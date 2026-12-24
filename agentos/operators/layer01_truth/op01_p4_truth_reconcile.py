"""算子 01 · P4 真值对账（ACTIVE-LOCAL）。

规则分类：客观事实 / 推演猜想 / 主观观点，附加元标签与置信度。
"""

from __future__ import annotations

from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import get_input

_INFERENCE_MARKERS = ("可能", "推测", "也许", "或许", "估计", "perhaps", "likely")
_OPINION_MARKERS = ("认为", "觉得", "应该", "偏好", "believe", "opinion", "建议")


class Op01TruthReconcile(Operator):
    operator_id = 1

    def run(self, context: Context) -> OperatorResult:
        fragments: List[Dict[str, Any]] = get_input(context, "fragments", [])
        classified: List[Dict[str, Any]] = []

        for frag in fragments:
            text = str(frag.get("text", ""))
            kind_hint = frag.get("kind_hint")
            if kind_hint == "fact":
                klass, confidence = "fact", 0.9
            elif any(m in text.lower() for m in _INFERENCE_MARKERS):
                klass, confidence = "inference", 0.65
            elif any(m in text.lower() for m in _OPINION_MARKERS):
                klass, confidence = "opinion", 0.55
            else:
                klass, confidence = "fact", 0.7
            tags = [t for t in (kind_hint, klass) if t]
            classified.append(
                {
                    "id": str(frag.get("id", "")),
                    "class": klass,
                    "confidence": round(confidence, 2),
                    "tags": tags,
                }
            )

        return self._make_result({"classified": classified})
