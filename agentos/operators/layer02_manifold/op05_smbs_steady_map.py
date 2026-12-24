"""算子 05 · SM-BS 双向稳态映射（ACTIVE-LOCAL）。

语义空间 ↔ 流形双向映射；守恒残差由距离矩阵规模估算，守恒标志本地判定。
"""

from __future__ import annotations

from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import upstream


class Op05SmbsSteadyMap(Operator):
    operator_id = 5

    def run(self, context: Context) -> OperatorResult:
        distances: List[Dict[str, Any]] = upstream(context, 4, "distances", [])
        semantic_ids: List[str] = []
        for d in distances:
            for node in d["pair"]:
                if node not in semantic_ids:
                    semantic_ids.append(node)

        mapping: List[Dict[str, str]] = [
            {"semantic_id": sid, "manifold_id": f"M{idx:03d}"}
            for idx, sid in enumerate(semantic_ids)
        ]
        residual = round(sum(float(d["distance"]) for d in distances) / max(1, len(distances)), 4)
        conservation_ok = residual < 0.95

        return self._make_result(
            {
                "mapping": mapping,
                "conservation_ok": conservation_ok,
                "residual": residual,
            }
        )
