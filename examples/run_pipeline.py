"""最小运行示例：离线合成夹具跑一遍十层流水线（不触网、不含真实凭据）。

运行：
    python examples/run_pipeline.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

# 允许从项目根直接运行
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from agentos.core.audit import AuditLog  # noqa: E402
from agentos.core.pipeline import Pipeline  # noqa: E402
from agentos import operators  # noqa: F401,E402


def synthetic_inputs() -> dict:
    # [SYNTHETIC-FICTIONAL] 全部为虚构样例数据
    return {
        "fragments": [
            {"id": "F1", "text": "节点心跳按小时记录一次", "kind_hint": "fact"},
            {"id": "F2", "text": "漂移率可能随版本迭代上升", "kind_hint": None},
            {"id": "F3", "text": "建议优先加固审计链完整性", "kind_hint": None},
        ],
        "external_sources": [{"source_id": "S1", "fact": "节点心跳记录"}],
        "baseline": [{"id": "V1", "vector": [1.0, 0.0, 0.0]}],
        "current": [{"id": "V1", "vector": [1.05, 0.02, 0.0]}],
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


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        audit = AuditLog(path=Path(tmp) / "events.jsonl")
        pipeline = Pipeline(audit=audit, mode="light")
        context = pipeline.run(synthetic_inputs())
        audit_height = audit.event_count

    summary = {
        "executed": len(context.results),
        "degradations": context.degradations,
        "audit_height": audit_height,
        "context": context.snapshot(),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
