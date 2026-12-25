"""R6（C1）降级与异常路径加固测试。

覆盖四类路径，全部离线、虚构夹具：
1. 算子抛异常 → 降级结果不中断流水线，审计事件 action="exception"；
2. 缺失上游 → 流水线级降级，审计事件 action="degrade"、result="missing"；
3. 预算超时 / 轮次耗尽 → budget_stop，审计 result 为超时或轮次原因，两者可区分；
4. 非法运行时配置 → BudgetConfig.validate() 抛明确 ValueError；
5. 降级 / 异常 / 预算停三类审计事件 action 与 result 可区分。
"""

from __future__ import annotations

import json
from typing import Any, Callable, Dict, List, Optional

import pytest

from agentos.core.audit import AuditLog
from agentos.core.base import Operator, OperatorMetadata, OperatorResult
from agentos.core.context import Context
from agentos.core.pipeline import Pipeline
from agentos.core.runtime_gate import BudgetConfig, RuntimeBudget
from agentos.operators.layer01_truth.op01_p4_truth_reconcile import Op01TruthReconcile


class _Clock:
    """可注入时钟：从 0 起，测试中手动推进。"""

    def __init__(self) -> None:
        self.value = 0.0

    def __call__(self) -> float:
        return self.value


def _patch_op01_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(self, context):  # noqa: ANN001, ANN201
        raise RuntimeError("synthetic operator failure")

    monkeypatch.setattr(Op01TruthReconcile, "run", _boom)


def _synthetic_operator(
    operator_id: int,
    depends_on: List[int],
    run_impl: Callable[[Context], OperatorResult],
) -> Operator:
    """构造不进注册表的合成算子，仅用于驱动 _execute 的分支路径。"""
    meta = OperatorMetadata(
        id=operator_id,
        code=f"op{operator_id:02d}_synthetic",
        name_zh="合成算子",
        layer=1,
        description="[SYNTHETIC-FICTIONAL] 测试专用合成算子",
        depends_on=depends_on,
        status="ACTIVE-LOCAL",
        modes={},
        input_schema={},
        output_schema={},
        local_state="",
        blocking_reason=None,
    )

    class _FakeOp(Operator):
        def run(self, context: Context) -> OperatorResult:
            return run_impl(context)

    return _FakeOp(meta)


def test_operator_exception_degrades_without_interrupt(
    tmp_path, monkeypatch, synthetic_inputs: Dict[str, Any]
) -> None:
    audit = AuditLog(path=tmp_path / "events.jsonl")
    pipeline = Pipeline(audit=audit)
    _patch_op01_failure(monkeypatch)

    ctx = pipeline.run(synthetic_inputs)

    # 流水线不中断：27 个算子全部有结果
    assert len(ctx.results) == 27
    failed = next(r for r in ctx.results if r.operator_id == 1)
    assert failed.degraded is True
    assert any("算子执行异常" in w for w in failed.warnings)

    events = audit.read_all()
    exc_events = [e for e in events if e["action"] == "exception"]
    assert len(exc_events) == 1
    assert exc_events[0]["subject"] == "op01"
    assert exc_events[0]["result"] == "degraded"
    assert "synthetic operator failure" in json.dumps(
        exc_events[0]["evidence"], ensure_ascii=False
    )


def test_missing_upstream_degrade_event_is_recorded(tmp_path) -> None:
    audit = AuditLog(path=tmp_path / "events.jsonl")
    pipeline = Pipeline(audit=audit)
    op = _synthetic_operator(
        99,
        depends_on=[98],
        run_impl=lambda ctx: OperatorResult(
            operator_id=99, code="op99_synthetic", status="ACTIVE-LOCAL"
        ),
    )
    result = pipeline._execute(op, Context(mode="light"))

    assert result.degraded is True
    assert any("缺失上游产物" in w for w in result.warnings)
    events = audit.read_all()
    degrade = [e for e in events if e["action"] == "degrade"]
    assert len(degrade) == 1
    assert degrade[0]["result"] == "missing"
    assert degrade[0]["evidence"]["missing"] == ["op98"]


def test_timeout_budget_stops_pipeline_with_distinct_reason(
    tmp_path, synthetic_inputs: Dict[str, Any]
) -> None:
    audit = AuditLog(path=tmp_path / "events.jsonl")
    clock = _Clock()
    budget = RuntimeBudget(
        config=BudgetConfig(max_rounds=64, timeout_seconds=5.0), clock=clock
    )
    pipeline = Pipeline(audit=audit, budget=budget)

    clock.value = 100.0  # elapsed 95s > 5s 超时
    ctx = pipeline.run(synthetic_inputs)

    assert len(ctx.results) == 1
    blocked = ctx.results[0]
    assert blocked.extra.get("budget_blocked") is True
    assert blocked.blocking_reason == "TIMEOUT"

    events = audit.read_all()
    stops = [e for e in events if e["action"] == "budget_stop"]
    assert stops, "超时停机必须留审计事件"
    assert stops[0]["result"] == "TIMEOUT"


