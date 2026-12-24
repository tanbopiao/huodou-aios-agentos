"""算子 23 · 风险识别分级（ACTIVE-LOCAL）。

按类别匹配风险信号，输出风险项与缓解措施模板（本地规则，不构成法律意见）。
"""

from __future__ import annotations

from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import get_input, upstream

_MITIGATION = {
    "legal": "补充合规复核与条款边界确认",
    "financial": "设定预算上限与回款节奏复核",
    "operational": "补充流程预案与回滚步骤",
    "reputational": "对外口径预审与舆情监控",
    "technical": "架构评审与灰度回滚方案",
    "compliance": "对照制度清单补齐留痕审计",
}


class Op23RiskIdentifyClassify(Operator):
    operator_id = 23

    def run(self, context: Context) -> OperatorResult:
        scored: List[Dict[str, Any]] = upstream(context, 22, "scored", [])
        signals: List[Dict[str, Any]] = get_input(context, "risk_signals", [])
        scored_ids = {s["option_id"] for s in scored}

        risks: List[Dict[str, Any]] = []
        for signal in signals:
            option_id = signal["option_id"]
            if scored_ids and option_id not in scored_ids:
                continue
            category = signal.get("category", "operational")
            risks.append(
                {
                    "option_id": option_id,
                    "category": category,
                    "level": signal.get("level", "yellow"),
                    "mitigation": _MITIGATION.get(category, "补充本地复核"),
                }
            )

        return self._make_result({"risks": risks})
