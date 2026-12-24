"""注册表完整性：27 算子、id 唯一连续、状态 / 模式 / schema 合法。"""

from agentos.constants import EXPECTED_OPERATOR_COUNT, VALID_MODES, VALID_STATUSES


def test_operator_count(registry):
    assert len(registry.all_metadata()) == EXPECTED_OPERATOR_COUNT


def test_ids_unique_and_contiguous(registry):
    ids = sorted(m.id for m in registry.all_metadata())
    assert ids == list(range(1, EXPECTED_OPERATOR_COUNT + 1))


def test_statuses_valid(registry):
    for meta in registry.all_metadata():
        assert meta.status in VALID_STATUSES, meta.id


def test_modes_valid(registry):
    for meta in registry.all_metadata():
        assert meta.modes.get("default", "light") in VALID_MODES


def test_schema_fields_present(registry):
    required = {"id", "code", "name_zh", "layer", "depends_on", "status",
                "modes", "input_schema", "output_schema", "description"}
    for meta in registry.all_metadata():
        raw = registry.metadata(meta.id)
        assert raw.input_schema and raw.output_schema
        assert raw.code and raw.name_zh and raw.description


def test_status_groups_match_expected(registry):
    groups = registry.status_groups()
    assert len(groups.get("ACTIVE-LOCAL", [])) == 17
    assert len(groups.get("PREACTIVE", [])) == 2
    assert len(groups.get("PARKED-NONBLOCKING", [])) == 8


def test_implementation_classes_registered(registry):
    for meta in registry.all_metadata():
        assert registry.operator_class(meta.id) is not None, meta.code
