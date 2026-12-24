"""CTE 预激活状态断言：13/14 不输出 measured；15 awakened=false。"""

from agentos.core.audit import AuditLog
from agentos.core.pipeline import Pipeline


def _run(tmp_path, synthetic_inputs):
    audit = AuditLog(path=tmp_path / "events.jsonl")
    pipeline = Pipeline(audit=audit)
    return pipeline.run(synthetic_inputs)


def test_preactive_operators_hold_preactive_state(tmp_path, synthetic_inputs):
    ctx = _run(tmp_path, synthetic_inputs)
    by_id = {r.operator_id: r for r in ctx.results}

    r13, r14 = by_id[13], by_id[14]
    assert r13.status == "PREACTIVE" and r14.status == "PREACTIVE"
    assert r13.evolution_state == "preactive"
    assert r14.evolution_state == "preactive"
    assert r14.outputs["evolution_state"] == "preactive"
    # 禁止出现 measured 闭环结论
    serialized = str(r13.outputs) + str(r14.outputs)
    assert "measured" not in serialized
    assert r13.extra["closed_loop"] is False
    assert r14.extra["closed_loop"] is False


def test_op15_evolution_domain_not_awakened(tmp_path, synthetic_inputs):
    ctx = _run(tmp_path, synthetic_inputs)
    r15 = {r.operator_id: r for r in ctx.results}[15]
    assert r15.status == "PARKED-NONBLOCKING"
    assert r15.outputs["awakened"] is False
    assert r15.extra["awakened"] is False
    assert r15.outputs["intervention_variables"] == []
