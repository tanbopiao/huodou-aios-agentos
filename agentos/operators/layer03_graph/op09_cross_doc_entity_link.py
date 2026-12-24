"""算子 09 · 跨文档实体链接（ACTIVE-LOCAL）。

别名 / 缩写归一，分配全局唯一实体 ID。
"""

from __future__ import annotations

import hashlib
from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import get_input, upstream


class Op09CrossDocEntityLink(Operator):
    operator_id = 9

    def run(self, context: Context) -> OperatorResult:
        triples: List[Dict[str, Any]] = upstream(context, 7, "triples", [])
        aliases: List[Dict[str, str]] = get_input(context, "aliases", [])
        alias_map = {a["alias"]: a["canonical"] for a in aliases}

        names: List[str] = []
        for t in triples:
            for node in (t["subject"], t["object"]):
                canonical = alias_map.get(node, node)
                if canonical not in names:
                    names.append(canonical)

        entities: List[Dict[str, Any]] = []
        for canonical in names:
            global_id = "ENT-" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:10]
            entity_aliases = [a for a, c in alias_map.items() if c == canonical]
            entities.append(
                {"global_id": global_id, "canonical": canonical, "aliases": entity_aliases}
            )

        return self._make_result({"entities": entities})
