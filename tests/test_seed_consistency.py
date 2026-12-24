"""种子 JSON 可解析，且与注册表数量 / 依赖 / 状态一致（单一事实源）。"""

import json

from agentos.constants import SEED_PATH


def test_seed_parseable_and_matches_registry(registry):
    seed = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    seed_ops = {int(o["id"]): o for o in seed["operators"]}
    assert len(seed_ops) == 27

    for meta in registry.all_metadata():
        raw = seed_ops[meta.id]
        assert meta.code == raw["code"]
        assert meta.layer == raw["layer"]
        assert meta.status == raw["status"]
        assert meta.depends_on == [int(x) for x in raw["depends_on"]]
        assert meta.input_schema == raw["input_schema"]
        assert meta.output_schema == raw["output_schema"]


def test_seed_brand_constants(registry):
    seed = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    brand = seed["brand"]
    assert brand["did"] == "DID-BR-000002"
    assert brand["node"] == "ZR-NODE-DC2E51C0"
    assert brand["internal_component"] == "ZONGYUAN-ROOT"


def test_seed_topology_layer_order(registry):
    seed = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    assert [l["layer"] for l in seed["layers"]] == list(range(1, 11))
