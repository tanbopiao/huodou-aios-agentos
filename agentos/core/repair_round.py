"""A8 元修复：闸门红自动开本地修复轮。

流程为「定位 → 有界修复提案 → 重跑闸门」，全程写入本地追加式账本与审计链。
本模块只编排本地状态、证据哈希和修复动作清单；不自动修改源码、不触发外部
写入、不新增第 28 个业务算子。修复动作默认保持 ``pending``，是否落地仍由后续
离线回归与人工/自治闸门确认。
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

try:  # POSIX 文件锁；非 POSIX 平台退化为无锁单进程写
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - 非 POSIX 回退
    _fcntl = None  # type: ignore[assignment]

from ..constants import DATA_DIR
from .audit import AuditLog
from .context import Context

SCHEMA = "AGENTOS-REPAIR-ROUND-V1"

_SENSITIVE_KEY_PATTERN = re.compile(
    r"(api[_-]?key|token|secret|password|passwd|private[_-]?key|credential)",
    re.IGNORECASE,
)

_HIGH_SEVERITY_CHECKS = {"autonomy_verify", "registry_topology", "audit_integrity"}
_MEDIUM_SEVERITY_CHECKS = {"feed_candidate", "context_degradation"}


def _scrub(value: Any) -> Any:
    if isinstance(value, dict):
        cleaned: Dict[str, Any] = {}
        for key, item in value.items():
            if _SENSITIVE_KEY_PATTERN.search(str(key)):
                cleaned[key] = "<redacted>"
            else:
                cleaned[key] = _scrub(item)
        return cleaned
    if isinstance(value, list):
        return [_scrub(item) for item in value]
    return value


def _canonical_hash(payload: Any) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _now() -> str:
    return _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=8))).isoformat(timespec="seconds")


def _normalize_check(check: Dict[str, Any]) -> Dict[str, Any]:
    blockers = check.get("blockers") or []
    if isinstance(blockers, str):
        blockers = [blockers]
    blockers = [str(item).strip() for item in blockers if str(item).strip()]
    reason = str(check.get("reason") or check.get("message") or "").strip()
    return {
        "name": str(check.get("name") or "unnamed_gate"),
        "pass": bool(check.get("pass", check.get("ok", False))),
        "reason": reason,
        "blockers": blockers,
        "evidence": _scrub(check.get("evidence") or {}),
    }


def _check_summary(checks: List[Dict[str, Any]]) -> Dict[str, Any]:
    failures = [
        {"name": item["name"], "reason": item["reason"], "blockers": item["blockers"]}
        for item in checks
        if not item["pass"]
    ]
    return {
        "executed": True,
        "check_count": len(checks),
        "failure_count": len(failures),
        "gate_pass": not failures,
        "failures": failures,
    }


@dataclass
class RepairAction:
    """单条有界修复动作；不代表已经修复完成。"""

    action_id: str
    severity: str
    scope: str
    issue_key: str
    diagnosis: str
    proposed_fix: str
    evidence_hash: str
    status: str = "pending"
    boundary: Dict[str, Any] = field(
        default_factory=lambda: {
            "offline": True,
            "network_connection": False,
            "external_write": False,
            "source_mutation": False,
            "append_only": True,
        }
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "action_id": self.action_id,
            "severity": self.severity,
            "scope": self.scope,
            "issue_key": self.issue_key,
            "diagnosis": self.diagnosis,
            "proposed_fix": self.proposed_fix,
            "evidence_hash": self.evidence_hash,
            "status": self.status,
            "boundary": self.boundary,
        }


@dataclass
class RepairRoundResult:
    schema: str
    round_id: str
    triggered: bool
    gate_pass: bool
    failure_count: int
    action_count: int
    actions: List[RepairAction]
    omitted_issue_keys: List[str]
    gate_runs: Dict[str, Any]
    audit_height: int
    evidence_hash: str
    boundary: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema": self.schema,
            "round_id": self.round_id,
            "triggered": self.triggered,
            "gate_pass": self.gate_pass,
            "failure_count": self.failure_count,
            "action_count": self.action_count,
            "actions": [action.to_dict() for action in self.actions],
            "omitted_issue_keys": self.omitted_issue_keys,
            "gate_runs": self.gate_runs,
            "audit_height": self.audit_height,
            "evidence_hash": self.evidence_hash,
            "boundary": self.boundary,
        }


class RepairRound:
    """闸门红修复轮账本与触发器。

    - ``path``：本地追加式 JSONL 修复轮账本；缺省落在 ``data/repair/repair-rounds.jsonl``。
    - ``audit``：可选审计链；触发、重跑闸门与动作数量都会留痕。
    - ``max_actions``：单轮修复动作上限，防止异常闸门产生无界动作清单。
    """

    def __init__(
        self,
        path: Optional[Path] = None,
        audit: Optional[AuditLog] = None,
        max_actions: int = 12,
    ) -> None:
        self.path = Path(path) if path else DATA_DIR / "repair" / "repair-rounds.jsonl"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.audit = audit
        self.max_actions = max(1, int(max_actions))
        self._corrupted: List[Tuple[int, str]] = []

    @property
    def corrupted_lines(self) -> List[Tuple[int, str]]:
        return list(self._corrupted)

    def read_all(self) -> List[Dict[str, Any]]:
        if not self.path.exists():
            return []
        records: List[Dict[str, Any]] = []
        self._corrupted = []
        with open(self.path, "r", encoding="utf-8", errors="replace") as fh:
            for lineno, line in enumerate(fh, 1):
                raw = line.strip()
                if not raw:
                    continue
                try:
                    record = json.loads(raw)
                    if not isinstance(record, dict):
                        raise ValueError("修复轮记录不是 JSON 对象")
                except Exception as exc:  # noqa: BLE001 - 坏行只登记不抛出
                    self._corrupted.append((lineno, f"{type(exc).__name__}: {exc}"))
                    continue
                records.append(record)
        return records

    def _severity(self, check_name: str) -> str:
        if check_name in _HIGH_SEVERITY_CHECKS:
            return "high"
        if check_name in _MEDIUM_SEVERITY_CHECKS:
            return "medium"
        return "medium"

    def _fix_for(self, check_name: str) -> str:
        fixes = {
            "autonomy_verify": "补齐缺失验收证据；修复前不得把未通过闸门标记为完成。",
            "registry_topology": "复核算子依赖、层级、状态与种子台账；修复拓扑冲突后重跑注册表校验。",
            "audit_integrity": "回放审计链并登记坏行或时间戳回退；修复追加写入后校验审计高度连续性。",
            "feed_candidate": "补齐候选来源、摘录哈希与对账证据；待审候选不得提升为真值。",
            "context_degradation": "复核缺失上游产物与降级边界；补离线回归测试；修复前保留降级标注。",
        }
        return fixes.get(
            check_name,
            "定位失败闸门的最小本地缺陷，补充离线回归测试后重跑闸门；不触发外部写入。",
        )

    def _action(
        self,
        scope: str,
        diagnosis: str,
        severity: str,
        proposed_fix: str,
        evidence: Dict[str, Any],
    ) -> RepairAction:
        issue_payload = {"scope": scope, "diagnosis": diagnosis}
        issue_hash = _canonical_hash(issue_payload)
        evidence_hash = _canonical_hash({"issue": issue_payload, "evidence": evidence})
        return RepairAction(
            action_id="REPAIR-" + issue_hash[:12],
            severity=severity,
            scope=scope,
            issue_key=issue_hash,
            diagnosis=diagnosis,
            proposed_fix=proposed_fix,
            evidence_hash=evidence_hash,
        )

    def _actions_from_checks(self, checks: List[Dict[str, Any]]) -> List[RepairAction]:
        actions: List[RepairAction] = []
        seen: Dict[str, RepairAction] = {}
        for check in checks:
            if check["pass"]:
                continue
            blockers = check["blockers"] or [check["reason"]]
            for blocker in blockers:
                diagnosis = check["reason"] or f"闸门 {check['name']} 未通过"
                if blocker:
                    diagnosis = f"{diagnosis}；阻塞项：{blocker}"
                action = self._action(
                    scope=f"gate:{check['name']}",
                    diagnosis=diagnosis,
                    severity=self._severity(check["name"]),
                    proposed_fix=self._fix_for(check["name"]),
                    evidence={"check": check["name"], "blocker": blocker},
                )
                seen.setdefault(action.issue_key, action)
        actions.extend(seen.values())
        return actions

    def _actions_from_context(self, context: Context) -> List[RepairAction]:
        actions: List[RepairAction] = []
        for operator_id, warnings in sorted(context.degradations.items()):
            diagnosis = f"算子 {operator_id} 存在降级记录：{', '.join(warnings)}"
            action = self._action(
                scope=f"operator:{operator_id}",
                diagnosis=diagnosis,
                severity="medium",
                proposed_fix=self._fix_for("context_degradation"),
                evidence={"operator_id": operator_id, "warnings": warnings},
            )
            actions.append(action)
        return actions

    def _run_gate(self, gate_check: Optional[Callable[[], Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        if gate_check is None:
            return [], {"executed": False, "reason": "gate_check callable not provided"}
        raw = gate_check()
        if isinstance(raw, dict) and "checks" in raw:
            raw = raw["checks"]
        checks = [_normalize_check(item) for item in list(raw or [])]
        return checks, _check_summary(checks)

    def run(
        self,
        checks: Optional[Sequence[Dict[str, Any]]] = None,
        *,
        gate_check: Optional[Callable[[], Any]] = None,
        context: Optional[Context] = None,
    ) -> RepairRoundResult:
        initial_checks, initial_summary = self._run_gate(gate_check)
        if not initial_checks:
            initial_checks = [_normalize_check(item) for item in list(checks or [])]
            initial_summary = _check_summary(initial_checks)

        candidate_actions = self._actions_from_checks(initial_checks)
        if context is not None:
            candidate_actions.extend(self._actions_from_context(context))

        unique: Dict[str, RepairAction] = {}
        for action in candidate_actions:
            unique.setdefault(action.issue_key, action)
        ordered = sorted(unique.values(), key=lambda item: (item.severity != "high", item.scope, item.action_id))

        omitted: List[str] = []
        if len(ordered) > self.max_actions:
            omitted = [item.issue_key for item in ordered[self.max_actions :]]
            ordered = ordered[: self.max_actions]

        recheck_checks, recheck_summary = self._run_gate(gate_check)
        if not recheck_checks:
            recheck_summary = {"executed": False, "reason": "gate_check callable not provided"}

        failures = [item for item in initial_checks if not item["pass"]]
        triggered = bool(failures or context and context.degradations)
        gate_pass = (
            recheck_summary["gate_pass"]
            if recheck_summary.get("executed", False)
            else initial_summary["gate_pass"]
        )

        boundary = {
            "offline": True,
            "network_connection": False,
            "external_write": False,
            "auto_external_dispatch": False,
            "append_only": True,
            "business_operator_delta": 0,
        }
        evidence_payload = {
            "initial": initial_summary,
            "recheck": recheck_summary,
            "actions": [action.to_dict() for action in ordered],
            "omitted": omitted,
        }
        evidence_hash = _canonical_hash(evidence_payload)
        round_id = "REPAIR-" + evidence_hash[:12]
        audit_height = self.audit.event_count if self.audit is not None else 0

        record = {
            "schema": SCHEMA,
            "round_id": round_id,
            "created_at": _now(),
            "triggered": triggered,
            "gate_pass": gate_pass,
            "failure_count": initial_summary["failure_count"],
            "actions": [action.to_dict() for action in ordered],
            "omitted_issue_keys": omitted,
            "gate_runs": {"initial": initial_summary, "recheck": recheck_summary},
            "audit_height": audit_height,
            "evidence_hash": evidence_hash,
            "boundary": boundary,
        }
        self._append_record(record)

        if self.audit is not None:
            self.audit.append(
                subject="repair_round",
                action="A8",
                obj="agentos_repair_round",
                result="TRIGGERED" if triggered else "NO_FAILURE",
                evidence={
                    "round_id": round_id,
                    "failure_count": initial_summary["failure_count"],
                    "action_count": len(ordered),
                    "gate_pass": gate_pass,
                    "evidence_hash": evidence_hash,
                },
                extra={"offline": True, "external_dispatch": False},
            )

        return RepairRoundResult(
            schema=SCHEMA,
            round_id=round_id,
            triggered=triggered,
            gate_pass=gate_pass,
            failure_count=initial_summary["failure_count"],
            action_count=len(ordered),
            actions=ordered,
            omitted_issue_keys=omitted,
            gate_runs={"initial": initial_summary, "recheck": recheck_summary},
            audit_height=audit_height,
            evidence_hash=evidence_hash,
            boundary=boundary,
        )

    def _append_record(self, record: Dict[str, Any]) -> None:
        payload = (json.dumps(record, ensure_ascii=False) + "\n").encode("utf-8")
        fd = os.open(str(self.path), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        try:
            if _fcntl is not None:
                _fcntl.flock(fd, _fcntl.LOCK_EX)
            try:
                written = 0
                while written < len(payload):
                    written += os.write(fd, payload[written:])
                os.fsync(fd)
            finally:
                if _fcntl is not None:
                    _fcntl.flock(fd, _fcntl.LOCK_UN)
        finally:
            os.close(fd)

    def export(self) -> Dict[str, Any]:
        records = self.read_all()
        return {
            "schema": SCHEMA,
            "path": str(self.path),
            "record_count": len(records),
            "append_only": True,
            "offline": True,
            "integrity": {
                "corrupted_lines": len(self._corrupted),
                "corrupted_at": [lineno for lineno, _ in self._corrupted],
                "raw_file_preserved": True,
            },
            "records": records,
        }
