"""算子 15 · EvolutionToCausal（PARKED-NONBLOCKING）。

进化域未唤醒；策略 → do-calculus 干预变量仅占位映射，awakened 恒为 false。
"""

from __future__ import annotations

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import make_parked_result


class Op15EvolutionToCausal(Operator):
    operator_id = 15

    def run(self, context: Context) -> OperatorResult:
        result = make_parked_result(self, context)
        result.outputs["intervention_variables"] = []
        result.outputs["awakened"] = False
        result.extra["awakened"] = False
        return result
