"""离线端到端样例：真值对账 → 决策评估 → 产物归档 → 证据完成判定。

本样例全程使用本地合成夹具、本地 JSON 台账和本地审计日志；不触网、不调用付费模型。
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict

from agentos.core.audit import AuditLog
from agentos.core.config import (
    assert_offline_config,
    config_isolated_from_credentials,
    load_config,
)
from agentos.core.pipeline import Pipeline
from agentos.core.runtime_gate import BudgetConfig, CompletionJudge, RuntimeBudget
from agentos.core.storage import LocalJsonStore


def _canonical_hash(payload: Any) -> str:
    encoded = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _synthetic_inputs() -> Dict[str, Any]:
    # [SYNTHETIC-FICTIONAL] 全部为虚构离线样例数据。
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
        "risk_signals": [{"option_id": "O1", "category": "technical", "level": "yellow"}],
        "branches": [{"branch_id": "BR1", "violations": ["rule_mismatch"]}],
        "threshold": 1,
        "rule_domains": [{"agent_id": "A1", "rules": ["truth:no_hallucination"]}],
        "allowed_domains": {"A1": ["truth"]},
    }


def test_offline_truth_decision_evidence_chain(tmp_path: Path) -> None:
    config = load_config("agentos")
    assert_offline_config(config)
    assert config_isolated_from_credentials(config)

    budget_config = BudgetConfig(
        max_rounds=64,
        timeout_seconds=180.0,
        max_output_bytes=65_536,
        max_artifact_bytes=10_485_760,
    )
    budget = RuntimeBudget(config=budget_config)
    audit = AuditLog(path=tmp_path / "e2e-events.jsonl")
    pipeline = Pipeline(
        audit=audit,
        mode=config["runtime"]["mode"],
        config=config,
        budget=budget,
    )
    context = pipeline.run(_synthetic_inputs())

    assert budget.rounds == 27
    for _stage in ("truth", "decision", "evidence_archive"):
        verdict = budget.reserve_round()
        assert verdict.allowed, verdict.reason

    truth = context.get_output(1, "classified")
    decision = context.get_output(22, "scored")
    best = context.get_output(22, "best")

    assert [item["class"] for item in truth] == ["fact", "inference", "opinion"]
    assert best == "O1"
    assert len(decision) == 2

    artifact_payload = {
        "scenario": "offline_truth_decision_evidence",
        "truth": {"operator_id": 1, "classified": truth},
        "decision": {"operator_id": 22, "scored": decision, "best": best},
        "context": context.snapshot(),
        "audit_event_count": audit.event_count,
        "budget_status": budget.status(),
    }
    artifact_bytes = len(
        json.dumps(artifact_payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    )
    size_verdict = budget.record_artifact(artifact_bytes)
    assert size_verdict.allowed, size_verdict.reason

    artifact_hash = _canonical_hash(artifact_payload)
    evidence_record = {
        "evidence_id": "local-offline-e2e-001",
        "artifact_hash": artifact_hash,
        "artifact_bytes": artifact_bytes,
        "source_operators": [1, 22],
        "pipeline_context": context.snapshot(),
        "budget_status": budget.status(),
        "blockers": [],
    }

    store = LocalJsonStore(base_dir=tmp_path / "e2e-evidence")
    evidence_path = store.put("offline_e2e", "local_run", evidence_record)
    persisted = store.get("offline_e2e", "local_run")
    assert persisted["artifact_hash"] == artifact_hash
    assert persisted["source_operators"] == [1, 22]
    assert evidence_path.exists()

    verdict = CompletionJudge().evaluate(
        artifacts=[artifact_payload],
        evidence=[persisted],
        blockers=[],
        tests_green=True,
        config_valid=True,
        model_self_completed=True,
    )
    assert verdict.state == "COMPLETED"
    assert verdict.missing == ()
    assert "model completion claim was not used" in verdict.reason

    blocked = CompletionJudge().evaluate(
        artifacts=[artifact_payload],
        evidence=[],
        blockers=[],
        tests_green=True,
        config_valid=True,
        model_self_completed=False,
    )
    assert blocked.state == "BLOCKED"
    assert "evidence_hashes_bound" in blocked.missing
