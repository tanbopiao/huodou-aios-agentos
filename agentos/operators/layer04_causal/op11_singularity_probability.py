"""算子 11 · 奇点概率预测（ACTIVE-LOCAL）。

规则启发式分级：蓝 / 黄 / 橙 / 红；概率预测模型为 PARKED 授权边界。
"""

from __future__ import annotations

from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import upstream


class Op11SingularityProbability(Operator):
    operator_id = 11

    def run(self, context: Context) -> OperatorResult:
        chains: List[Dict[str, Any]] = upstream(context, 10, "chains", [])
        singularities: List[Dict[str, Any]] = []

        for chain in chains:
            strengths = chain.get("edge_strengths", [])
            avg = sum(strengths) / len(strengths) if strengths else 0.0
            if avg >= 0.8:
                level, probability = "red", round(avg, 2)
            elif avg >= 0.6:
                level, probability = "orange", round(avg, 2)
            elif avg >= 0.4:
                level, probability = "yellow", round(avg, 2)
            else:
                level, probability = "blue", round(avg, 2)
            singularities.append(
                {"node": chain["path"][-1], "probability": probability, "level": level}
            )

        return self._make_result({"singularities": singularities})
