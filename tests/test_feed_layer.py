"""进化养料层（evolution/）与 S0 采集器的契约测试（离线）。"""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
FEED = ROOT / "evolution"

HEX64 = re.compile(r"^[0-9a-f]{64}$")
SECRET_PAT = re.compile(
    r"(sk-[A-Za-z0-9]{12,}|ghp_[A-Za-z0-9]{20,}|PRIVATE-TOKEN\s*:|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|[Aa]pp[_ ]?[Ss]ecret\s*[:=])"
)
PII_PAT = re.compile(r"(1[3-9]\d{9}|[\w.+-]+@[\w-]+\.\w{2,}|\d{17}[\dXx])")
NETWORK_PAT = re.compile(
    r"(\brequests\b|\burllib\b|\bhttpx\b|\bsocket\b|\bcurl\b|\bhttp\.client\b)"
)


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


@pytest.fixture(scope="module")
def collector():
    return _load("feed_s0_collect", TOOLS / "feed_s0_collect.py")


@pytest.fixture(scope="module")
def draft_rows():
    path = FEED / "candidates.draft.jsonl"
    assert path.exists(), "candidates.draft.jsonl 必须存在"
    rows = [json.loads(ln) for ln in path.read_text("utf-8").splitlines() if ln.strip()]
    assert rows, "候选主账不应为空（至少含 S0 种子事实）"
    return rows


@pytest.fixture(scope="module")
def ledger_rows():
    path = FEED / "reject-ledger.jsonl"
    assert path.exists(), "reject-ledger.jsonl 必须存在"
    return [json.loads(ln) for ln in path.read_text("utf-8").splitlines() if ln.strip()]


def test_feed_files_exist():
    for name in (
        "README.md",
        "candidates.draft.jsonl",
        "dedup.index.json",
        "reject-ledger.jsonl",
        "feed-manifest.json",
    ):
        assert (FEED / name).exists(), f"evolution/{name} 缺失"


def test_candidate_contract_fields(collector, draft_rows):
    for row in draft_rows:
        for key in collector.REQUIRED_FIELDS:
            assert key in row, f"{row.get('candidate_id')} 缺字段 {key}"
        assert row["schema"] == collector.CANDIDATE_SCHEMA
        assert row["source_type"] in collector.SOURCE_TYPES
        assert row["category"] in collector.CATEGORIES
        assert row["confidence"] in collector.CONFIDENCE
        assert row["status"] in collector.STATUS
        assert row["authorization"] in collector.AUTHORIZATION
        assert row["statement"].strip(), "statement 不得为空"
        assert HEX64.match(row["raw_hash"]), f"raw_hash 非 SHA-256: {row['candidate_id']}"
        assert HEX64.match(row["excerpt_hash"]), f"excerpt_hash 非 SHA-256: {row['candidate_id']}"
        assert row["layer"] in {"S0", "S1", "S2", "S3", "S4", "S5"}


def test_candidate_ids_unique_and_ordered(draft_rows):
    ids = [r["candidate_id"] for r in draft_rows]
    assert len(ids) == len(set(ids)), "candidate_id 必须唯一"
    assert all(i.startswith("EVOL-FEED-") for i in ids)


def test_new_candidates_default_needs_review(draft_rows):
    for row in draft_rows:
        assert row["status"] == "needs_review", "采集器不得自行提升状态"
        assert row["consumed_by"] == {"commit": "", "test": "", "audit_event": "", "outcome": ""}


def test_dedup_key_is_stable(collector, draft_rows):
    for row in draft_rows:
        assert collector.dedup_key(row) == row["dedup_key"]


def test_append_is_idempotent(collector, tmp_path):
    draft = tmp_path / "candidates.draft.jsonl"
    dedup = tmp_path / "dedup.index.json"
    rec = {
        "candidate_id": "",
        "source_type": "local_repo",
        "source_ref": "registry_seed/operators_27.json",
        "statement": "同一事实重复采集应被去重",
        "raw_hash": "0" * 64,
    }
    first, skipped_first = collector.append_candidates([rec], draft, dedup, cap=5)
    second, skipped_second = collector.append_candidates([rec], draft, dedup, cap=5)
    assert len(first) == 1 and not skipped_first
    assert len(second) == 0 and len(skipped_second) == 1
    assert skipped_second[0]["skip_reason"] == "duplicate_by_dedup_key"
    assert len(draft.read_text("utf-8").splitlines()) == 1


