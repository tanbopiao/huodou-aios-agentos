"""A1–A9 元自治循环：把感知、学习、吸收、创造、验证、校验、存储、修复、迭代映射到现有 AgentOS 运行时。

边界：
- 本循环是控制平面内的本地状态编排器，不新增第 27+ 业务算子；27 算子台账仍由 seed JSON 作为唯一事实源。
- 循环不触网、不调用付费模型；外部连接器、生产库、RAG、RBAC、监控与 HA 继续保持授权后占位。
- 每个阶段输出结构化结果、证据与下一阶段；A9 回到 A1 形成闭环，但不伪造 measured 进化结论。
"""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

from .audit import AuditLog
from .base import Artifact
from .context import Context
from .iteration import RoundIteration
from .pipeline import Pipeline
from .registry import Registry, get_registry
from .repair_round import RepairRound


class MetaStage(str, Enum):
    """A1–A9 元循环阶段编号。"""

    PERCEIVE = "A1"
    LEARN = "A2"
    ABSORB = "A3"
    CREATE = "A4"
    VERIFY_AUTONOMY = "A5"
    CHECK = "A6"
    STORE = "A7"
    REPAIR = "A8"
    ITERATE = "A9"


STAGE_ORDER: List[MetaStage] = list(MetaStage)

STAGE_DEFINITIONS: Dict[MetaStage, Dict[str, Any]] = {
    MetaStage.PERCEIVE: {
        "name_zh": "元感知",
        "summary": "采集上下文、预算、审计高度、注册表计划与养料候选，形成本轮观测基线。",
        "module_refs": ["Context", "AuditLog", "RuntimeBudget", "Registry", "feed candidates"],
        "operator_refs": [1, 2, 3, 6],
    },
    MetaStage.LEARN: {
        "name_zh": "元学习",
        "summary": "从降级记录、候选状态、审计高度和本地证据中提炼可回溯的学习结论。",
        "module_refs": ["Context.degradations", "AuditLog", "truth/drift/relation operators"],
        "operator_refs": [1, 3, 6, 7, 10],
    },
    MetaStage.ABSORB: {
        "name_zh": "元吸收",
        "summary": "只吸收已通过对账的 queued/approved 候选；needs_review、rejected、parked 保持原状态。",
        "module_refs": ["feed candidate ledger", "truth reconcile", "backlog mapping"],
        "operator_refs": [1, 3, 17],
    },
    MetaStage.CREATE: {
        "name_zh": "元创造",
        "summary": "基于学习结论与待办约束生成本地提案/产物草案，产物载荷计算可复算哈希。",
        "module_refs": ["Context Artifact", "decision/risk operators"],
        "operator_refs": [22, 23],
    },
    MetaStage.VERIFY_AUTONOMY: {
        "name_zh": "元自治验证",
        "summary": "校验离线边界、预算状态、证据齐备性、测试与配置口径；模型自述不能替代运行时验收。",
        "module_refs": ["CompletionJudge", "RuntimeBudget", "Pipeline offline config"],
        "operator_refs": [22, 23],
    },
    MetaStage.CHECK: {
        "name_zh": "元校验",
        "summary": "复核注册表拓扑、审计完整性、候选证据哈希与敏感键泄漏；不通过项进入修复队列。",
        "module_refs": ["Registry.validate", "AuditLog integrity", "CredentialPolicy", "Merkle-DAG"],
        "operator_refs": [18, 20, 26],
    },
    MetaStage.STORE: {
        "name_zh": "元存储",
        "summary": "把上下文、预算、审计高度、完成判定和阶段状态写入本地快照或可序列化状态字典。",
        "module_refs": ["RuntimeSnapshotStore", "LocalJsonStore", "AuditLog", "Merkle-DAG manifest"],
        "operator_refs": [16, 17, 18],
    },
    MetaStage.REPAIR: {
        "name_zh": "元修复",
        "summary": "把降级、校验失败、自治验收缺项转换为有界修复动作；隔离问题分支，不覆盖历史账本。",
        "module_refs": ["pipeline degradation path", "eFuse isolation", "snapshot restore", "backlog blocker"],
        "operator_refs": [20, 23],
    },
    MetaStage.ITERATE: {
        "name_zh": "元迭代",
        "summary": "回写下一轮开放任务，闭环指回 A1；迭代节奏沿用既有定时循环，不新增第二条调度任务。",
        "module_refs": ["scheduled completion queue", "RuntimeSnapshotStore", "backlog"],
        "operator_refs": [14, 15],
    },
}

