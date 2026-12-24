"""算子 24 · 法律意见草拟（PARKED-NONBLOCKING）。

法律检索语料与执业法务复核未就位；骨架不自动出具法律结论，草案各节为空占位。
"""

from __future__ import annotations

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import make_parked_result


class Op24LegalOpinionDraft(Operator):
    operator_id = 24

    def run(self, context: Context) -> OperatorResult:
        result = make_parked_result(self, context)
        result.outputs["requires_counsel_review"] = True
        return result
