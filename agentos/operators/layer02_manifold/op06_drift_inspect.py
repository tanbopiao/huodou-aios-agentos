"""算子 06 · 漂移巡检量化（ACTIVE-LOCAL）。

漂移率 (%) + 方向向量 + Top-N；阈值 黄 >5 / 橙 >10 / 红 >20。
"""

from __future__ import annotations

import math
from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from ...security.drift_gate import classify
from .._helpers import get_input, upstream


class Op06DriftInspect(Operator):
    operator_id = 6

    def run(self, context: Context) -> OperatorResult:
        baseline: List[Dict[str, Any]] = get_input(context, "baseline", [])
        current: List[Dict[str, Any]] = get_input(context, "current", [])
        current_by_id = {c["id"]: c for c in current}

        drifts: List[Dict[str, Any]] = []
        direction: List[float] = []
        total = 0.0
        count = 0

        for base in baseline:
            cvec = current_by_id.get(base["id"], {}).get("vector", [])
            bvec = base.get("vector", [])
            if not bvec or not cvec:
                continue
            diffs = [float(c) - float(b) for b, c in zip(bvec, cvec)]
            mag_b = math.sqrt(sum(float(x) ** 2 for x in bvec)) or 1.0
            drift_pct = round(100.0 * math.sqrt(sum(d ** 2 for d in diffs)) / mag_b, 2)
            verdict = classify(drift_pct)
            drifts.append(
                {"id": base["id"], "drift": drift_pct, "level": verdict.level}
            )
            total += drift_pct
            count += 1
            if not direction:
                direction = [round(d, 4) for d in diffs]

        drift_rate = round(total / count, 2) if count else 0.0
        drifts.sort(key=lambda x: x["drift"], reverse=True)
        top_n = drifts[:5]

        return self._make_result(
            {
                "drift_rate": drift_rate,
                "direction": direction,
                "top_n": top_n,
                "level_thresholds": {"yellow": 5, "orange": 10, "red": 20},
            }
        )
