"""流水线集成：全量执行、非阻断、降级记录、审计追加。"""

from agentos.core.audit import AuditLog
from agentos.core.pipeline import Pipeline
from agentos.core.runtime_gate import BudgetConfig, RuntimeBudget


def test_full_run_completes_with_27_results(tmp_path, synthetic_inputs):
    audit = AuditLog(path=tmp_path / "events.jsonl")
    pipeline = Pipeline(audit=audit)
    ctx = pipeline.run(synthetic_inputs)

    assert len(ctx.results) == 27
    statuses = {r.operator_id: r.status for r in ctx.results}
    assert statuses[8] == "PARKED-NONBLOCKING"
    assert statuses[13] == "PREACTIVE"
    # PARKED / PREACTIVE 不阻断流水线
    assert all(r.operator_id for r in ctx.results)
    assert audit.event_count >= 27


def test_missing_upstream_degrades_without_interrupt(tmp_path):
    audit = AuditLog(path=tmp_path / "events.jsonl")
    pipeline = Pipeline(audit=audit)
    ctx = pipeline.run({})  # 空输入：多数上游产物缺失
    assert len(ctx.results) == 27
    # 至少存在降级记录或空结果，流水线仍走完十层
    layer_ids = {r.operator_id for r in ctx.results}
    assert layer_ids == set(range(1, 28))


def test_audit_events_are_structured(tmp_path, synthetic_inputs):
    audit = AuditLog(path=tmp_path / "events.jsonl")
    Pipeline(audit=audit).run(synthetic_inputs)
    events = audit.read_all()
    required = {"timestamp", "subject", "action", "object", "result", "evidence"}
    for event in events:
        assert required <= set(event.keys())


def test_audit_redacts_sensitive_keys(tmp_path):
    audit = AuditLog(path=tmp_path / "events.jsonl")
    audit.append("op1", "run", "x", "ok", evidence={"api_key": "should-be-hidden"})
    dumped = str(audit.read_all())
    assert "should-be-hidden" not in dumped


def test_pipeline_records_active_budget_state(tmp_path, synthetic_inputs):
    audit = AuditLog(path=tmp_path / "events.jsonl")
    budget = RuntimeBudget(
        BudgetConfig(
            max_rounds=64,
            timeout_seconds=180.0,
            max_output_bytes=65_536,
            max_artifact_bytes=10_485_760,
        )
    )
    pipeline = Pipeline(audit=audit, budget=budget)
    ctx = pipeline.run(synthetic_inputs)

    assert len(ctx.results) == 27
    assert budget.rounds == 27
    assert ctx.snapshot()["runtime_state"]["rounds"] == 27
    assert any(event["action"] == "budget_init" for event in audit.read_all())


def test_pipeline_stops_when_round_budget_exhausted(tmp_path, synthetic_inputs):
    audit = AuditLog(path=tmp_path / "events.jsonl")
    budget = RuntimeBudget(BudgetConfig(max_rounds=1))
    pipeline = Pipeline(audit=audit, budget=budget)
    ctx = pipeline.run(synthetic_inputs)

    assert len(ctx.results) < 27
    blocked = ctx.results[-1]
    assert blocked.extra["budget_blocked"] is True
    assert blocked.blocking_reason == "BUDGET_ROUNDS_EXHAUSTED"
    assert any(event["action"] == "budget_stop" for event in audit.read_all())


def test_pipeline_completion_verdict_is_audited(tmp_path, synthetic_inputs):
    audit = AuditLog(path=tmp_path / "events.jsonl")
    pipeline = Pipeline(audit=audit)
    ctx = pipeline.run(synthetic_inputs)
    evidence = ctx.snapshot()

    verdict = pipeline.evaluate_completion(
        artifacts=[{"context_snapshot": evidence}],
        evidence=evidence,
        blockers=[],
        tests_green=True,
        config_valid=True,
    )

    assert verdict.state == "COMPLETED"
    completion_events = [
        event for event in audit.read_all() if event["action"] == "completion"
    ]
    assert len(completion_events) == 1
    assert completion_events[0]["evidence"]["state"] == "COMPLETED"
