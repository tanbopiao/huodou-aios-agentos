"""算子 22 · 方案生成与评估（ACTIVE-LOCAL）。

加权评分：兴趣 0.4 / 风险 0.35 / 成本 0.25；风险与成本越低得分越高。
"""

from __future__ import annotations

from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import get_input

WEIGHTS = {"interest": 0.4, "risk": 0.35, "cost": 0.25}


class Op22OptionGenerateEval(Operator):
    operator_id = 22

    def run(self, context: Context) -> OperatorResult:
        options: List[Dict[str, Any]] = get_input(context, "options", [])
        scored: List[Dict[str, Any]] = []

        for option in options:
            interest = float(option.get("interest", 0.5))
            risk = float(option.get("risk", 0.5))
            cost = float(option.get("cost", 0.5))
            weighted = round(
                WEIGHTS["interest"] * interest
                + WEIGHTS["risk"] * (1 - risk)
                + WEIGHTS["cost"] * (1 - cost),
                4,
            )
            scored.append(
                {
                    "option_id": option["option_id"],
                    "weighted_score": weighted,
                    "weights": dict(WEIGHTS),
                }
            )

        best = max(scored, key=lambda x: x["weighted_score"])["option_id"] if scored else None
        return self._make_result({"scored": scored, "best": best})
