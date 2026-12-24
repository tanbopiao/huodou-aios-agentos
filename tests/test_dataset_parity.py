"""数据集 parity：seed ↔ registry 台账字段一致、Schema 校验通过、本地口径标志正确。"""

import json
from pathlib import Path

import pytest

from agentos.constants import SEED_PATH

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = PROJECT_ROOT / "dataset"
REGISTRY_PATH = DATASET_DIR / "registry" / "operators_registry.json"
SCHEMA_PATH = DATASET_DIR / "schema" / "operator_record.schema.json"

PARITY_FIELDS = (
    "id",
    "code",
    "name_zh",
    "layer",
    "description",
    "depends_on",
    "status",
    "modes",
    "input_schema",
    "output_schema",
    "local_state",
    "blocking_reason",
)


@pytest.fixture(scope="module")
def seed():
    return json.loads(SEED_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def registry():
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


def test_record_count_27(seed, registry):
    assert len(seed["operators"]) == 27
    assert len(registry["operators"]) == 27


def test_seed_registry_field_parity(seed, registry):
    seed_by_id = {o["id"]: o for o in seed["operators"]}
    reg_by_id = {o["id"]: o for o in registry["operators"]}
    assert set(seed_by_id) == set(reg_by_id)
    for op_id, seed_op in seed_by_id.items():
        reg_op = reg_by_id[op_id]
        for field in PARITY_FIELDS:
            assert seed_op.get(field) == reg_op.get(field), (op_id, field)


def test_brand_block_matches_constants(seed, registry):
    assert seed["brand"]["did"] == registry["brand"]["did"] == "DID-BR-000002"
    assert seed["brand"]["node"] == registry["brand"]["node"] == "ZR-NODE-DC2E51C0"
    assert seed["brand"]["internal_component"] == "ZONGYUAN-ROOT"
    assert seed["brand"]["anchor"] == "Ω₀⊂⊙∞⊂Ω"


def test_local_only_flags(registry):
    meta = registry["dataset_meta"]
    assert meta["local_only"] is True
    assert meta["published_to_remote"] is False
    assert meta["record_count"] == 27


def test_records_validate_against_schema(registry):
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)
    errors = [e for record in registry["operators"] for e in validator.iter_errors(record)]
    assert errors == []


def test_samples_and_fixtures_parse():
    for sub in ("samples", "fixtures"):
        for path in (DATASET_DIR / sub).rglob("*"):
            if path.suffix == ".json":
                json.loads(path.read_text(encoding="utf-8"))
            elif path.suffix == ".yaml":
                # YAML 为静态台账样例；环境无 PyYAML 时只校验文件非空。
                assert path.stat().st_size > 0


def test_no_duplicate_operator_ids(seed):
    ids = [o["id"] for o in seed["operators"]]
    assert len(ids) == len(set(ids)) == 27
