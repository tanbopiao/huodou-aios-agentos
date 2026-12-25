"""R1 · E2E 证据绑定回归测试（2026-12-25 补）。

锁住三件事实，防回归：
1. 预算轮次缺省必须覆盖算子数——骨架期默认 12 轮曾把 27 算子流水线截断，
   输出看似跑完、实为预算停止。
2. 归档算子（op18）必须登记真实产物，否则完成判定永远缺产物。
3. 完成判定与证据同源：产物哈希可复算，缺项如实列出，不用模型自述充当通过。
"""

import hashlib
import json

from agentos import cli


def _run(capsys, *extra):
    assert cli.main(["run", *extra]) == 0
    return json.loads(capsys.readouterr().out)


def test_budget_covers_all_operators(capsys):
    data = _run(capsys, "--tests-green")
    ev = data["evidence"]
    assert data["executed"] == 27
    # 预算未截断：轮次达到 27、未触发停止
    assert ev["budget"]["rounds"] >= 27
    assert ev["budget"]["stopped"] is False
    assert ev["budget"]["max_rounds"] >= 27


def test_archive_operator_registers_artifact(capsys):
    ev = _run(capsys, "--tests-green")["evidence"]
    assert ev["artifacts_count"] >= 1
    keys = [a["key"] for a in ev["artifacts"]]
    assert "merkle_dag_snapshot" in keys
    snap = next(a for a in ev["artifacts"] if a["key"] == "merkle_dag_snapshot")
    assert snap["producer_id"] == 18
    assert snap["schema_name"] == "AGENTOS-MERKLE-DAG-SNAPSHOT-V1"
    assert len(snap["sha256"]) == 64


def test_artifact_digest_is_recomputable(capsys):
    """同一夹具两次运行，产物哈希必须一致（证据可复算，与机器状态无关）。"""
    first = _run(capsys, "--tests-green")["evidence"]
    second = _run(capsys, "--tests-green")["evidence"]
    h1 = {a["key"]: a["sha256"] for a in first["artifacts"]}
    h2 = {a["key"]: a["sha256"] for a in second["artifacts"]}
    assert h1 == h2


def test_completion_completed_when_evidence_bound(capsys):
    ev = _run(capsys, "--tests-green")["evidence"]
    assert ev["completion"]["state"] == "COMPLETED"
    assert ev["completion"]["missing"] == []


def test_tests_green_not_assumed_by_default(capsys):
    """未显式声明测试绿时，完成判定必须列出该缺项，不得默认放行。"""
    ev = _run(capsys)["evidence"]
    assert ev["tests_green"] is False
    assert "tests_green" in ev["completion"]["missing"]
    assert ev["completion"]["state"] == "BLOCKED"


def test_evidence_binds_audit_and_blockers(capsys):
    ev = _run(capsys, "--tests-green")["evidence"]
    assert ev["schema"] == "AGENTOS-E2E-EVIDENCE-BINDING-V1"
    assert ev["audit_height"] > 0
    assert isinstance(ev["blockers"], list)
