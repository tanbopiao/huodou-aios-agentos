"""端到端流水线冒烟：调度计划、执行顺序、状态保持、审计追加、离线配置边界。"""

import pytest

from agentos.core.audit import AuditLog
from agentos.core.pipeline import Pipeline, PipelineConfigError


def _inputs():
    return {
        "fragments": [
            {"id": "F1", "text": "节点心跳按小时记录一次", "kind_hint": "fact"},
            {"id": "F2", "text": "漂移率可能随版本迭代上升", "kind_hint": None},
            {"id": "F3", "text": "建议优先加固审计链完整性", "kind_hint": None},
        ],
        "external_sources": [{"source_id": "S1", "fact": "节点心跳记录"}],
        "baseline": [
            {"id": "V1", "vector": [1.0, 0.0, 0.0]},
            {"id": "V2", "vector": [0.0, 1.0, 0.0]},
        ],
        "current": [
            {"id": "V1", "vector": [1.05, 0.02, 0.0]},
            {"id": "V2", "vector": [0.05, 1.0, 0.03]},
        ],
        "edges": [{"source": "A", "target": "B", "weight": 0.7}],
        "aliases": [],
        "options": [
            {"option_id": "O1", "interest": 0.8, "risk": 0.3, "cost": 0.4},
            {"option_id": "O2", "interest": 0.6, "risk": 0.5, "cost": 0.6},
        ],
        "risk_signals": [{"option_id": "O1", "category": "technical", "level": "yellow"}],
        "branches": [{"branch_id": "BR1", "violations": ["rule_mismatch"]}],
        "threshold": 1,
        "rule_domains": [{"agent_id": "A1", "rules": ["truth:no_hallucination"]}],
        "allowed_domains": {"A1": ["truth"]},
    }


def test_plan_matches_execution_order(tmp_path):
    audit = AuditLog(path=tmp_path / "events.jsonl")
    pipeline = Pipeline(audit=audit)
    plan = pipeline.plan()
    plan_ids = [step["operator_id"] for step in plan]

    context = pipeline.run(_inputs())
    executed_ids = [result.operator_id for result in context.results]

    assert plan_ids == executed_ids
    assert len(executed_ids) == 27
    assert plan[0]["layer"] == 1 and plan[-1]["layer"] == 10


def test_result_statuses_match_registry(registry, tmp_path):
    audit = AuditLog(path=tmp_path / "events.jsonl")
    context = Pipeline(audit=audit).run(_inputs())
    for result in context.results:
        meta = registry.metadata(result.operator_id)
        assert result.status == meta.status
        assert result.code == meta.code


def test_audit_records_each_operator_and_pipeline_completion(tmp_path):
    audit = AuditLog(path=tmp_path / "events.jsonl")
    Pipeline(audit=audit).run(_inputs())
    events = audit.read_all()
    run_events = [e for e in events if e["action"] == "run" and e["subject"].startswith("op")]
    assert len(run_events) == 27
    assert any(e["subject"] == "pipeline" and e["result"] == "completed" for e in events)
    required = {"timestamp", "subject", "action", "object", "result", "evidence"}
    for event in events:
        assert required <= set(event.keys())


def test_empty_inputs_degrade_without_interrupt(tmp_path):
    audit = AuditLog(path=tmp_path / "events.jsonl")
    context = Pipeline(audit=audit).run({})
    assert len(context.results) == 27
    assert set(result.operator_id for result in context.results) == set(range(1, 28))
    assert context.snapshot()["result_count"] == 27


def test_invalid_mode_rejected():
    with pytest.raises(PipelineConfigError):
        Pipeline(mode="deep-space")


def test_network_access_config_rejected():
    with pytest.raises(PipelineConfigError):
        Pipeline(config={"runtime": {"network_access": True}})


def test_context_snapshot_exposes_degraded_ids(tmp_path):
    audit = AuditLog(path=tmp_path / "events.jsonl")
    context = Pipeline(audit=audit).run({})
    snapshot = context.snapshot()
    assert "degraded_operator_ids" in snapshot
    assert snapshot["result_count"] == 27
