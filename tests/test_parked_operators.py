"""PARKED 算子不产生伪造生产结论；仅输出占位契约与阻塞原因。"""

from agentos.core.context import Context

PARKED_IDS = [8, 12, 15, 19, 21, 24, 25, 27]


def test_parked_operators_contract_only(registry):
    context = Context()
    for op_id in PARKED_IDS:
        op = registry.instantiate(op_id)
        result = op.run(context)
        assert result.status == "PARKED-NONBLOCKING"
        assert result.extra.get("parked") is True
        assert result.blocking_reason
        # 占位契约覆盖 schema 顶层键
        for key in op.meta.output_schema:
            assert key in result.outputs
        # 列表型占位必须为空，不得伪造链接 / 对账 / 风险结论
        for key, schema_value in op.meta.output_schema.items():
            if isinstance(schema_value, list):
                assert result.outputs[key] == []
        # 结果序列化不得出现生产性评分 / 概率结论字段填充
        assert "weighted_score" not in str(result.outputs)
