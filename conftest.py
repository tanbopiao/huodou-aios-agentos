"""pytest 全局夹具：项目根入 sys.path，导入算子注册，提供合成输入夹具。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agentos.core.registry import get_registry  # noqa: E402
from agentos import operators  # noqa: F401,E402


@pytest.fixture(scope="session")
def registry():
    return get_registry()


@pytest.fixture
def synthetic_inputs():
    # [SYNTHETIC-FICTIONAL] 虚构样例，不含真实客户数据或凭据
    return {
        "fragments": [
            {"id": "F1", "text": "节点心跳按小时记录一次", "kind_hint": "fact"},
            {"id": "F2", "text": "漂移率可能随版本迭代上升", "kind_hint": None},
            {"id": "F3", "text": "建议优先加固审计链完整性", "kind_hint": None},
        ],
        "external_sources": [{"source_id": "S1", "fact": "节点心跳记录"}],
        "baseline": [
            {"id": "V1", "vector": [1.0, 0.0, 0.0]},
            {"id": "V2", "vector": [0.0, 1.0, 0.0]},
        ],
        "current": [
            {"id": "V1", "vector": [1.05, 0.02, 0.0]},
            {"id": "V2", "vector": [0.05, 1.0, 0.03]},
        ],
        "edges": [{"source": "A", "target": "B", "weight": 0.7}],
        "aliases": [],
        "options": [
            {"option_id": "O1", "interest": 0.8, "risk": 0.3, "cost": 0.4},
            {"option_id": "O2", "interest": 0.6, "risk": 0.5, "cost": 0.6},
        ],
        "risk_signals": [
            {"option_id": "O1", "category": "technical", "level": "yellow"}
        ],
        "branches": [{"branch_id": "BR1", "violations": ["rule_mismatch"]}],
        "threshold": 1,
        "rule_domains": [{"agent_id": "A1", "rules": ["truth:no_hallucination"]}],
        "allowed_domains": {"A1": ["truth"]},
        "_marker": "[SYNTHETIC-FICTIONAL]",
    }
