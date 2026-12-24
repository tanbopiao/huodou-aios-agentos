"""算子 13 · CausalToTruth（PREACTIVE）。

因果边 → 真值条目；奇点等级 → 置信度。适配器预激活：不输出 measured 闭环结论。
"""

from __future__ import annotations

from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import make_preactive_result, upstream

_LEVEL_CONFIDENCE = {"red": 0.9, "orange": 0.75, "yellow": 0.6, "blue": 0.45}


class Op13CausalToTruth(Operator):
    operator_id = 13

    def run(self, context: Context) -> OperatorResult:
        chains: List[Dict[str, Any]] = upstream(context, 12, "chains", [])
        singularities: List[Dict[str, Any]] = upstream(
            context, 11, "singularities", []
        )
        level_by_node = {s["node"]: s["level"] for s in singularities}

        truth_entries: List[Dict[str, Any]] = []
        for chain in chains:
            node = chain["path"][-1]
            level = level_by_node.get(node, "blue")
            truth_entries.append(
                {
                    "id": f"T-{node}",
                    "source_edge": chain["path"][0] if chain["path"] else node,
                    "confidence": _LEVEL_CONFIDENCE.get(level, 0.45),
                }
            )

        return make_preactive_result(
            self,
            {"truth_entries": truth_entries},
            warnings=["CTE 预激活：闭环未闭合，不输出 measured 结论。"],
        )
