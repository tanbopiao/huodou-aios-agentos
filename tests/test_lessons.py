"""A2 元学习教训账本回归测试。

锁住：记录 schema、追加式去重、审计回放提炼、上下文降级提炼、元循环学习结论固化，
以及账本模块的离线导入边界。
"""

from __future__ import annotations

import json
from pathlib import Path

from agentos import operators  # noqa: F401
from agentos.core.audit import AuditLog
from agentos.core.context import Context
from agentos.core.lessons import SCHEMA, LessonsLedger
from agentos.core.meta_loop import MetaLoop
from agentos.core.pipeline import Pipeline
from agentos.core.runtime_gate import BudgetConfig, RuntimeBudget


def _meta_result(tmp_path: Path):
    audit = AuditLog(tmp_path / "meta-audit.jsonl")
    budget = RuntimeBudget(BudgetConfig(max_rounds=30, timeout_seconds=10.0))
    pipeline = Pipeline(audit=audit, budget=budget)
    context = pipeline.run({})
    loop = MetaLoop(
        pipeline=pipeline,
        audit=audit,
        context=context,
        config={"runtime": {"network_access": False}},
    )
    return loop.run({"tests_green": True})


def test_ledger_schema_dedup_and_evidence_hash(tmp_path):
    ledger = LessonsLedger(tmp_path / "lessons.jsonl")
    payload = dict(
        source="context",
        source_ref="operator:7:test",
        observation="算子 7 存在降级记录。",
        lesson="修复前不得把降级算子输出视为完整真值。",
        confidence=0.7,
        tags=["context", "degradation"],
    )

    first, added_first = ledger.add(**payload)
    second, added_second = ledger.add(**payload)

    assert added_first is True
    assert added_second is False
    assert first["schema"] == SCHEMA
    assert first["lesson_id"].startswith("LESSON-")
    assert len(first["evidence_hash"]) == 64
    assert first["evidence_hash"] == second["evidence_hash"]
    assert first["boundary"] == {
        "offline": True,
        "network_connection": False,
        "external_reference_only": False,
        "append_only": True,
    }
    assert ledger.export()["record_count"] == 1


def test_extract_audit_timestamp_regression_and_corrupted_line(tmp_path):
    audit_path = tmp_path / "audit.jsonl"
    events = [
        {
            "timestamp": "2026-12-25T10:00:00+08:00",
            "subject": "test",
            "action": "A1",
            "object": "evidence",
            "result": "PASS",
            "evidence": {},
            "extra": {},
        },
        {
            "timestamp": "2026-12-25T09:00:00+08:00",
            "subject": "test",
            "action": "A2",
            "object": "evidence",
            "result": "PASS",
            "evidence": {},
            "extra": {},
        },
    ]
    audit_path.write_text(
        "\n".join(json.dumps(event, ensure_ascii=False) for event in events) + "\n",
        encoding="utf-8",
    )
    audit_path.write_text(
        audit_path.read_text(encoding="utf-8") + "{broken-json}\n",
        encoding="utf-8",
    )
    audit = AuditLog(audit_path)
    ledger = LessonsLedger(tmp_path / "lessons.jsonl")

    created = ledger.extract_from_audit(audit)

    assert len(created) == 2
    sources = {record["source_ref"].split(":")[0] for record in created}
    assert sources == {"regression", "corrupted-line"}
    assert len(audit.corrupted_lines) == 1


def test_extract_context_degradation_lesson(tmp_path):
    context = Context()
    context.record_missing_upstream(7, ["missing_upstream_artifact"])
    ledger = LessonsLedger(tmp_path / "lessons.jsonl")

    created = ledger.extract_from_context(context)

    assert len(created) == 1
    assert created[0]["source"] == "context"
    assert created[0]["tags"] == ["context", "degradation", "operator-boundary"]
    assert "算子 7" in created[0]["observation"]


def test_extract_meta_loop_learnings_into_ledger(tmp_path):
    result = _meta_result(tmp_path)
    ledger = LessonsLedger(tmp_path / "lessons.jsonl")

    created = ledger.extract_from_meta_result(result)

    assert len(created) >= 1
    assert all(record["source"] == "meta_loop" for record in created)
    assert all(record["lesson_id"].startswith("LESSON-") for record in created)
    assert result.state["learnings"]
    ledger_export = ledger.export()
    assert ledger_export["append_only"] is True
    assert ledger_export["offline"] is True


def test_lessons_source_has_no_network_runtime_imports():
    source = Path(__file__).resolve().parent.parent / "agentos" / "core" / "lessons.py"
    text = source.read_text(encoding="utf-8")
    banned = ["import requests", "import urllib", "import socket", "import httpx"]
    assert all(item not in text for item in banned)
