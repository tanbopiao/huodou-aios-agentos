"""R7（C2）审计回放与快照恢复加固测试。

覆盖：
1. AuditLog.replay()：按序回放、action/subject 计数、时间戳单调检测、坏行穿透；
2. RuntimeSnapshotStore.load(expected_audit_event_count=...)：审计高度与快照不符时
   抛明确 SnapshotError，不伪造连续性；一致时恢复成功。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agentos.core.audit import AuditLog
from agentos.core.pipeline import Pipeline
from agentos.core.runtime_gate import BudgetConfig, RuntimeBudget
from agentos.core.runtime_snapshot import RuntimeSnapshotStore, SnapshotError


def test_replay_counts_actions_and_subjects(tmp_path) -> None:
    audit = AuditLog(path=tmp_path / "events.jsonl")
    audit.append(subject="pipeline", action="run", obj="context", result="completed")
    audit.append(subject="op01", action="run", obj="op01", result="ACTIVE-LOCAL")
    audit.append(subject="op01", action="degrade", obj="upstream", result="missing")

    report = audit.replay()
    assert report["event_count"] == 3
    assert report["actions"] == {"run": 2, "degrade": 1}
    assert report["subjects"] == {"pipeline": 1, "op01": 2}
    assert report["timestamp_monotonic"] is True
    assert report["regressions"] == []
    assert report["corrupted_lines"] == []


def test_replay_detects_timestamp_regression_and_corrupted_lines(tmp_path) -> None:
    path = tmp_path / "events.jsonl"
    audit = AuditLog(path=path)
    # 直接写原始行：构造时间戳回退 + 一条坏行（回放只登记，不抛出）
    lines = [
        json.dumps(
            {
                "timestamp": "2026-12-25T12:00:02+08:00",
                "subject": "op02",
                "action": "run",
                "object": "op02",
                "result": "ACTIVE-LOCAL",
                "evidence": {},
                "extra": {},
            },
            ensure_ascii=False,
        ),
        "not-a-json-line",
        json.dumps(
            {
                "timestamp": "2026-12-25T12:00:01+08:00",
                "subject": "op03",
                "action": "run",
                "object": "op03",
                "result": "ACTIVE-LOCAL",
                "evidence": {},
                "extra": {},
            },
            ensure_ascii=False,
        ),
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    report = audit.replay()
    assert report["event_count"] == 2
    assert report["timestamp_monotonic"] is False
    assert len(report["regressions"]) == 1
    assert report["regressions"][0]["index"] == 1
    assert report["regressions"][0]["timestamp"] == "2026-12-25T12:00:01+08:00"
    assert report["regressions"][0]["previous"] == "2026-12-25T12:00:02+08:00"
    assert len(report["corrupted_lines"]) == 1
    assert report["corrupted_lines"][0][0] == 2  # 坏行行号
    # 原始文件保持只追加、未被改写
    assert path.read_text(encoding="utf-8").count("\n") == 3


def test_snapshot_rejects_audit_height_mismatch_with_clear_reason(
    tmp_path, synthetic_inputs
) -> None:
    audit = AuditLog(path=tmp_path / "events.jsonl")
    budget = RuntimeBudget(BudgetConfig(max_rounds=64))
    store = RuntimeSnapshotStore(tmp_path / "snapshots")
    pipeline = Pipeline(audit=audit, budget=budget, snapshot_store=store)
    context = pipeline.run(synthetic_inputs)
    saved = pipeline.save_runtime_snapshot(context, snapshot_id="height-check")

    snapshot_height = saved["audit_event_count"]
    assert snapshot_height > 0

    # 快照保存后审计继续追加：调用方若仍按旧高度校验，应得到明确拒绝
    audit.append(subject="pipeline", action="post_snapshot", obj="audit", result="appended")

    with pytest.raises(SnapshotError, match="审计高度与快照不符"):
        store.load(saved["path"], expected_audit_event_count=snapshot_height + 1)

    # 高度与快照记录一致时恢复成功，不伪造连续性
    restored = store.load(saved["path"], expected_audit_event_count=snapshot_height)
    assert restored["audit"]["event_count"] == snapshot_height
    assert restored["state_hash"] == saved["state_hash"]
