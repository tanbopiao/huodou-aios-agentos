"""算子 04 · 黎曼流形度量（ACTIVE-LOCAL）。

本地以 token Jaccard 距离实现最小可计算相似度 / 距离；学习型嵌入流形为授权边界。
"""

from __future__ import annotations

from itertools import combinations
from typing import Any, Dict, List, Set

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import upstream


def _tokens(text: str) -> Set[str]:
    return {t for t in text.split() if len(t) > 1} or {text}


class Op04RiemannMetric(Operator):
    operator_id = 4

    def run(self, context: Context) -> OperatorResult:
        entries: List[Dict[str, Any]] = upstream(context, 3, "truth_entries", [])
        distances: List[Dict[str, Any]] = []
        discontinuities: List[Dict[str, Any]] = []

        for a, b in combinations(entries, 2):
            ta, tb = _tokens(a.get("summary", "")), _tokens(b.get("summary", ""))
            union = ta | tb
            jaccard = len(ta & tb) / len(union) if union else 0.0
            distance = round(1.0 - jaccard, 3)
            distances.append(
                {"pair": [a["id"], b["id"]], "distance": distance}
            )
            if distance > 0.85:
                discontinuities.append(
                    {"nodes": [a["id"], b["id"]], "severity": "high"}
                )

        return self._make_result(
            {"distances": distances, "discontinuities": discontinuities}
        )
