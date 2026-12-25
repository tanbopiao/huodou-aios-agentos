"""A8 闸门红本地修复轮回归测试。

锁住：触发判定、有界修复动作、追加式账本、闸门复跑记录、上下文降级动作、
离线边界与无网络运行时导入；修复动作不得在测试中被标记为已完成。
"""

from __future__ import annotations

from pathlib import Path

from agentos import operators  # noqa: F401
from agentos.core.audit import AuditLog
from agentos.core.context import Context
from agentos.core.repair_round import SCHEMA, RepairRound


def _repair(tmp_path: Path, audit: AuditLog, max_actions: int = 12) -> RepairRound:
    return RepairRound(tmp_path / "repair-rounds.jsonl", audit=audit, max_actions=max_actions)


def test_schema_triggered_action_ledger_and_audit(tmp_path):
    audit = AuditLog(tmp_path / "audit.jsonl")
    repair = _repair(tmp_path, audit)
    checks = [
        {
            "name": "autonomy_verify",
            "pass": False,
            "reason": "自治验收存在缺项",
            "blockers": ["tests_green"],
            "evidence": {"missing": ["tests_green"]},
        }
    ]

    result = repair.run(checks)

    assert result.schema == SCHEMA
    assert result.triggered is True
    assert result.gate_pass is False
    assert result.failure_count == 1
    assert result.action_count == 1
    action = result.actions[0]
    assert action.status == "pending"
    assert action.scope == "gate:autonomy_verify"
    assert len(action.evidence_hash) == 64
    assert action.boundary["offline"] is True
    assert action.boundary["external_write"] is False

    records = repair.read_all()
    assert len(records) == 1
    assert records[0]["round_id"] == result.round_id
    assert records[0]["evidence_hash"] == result.evidence_hash
    audit_events = audit.read_all()
    assert audit_events[-1]["action"] == "A8"
    assert audit_events[-1]["result"] == "TRIGGERED"


def test_deduplicate_and_enforce_action_cap(tmp_path):
    audit = AuditLog(tmp_path / "audit.jsonl")
    repair = _repair(tmp_path, audit, max_actions=2)
    blockers = ["blocker-a", "blocker-b", "blocker-c", "blocker-d"]
    checks = [
        {
            "name": "registry_topology",
            "pass": False,
            "blockers": blockers,
            "evidence": {"errors": blockers},
        }
    ]

    result = repair.run(checks)

    assert result.action_count == 2
    assert len(result.omitted_issue_keys) == 2
    scopes = {action.scope for action in result.actions}
    assert scopes == {"gate:registry_topology"}


def test_gate_recheck_records_initial_and_repair_round(tmp_path):
    audit = AuditLog(tmp_path / "audit.jsonl")
    repair = _repair(tmp_path, audit)
    calls = {"count": 0}

    def gate_check():
        calls["count"] += 1
        return [
            {
                "name": "autonomy_verify",
                "pass": calls["count"] >= 2,
                "blockers": [] if calls["count"] >= 2 else ["tests_green"],
            }
        ]

    result = repair.run([], gate_check=gate_check)

    assert calls["count"] == 2
    assert result.triggered is True
    assert result.gate_pass is True
    assert result.gate_runs["initial"]["failure_count"] == 1
    assert result.gate_runs["recheck"]["gate_pass"] is True
    assert all(action.status == "pending" for action in result.actions)


def test_context_degradation_creates_operator_scoped_action(tmp_path):
    audit = AuditLog(tmp_path / "audit.jsonl")
    repair = _repair(tmp_path, audit)
    context = Context()
    context.record_missing_upstream(7, ["missing_upstream_artifact"])

    result = repair.run([], context=context)

    assert result.triggered is True
    assert result.action_count == 1
    action = result.actions[0]
    assert action.scope == "operator:7"
    assert "算子 7" in action.diagnosis


def test_passing_gate_does_not_trigger_repair(tmp_path):
    audit = AuditLog(tmp_path / "audit.jsonl")
    repair = _repair(tmp_path, audit)
    checks = [
        {
            "name": "registry_topology",
            "pass": True,
            "blockers": [],
            "evidence": {"ok": True},
        }
    ]

    result = repair.run(checks)

    assert result.triggered is False
    assert result.gate_pass is True
    assert result.actions == []
    assert repair.read_all()[0]["triggered"] is False


def test_repair_source_has_no_network_runtime_imports():
    source = Path(__file__).resolve().parent.parent / "agentos" / "core" / "repair_round.py"
    text = source.read_text(encoding="utf-8")
    banned = ["import requests", "import urllib", "import socket", "import httpx"]
    assert all(item not in text for item in banned)
