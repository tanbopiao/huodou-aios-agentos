"""算子 03 · 真值提炼蒸馏（ACTIVE-LOCAL）。

输出高纯度真值条目、纯度评分 (0-100) 与压缩比。
"""

from __future__ import annotations

from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import get_input, upstream


class Op03TruthDistill(Operator):
    operator_id = 3

    def run(self, context: Context) -> OperatorResult:
        classified: List[Dict[str, Any]] = upstream(context, 1, "classified", [])
        anchored: List[Dict[str, Any]] = upstream(context, 2, "anchored", [])
        anchor_by_id = {a["id"]: a for a in anchored}

        truth_entries: List[Dict[str, Any]] = []
        fragments: List[Dict[str, Any]] = get_input(context, "fragments", [])
        text_by_id = {str(f.get("id", "")): str(f.get("text", "")) for f in fragments}

        for item in classified:
            item_id = item["id"]
            anchor = anchor_by_id.get(item_id, {})
            base_conf = float(item.get("confidence", 0.5))
            anchor_conf = float(anchor.get("confidence", 0.5))
            purity = round(min(100.0, (base_conf * 0.6 + anchor_conf * 0.4) * 100), 1)
            text = text_by_id.get(item_id, "")
            summary = text[:40]
            compression_ratio = round(len(summary) / max(1, len(text)), 3)
            truth_entries.append(
                {
                    "id": item_id,
                    "purity_score": purity,
                    "compression_ratio": compression_ratio,
                    "summary": summary,
                }
            )

        return self._make_result({"truth_entries": truth_entries})