_ABSORBABLE_STATUSES = {"queued", "approved", "absorbed"}
_PENDING_STATUSES = {"needs_review", "rejected", "parked"}


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def _sha256_json(value: Any) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


@dataclass
class MetaStageResult:
    stage: str
    name_zh: str
    status: str
    summary: str
    module_refs: List[str]
    operator_refs: List[int]
    outputs: Dict[str, Any] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)
    evidence: Dict[str, Any] = field(default_factory=dict)
    next_stage: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "stage": self.stage,
            "name_zh": self.name_zh,
            "status": self.status,
            "summary": self.summary,
            "module_refs": list(self.module_refs),
            "operator_refs": list(self.operator_refs),
            "outputs": copy.deepcopy(self.outputs),
            "warnings": list(self.warnings),
            "evidence": copy.deepcopy(self.evidence),
            "next_stage": self.next_stage,
        }


@dataclass
class MetaLoopResult:
    cycle: int
    closed_loop: bool
    stages: List[MetaStageResult]
    state: Dict[str, Any]
    audit_height: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cycle": self.cycle,
            "closed_loop": self.closed_loop,
            "stages": [stage.to_dict() for stage in self.stages],
            "state": copy.deepcopy(self.state),
            "audit_height": self.audit_height,
        }


class MetaLoop:
    """本地 A1–A9 元循环编排器。"""

    def __init__(
        self,
        pipeline: Optional[Pipeline] = None,
        audit: Optional[AuditLog] = None,
        context: Optional[Context] = None,
        registry: Optional[Registry] = None,
        config: Optional[Dict[str, Any]] = None,
        cycle: int = 1,
    ) -> None:
        self.pipeline = pipeline
        self.audit = audit or AuditLog()
        self.context = context or Context(config=config or {})
        self.registry = registry or (pipeline.registry if pipeline else get_registry())
        self.config = copy.deepcopy(config or {})
        self.cycle = max(1, int(cycle))

    def run(self, inputs: Optional[Dict[str, Any]] = None) -> MetaLoopResult:
        inputs = copy.deepcopy(inputs or {})
        state: Dict[str, Any] = {
            "cycle": self.cycle,
            "observations": {},
            "learnings": [],
            "absorbed_candidates": [],
            "pending_candidates": [],
            "proposal": None,
            "autonomy_check": {},
            "registry_check": {},
            "stored": {},
            "repair_actions": [],
            "iteration": {},
        }
        stages: List[MetaStageResult] = []

        for index, stage in enumerate(STAGE_ORDER):
            handler = getattr(self, f"_{stage.value.lower()}")
            result = handler(state, inputs)
            if index + 1 < len(STAGE_ORDER):
                result.next_stage = STAGE_ORDER[index + 1].value
            else:
                result.next_stage = STAGE_ORDER[0].value
            stages.append(result)
            self.audit.append(
                subject="meta_loop",
                action=stage.value,
                obj="agentos_meta_cycle",
                result=result.status,
                evidence=result.to_dict(),
            )

        closed = stages[-1].outputs.get("loop_closed", False) is True
        final_state = copy.deepcopy(state)
        final_state["state_hash"] = _sha256_json(
            {
                "cycle": self.cycle,
                "observations": state["observations"],
                "learnings": state["learnings"],
                "absorbed": state["absorbed_candidates"],
                "pending": state["pending_candidates"],
                "proposal": state["proposal"],
                "autonomy": state["autonomy_check"],
                "registry": state["registry_check"],
                "stored": state["stored"],
                "repair": state["repair_actions"],
                "iteration": state["iteration"],
            }
        )
        return MetaLoopResult(
            cycle=self.cycle,
            closed_loop=closed,
            stages=stages,
            state=final_state,
            audit_height=self.audit.event_count,
        )

    # -- A1 感知 ------------------------------------------------------------
    def _a1(self, state: Dict[str, Any], inputs: Dict[str, Any]) -> MetaStageResult:
        definition = STAGE_DEFINITIONS[MetaStage.PERCEIVE]
        budget = self.pipeline.budget.status() if self.pipeline and self.pipeline.budget else None
        plan = [
            {
                "operator_id": meta.id,
                "code": meta.code,
                "status": meta.status,
                "depends_on": list(meta.depends_on),
            }
            for meta in self.registry.topological_order()
        ]
        observations = {
            "context_snapshot": self.context.snapshot(),
            "budget": budget,
            "audit_height": self.audit.event_count,
            "registry_plan": plan,
            "input_keys": sorted(str(key) for key in inputs.keys()),
            "feed_candidates": copy.deepcopy(inputs.get("candidates", [])),
        }
        state["observations"] = observations
        return self._result(
            MetaStage.PERCEIVE,
            status="PASS",
            outputs={
                "observed": True,
                "input_count": len(observations["input_keys"]),
                "candidate_count": len(observations["feed_candidates"]),
                "registry_operator_count": len(plan),
            },
            evidence={"observations_hash": _sha256_json(observations)},
        )

    # -- A2 学习 ------------------------------------------------------------
    def _a2(self, state: Dict[str, Any], inputs: Dict[str, Any]) -> MetaStageResult:
        degraded = self.context.degraded_operator_ids()
        candidates = state["observations"].get("feed_candidates", [])
        status_counts: Dict[str, int] = {}
        for candidate in candidates:
            status = str(candidate.get("status", "unknown"))
            status_counts[status] = status_counts.get(status, 0) + 1
        learnings: List[Dict[str, Any]] = []
        if degraded:
            learnings.append(
                {
                    "kind": "degraded_operators",
                    "operator_ids": degraded,
                    "lesson": "复核缺失上游产物与降级原因，修复前不得把降级算子输出视为完整真值。",
                }
            )
        if status_counts:
            learnings.append(
                {
                    "kind": "candidate_status",
                    "counts": status_counts,
                    "lesson": "候选必须先对账、去重并标注证据；未通过校验前留在草稿或待审状态。",
                }
            )
        learnings.append(
            {
                "kind": "runtime_evidence",
                "audit_height": state["observations"].get("audit_height"),
                "lesson": "预算、审计高度、产物哈希和上下文快照必须同链回溯，完成判定不依赖模型自述。",
            }
        )
        state["learnings"] = learnings
        return self._result(
            MetaStage.LEARN,
            status="PASS",
            outputs={"learning_count": len(learnings), "degraded_operator_ids": degraded},
            evidence={"learning_hash": _sha256_json(learnings)},
        )

    # -- A3 吸收 ------------------------------------------------------------
    def _a3(self, state: Dict[str, Any], inputs: Dict[str, Any]) -> MetaStageResult:
        absorbed: List[Dict[str, Any]] = []
        pending: List[Dict[str, Any]] = []
        for candidate in state["observations"].get("feed_candidates", []):
            record = copy.deepcopy(candidate)
            status = str(record.get("status", "unknown"))
            record.setdefault("source_ref", record.get("source", ""))
            record.setdefault("raw_hash", record.get("hash", ""))
            if status in _ABSORBABLE_STATUSES:
                record["absorbed_at_stage"] = "A3"
                absorbed.append(record)
            else:
                record.setdefault("pending_reason", f"status={status}; 未进入吸收队列")
                pending.append(record)
        state["absorbed_candidates"] = absorbed
        state["pending_candidates"] = pending
        warnings: List[str] = []
        if pending:
            warnings.append(f"{len(pending)} 个候选未吸收，保持待审/挂起/拒绝状态。")
        return self._result(
            MetaStage.ABSORB,
            status="PASS" if absorbed or not state["observations"].get("feed_candidates") else "WARNING",
            outputs={"absorbed_count": len(absorbed), "pending_count": len(pending)},
            warnings=warnings,
            evidence={
                "absorbed_ids": [c.get("candidate_id") for c in absorbed],
                "pending_ids": [c.get("candidate_id") for c in pending],
            },
        )

    # -- A4 创造 ------------------------------------------------------------
    def _a4(self, state: Dict[str, Any], inputs: Dict[str, Any]) -> MetaStageResult:
        next_tasks = inputs.get("open_tasks") or [
            item.get("id", "unspecified")
            for item in state.get("repair_actions", [])
        ] or ["继续按既有定时补齐队列推进"]
        proposal_payload = {
            "schema": "AGENTOS-META-LOOP-PROPOSAL-V1",
            "cycle": self.cycle,
            "based_on_learnings": [item.get("kind") for item in state["learnings"]],
            "absorbed_count": len(state["absorbed_candidates"]),
            "open_tasks": list(next_tasks),
            "synthetic_marker": inputs.get("_marker", ""),
        }
        proposal = {
            "key": "meta_loop_proposal",
            "payload": proposal_payload,
            "producer_id": 0,
            "schema_name": proposal_payload["schema"],
            "sha256": _sha256_json(proposal_payload),
        }
        state["proposal"] = proposal
        self.context.add_artifact(
            Artifact(
                key=proposal["key"],
                payload=proposal["payload"],
                producer_id=proposal["producer_id"],
                schema_name=proposal["schema_name"],
            )
        )
        return self._result(
            MetaStage.CREATE,
            status="PASS",
            outputs={"proposal_key": proposal["key"], "artifact_hash": proposal["sha256"]},
            evidence={"proposal": proposal},
        )

    # -- A5 自治验证 ---------------------------------------------------------
    def _a5(self, state: Dict[str, Any], inputs: Dict[str, Any]) -> MetaStageResult:
        runtime = self.config.get("runtime", {}) if isinstance(self.config, dict) else {}
        offline_ok = runtime.get("network_access", False) is False
        tests_green = bool(inputs.get("tests_green", False))
        config_valid = bool(inputs.get("config_valid", True))
        evidence_ready = bool(state["proposal"])
        missing: List[str] = []
        if not offline_ok:
            missing.append("network_access_must_be_false")
        if not tests_green:
            missing.append("tests_green")
        if not config_valid:
            missing.append("config_valid")
        if not evidence_ready:
            missing.append("proposal_evidence")
        status = "PASS" if not missing else "BLOCKED"
        check = {
            "offline": offline_ok,
            "tests_green": tests_green,
            "config_valid": config_valid,
            "evidence_ready": evidence_ready,
            "missing": missing,
        }
        state["autonomy_check"] = check
        warnings = [f"自治验收缺项: {item}" for item in missing]
        return self._result(
            MetaStage.VERIFY_AUTONOMY,
            status=status,
            outputs=check,
            warnings=warnings,
            evidence={"autonomy_hash": _sha256_json(check)},
        )

    # -- A6 校验 ------------------------------------------------------------
    def _a6(self, state: Dict[str, Any], inputs: Dict[str, Any]) -> MetaStageResult:
        validation = self.registry.validate()
        corrupted = list(self.audit.corrupted_lines) if self.audit else []
        absorbed = state["absorbed_candidates"]
        missing_evidence = [
            str(c.get("candidate_id", "unknown"))
            for c in absorbed
            if not c.get("source_ref") or not c.get("raw_hash")
        ]
        sensitive_keys = _find_sensitive_keys(state)
        check = {
            "registry_ok": validation["ok"],
            "registry_errors": validation["errors"],
            "audit_corrupted_lines": len(corrupted),
            "absorbed_missing_evidence": missing_evidence,
            "sensitive_keys_found": sensitive_keys,
        }
        ok = (
            validation["ok"]
            and not corrupted
            and not missing_evidence
            and not sensitive_keys
        )
        state["registry_check"] = check
        warnings: List[str] = []
        if validation["errors"]:
            warnings.append("注册表拓扑校验存在错误。")
        if missing_evidence:
            warnings.append("部分已吸收候选缺少来源或哈希证据。")
        if sensitive_keys:
            warnings.append("状态中发现疑似敏感键名。")
        return self._result(
            MetaStage.CHECK,
            status="PASS" if ok else "FAILED",
            outputs=check,
            warnings=warnings,
            evidence={"check_hash": _sha256_json(check)},
        )

    # -- A7 存储 ------------------------------------------------------------
    def _a7(self, state: Dict[str, Any], inputs: Dict[str, Any]) -> MetaStageResult:
        saved: Dict[str, Any]
        if self.pipeline is not None:
            saved = self.pipeline.save_runtime_snapshot(
                self.context,
                metadata={"meta_loop_cycle": self.cycle, "stage": MetaStage.STORE.value},
            )
            storage_target = "runtime_snapshot"
        else:
            stored_state = {
                "context": self.context.export_state(),
                "autonomy_check": state["autonomy_check"],
                "registry_check": state["registry_check"],
                "absorbed_candidates": state["absorbed_candidates"],
            }
            saved = {
                "path": None,
                "state_hash": _sha256_json(stored_state),
                "audit_event_count": self.audit.event_count,
            }
            storage_target = "local_state_dict"
        record = {
            "storage_target": storage_target,
            "state_hash": saved.get("state_hash"),
            "audit_event_count": saved.get("audit_event_count", self.audit.event_count),
            "artifact_count": len(self.context.artifacts),
        }
        state["stored"] = record
        return self._result(
            MetaStage.STORE,
            status="PASS",
            outputs=record,
            evidence={"saved": saved},
        )

    # -- A8 修复 ------------------------------------------------------------
    def _a8(self, state: Dict[str, Any], inputs: Dict[str, Any]) -> MetaStageResult:
        autonomy = state["autonomy_check"]
        registry = state["registry_check"]
        checks = [
            {
                "name": "autonomy_verify",
                "pass": not autonomy.get("missing"),
                "blockers": autonomy.get("missing", []),
                "evidence": autonomy,
            },
            {
                "name": "registry_topology",
                "pass": registry.get("registry_ok", False),
                "blockers": registry.get("registry_errors", []),
                "evidence": registry,
            },
            {
                "name": "feed_candidate",
                "pass": not registry.get("absorbed_missing_evidence"),
                "blockers": registry.get("absorbed_missing_evidence", []),
                "evidence": registry,
            },
        ]
        repair = RepairRound(audit=self.audit)
        repair_result = repair.run(checks, context=self.context)
        actions = [action.to_dict() for action in repair_result.actions]
        state["repair_actions"] = actions
        status = "OK" if not actions else "REPAIR_PENDING"
        return self._result(
            MetaStage.REPAIR,
            status=status,
            outputs={
                "repair_round_id": repair_result.round_id,
                "triggered": repair_result.triggered,
                "repair_action_count": len(actions),
                "gate_pass": repair_result.gate_pass,
                "omitted_issue_keys": repair_result.omitted_issue_keys,
            },
            evidence={"repair_round": repair_result.to_dict()},
        )

    # -- A9 迭代 ------------------------------------------------------------
    def _a9(self, state: Dict[str, Any], inputs: Dict[str, Any]) -> MetaStageResult:
        open_tasks = inputs.get("open_tasks") or [
            action.get("proposed_fix") or action.get("action")
            for action in state["repair_actions"]
        ] or ["继续按既有定时补齐队列推进"]
        round_selection = None
        round_state = inputs.get("round_state")
        if isinstance(round_state, dict):
            selection_result = RoundIteration(round_state, audit=self.audit).select()
            round_selection = selection_result.to_dict()
            selected = selection_result.selected
            if selected is not None:
                open_tasks = [f"{selected.round_id}: {selected.task}"]
        iteration = {
            "next_round": self.cycle + 1,
            "next_stage": MetaStage.PERCEIVE.value,
            "open_tasks": list(open_tasks),
            "loop_closed": True,
            "schedule_binding": "existing_cron; no second scheduled task",
            "round_selection": round_selection,
        }
        state["iteration"] = iteration
        return self._result(
            MetaStage.ITERATE,
            status="PASS",
            outputs=iteration,
            evidence={"iteration_hash": _sha256_json(iteration)},
        )

    def _result(
        self,
        stage: MetaStage,
        status: str,
        outputs: Dict[str, Any],
        warnings: Optional[List[str]] = None,
        evidence: Optional[Dict[str, Any]] = None,
    ) -> MetaStageResult:
        definition = STAGE_DEFINITIONS[stage]
        return MetaStageResult(
            stage=stage.value,
            name_zh=definition["name_zh"],
            status=status,
            summary=definition["summary"],
            module_refs=list(definition["module_refs"]),
            operator_refs=list(definition["operator_refs"]),
            outputs=copy.deepcopy(outputs),
            warnings=list(warnings or []),
            evidence=copy.deepcopy(evidence or {}),
        )


def _find_sensitive_keys(value: Any, path: str = "") -> List[str]:
    sensitive = ("token", "secret", "password", "private_key", "credential", "api_key")
    found: List[str] = []
    if isinstance(value, dict):
        for key, child in value.items():
            key_text = str(key).lower()
            if any(name in key_text for name in sensitive):
                found.append(f"{path}.{key}" if path else key_text)
            found.extend(_find_sensitive_keys(child, f"{path}.{key}" if path else str(key)))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            found.extend(_find_sensitive_keys(child, f"{path}[{index}]"))
    return sorted(set(found))
