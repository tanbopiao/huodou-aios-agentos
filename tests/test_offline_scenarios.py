"""R9（C4）离线合成场景扩充测试。

四个虚构场景，全部离线、不调用付费模型：
1. 真值提炼：多条陈述去重 + 共识提炼（纯函数，虚构夹具）；
2. 风险分级：yellow / orange / red 分级与升级判定（纯函数，虚构夹具）；
3. 因果旁路：缺失上游时下游降级继续、审计留痕（复用真实流水线）；
4. 角色隔离：工具白名单外的调用被拒并停机（复用真实预算闸门）。
"""

from __future__ import annotations

from typing import Any, Dict, List

from agentos.core.audit import AuditLog
from agentos.core.pipeline import Pipeline
from agentos.core.runtime_gate import BudgetConfig, RuntimeBudget

# [SYNTHETIC-FICTIONAL] 以下全部为虚构离线样例数据，不含真实业务数据或凭据。


def _distill_truth(statements: List[Dict[str, Any]]) -> Dict[str, Any]:
    """真值提炼（场景一）：按规范化文本去重，按来源数取共识。"""
    seen: Dict[str, Dict[str, Any]] = {}
    for item in statements:
        text = "".join(str(item["text"]).split())  # 去除全部空白后归一
        key = text.lower()
        if key in seen:
            seen[key]["sources"] += 1
        else:
            seen[key] = {"text": text, "kind": item.get("kind") or "inference", "sources": 1}
    distilled = sorted(seen.values(), key=lambda s: (-s["sources"], s["text"]))
    consensus = [s for s in distilled if s["sources"] >= 2]
    return {"distilled": distilled, "consensus": consensus}


def test_scenario_truth_distillation_dedup_and_consensus() -> None:
    statements = [
        {"text": "节点心跳按小时记录", "kind": "fact", "source": "A"},
        {"text": "节点心跳按小时记录", "kind": "fact", "source": "B"},
        {"text": "节点心跳  按小时记录", "kind": None, "source": "C"},  # 空白差异归一
        {"text": "漂移率可能上升", "kind": None, "source": "D"},
    ]
    result = _distill_truth(statements)

    # 三条同义陈述归一为一条，来源数 3
    assert len(result["distilled"]) == 2
    top = result["distilled"][0]
    assert top["text"] == "节点心跳按小时记录"
    assert top["sources"] == 3
    assert top["kind"] == "fact"  # 首次出现的 kind 保留
    # 共识 = 来源数 >= 2 的陈述
    assert [s["text"] for s in result["consensus"]] == ["节点心跳按小时记录"]


def _grade_risk(signals: List[Dict[str, Any]]) -> Dict[str, Any]:
    """风险分级（场景二）：yellow/orange/red 有序，两个以上 yellow 升级为 orange。"""
    order = {"green": 0, "yellow": 1, "orange": 2, "red": 3}
    levels = [str(s["level"]) for s in signals]
    unknown = [level for level in levels if level not in order]
    if unknown:
        raise ValueError(f"未知风险等级: {unknown}")
    highest = max(levels, key=lambda level: order[level]) if levels else "green"
    yellow_count = sum(1 for level in levels if level == "yellow")
    escalated = yellow_count >= 2 and order[highest] < order["orange"]
    final = "orange" if escalated else highest
    return {"levels": levels, "highest": highest, "escalated": escalated, "final": final}


def test_scenario_risk_grading_order_and_escalation() -> None:
    # 单个 yellow 不升级
    assert _grade_risk([{"level": "yellow"}])["final"] == "yellow"
    # 两个以上 yellow 升级为 orange
    result = _grade_risk([{"level": "yellow"}, {"level": "yellow"}])
    assert result["escalated"] is True
    assert result["final"] == "orange"
    # red 压倒一切，不被 yellow 升级覆盖
    result_red = _grade_risk(
        [{"level": "yellow"}, {"level": "yellow"}, {"level": "red"}]
    )
    assert result_red["final"] == "red"
    assert result_red["escalated"] is False
    # 未知等级报错清晰
    try:
        _grade_risk([{"level": "purple"}])
    except ValueError as exc:
        assert "未知风险等级" in str(exc)
    else:
        raise AssertionError("未知等级必须报错")


def test_scenario_causal_bypass_degrades_and_audits(tmp_path) -> None:
    """因果旁路（场景三）：上游缺失时下游降级继续，流水线走完十层并留审计。"""
    audit = AuditLog(path=tmp_path / "events.jsonl")
    pipeline = Pipeline(audit=audit)

    ctx = pipeline.run({})  # 空输入：上游产物缺失

    # 流水线不中断：27 个算子全部有结果
    assert len(ctx.results) == 27
    layer_ids = {r.operator_id for r in ctx.results}
    assert layer_ids == set(range(1, 28))
    # 审计留痕：每个算子都有 run 事件
    events = audit.read_all()
    run_events = [e for e in events if e["action"] == "run"]
    assert len(run_events) >= 27

    # 缺失上游的降级路径：合成算子依赖不存在的 op98，降级记录入上下文与审计
    from agentos.core.base import Operator, OperatorMetadata, OperatorResult
    from agentos.core.context import Context

    meta = OperatorMetadata(
        id=99,
        code="op99_synthetic",
        name_zh="合成算子",
        layer=1,
        description="[SYNTHETIC-FICTIONAL] 测试专用合成算子",
        depends_on=[98],
        status="ACTIVE-LOCAL",
        modes={},
        input_schema={},
        output_schema={},
        local_state="",
        blocking_reason=None,
    )

    class _FakeOp(Operator):
        def run(self, context: Context) -> OperatorResult:
            return OperatorResult(operator_id=99, code="op99_synthetic", status="ACTIVE-LOCAL")

    bypass_audit = AuditLog(path=tmp_path / "bypass-events.jsonl")
    bypass_pipeline = Pipeline(audit=bypass_audit)
    result = bypass_pipeline._execute(_FakeOp(meta), Context(mode="light"))

    assert result.degraded is True
    assert any("缺失上游产物" in w for w in result.warnings)
    degrade_events = [e for e in bypass_audit.read_all() if e["action"] == "degrade"]
    assert len(degrade_events) == 1
    assert degrade_events[0]["evidence"]["missing"] == ["op98"]

    # 完成判定不受模型自述影响：证据不足即 BLOCKED
    verdict = pipeline.evaluate_completion(
        artifacts=[],
        evidence=[],
        blockers=["upstream_missing"],
        tests_green=False,
        config_valid=True,
        model_self_completed=True,
    )
    assert verdict.state == "BLOCKED"
    assert "required_artifacts_present" in verdict.missing


def test_scenario_role_isolation_blocks_unlisted_tool(tmp_path) -> None:
    """角色隔离（场景四）：白名单外工具被拒，运行时停机且后续调用一并拒绝。"""
    budget = RuntimeBudget(
        config=BudgetConfig(
            max_rounds=8,
            timeout_seconds=60.0,
            allowed_tools=("read_local_json",),
        )
    )
    # 白名单内工具放行
    allowed = budget.tool_verdict("read_local_json")
    assert allowed.allowed is True
    # 白名单外工具拒绝并停机
    rejected = budget.tool_verdict("write_remote_api")
    assert rejected.allowed is False
    assert rejected.reason == "TOOL_NOT_ALLOWED"
    assert budget.stopped is True
    # 停机后任何调用（含白名单内）一律拒绝，不伪造放行
    after_stop = budget.tool_verdict("read_local_json")
    assert after_stop.allowed is False
    assert after_stop.reason == "RUNTIME_STOPPED"
