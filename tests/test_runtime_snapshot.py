"""本地运行时快照：预算、上下文、审计高度与终止原因的恢复测试。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agentos.core.audit import AuditLog
from agentos.core.pipeline import Pipeline
from agentos.core.runtime_gate import BudgetConfig, RuntimeBudget
from agentos.core.runtime_snapshot import RuntimeSnapshotStore, SnapshotError


def test_snapshot_restores_budget_context_and_audit_height(tmp_path, synthetic_inputs):
    audit = AuditLog(path=tmp_path / "events.jsonl")
    budget = RuntimeBudget(
        BudgetConfig(
            max_rounds=64,
            timeout_seconds=180.0,
            max_output_bytes=65_536,
            max_artifact_bytes=10_485_760,
        )
    )
    store = RuntimeSnapshotStore(tmp_path / "snapshots")
    pipeline = Pipeline(audit=audit, budget=budget, snapshot_store=store)
    context = pipeline.run(synthetic_inputs)
    saved = pipeline.save_runtime_snapshot(context, snapshot_id="full-run")

    restored = pipeline.restore_runtime_snapshot(saved["path"])
    restored_context = restored["context"]

    assert restored["budget"].rounds == 27
    assert len(restored_context.results) == 27
    assert restored_context.snapshot()["runtime_state"]["rounds"] == 27
    assert restored["audit"]["event_count"] == saved["audit_event_count"]
    assert restored["state_hash"] == saved["state_hash"]


def test_blocked_runtime_snapshot_preserves_stop_reason_and_audit_height(
    tmp_path, synthetic_inputs
):
    audit = AuditLog(path=tmp_path / "events.jsonl")
    budget = RuntimeBudget(BudgetConfig(max_rounds=1))
    store = RuntimeSnapshotStore(tmp_path / "snapshots")
    pipeline = Pipeline(audit=audit, budget=budget, snapshot_store=store)
    context = pipeline.run(synthetic_inputs)
    saved = pipeline.save_runtime_snapshot(context, snapshot_id="blocked-run")

    restored = pipeline.restore_runtime_snapshot(saved["path"])
    assert restored["budget"].stopped is True
    assert restored["budget"].stop_reason == "BUDGET_ROUNDS_EXHAUSTED"
    assert restored["audit"]["event_count"] == saved["audit_event_count"]
    assert restored["audit"]["event_count"] > 0


def test_tampered_snapshot_hash_is_rejected(tmp_path, synthetic_inputs):
    audit = AuditLog(path=tmp_path / "events.jsonl")
    store = RuntimeSnapshotStore(tmp_path / "snapshots")
    pipeline = Pipeline(audit=audit, snapshot_store=store)
    context = pipeline.run(synthetic_inputs)
    saved = pipeline.save_runtime_snapshot(context, snapshot_id="tamper-check")

    snapshot_path = Path(saved["path"])
    raw = json.loads(snapshot_path.read_text(encoding="utf-8"))
    raw["context"]["result_count"] = 999
    snapshot_path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(SnapshotError, match="状态哈希"):
        store.load(snapshot_path)


def test_missing_snapshot_raises_clear_error(tmp_path):
    store = RuntimeSnapshotStore(tmp_path / "snapshots")
    with pytest.raises(SnapshotError, match="快照不存在"):
        store.load(tmp_path / "snapshots" / "missing.json")
