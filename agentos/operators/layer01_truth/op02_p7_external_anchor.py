"""算子 02 · P7 外部锚定（ACTIVE-LOCAL）。

本地对提供的快照事实源做子串匹配锚定；实时外部抓取通道为 PARKED 适配边界。
"""

from __future__ import annotations

from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import get_input, upstream


class Op02ExternalAnchor(Operator):
    operator_id = 2

    def run(self, context: Context) -> OperatorResult:
        fragments: List[Dict[str, Any]] = get_input(context, "fragments", [])
        sources: List[Dict[str, Any]] = get_input(context, "external_sources", [])
        anchored: List[Dict[str, Any]] = []

        for frag in fragments:
            frag_id = str(frag.get("id", ""))
            text = str(frag.get("text", ""))
            anchors: List[str] = []
            for source in sources:
                fact = str(source.get("fact", ""))
                if fact and (fact in text or text in fact or self._token_overlap(text, fact)):
                    anchors.append(str(source.get("source_id", "")))
            confidence = round(min(0.95, 0.5 + 0.15 * len(anchors)), 2)
            anchored.append({"id": frag_id, "anchors": anchors, "confidence": confidence})

        # 上游分类结果透传供下游使用（不覆盖 seed 输出契约）
        classified = upstream(context, 1, "classified", [])
        result = self._make_result({"anchored": anchored})
        result.extra["upstream_classified_count"] = len(classified)
        return result

    @staticmethod
    def _token_overlap(a: str, b: str) -> bool:
        tokens_a = {t for t in a.split() if len(t) > 1}
        tokens_b = {t for t in b.split() if len(t) > 1}
        return bool(tokens_a & tokens_b)
