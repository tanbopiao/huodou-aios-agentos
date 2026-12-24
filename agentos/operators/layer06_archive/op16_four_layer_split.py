"""算子 16 · 四层结构化拆分（ACTIVE-LOCAL）。

L1 元数据 / L2 内容 / L3 关系 / L4 真值四层拆分。
"""

from __future__ import annotations

from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import get_input, upstream


class Op16FourLayerSplit(Operator):
    operator_id = 16

    def run(self, context: Context) -> OperatorResult:
        entries: List[Dict[str, Any]] = upstream(context, 13, "truth_entries", [])
        if not entries:
            entries = get_input(context, "truth_entries", [])

        l1 = {"count": len(entries), "schema": "L1_metadata"}
        l2 = {"summaries": [e.get("summary", e.get("id", "")) for e in entries]}
        l3 = {"relations_ref": "layer03_graph"}
        l4 = {"entries": entries}

        return self._make_result(
            {"layers": {"L1_metadata": l1, "L2_content": l2, "L3_relations": l3, "L4_truth": l4}}
        )
