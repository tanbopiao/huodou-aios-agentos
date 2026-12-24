"""算子 17 · 九类元分类（ACTIVE-LOCAL）。

axiom / theorem / method / data / case / decision / creative / risk / protocol。
"""

from __future__ import annotations

from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import upstream

_KEYWORDS = (
    ("axiom", ("公理", "axiom", "不可违")),
    ("theorem", ("定理", "theorem", "推导")),
    ("method", ("方法", "method", "算法")),
    ("data", ("数据", "data", "台账")),
    ("case", ("案例", "case", "实例")),
    ("decision", ("决策", "decision", "方案")),
    ("creative", ("创作", "creative", "角色")),
    ("risk", ("风险", "risk", "违规")),
    ("protocol", ("协议", "protocol", "流程")),
)


class Op17NineMetaclassClassify(Operator):
    operator_id = 17

    def run(self, context: Context) -> OperatorResult:
        layers = upstream(context, 16, "layers", {})
        items_raw: List[Dict[str, Any]] = []
        l2 = layers.get("L2_content", {}) if isinstance(layers, dict) else {}
        for summary in l2.get("summaries", []):
            items_raw.append({"id": f"ITEM-{len(items_raw) + 1}", "text": str(summary)})

        classified: List[Dict[str, Any]] = []
        for item in items_raw:
            text = item["text"].lower()
            metaclass = "data"
            for klass, markers in _KEYWORDS:
                if any(m in text for m in markers):
                    metaclass = klass
                    break
            classified.append({"id": item["id"], "metaclass": metaclass})

        return self._make_result({"items": classified})
