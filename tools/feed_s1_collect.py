#!/usr/bin/env python3
"""S1 本地档案 / 共享大脑养料采集器（离线、零网络、只追加）。

与 `feed_s0_collect.py` 的分工：
- S0 = 本仓运行证据（测试、审计、git、注册表）；
- S1 = **仓外本地档案**（轮次决策、部署/架构约束、既有工程台账、历史会话卷宗摘要），
  只取可复算的结论与指纹，不复制原文、不采集 PII 与凭据。

口径（对齐 roadmap/evolution-feed-plan-20261225.md 第二节 S1 表）：
- 每条候选必须带来源路径、抓取时间、原文哈希、摘录哈希、置信度与可回放证据；
- 默认 `needs_review`，不自行提升为真值；拒绝只追加；
- 外部/仓外路径不存在时静默跳过（`skipped_sources` 记录原因），不报错、不重试；
- 每轮上限 8 条，去重键 `sha256(source_type|source_ref|statement)`。

落盘：
- `evolution/candidates.s1.jsonl`（只追加、按 candidate_id 去重）
- `evolution/feed-manifest-s1.json`（本层清单，独立于 S0 清单，避免互相覆盖）

用法：
    python3 tools/feed_s1_collect.py --dry-run --json
    python3 tools/feed_s1_collect.py --cap 8 --json
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
EVOLUTION = ROOT / "evolution"
DRAFT = EVOLUTION / "candidates.s1.jsonl"
MANIFEST = EVOLUTION / "feed-manifest-s1.json"
DEDUP = EVOLUTION / "dedup.index.s1.json"

TZ = dt.timezone(dt.timedelta(hours=8))
SCHEMA = "AGENTOS-EVOLUTION-FEED-MANIFEST-S1-V1"
DEFAULT_CAP = 8

# 只允许本地路径；不放宽到网络
ARCHIVE_CANDIDATES = [
    Path("/home/user/Doubao/chats/38453940861465858/trace-engine/progress.json"),
    Path("/home/user/Doubao/chats/38453940861465858/trace-engine/LOCK-TRACESYS-P1-V2-20261116.json"),
    Path("/home/user/ZONGYUAN-ROOT/03_文档资产/知识库/INDEX-MAIN.md"),
]

_PII = re.compile(r"(\b1[3-9]\d{9}\b|[\w.+-]+@[\w-]+\.[\w.]+|\b\d{17}[\dXx]\b)")


def _now() -> str:
    return dt.datetime.now(TZ).isoformat(timespec="seconds")


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _redact(text: str) -> str:
    return _PII.sub("<redacted>", text)


def _cand(
    *,
    source_type: str,
    source_ref: str,
    raw: str,
    statement: str,
    category: str,
    confidence: str,
    evidence: str,
    linked_task: str,
    authorization: str = "local-public",
    rule_check: str = "",
) -> Dict[str, Any]:
    clean = _redact(statement)
    return {
        "candidate_id": "",
        "source_type": source_type,
        "source_ref": source_ref,
        "fetched_at": _now(),
        "raw_hash": _sha(_redact(raw)),
        "excerpt_hash": _sha(clean),
        "category": category,
        "statement": clean,
        "confidence": confidence,
        "evidence": evidence,
        "rule_check": rule_check,
        "authorization": authorization,
        "status": "needs_review",
        "linked_task": linked_task,
        "consumed_by": {"commit": "", "test": "", "audit_event": "", "outcome": ""},
        "reject_reason": "",
        "layer": "S1",
    }


def collect_rounds() -> List[Dict[str, Any]]:
    """轮次状态 → 决策类候选（只取 DONE 且有回执的轮次）。"""
    out: List[Dict[str, Any]] = []
    state_path = ROOT / "roadmap" / "round-state.json"
    if not state_path.exists():
        return out
    raw = state_path.read_text(encoding="utf-8")
    state = json.loads(raw)
    for r in state.get("rounds", []):
        if r.get("status") != "DONE":
            continue
        receipt = r.get("last_receipt") or r.get("receipt") or ""
        exists = bool(receipt) and (ROOT / receipt).exists()
        out.append(_cand(
            source_type="local_repo",
            source_ref="roadmap/round-state.json#%s" % r["id"],
            raw=raw,
            statement="轮次 %s（%s）已收口：%s；回执%s。" % (
                r["id"], r.get("code", "-"), r.get("task", ""),
                receipt if exists else "缺失（需补跑闸门）"),
            category="business_case",
            confidence="high" if exists else "low",
            evidence="roadmap/round-state.json + %s" % (receipt or "无回执"),
            linked_task=r["id"],
        ))
    return out


def collect_doc_constraints() -> List[Dict[str, Any]]:
    """部署/架构文档的强制约束 → 工程实践候选（取小节标题，不复制正文）。"""
    out: List[Dict[str, Any]] = []
    for rel, task in (("docs/LOCAL-DEPLOY-CHECKLIST.md", "AIOS-2"),
                      ("docs/ARCHITECTURE.md", "Wave B")):
        path = ROOT / rel
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        heads = [l.lstrip("# ").strip() for l in text.splitlines()
                 if l.startswith("## ") and l.strip("# ").strip()]
        if not heads:
            continue
        out.append(_cand(
            source_type="local_repo",
            source_ref=rel,
            raw=text,
            statement="%s 强制的 %d 个约束面：%s。" % (rel, len(heads), "、".join(heads[:6])),
            category="engineering_practice",
            confidence="high",
            evidence="%s 小节标题" % rel,
            linked_task=task,
        ))
    return out


def collect_archive() -> List[Dict[str, Any]]:
    """仓外本地卷宗摘要（存在才采；只取指标字段，不取原文）。"""
    out: List[Dict[str, Any]] = []
    for path in ARCHIVE_CANDIDATES:
        if not path.exists():
            continue
        try:
            raw = path.read_text(encoding="utf-8", errors="ignore")[:200_000]
        except OSError:
            continue
        if path.suffix == ".json":
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                continue
            metrics = data.get("metrics_snapshot") or data.get("metrics") or {}
            if not metrics:
                continue
            statement = "%s 指标快照：%s。" % (
                path.name, "、".join("%s=%s" % (k, v) for k, v in list(metrics.items())[:8]))
            category = "business_case"
        else:
            first = next((l.strip() for l in raw.splitlines() if l.strip()), "")
            statement = "%s 索引首行：%s。" % (path.name, first[:80])
            category = "engineering_practice"
        out.append(_cand(
            source_type="local_archive",
            source_ref=str(path),
            raw=raw,
            statement=statement,
            category=category,
            confidence="medium",
            evidence="sha256(raw)=%s" % _sha(_redact(raw))[:16],
            linked_task="TRU-3-LOCAL",
            authorization="local-private-pending",
        ))
    return out


def dedup_key(rec: Dict[str, Any]) -> str:
    return _sha("%s|%s|%s" % (rec["source_type"], rec["source_ref"], rec["statement"]))


def load_index() -> Dict[str, str]:
    if DEDUP.exists():
        try:
            return json.loads(DEDUP.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def next_seq(day: str) -> int:
    if not DRAFT.exists():
        return 1
    n = 0
    for line in DRAFT.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        n += 1
    return n + 1


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="S1 本地档案养料采集（离线）")
    ap.add_argument("--cap", type=int, default=DEFAULT_CAP)
    # 仓外私有档案默认不落仓（本仓为 public），仅在显式开启时采集
    ap.add_argument("--include-archive", action="store_true",
                    help="采集仓外本地私有档案摘要（默认关闭，public 仓不落私有内容）")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    collected = collect_rounds() + collect_doc_constraints()
    if args.include_archive:
        collected += collect_archive()
    index = load_index()
    day = dt.datetime.now(TZ).strftime("%Y%m%d")
    seq = next_seq(day)
    fresh: List[Dict[str, Any]] = []
    dup = 0
    for rec in collected:
        key = dedup_key(rec)
        if key in index:
            dup += 1
            continue
        if len(fresh) >= args.cap:
            break
        rec["candidate_id"] = "EVOL-S1-%s-%03d" % (day, seq)
        seq += 1
        index[key] = rec["candidate_id"]
        fresh.append(rec)

    skipped = [str(p) for p in ARCHIVE_CANDIDATES if not p.exists()]
    archive_deferred = [] if args.include_archive else [str(p) for p in ARCHIVE_CANDIDATES]
    summary = {
        "schema": SCHEMA,
        "generated_at": _now(),
        "layer": "S1",
        "anchor": {"did": "DID-BR-000002", "node": "ZR-NODE-DC2E51C0", "axiom": "Ω₀⊂⊙∞⊂Ω"},
        "boundary": {"no_network": True, "paid_api": False, "credentials_in_repo": False,
                     "pii_redacted": True, "append_only": True},
        "round_cap": args.cap,
        "collected": len(collected),
        "appended": len(fresh),
        "duplicates": dup,
        "skipped_sources": skipped,
        "archive_deferred": archive_deferred,
        "dry_run": args.dry_run,
    }

    if not args.dry_run and fresh:
        EVOLUTION.mkdir(parents=True, exist_ok=True)
        with open(DRAFT, "a", encoding="utf-8") as fh:
            for rec in fresh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        DEDUP.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        MANIFEST.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                            encoding="utf-8")

    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print("S1 collected=%d appended=%d dup=%d skipped=%d%s"
              % (len(collected), len(fresh), dup, len(skipped),
                 " (dry-run)" if args.dry_run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
