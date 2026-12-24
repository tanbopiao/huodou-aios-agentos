"""算子本地逻辑单元校验：ACTIVE 最小可验证计算；PARKED 离线统计 / 契约占位。"""

from agentos.core.context import Context


def _context_with_inputs(**inputs) -> Context:
    ctx = Context()
    ctx._outputs[0] = dict(inputs)
    return ctx


# -- ACTIVE-LOCAL 算子 -------------------------------------------------------


def test_op01_classifies_fact_inference_opinion(registry):
    op = registry.instantiate(1)
    ctx = _context_with_inputs(
        fragments=[
            {"id": "F1", "text": "节点心跳按小时记录", "kind_hint": "fact"},
            {"id": "F2", "text": "漂移率可能继续上升", "kind_hint": None},
            {"id": "F3", "text": "我认为应优先加固审计链", "kind_hint": None},
        ]
    )
    result = op.run(ctx)
    classes = {item["id"]: item["class"] for item in result.outputs["classified"]}
    assert classes["F1"] == "fact"
    assert classes["F2"] == "inference"
    assert classes["F3"] == "opinion"
    assert all(0 <= item["confidence"] <= 1 for item in result.outputs["classified"])


def test_op22_scores_options_and_picks_best(registry):
    op = registry.instantiate(22)
    ctx = _context_with_inputs(
        options=[
            {"option_id": "O1", "interest": 0.9, "risk": 0.2, "cost": 0.2},
            {"option_id": "O2", "interest": 0.5, "risk": 0.8, "cost": 0.8},
        ]
    )
    result = op.run(ctx)
    scored = {item["option_id"]: item["weighted_score"] for item in result.outputs["scored"]}
    assert scored["O1"] > scored["O2"]
    assert result.outputs["best"] == "O1"


def test_op26_detects_cross_domain_leak(registry):
    op = registry.instantiate(26)
    ctx = _context_with_inputs(
        rule_domains=[{"agent_id": "A1", "rules": ["truth:ok", "finance:secret"]}],
        allowed_domains={"A1": ["truth"]},
    )
    result = op.run(ctx)
    assert result.outputs["isolated"] is False
    assert len(result.outputs["cross_domain_leaks"]) == 1


def test_op06_drift_level_classification(registry):
    op = registry.instantiate(6)
    ctx = _context_with_inputs(
        baseline=[{"id": "V1", "vector": [1.0, 0.0, 0.0]}],
        current=[{"id": "V1", "vector": [1.3, 0.2, 0.0]}],
    )
    result = op.run(ctx)
    assert "drift_rate" in result.outputs
    assert result.outputs["top_n"]
    assert result.outputs["level_thresholds"]["red"] == 20


def test_op18_chain_integrity_ok(registry):
    op = registry.instantiate(18)
    ctx = _context_with_inputs(
        blocks=[
            {"block_id": "B1", "payload": {"v": 1}},
            {"block_id": "B2", "payload": {"v": 2}},
        ]
    )
    result = op.run(ctx)
    assert result.outputs["integrity_ok"] is True
    assert len(result.outputs["block_hashes"]) == 2
    assert result.outputs["chain_root"]


# -- PARKED 算子离线本地统计 -------------------------------------------------


def test_op08_local_orphan_and_density(registry):
    op = registry.instantiate(8)
    ctx = Context()
    ctx._outputs[7] = {
        "triples": [
            {"subject": "A", "relation": "rel", "object": "B"},
            {"subject": "A", "relation": "rel", "object": "C"},
            {"subject": "D", "relation": "rel", "object": "E"},
        ]
    }
    result = op.run(ctx)
    assert result.outputs["predicted_links"] == []
    # 度为 1 的叶子节点即本地孤立统计节点；A 度为 2 不计入。
    assert result.outputs["orphan_nodes"] == ["B", "C", "D", "E"]
    assert result.outputs["density"] is not None
    assert result.status == "PARKED-NONBLOCKING"


def test_op19_offline_snapshot_diff(registry):
    op = registry.instantiate(19)
    ctx = _context_with_inputs(
        left_snapshot=[
            {"resource_id": "R1", "hash": "h1"},
            {"resource_id": "R2", "hash": "h2"},
        ],
        right_snapshot=[
            {"resource_id": "R2", "hash": "h2-changed"},
            {"resource_id": "R3", "hash": "h3"},
        ],
    )
    result = op.run(ctx)
    assert result.outputs["added"] == ["R3"]
    assert result.outputs["removed"] == ["R1"]
    assert [m["resource_id"] for m in result.outputs["modified"]] == ["R2"]
    assert result.outputs["reconciled"] is False


def test_op21_commitment_consistency_local_check(registry):
    from agentos.security.zkp import commitment

    public_inputs = {"node": "N1", "value": 7}
    good = commitment(public_inputs)
    op = registry.instantiate(21)
    ctx = _context_with_inputs(
        commitments=[{"subject_id": "S1", "commitment": good}],
        proof={"public_inputs": public_inputs},
    )
    result = op.run(ctx)
    assert result.outputs["verified"] is True
    assert result.outputs["violations"] == []

    ctx_bad = _context_with_inputs(
        commitments=[{"subject_id": "S1", "commitment": "deadbeef"}],
        proof={"public_inputs": public_inputs},
    )
    bad_result = op.run(ctx_bad)
    assert bad_result.outputs["verified"] is False
    assert bad_result.outputs["violations"]


def test_op25_anchor_validation(registry):
    op = registry.instantiate(25)
    ctx = _context_with_inputs(
        agents=[
            {"agent_id": "A1", "anchor": "anchor-x", "traits": ["calm"]},
            {"agent_id": "A2", "anchor": "", "traits": []},
        ]
    )
    result = op.run(ctx)
    assert result.outputs["anchors_ok"] is False
    assert len(result.outputs["violations"]) == 2
    assert result.outputs["mdag_ref"] is None


def test_op27_descriptor_consistency(registry):
    op = registry.instantiate(27)
    ctx = _context_with_inputs(
        keyframes=[
            {"frame_id": "K1", "appearance": "tall", "palette": "dark", "style": "anime", "ratio": "9:16"},
            {"frame_id": "K2", "appearance": "tall", "palette": "light", "style": "anime", "ratio": "9:16"},
        ]
    )
    result = op.run(ctx)
    assert result.outputs["consistency_ok"] is False
    assert any(item["dimension"] == "palette" for item in result.outputs["drift_items"])


def test_op12_registers_intervention_without_counterfactual(registry):
    op = registry.instantiate(12)
    ctx = _context_with_inputs(intervention={"variable": "X", "do_value": 0.5})
    result = op.run(ctx)
    assert result.outputs["counterfactual"] is None
    assert result.outputs["abduction"] == []
    assert result.extra["registered_intervention"]["variable"] == "X"
