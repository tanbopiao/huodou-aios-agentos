"""算子 12 · 因果干预模拟（PARKED-NONBLOCKING）。

do-calculus 干预与反事实推理仿真引擎未接入；本地仅登记干预变量输入，
``counterfactual`` 与 ``abduction`` 保持空占位，不输出反事实结论或溯因结果。
"""

from __future__ import annotations

from typing import Any, Dict

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import get_input, make_parked_result


class Op12CausalInterventionSim(Operator):
    operator_id = 12

    def run(self, context: Context) -> OperatorResult:
        intervention: Dict[str, Any] = get_input(context, "intervention", {})

        result = make_parked_result(self, context)
        result.outputs["counterfactual"] = None
        result.outputs["abduction"] = []
        result.extra["registered_intervention"] = {
            "variable": intervention.get("variable"),
            "do_value": intervention.get("do_value"),
        }
        result.extra["counterfactual_engine_parked"] = True
        return result
