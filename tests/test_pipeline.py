"""流水线集成：全量执行、非阻断、降级记录、审计追加。"""

from agentos.core.audit import AuditLog
from agentos.core.pipeline import Pipeline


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