def test_rounds_exhausted_budget_stop_reason_differs_from_timeout(
    tmp_path, synthetic_inputs: Dict[str, Any]
) -> None:
    audit = AuditLog(path=tmp_path / "events.jsonl")
    budget = RuntimeBudget(config=BudgetConfig(max_rounds=1, timeout_seconds=60.0))
    pipeline = Pipeline(audit=audit, budget=budget)

    ctx = pipeline.run(synthetic_inputs)

    # 第 1 个算子正常执行，第 2 个算子被轮次预算拦下
    assert len(ctx.results) == 2
    blocked = ctx.results[1]
    assert blocked.extra.get("budget_blocked") is True
    assert blocked.blocking_reason == "BUDGET_ROUNDS_EXHAUSTED"
    stops = [e for e in audit.read_all() if e["action"] == "budget_stop"]
    assert stops and stops[0]["result"] == "BUDGET_ROUNDS_EXHAUSTED"


def test_invalid_budget_config_rejected_with_clear_error() -> None:
    with pytest.raises(ValueError, match="max_rounds must be positive"):
        BudgetConfig(max_rounds=0).validate()
    with pytest.raises(ValueError, match="timeout_seconds must be positive"):
        BudgetConfig(timeout_seconds=-1.0).validate()
    with pytest.raises(ValueError, match="byte limits must be positive"):
        BudgetConfig(max_output_bytes=0).validate()
    with pytest.raises(ValueError, match="allowed_tools"):
        BudgetConfig(allowed_tools=(" ",)).validate()
    # from_config 读到非法 runtime 段同样报错清晰
    cfg = BudgetConfig.from_config({"runtime": {"max_rounds": -3}})
    with pytest.raises(ValueError, match="max_rounds must be positive"):
        cfg.validate()


def test_degrade_exception_budget_events_are_distinguishable(tmp_path) -> None:
    """三类异常路径的审计事件 action 与 result 两两可区分。"""
    # 1) 缺失上游 → action="degrade", result="missing"
    audit_a = AuditLog(path=tmp_path / "degrade.jsonl")
    pipeline_a = Pipeline(audit=audit_a)
    op = _synthetic_operator(
        99,
        depends_on=[98],
        run_impl=lambda ctx: OperatorResult(
            operator_id=99, code="op99_synthetic", status="ACTIVE-LOCAL"
        ),
    )
    pipeline_a._execute(op, Context(mode="light"))

    # 2) 算子异常 → action="exception", result="degraded"
    audit_b = AuditLog(path=tmp_path / "exception.jsonl")
    pipeline_b = Pipeline(audit=audit_b)
    op_boom = _synthetic_operator(
        99,
        depends_on=[],
        run_impl=_boom,
    )
    pipeline_b._execute(op_boom, Context(mode="light"))

    # 3) 预算超时 → action="budget_stop", result="TIMEOUT"
    audit_c = AuditLog(path=tmp_path / "budget.jsonl")
    clock = _Clock()
    budget = RuntimeBudget(
        config=BudgetConfig(max_rounds=64, timeout_seconds=5.0), clock=clock
    )
    pipeline_c = Pipeline(audit=audit_c, budget=budget)
    clock.value = 100.0
    pipeline_c._execute(
        _synthetic_operator(
            99,
            depends_on=[],
            run_impl=lambda ctx: OperatorResult(
                operator_id=99, code="op99_synthetic", status="ACTIVE-LOCAL"
            ),
        ),
        Context(mode="light"),
    )

    degrade_events = [e for e in audit_a.read_all() if e["action"] == "degrade"]
    exception_events = [e for e in audit_b.read_all() if e["action"] == "exception"]
    budget_events = [e for e in audit_c.read_all() if e["action"] == "budget_stop"]

    assert degrade_events and exception_events and budget_events
    actions = {
        degrade_events[0]["action"],
        exception_events[0]["action"],
        budget_events[0]["action"],
    }
    assert actions == {"degrade", "exception", "budget_stop"}
    results = {
        degrade_events[0]["result"],
        exception_events[0]["result"],
        budget_events[0]["result"],
    }
    assert len(results) == 3  # missing / degraded / TIMEOUT 互不相同


def _boom(self, context):  # noqa: ANN001, ANN201
    raise RuntimeError("synthetic operator failure")
