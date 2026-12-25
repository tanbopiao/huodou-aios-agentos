"""A9 元迭代：本地轮次自驱认领与依赖顺序编排。

边界：
- 本模块只读取本地轮次状态并做确定性选择；不触网、不新增定时任务、不修改账本历史。
- 它是控制平面内部编排器，不新增第 28 个业务算子；27 算子台账仍由种子 JSON 维护。
- ``needs_authoring`` 的 GATES-PASS 轮次保持待补齐状态，不被选择为可执行轮次；
  BLOCKED 轮次受重试上限约束，避免失败轮次无限抢占队列。
"""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .audit import AuditLog

SCHEMA = "AGENTOS-ROUND-ITERATION-V1"
ACTIVE_STATUSES = {"PENDING", "GATES-PASS"}
DONE_STATUS = "DONE"
BLOCKED_STATUS = "BLOCKED"
DEFAULT_MAX_BLOCKED_ATTEMPTS = 2


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def _sha256_json(value: Any) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


@dataclass
class DependencyResult:
    dep_id: str
    status: Optional[str]
    satisfied: bool
    reason: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "dep_id": self.dep_id,
            "status": self.status,
            "satisfied": self.satisfied,
            "reason": self.reason,
        }


@dataclass
class RoundSelection:
    round_id: str
    code: str
    task: str
    status: str
    needs_authoring: bool
    eligible: bool
    reason: str
    dependencies: List[DependencyResult] = field(default_factory=list)
    evidence_hash: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "round_id": self.round_id,
            "code": self.code,
            "task": self.task,
            "status": self.status,
            "needs_authoring": self.needs_authoring,
            "eligible": self.eligible,
            "reason": self.reason,
            "dependencies": [dep.to_dict() for dep in self.dependencies],
            "evidence_hash": self.evidence_hash,
        }


@dataclass
class IterationResult:
    schema: str
    selected: Optional[RoundSelection]
    skipped: List[RoundSelection]
    round_count: int
    eligible_count: int
    audit_height: int
    evidence_hash: str
    boundary: Dict[str, Any]
    next_stage: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema": self.schema,
            "selected": self.selected.to_dict() if self.selected else None,
            "skipped": [item.to_dict() for item in self.skipped],
            "round_count": self.round_count,
            "eligible_count": self.eligible_count,
            "audit_height": self.audit_height,
            "evidence_hash": self.evidence_hash,
            "boundary": copy.deepcopy(self.boundary),
            "next_stage": self.next_stage,
        }


class RoundIteration:
    """按依赖、状态、作者补齐标记和重试上限确定性认领下一轮。"""

    def __init__(
        self,
        state: Dict[str, Any],
        audit: Optional[AuditLog] = None,
        max_blocked_attempts: int = DEFAULT_MAX_BLOCKED_ATTEMPTS,
    ) -> None:
        self.state = copy.deepcopy(state or {})
        self.audit = audit
        self.max_blocked_attempts = max(1, int(max_blocked_attempts))
        self.rounds: List[Dict[str, Any]] = list(self.state.get("rounds") or [])
        self.by_id = {str(round_item.get("id")): round_item for round_item in self.rounds}
        self.boundary = {
            "offline": True,
            "network_connection": False,
            "external_write": False,
            "append_only": True,
            "business_operator_delta": 0,
            "new_scheduled_task": False,
        }

    def _dependency_results(self, round_item: Dict[str, Any]) -> List[DependencyResult]:
        results: List[DependencyResult] = []
        dep_ids = round_item.get("depends_on") or round_item.get("dep") or []
        for dep_id in dep_ids:
            dep = self.by_id.get(str(dep_id))
            if dep is None:
                results.append(
                    DependencyResult(
                        dep_id=str(dep_id),
                        status=None,
                        satisfied=False,
                        reason="dependency_not_found",
                    )
                )
                continue
            dep_status = str(dep.get("status") or "UNKNOWN")
            satisfied = dep_status == DONE_STATUS
            reason = "dependency_done" if satisfied else "dependency_not_done"
            results.append(
                DependencyResult(
                    dep_id=str(dep_id),
                    status=dep_status,
                    satisfied=satisfied,
                    reason=reason,
                )
            )
        return results

    def _eligibility(self, round_item: Dict[str, Any]) -> tuple[bool, str, List[DependencyResult]]:
        round_id = str(round_item.get("id") or "unknown")
        status = str(round_item.get("status") or "UNKNOWN")
        needs_authoring = bool(round_item.get("needs_authoring"))
        dependencies = self._dependency_results(round_item)

        if status == DONE_STATUS:
            return False, "already_done", dependencies
        if status not in ACTIVE_STATUSES and status != BLOCKED_STATUS:
            return False, f"unsupported_status:{status}", dependencies
        if any(not dep.satisfied for dep in dependencies):
            return False, "dependency_not_satisfied", dependencies
        if status == BLOCKED_STATUS:
            attempts = int(round_item.get("attempts") or 0)
            if attempts >= self.max_blocked_attempts:
                return False, "blocked_retry_cap", dependencies
            return True, "blocked_retry_allowed", dependencies
        if status == "GATES-PASS" and needs_authoring:
            return False, "authoring_pending", dependencies
        return True, "eligible", dependencies

    def select(self) -> IterationResult:
        selected: Optional[RoundSelection] = None
        skipped: List[RoundSelection] = []
        eligible_count = 0

        for round_item in self.rounds:
            round_id = str(round_item.get("id") or "unknown")
            code = str(round_item.get("code") or "")
            task = str(round_item.get("task") or "")
            status = str(round_item.get("status") or "UNKNOWN")
            needs_authoring = bool(round_item.get("needs_authoring"))
            eligible, reason, dependencies = self._eligibility(round_item)
            payload = {
                "id": round_id,
                "code": code,
                "task": task,
                "status": status,
                "needs_authoring": needs_authoring,
                "eligible": eligible,
                "reason": reason,
                "dependencies": [dep.to_dict() for dep in dependencies],
            }
            selection = RoundSelection(
                round_id=round_id,
                code=code,
                task=task,
                status=status,
                needs_authoring=needs_authoring,
                eligible=eligible,
                reason=reason,
                dependencies=dependencies,
                evidence_hash=_sha256_json(payload),
            )
            if eligible:
                eligible_count += 1
                if selected is None:
                    selected = selection
                else:
                    skipped.append(selection)
            else:
                skipped.append(selection)

        result_payload = {
            "selected": selected.to_dict() if selected else None,
            "skipped": [item.to_dict() for item in skipped],
            "round_count": len(self.rounds),
            "eligible_count": eligible_count,
            "boundary": self.boundary,
            "next_stage": "A1",
        }
        evidence_hash = _sha256_json(result_payload)
        result = IterationResult(
            schema=SCHEMA,
            selected=selected,
            skipped=skipped,
            round_count=len(self.rounds),
            eligible_count=eligible_count,
            audit_height=self.audit.event_count if self.audit else 0,
            evidence_hash=evidence_hash,
            boundary=self.boundary,
            next_stage="A1",
        )
        if self.audit is not None:
            self.audit.append(
                subject="meta_loop",
                action="A9",
                obj="round_iteration",
                result="SELECTED" if selected else "NO-ROUND",
                evidence=result.to_dict(),
            )
        return result
