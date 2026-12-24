"""算子 14 · TruthToEvolution（PREACTIVE）。

纯度 → 适应度、冲突 → 目标、漂移 → 压力；进化 measured 输出等待状态机补齐。
输出 evolution_state 恒为 preactive。
"""

from __future__ import annotations

from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import get_input, make_preactive_result, upstream


class Op14TruthToEvolution(Operator):
    operator_id = 14

    def run(self, context: Context) -> OperatorResult:
        truth_entries: List[Dict[str, Any]] = upstream(
            context, 13, "truth_entries", []
        )
        conflicts: List[Dict[str, Any]] = get_input(context, "conflicts", [])
        drift = get_input(context, "drift", {})

        fitness: List[Dict[str, Any]] = []
        for entry in truth_entries:
            purity = float(entry.get("purity_score", entry.get("confidence", 0.5)) * 100)
            fitness.append({"id": entry["id"], "value": round(purity / 100, 3)})

        goals: List[Dict[str, Any]] = [{"id": c.get("id", f"C{idx}")} for idx, c in enumerate(conflicts)]
        pressure: List[Dict[str, Any]] = [
            {"id": "drift", "value": float(drift.get("drift_rate", 0.0))}
        ]

        return make_preactive_result(
            self,
            {
                "fitness": fitness,
                "goals": goals,
                "pressure": pressure,
                "evolution_state": "preactive",
            },
            warnings=["进化域状态机未就绪：evolution_state 保持 preactive，不输出 measured。"],
        )
