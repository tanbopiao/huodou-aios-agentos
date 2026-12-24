"""十层流水线编排。

- 按 layer 升序、层内按 id 升序执行；上游产物写入上下文供下游读取。
- PARKED / PREACTIVE 算子不阻断流水线；其占位契约写入上下文。
- 缺失上游产物时：标记降级、写审计记录，继续执行（不抛异常中断）。
- 离线口径：骨架默认 ``network_access=False``；配置显式开启网络即拒绝构造。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..constants import LAYER_ORDER, VALID_MODES
from .audit import AuditLog
from .base import Operator, OperatorResult
from .context import Context
from .registry import Registry, get_registry


class PipelineConfigError(ValueError):
    """流水线配置非法（模式非法或离线口径被突破）。"""


class Pipeline:
    def __init__(
        self,
        registry: Optional[Registry] = None,
        audit: Optional[AuditLog] = None,
        mode: str = "light",
        config: Optional[Dict[str, Any]] = None,
    ) -> None:
        if mode not in VALID_MODES:
            raise PipelineConfigError(f"非法运行模式: {mode}（允许 {sorted(VALID_MODES)}）")
        self.registry = registry or get_registry()
        self.audit = audit or AuditLog()
        self.mode = mode
        self.config = config or {}
        runtime = self.config.get("runtime", {}) if isinstance(self.config, dict) else {}
        if runtime.get("network_access") is True:
            raise PipelineConfigError(
                "骨架离线口径：禁止在本地流水线配置中开启 network_access。"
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
                self._execute(operator, context)

        self.audit.append(
            subject="pipeline",
            action="run",
            obj="context",
            result="completed",
            evidence=context.snapshot(),
        )
        return context

    def _execute(self, operator: Operator, context: Context) -> OperatorResult:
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
            },
        )
        return result
