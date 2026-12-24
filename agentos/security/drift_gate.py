"""漂移阈值分级闸门：黄 >5% / 橙 >10% / 红 >20%。

阈值与 seed op06 一致；返回等级与是否越限。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

from ..constants import DRIFT_THRESHOLDS


@dataclass
class DriftVerdict:
    drift_rate: float
    level: str  # blue | yellow | orange | red
    thresholds: Dict[str, float]
    exceeded: bool


def classify(drift_rate: float) -> DriftVerdict:
    thresholds = dict(DRIFT_THRESHOLDS)
    if drift_rate > thresholds["red"]:
        level = "red"
    elif drift_rate > thresholds["orange"]:
        level = "orange"
    elif drift_rate > thresholds["yellow"]:
        level = "yellow"
    else:
        level = "blue"
    return DriftVerdict(
        drift_rate=float(drift_rate),
        level=level,
        thresholds=thresholds,
        exceeded=level != "blue",
    )


def gate(drift_rate: float) -> Dict[str, object]:
    verdict = classify(drift_rate)
    return {
        "drift_rate": verdict.drift_rate,
        "level": verdict.level,
        "exceeded": verdict.exceeded,
        "thresholds": verdict.thresholds,
    }
