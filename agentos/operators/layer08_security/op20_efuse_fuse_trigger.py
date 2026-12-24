"""算子 20 · 熔断触发（ACTIVE-LOCAL）。

分支违规达到阈值即隔离；隔离分支不可写入主链，主链完整性本地判定。
"""

from __future__ import annotations

from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from ...security.efuse import EfuseController
from .._helpers import get_input, upstream


class Op20EfuseFuseTrigger(Operator):
    operator_id = 20

    def run(self, context: Context) -> OperatorResult:
        branches: List[Dict[str, Any]] = get_input(context, "branches", [])
        threshold = int(get_input(context, "threshold", 1))
        controller = EfuseController(threshold=threshold)

        fused: List[Dict[str, Any]] = []
        for branch in branches:
            result = controller.evaluate(
                str(branch["branch_id"]), list(branch.get("violations", []))
            )
            fused.append(
                {
                    "branch_id": result.branch_id,
                    "isolated": result.isolated,
                    "reason": result.reason,
                }
            )

        return self._make_result(
            {
                "fused": fused,
                "main_chain_intact": controller.main_chain_intact,
            }
        )
