"""A9 元迭代轮次自驱认领回归测试。

锁住：依赖未完成不抢占、needs_authoring 闸门轮保持待补齐、BLOCKED 重试上限、
确定性选择、离线边界、审计留痕，以及元循环把认领结果回写到下一轮开放任务。
"""

from __future__ import annotations

import json
from pathlib import Path

from agentos import cli
from agentos import operators  # noqa: F401
from agentos.core.audit import AuditLog
from agentos.core.context import Context
from agentos.core.iteration import SCHEMA, RoundIteration
from agentos.core.meta_loop import MetaLoop


def _state(rounds: list[dict]) -> dict:
    return {
        "anchor": {"did": "DID-BR-000002", "node": "ZR-NODE-DC2E51C0", "axiom": "Ω₀⊂⊙∞⊂Ω"},
        "rounds": rounds,
        "boundary": {
            "offline_first": True,
            "paid_api": False,
            "credentials_in_repo": False,
            "remote_write": False,
            "append_only": True,
        },
    }


def _round(round_id: str, status: str, dep: list[str] | None = None, **extra) -> dict:
    item = {
        "id": round_id,
        "code": "TEST",
        "task": f"{round_id} 测试任务",
        "status": status,
        "dep": dep or [],
    }
    item.update(extra)
    return item


def test_dependency_must_be_done_before_selection():
    pending = _state([
        _round("R1", "PENDING"),
        _round("R2", "PENDING", dep=["R1"]),
    ])
    first = RoundIteration(pending).select()
    assert first.selected.round_id == "R1"
    blocked = next(item for item in first.skipped if item.round_id == "R2")
    assert blocked.eligible is False
    assert blocked.reason == "dependency_not_satisfied"

    pending["rounds"][0]["status"] = "DONE"
    second = RoundIteration(pending).select()
    assert second.selected.round_id == "R2"


def test_needs_authoring_gates_pass_round_stays_pending():
    state = _state([
        _round("R1", "DONE"),
        _round("R2", "GATES-PASS", needs_authoring=True),
        _round("R3", "PENDING"),
    ])
    result = RoundIteration(state).select()
    assert result.selected.round_id == "R3"
    authoring = next(item for item in result.skipped if item.round_id == "R2")
    assert authoring.reason == "authoring_pending"


def test_blocked_round_respects_retry_cap():
    under_cap = _state([_round("R1", "BLOCKED", attempts=1)])
    first = RoundIteration(under_cap).select()
    assert first.selected.round_id == "R1"
    assert first.selected.reason == "blocked_retry_allowed"

    at_cap = _state([_round("R1", "BLOCKED", attempts=2)])
    second = RoundIteration(at_cap).select()
    assert second.selected is None
    assert second.skipped[0].reason == "blocked_retry_cap"


def test_no_eligible_round_keeps_offline_boundary_and_closes_to_a1():
    state = _state([
        _round("R1", "DONE"),
        _round("R2", "GATES-PASS", needs_authoring=True),
    ])
    audit = AuditLog()
    result = RoundIteration(state, audit=audit).select()

    assert result.schema == SCHEMA
    assert result.selected is None
    assert result.eligible_count == 0
    assert result.next_stage == "A1"
    assert result.boundary["offline"] is True
    assert result.boundary["new_scheduled_task"] is False
    assert result.boundary["business_operator_delta"] == 0
    assert result.evidence_hash
    events = audit.read_all()
    assert events[-1]["action"] == "A9"
    assert events[-1]["result"] == "NO-ROUND"


def test_meta_loop_attaches_selected_round_to_next_open_task():
    state = _state([
        _round("R1", "DONE"),
        _round("R2", "PENDING"),
    ])
    audit = AuditLog()
    loop = MetaLoop(audit=audit, context=Context(), config={"runtime": {"network_access": False}})
    result = loop.run({"round_state": state, "tests_green": True})

    iteration = result.state["iteration"]
    assert iteration["loop_closed"] is True
    assert iteration["round_selection"]["selected"]["round_id"] == "R2"
    assert iteration["open_tasks"][0].startswith("R2:")


def test_iteration_source_has_no_network_runtime_imports():
    source = Path(__file__).resolve().parent.parent / "agentos" / "core" / "iteration.py"
    text = source.read_text(encoding="utf-8")
    banned = ["import requests", "import urllib", "import socket", "import httpx"]
    assert all(item not in text for item in banned)


def test_cli_iterate_exports_valid_json(tmp_path: Path, capsys):
    state_path = tmp_path / "round-state.json"
    state_path.write_text(
        json.dumps(_state([_round("R1", "PENDING")]), ensure_ascii=False),
        encoding="utf-8",
    )
    assert cli.main(["iterate", "--state", str(state_path)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["schema"] == SCHEMA
    assert result["selected"]["round_id"] == "R1"