def test_append_respects_round_cap(collector, tmp_path):
    draft = tmp_path / "draft.jsonl"
    dedup = tmp_path / "dedup.json"
    recs = [
        {
            "candidate_id": "",
            "source_type": "local_runtime",
            "source_ref": f"probe-{i}",
            "statement": f"第 {i} 条互异事实",
            "raw_hash": "1" * 64,
        }
        for i in range(4)
    ]
    added, skipped = collector.append_candidates(recs, draft, dedup, cap=2)
    assert len(added) == 2
    assert {s["skip_reason"] for s in skipped} == {"round_cap_reached"}


def test_manifest_matches_draft(draft_rows, ledger_rows):
    manifest = json.loads((FEED / "feed-manifest.json").read_text("utf-8"))
    assert manifest["candidates"] == len(draft_rows)
    assert manifest["rejected"] == len(ledger_rows)
    assert manifest["layer_counts"]["S0"] == len(draft_rows)
    assert manifest["files"]["draft"]["lines"] == len(draft_rows)
    assert manifest["boundary"]["no_network"] is True
    assert manifest["boundary"]["credentials_in_repo"] is False


def test_reject_ledger_reasons(ledger_rows):
    assert ledger_rows, "拒绝台账需保留边界记录"
    for row in ledger_rows:
        assert row["status"] == "rejected"
        assert row["reject_reason"].strip(), "拒绝必须写明原因"
        assert row["authorization"] in {"public-free", "local-private-pending", "parked-unauthorized"}


def test_collector_is_offline_by_source():
    text = (TOOLS / "feed_s0_collect.py").read_text("utf-8")
    assert "subprocess" in text, "允许读取本地 git，但不得触网"
    network_import = re.compile(
        r"^\s*(?:import|from)\s+(?:requests|urllib|httpx|socket|http|aiohttp|ftplib|smtplib)\b",
        re.MULTILINE,
    )
    assert not network_import.search(text), "采集器不得导入任何网络库"
    assert "socket." not in text.replace("sockets", "")


def test_feed_text_has_no_secret_or_pii():
    for path in [FEED / "README.md", FEED / "candidates.draft.jsonl", FEED / "reject-ledger.jsonl"]:
        text = path.read_text("utf-8")
        assert not SECRET_PAT.search(text), f"{path.name} 含疑似凭据"
        assert not PII_PAT.search(text), f"{path.name} 含疑似 PII"


def test_emit_records_prints_full_payload(collector, capsys, tmp_path):
    # dry-run + emit-records：只输出候选全文，不写主账（供外部存储落账）
    # 用空台账的临时根跑，避免依赖仓内主账已被消费到哪里（否则主账喂满后本测试必然空）
    root = tmp_path / "bare"
    shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns(
        "evolution", ".git", "tests", ".venv", "__pycache__", "*.whl"))
    (root / "evolution").mkdir()
    assert collector.main(["--dry-run", "--emit-records", "--json", "--root", str(root)]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["records"], "emit-records 必须输出新增候选全文"
    for rec in payload["records"]:
        assert rec["candidate_id"] and rec["dedup_key"]
        assert rec["schema"] == collector.CANDIDATE_SCHEMA
        assert rec["status"] == "needs_review"


def test_collect_registry_facts(collector):
    recs = collector.collect_registry(ROOT)
    assert recs, "注册表应产出 S0 事实"
    joined = " ".join(r["statement"] for r in recs)
    assert "27" in joined
    assert "ACTIVE-LOCAL" in joined


def test_collect_git_facts(collector):
    recs = collector.collect_git(ROOT)
    assert recs, "git 应产出 S0 事实"
    assert recs[0]["source_type"] == "local_runtime"
    assert HEX64.match(recs[0]["raw_hash"])
