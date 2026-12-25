"""A1–A9 元自治循环回归测试。

锁住：阶段顺序与闭环回指、候选吸收闸门、修复动作产生、离线边界、
本地快照/状态哈希与审计留痕；元循环不新增第 28 个业务算子。
"""

from __future__ import annotations

from pathlib import Path

from agentos import operators  # noqa: F401
from agentos.core.audit import AuditLog
from agentos.core.context import Context
from agentos.core.meta_loop import MetaLoop, STAGE_ORDER, MetaStage
from agentos.core.pipeline import Pipeline
from agentos.core.runtime_gate import BudgetConfig, RuntimeBudget


def _make_loop(tmp_path, inputs=None, run_pipeline: bool = True) -> MetaLoop:
    audit = AuditLog(tmp_path / "meta-loop-audit.jsonl")
    budget = RuntimeBudget(BudgetConfig(max_rounds=30, timeout_seconds=10.0))
    pipeline = Pipeline(audit=audit, budget=budget)
    context = pipeline.run({}) if run_pipeline else Context(
        config={"runtime": {"network_access": False}}
    )
    loop = MetaLoop(
        pipeline=pipeline,
        audit=audit,
        context=context,
        config={"runtime": {"network_access": False}},
    )
    return loop.run(inputs or {})


def test_stage_order_and_closed_loop(tmp_path):
    result = _make_loop(tmp_path, {"tests_green": True})

    assert [stage.stage for stage in result.stages] == [s.value for s in STAGE_ORDER]
    assert result.closed_loop is True
    assert result.stages[-1].next_stage == MetaStage.PERCEIVE.value
    assert result.state["iteration"]["next_stage"] == MetaStage.PERCEIVE.value
    assert result.state["iteration"]["next_round"] == 2


def test_absorb_only_passed_candidates(tmp_path):
    candidates = [
        {
            "candidate_id": "C1",
            "status": "queued",
            "source_ref": "local://evidence/c1",
            "raw_hash": "h1",
        },
        {
            "candidate_id": "C2",
            "status": "needs_review",
            "source_ref": "local://evidence/c2",
            "raw_hash": "h2",
        },
        {
            "candidate_id": "C3",
            "status": "rejected",
            "source_ref": "local://evidence/c3",
            "raw_hash": "h3",
        },
    ]

    result = _make_loop(tmp_path, {"tests_green": True, "candidates": candidates})

    absorbed = [item["candidate_id"] for item in result.state["absorbed_candidates"]]
    pending = [item["candidate_id"] for item in result.state["pending_candidates"]]
    assert absorbed == ["C1"]
    assert pending == ["C2", "C3"]

    a3 = next(stage for stage in result.stages if stage.stage == "A3")
    assert a3.outputs == {"absorbed_count": 1, "pending_count": 2}


def test_repair_records_autonomy_missing_items(tmp_path):
    result = _make_loop(tmp_path, {"tests_green": False})

    autonomy = result.state["autonomy_check"]
    assert "tests_green" in autonomy["missing"]
    repair = result.state["repair_actions"]
    assert any(action["scope"] == "gate:autonomy_verify" for action in repair)

    a8 = next(stage for stage in result.stages if stage.stage == "A8")
    assert a8.status == "REPAIR_PENDING"
    assert a8.outputs["repair_action_count"] >= 1


def test_loop_preserves_registry_operator_count(tmp_path):
    result = _make_loop(tmp_path, {"tests_green": True})
    a1 = next(stage for stage in result.stages if stage.stage == "A1")

    assert a1.outputs["registry_operator_count"] == 27
    assert result.state["registry_check"]["registry_ok"] is True


def test_saved_state_hash_and_audit_events(tmp_path):
    result = _make_loop(tmp_path, {"tests_green": True})

    assert len(result.state["state_hash"]) == 64
    assert len(result.state["stored"]["state_hash"]) == 64
    assert result.audit_height >= len(STAGE_ORDER)
    stored = result.state["stored"]
    assert stored["artifact_count"] >= 1


def test_meta_loop_source_has_no_network_runtime_imports():
    source = Path(__file__).resolve().parent.parent / "agentos" / "core" / "meta_loop.py"
    text = source.read_text(encoding="utf-8")
    banned = ["import requests", "import urllib", "import socket", "import httpx"]
    assert all(item not in text for item in banned)
