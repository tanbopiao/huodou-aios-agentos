"""S1 本地档案养料层回归：离线、去重、上限、脱敏、只追加。"""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "feed_s1_collect.py"


def _load():
    spec = importlib.util.spec_from_file_location("feed_s1_collect", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _fake_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    (repo / "tools").mkdir(parents=True)
    (repo / "evolution").mkdir()
    (repo / "roadmap").mkdir()
    (repo / "docs").mkdir()
    shutil.copy(TOOL, repo / "tools" / "feed_s1_collect.py")
    (repo / "roadmap" / "round-state.json").write_text(json.dumps({
        "schema": "T", "rounds": [
            {"id": "R1", "code": "A4", "task": "收口", "status": "DONE",
             "receipt": "receipts/none.json"},
            {"id": "R2", "code": "A5", "task": "待办", "status": "PENDING"},
        ]}), encoding="utf-8")
    (repo / "docs" / "LOCAL-DEPLOY-CHECKLIST.md").write_text(
        "# 清单\n\n## 离线优先\n\n## 凭据不入仓\n", encoding="utf-8")
    return repo


def test_offline_by_construction():
    src = TOOL.read_text(encoding="utf-8")
    for banned in ("import urllib", "import requests", "import socket", "from urllib"):
        assert banned not in src


def test_dry_run_manifest_contract():
    out = subprocess.run([sys.executable, str(TOOL), "--dry-run", "--json"],
                         cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    data = json.loads(out.stdout.strip().splitlines()[-1])
    assert data["layer"] == "S1"
    assert data["boundary"]["no_network"] is True
    assert data["boundary"]["append_only"] is True
    assert data["dry_run"] is True
    assert data["appended"] + data["duplicates"] > 0


def test_append_then_dedup(tmp_path):
    repo = _fake_repo(tmp_path)
    tool = repo / "tools" / "feed_s1_collect.py"
    first = subprocess.run([sys.executable, str(tool), "--json"], cwd=repo,
                           capture_output=True, text=True, timeout=120)
    assert first.returncode == 0, first.stderr
    d1 = json.loads(first.stdout.strip().splitlines()[-1])
    lines1 = (repo / "evolution" / "candidates.s1.jsonl").read_text(encoding="utf-8").splitlines()
    assert d1["appended"] == len(lines1) > 0
    rec = json.loads(lines1[0])
    assert rec["status"] == "needs_review" and rec["candidate_id"].startswith("EVOL-S1-")
    assert rec["layer"] == "S1" and rec["confidence"] in ("high", "medium", "low")

    second = subprocess.run([sys.executable, str(tool), "--json"], cwd=repo,
                            capture_output=True, text=True, timeout=120)
    d2 = json.loads(second.stdout.strip().splitlines()[-1])
    lines2 = (repo / "evolution" / "candidates.s1.jsonl").read_text(encoding="utf-8").splitlines()
    assert d2["appended"] == 0 and d2["duplicates"] == d1["appended"]
    assert lines2 == lines1  # 只追加，不重写


def test_cap_respected(tmp_path):
    repo = _fake_repo(tmp_path)
    state = repo / "roadmap" / "round-state.json"
    data = json.loads(state.read_text(encoding="utf-8"))
    data["rounds"] = [{"id": "R%d" % i, "code": "C", "task": "t", "status": "DONE"}
                      for i in range(1, 21)]
    state.write_text(json.dumps(data), encoding="utf-8")
    out = subprocess.run([sys.executable, str(repo / "tools" / "feed_s1_collect.py"),
                          "--json", "--cap", "3"], cwd=repo,
                         capture_output=True, text=True, timeout=120)
    d = json.loads(out.stdout.strip().splitlines()[-1])
    assert d["round_cap"] == 3 and d["appended"] <= 3


def test_pii_redaction():
    mod = _load()
    text = "联系 13800138000 或 a.b@example.com，证件 110101199001011234"
    clean = mod._redact(text)
    assert "13800138000" not in clean and "a.b@example.com" not in clean
    assert "110101199001011234" not in clean
