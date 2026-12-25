"""十层流水线编排。

- 按 layer 升序、层内按 id 升序执行；上游产物写入上下文供下游读取。
- PARKED / PREACTIVE 算子不阻断流水线；其占位契约写入上下文。
- 缺失上游产物时：标记降级、写审计记录，继续执行（不抛异常中断）。
- 离线口径：骨架默认 ``network_access=False``；配置显式开启网络即拒绝构造。
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Sequence

from ..constants import LAYER_ORDER, VALID_MODES
from .audit import AuditLog
from .base import Operator, OperatorResult
from .context import Context
from .registry import Registry, get_registry
from .runtime_gate import CompletionJudge, RuntimeBudget
from .runtime_snapshot import RuntimeSnapshotStore


class PipelineConfigError(ValueError):
    """流水线配置非法（模式非法或离线口径被突破）。"""


class Pipeline:
    def __init__(
        self,
        registry: Optional[Registry] = None,
        audit: Optional[AuditLog] = None,
        mode: str = "light",
        config: Optional[Dict[str, Any]] = None,
        budget: Optional[RuntimeBudget] = None,
        snapshot_store: Optional[RuntimeSnapshotStore] = None,
    ) -> None:
        if mode not in VALID_MODES:
            raise PipelineConfigError(f"非法运行模式: {mode}（允许 {sorted(VALID_MODES)}）")
        self.registry = registry or get_registry()
        self.audit = audit or AuditLog()
        self.mode = mode
        self.config = config or {}
        self.budget = budget
        self.snapshot_store = snapshot_store or RuntimeSnapshotStore()
        runtime = self.config.get("runtime", {}) if isinstance(self.config, dict) else {}
        if runtime.get("network_access") is True:
            raise PipelineConfigError(
                "骨架离线口径：禁止在本地流水线配置中开启 network_access。"
            )
        if self.budget is not None:
            self.audit.append(
                subject="pipeline",
                action="budget_init",
                obj="runtime_budget",
                result="active",
                evidence=self.budget.status(),
            )

    def plan(self) -> List[Dict[str, Any]]:
        """导出调度计划（层序 + 算子 id / code / 状态），不执行算子。"""
        return [
            {
                "layer": meta.layer,
                "operator_id": meta.id,
                "code": meta.code,
                "status": meta.status,
                "depends_on": list(meta.depends_on),
            }
            for meta in self.registry.topological_order()
        ]

    def run(self, inputs: Optional[Dict[str, Any]] = None) -> Context:
        context = Context(mode=self.mode, config=self.config)
        inputs = inputs or {}

        # 顶层输入直接挂到上下文（供 op01/op02 等读取）
        for key, value in inputs.items():
            context._outputs.setdefault(0, {})[key] = value

        validation = self.registry.validate()
        if not validation["ok"]:
            self.audit.append(
                subject="pipeline",
                action="validate",
                obj="registry",
                result="error",
                evidence={"errors": validation["errors"]},
            )
            raise RuntimeError("注册表拓扑校验失败: " + "; ".join(validation["errors"]))

        grouped = self.registry.by_layer()
        for layer in LAYER_ORDER:
            for meta in grouped.get(layer, []):
                operator = self.registry.instantiate(meta.id)
                result = self._execute(operator, context)
                if result.extra.get("budget_blocked") is True:
                    break
            if result.extra.get("budget_blocked") is True:
                break

        context.record_runtime_state(self.budget.status() if self.budget else None)
        self.audit.append(
            subject="pipeline",
            action="run",
            obj="context",
            result="completed",
            evidence=context.snapshot(),
        )
        return context

    def _execute(self, operator: Operator, context: Context) -> OperatorResult:
        if self.budget is not None:
            timeout = self.budget.check_timeout()
            if not timeout.allowed:
                blocked = OperatorResult(
                    operator_id=operator.id,
                    code=operator.code,
                    status=operator.status,
                    outputs={},
                    degraded=True,
                    warnings=[f"运行时超时停止: {timeout.reason}"],
                    blocking_reason=timeout.reason,
                    extra={
                        "budget_blocked": True,
                        "budget_status": self.budget.status(),
                    },
                )
                context.record_result(blocked)
                self.audit.append(
                    subject=f"op{operator.id:02d}",
                    action="budget_stop",
                    obj=operator.code,
                    result=timeout.reason,
                    evidence=self.budget.status(),
                )
                return blocked

            reserved = self.budget.reserve_round()
            if not reserved.allowed:
                blocked = OperatorResult(
                    operator_id=operator.id,
                    code=operator.code,
                    status=operator.status,
                    outputs={},
                    degraded=True,
                    warnings=[f"运行时轮次预算停止: {reserved.reason}"],
                    blocking_reason=reserved.reason,
                    extra={
                        "budget_blocked": True,
                        "budget_status": self.budget.status(),
                    },
                )
                context.record_result(blocked)
                self.audit.append(
                    subject=f"op{operator.id:02d}",
                    action="budget_stop",
                    obj=operator.code,
                    result=reserved.reason,
                    evidence=self.budget.status(),
                )
                return blocked

        # 上游产物完整性检查
        missing: List[str] = []
        for dep_id in operator.meta.depends_on:
            if not context.has_output(dep_id):
                missing.append(f"op{dep_id:02d}")
        if missing:
            context.record_missing_upstream(operator.id, missing)
            self.audit.append(
                subject=f"op{operator.id:02d}",
                action="degrade",
                obj="upstream",
                result="missing",
                evidence={"missing": missing, "code": operator.code},
            )

        try:
            result = operator.run(context)
        except Exception as exc:  # 算子内部异常 → 降级结果，不中断流水线
            result = OperatorResult(
                operator_id=operator.id,
                code=operator.code,
                status=operator.status,
                outputs={},
                degraded=True,
                warnings=[f"算子执行异常: {type(exc).__name__}: {exc}"],
                blocking_reason=operator.meta.blocking_reason,
            )
            self.audit.append(
                subject=f"op{operator.id:02d}",
                action="exception",
                obj=operator.code,
                result="degraded",
                evidence={"error": str(exc)},
            )

        if missing:
            result.degraded = True
            result.add_warning(f"缺失上游产物: {', '.join(missing)}")

        if self.budget is not None:
            output_bytes = len(
                json.dumps(
                    result.outputs,
                    ensure_ascii=False,
                    sort_keys=True,
                    default=str,
                ).encode("utf-8")
            )
            output_verdict = self.budget.record_output(output_bytes)
            if not output_verdict.allowed:
                result.degraded = True
                result.add_warning(f"输出预算停止: {output_verdict.reason}")
                result.blocking_reason = output_verdict.reason
                result.extra["budget_blocked"] = True
                result.extra["budget_status"] = self.budget.status()
                self.audit.append(
                    subject=f"op{operator.id:02d}",
                    action="budget_stop",
                    obj=operator.code,
                    result=output_verdict.reason,
                    evidence=self.budget.status(),
                )

        context.record_result(result)
        self.audit.append(
            subject=f"op{operator.id:02d}",
            action="run",
            obj=operator.code,
            result=result.status,
            evidence={
                "layer": operator.layer,
                "degraded": result.degraded,
                "warnings": result.warnings,
                "evolution_state": result.evolution_state,
                "budget_blocked": result.extra.get("budget_blocked", False),
            },
        )
        return result

    def save_runtime_snapshot(
        self,
        context: Context,
        *,
        verdict: Optional[CompletionVerdict] = None,
        snapshot_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        saved = self.snapshot_store.save(
            context=context,
            budget=self.budget,
            audit=self.audit,
            verdict=verdict,
            snapshot_id=snapshot_id,
            metadata=metadata,
        )
        self.audit.append(
            subject="pipeline",
            action="runtime_snapshot_save",
            obj="context",
            result="saved",
            evidence=saved,
        )
        return saved

    def restore_runtime_snapshot(self, path: Any) -> Dict[str, Any]:
        loaded = self.snapshot_store.load(path)
        self.budget = loaded["budget"]
        self.audit.append(
            subject="pipeline",
            action="runtime_snapshot_restore",
            obj="context",
            result="restored",
            evidence={
                "state_hash": loaded["state_hash"],
                "audit_event_count": (loaded["audit"] or {}).get("event_count"),
                "result_count": len(loaded["context"].results),
                "budget_stop_reason": (loaded["budget"].stop_reason if loaded["budget"] else None),
            },
        )
        return loaded

    def evaluate_completion(
        self,
        *,
        artifacts: Sequence[Any],
        evidence: Sequence[Any] | Dict[str, Any],
        blockers: Sequence[str],
        tests_green: bool,
        config_valid: bool,
        model_self_completed: bool = False,
    ):
        verdict = CompletionJudge().evaluate(
            artifacts=artifacts,
            evidence=evidence,
            blockers=blockers,
            tests_green=tests_green,
            config_valid=config_valid,
            model_self_completed=model_self_completed,
        )
        self.audit.append(
            subject="pipeline",
            action="completion",
            obj="completion_judge",
            result=verdict.state,
            evidence=verdict.to_dict(),
        )
        return verdict
