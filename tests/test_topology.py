"""拓扑校验：依赖只引上游、无环、层级一致、层序不倒置。"""


def test_dependencies_reference_upstream_only(registry):
    for meta in registry.all_metadata():
        for dep_id in meta.depends_on:
            assert dep_id < meta.id, f"op{meta.id} 依赖非上游 {dep_id}"


def test_layer_not_higher_than_dependency(registry):
    for meta in registry.all_metadata():
        for dep_id in meta.depends_on:
            dep_meta = registry.metadata(dep_id)
            assert dep_meta.layer <= meta.layer


def test_validation_passes(registry):
    result = registry.validate()
    assert result["ok"] is True, result["errors"]


def test_no_cycle(registry):
    color = {m.id: 0 for m in registry.all_metadata()}

    def visit(node):
        color[node] = 1
        meta = registry.metadata(node)
        for dep in meta.depends_on:
            assert color[dep] != 1, f"环涉及算子 {dep}"
            if color[dep] == 0:
                visit(dep)
        color[node] = 2

    for meta in registry.all_metadata():
        if color[meta.id] == 0:
            visit(meta.id)


def test_layer_order_sorted(registry):
    grouped = registry.by_layer()
    previous = 0
    for layer, metas in grouped.items():
        assert layer >= previous
        previous = layer
        ids = [m.id for m in metas]
        assert ids == sorted(ids)
