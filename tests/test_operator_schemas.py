"""算子 schema 字段存在性与输出契约对齐。"""


def test_each_operator_input_output_schema_dict(registry):
    for meta in registry.all_metadata():
        assert isinstance(meta.input_schema, dict) and meta.input_schema
        assert isinstance(meta.output_schema, dict) and meta.output_schema


def test_output_schema_top_level_keys(registry):
    # 与 seed 输出契约顶层键一致（运行时由 seed 提供，此处只校验非空结构）
    for meta in registry.all_metadata():
        assert len(meta.output_schema) >= 1


def test_instantiated_operator_exposes_meta(registry):
    for meta in registry.all_metadata():
        op = registry.instantiate(meta.id)
        assert op.meta.id == meta.id
        assert op.meta.code == meta.code
        assert op.layer == meta.layer
