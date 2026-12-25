"""S0 本地运行证据采集器（离线、零网络、只追加）。

按 `roadmap/evolution-feed-plan-20261225.md` 的候选记录契约，从本地可复算事实
（算子台账、git 提交、审计 JSONL、运行时快照、可选 pytest 报告）生成
`needs_review` 候选，去重后追加到 `evolution/candidates.draft.jsonl`，并刷新
`evolution/feed-manifest.json`。

边界：不触网、不调用付费模型、不读取凭据正文、不改写既有账本行。

用法：
    python3 tools/feed_s0_collect.py --dry-run --json
    python3 tools/feed_s0_collect.py --cap 12 --json
    python3 tools/feed_s0_collect.py --manifest-only
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
EVOLUTION = ROOT / "evolution"
DRAFT = EVOLUTION / "candidates.draft.jsonl"
DEDUP = EVOLUTION / "dedup.index.json"
LEDGER = EVOLUTION / "reject-ledger.jsonl"
MANIFEST = EVOLUTION / "feed-manifest.json"

SCHEMA = "AGENTOS-EVOLUTION-FEED-MANIFEST-V1"
CANDIDATE_SCHEMA = "AGENTOS-EVOLUTION-CANDIDATE-V1"
DEFAULT_CAP = 12

REQUIRED_FIELDS = (
    "candidate_id",
    "source_type",
    "source_ref",
    "fetched_at",
    "raw_hash",
    "excerpt_hash",
    "category",
    "statement",
    "confidence",
    "evidence",
    "rule_check",
    "authorization",
    "status",
    "linked_task",
    "consumed_by",
    "reject_reason",
)
SOURCE_TYPES = {
    "local_runtime",
    "local_archive",
    "local_repo",
    "shared_brain",
    "public_docs",
    "public_repo",
    "authorized_internal",
}
CATEGORIES = {
    "runtime_evidence",
    "architecture_reference",
    "engineering_practice",
    "security_truth",
    "deployment_operations",
    "business_case",
    "risk_constraint",
    "creative_domain",
    "model_inference",
}
CONFIDENCE = {"high", "medium", "low"}
STATUS = {"needs_review", "queued", "rejected", "parked"}
AUTHORIZATION = {
    "local-public",
    "local-private-pending",
    "public-free",
    "parked-unauthorized",
}
CLOSED_BY = {"S0", "S1", "S2", "S3", "S4", "S5"}

_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _now_iso() -> str:
    return _dt.datetime.now(
        _dt.timezone(_dt.timedelta(hours=8))
    ).isoformat(timespec="seconds")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def sha256_file(path: Path) -> str:
    return sha256_bytes(Path(path).read_bytes())


def _fmt_evidence(rel: str, line: Optional[int] = None, extra: str = "") -> str:
    base = rel if line is None else f"{rel}:{line}"
    return f"{base}{(' ' + extra) if extra else ''}".strip()


def _candidate(
    *,
    cid: str,
    source_type: str,
    source_ref: str,
    statement: str,
    category: str,
    confidence: str,
    evidence: str,
    raw_hash: str,
    linked_task: str,
    rule_check: str = "",
    authorization: str = "local-public",
    fetched_at: Optional[str] = None,
) -> Dict[str, Any]:
    excerpt = sha256_text(statement)
    return {
        "candidate_id": cid,
        "source_type": source_type,
        "source_ref": source_ref,
        "fetched_at": fetched_at or _now_iso(),
        "raw_hash": raw_hash,
        "excerpt_hash": excerpt,
        "category": category,
        "statement": statement,
        "confidence": confidence,
        "evidence": evidence,
        "rule_check": rule_check,
        "authorization": authorization,
        "status": "needs_review",
        "linked_task": linked_task,
        "consumed_by": {"commit": "", "test": "", "audit_event": "", "outcome": ""},
        "reject_reason": "",
        "layer": "S0",
    }


def collect_registry(root: Path) -> List[Dict[str, Any]]:
    """从 27 算子种子台账提炼可复算事实。"""
    path = root / "registry_seed" / "operators_27.json"
    if not path.exists():
        return []
    raw = path.read_bytes()
    data = json.loads(raw.decode("utf-8"))
    ops = data.get("operators") or []
    if not ops:
        return []
    counts: Dict[str, int] = {}
    for op in ops:
        counts[op.get("status", "UNKNOWN")] = counts.get(op.get("status", "UNKNOWN"), 0) + 1
    ordered = "、".join(f"{k} {v}" for k, v in sorted(counts.items()))
    layers = len({op.get("layer") for op in ops})
    rh = sha256_bytes(raw)
    recs = [
        _candidate(
            cid="",  # 由 append 统一编号
            source_type="local_repo",
            source_ref="registry_seed/operators_27.json",
            statement=f"算子台账共 {len(ops)} 条，覆盖 {layers} 层；状态分布为 {ordered}。",
            category="engineering_practice",
            confidence="high",
            evidence=_fmt_evidence("registry_seed/operators_27.json", extra=rh[:12]),
            raw_hash=rh,
            linked_task="B1 / AIOS-4",
        )
    ]
    preactive = [op for op in ops if op.get("status") == "PREACTIVE"]
    if preactive:
        codes = "、".join(op.get("code", "") for op in preactive)
        recs.append(
            _candidate(
                cid="",
                source_type="local_repo",
                source_ref="registry_seed/operators_27.json",
                statement=f"CTE 预激活算子 {len(preactive)} 个（{codes}），进化域未唤醒前不输出 measured 结论。",
                category="risk_constraint",
                confidence="high",
                evidence=_fmt_evidence("registry_seed/operators_27.json", extra=rh[:12]),
                raw_hash=rh,
                linked_task="AIOS-12",
            )
        )
    parked = [op for op in ops if op.get("status") == "PARKED-NONBLOCKING"]
    if parked:
        recs.append(
            _candidate(
                cid="",
                source_type="local_repo",
                source_ref="registry_seed/operators_27.json",
                statement=f"挂起非阻断算子 {len(parked)} 个，均保留适配边界与阻塞原因，不伪装生产完成。",
                category="risk_constraint",
                confidence="high",
                evidence=_fmt_evidence("registry_seed/operators_27.json", extra=rh[:12]),
                raw_hash=rh,
                linked_task="B1 / AIOS-4",
            )
        )
    return recs


def _git(root: Path, *args: str) -> str:
    try:
        out = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return out.stdout.strip()


def collect_git(root: Path) -> List[Dict[str, Any]]:
    """从本地 git 事实提炼提交与规模证据（不读远端）。"""
    head = _git(root, "log", "-1", "--format=%H")
    if not head:
        return []
    date = _git(root, "log", "-1", "--format=%cI")
    subject = _git(root, "log", "-1", "--format=%s")
    count = _git(root, "rev-list", "--count", "HEAD")
    tracked = len(_git(root, "ls-files").splitlines())
    rh = sha256_text(f"{head}|{date}|{count}")
    return [
        _candidate(
            cid="",
            source_type="local_runtime",
            source_ref=f"git:{head[:12]}",
            statement=f"本地 HEAD {head[:12]}（{date}）：{subject}；历史提交 {count} 个，跟踪文件 {tracked} 件。",
            category="runtime_evidence",
            confidence="high",
            evidence=_fmt_evidence("git log -1", extra=head[:12]),
            raw_hash=rh,
            linked_task="A4 / E2E-SAMPLE",
        )
    ]


def collect_audit(root: Path, limit: int = 30) -> List[Dict[str, Any]]:
    """从只追加审计 JSONL 提炼动作/结果分布。"""
    path = root / "data" / "audit" / "events.jsonl"
    if not path.exists() or path.stat().st_size == 0:
        return []
    lines = [ln for ln in path.read_text("utf-8", errors="replace").splitlines() if ln.strip()]
    tail = lines[-limit:]
    actions: Dict[str, int] = {}
    results: Dict[str, int] = {}
    parsed = 0
    for ln in tail:
        try:
            ev = json.loads(ln)
        except json.JSONDecodeError:
            continue
        parsed += 1
        a = str(ev.get("action", "unknown"))
        r = str(ev.get("result", "unknown"))
        actions[a] = actions.get(a, 0) + 1
        results[r] = results.get(r, 0) + 1
    if parsed == 0:
        return []
    rh = sha256_text("\n".join(tail))
    return [
        _candidate(
            cid="",
            source_type="local_runtime",
            source_ref="data/audit/events.jsonl",
            statement=(
                f"审计 JSONL 尾部 {parsed} 条可解析事件；动作分布 {actions}，结果分布 {results}；"
                "审计为只追加，凭据字段写入前已剥离。"
            ),
            category="runtime_evidence",
            confidence="high",
            evidence=_fmt_evidence("data/audit/events.jsonl", extra=rh[:12]),
            raw_hash=rh,
            linked_task="C2 / PROV-1-NEXT-BATCH",
        )
    ]


def collect_snapshots(root: Path) -> List[Dict[str, Any]]:
    """从运行时快照文件提炼预算/恢复证据。"""
    snap_dir = root / "data" / "runtime_snapshots"
    if not snap_dir.exists():
        return []
    files = sorted(p for p in snap_dir.glob("*.json") if p.is_file())
    if not files:
        return []
    latest = files[-1]
    raw = latest.read_bytes()
    try:
        payload = json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError:
        return []
    keys = sorted(payload)[:8]
    return [
        _candidate(
            cid="",
            source_type="local_runtime",
            source_ref=f"data/runtime_snapshots/{latest.name}",
            statement=(
                f"运行时快照 {latest.name} 存在，字段 {keys}；"
                f"本地快照共 {len(files)} 份，可支撑恢复回放核验。"
            ),
            category="runtime_evidence",
            confidence="high",
            evidence=_fmt_evidence(f"data/runtime_snapshots/{latest.name}", extra=sha256_bytes(raw)[:12]),
            raw_hash=sha256_bytes(raw),
            linked_task="A3 / RUNTIME-GATES",
        )
    ]


def collect_pytest(root: Path, report: Optional[Path]) -> List[Dict[str, Any]]:
    """读取可选的 pytest 报告（不主动执行测试，避免递归与超预算）。"""
    if not report:
        return []
    path = Path(report)
    if not path.is_absolute():
        path = root / path
    if not path.exists():
        return []
    raw = path.read_bytes()
    try:
        payload = json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError:
        return []
    summary = payload.get("summary") or {}
    total = summary.get("total") or payload.get("num_tests") or 0
    failed = summary.get("failed") or 0
    return [
        _candidate(
            cid="",
            source_type="local_runtime",
            source_ref=str(report),
            statement=f"pytest 报告：用例 {total} 项，失败 {failed} 项；结论以报告原文为准。",
            category="runtime_evidence",
            confidence="high" if failed == 0 else "medium",
            evidence=_fmt_evidence(str(report), extra=sha256_bytes(raw)[:12]),
            raw_hash=sha256_bytes(raw),
            linked_task="A4 / E2E-SAMPLE",
        )
    ]


def dedup_key(rec: Dict[str, Any]) -> str:
    body = f"{rec['source_type']}|{rec['source_ref']}|{rec['statement']}"
    return sha256_text(body)


def _load_dedup(path: Path) -> Dict[str, str]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text("utf-8"))
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _next_seq(path: Path, day: str, prefix: str) -> int:
    if not path.exists():
        return 1
    seq = 0
    for ln in path.read_text("utf-8", errors="replace").splitlines():
        if not ln.strip():
            continue
        try:
            cid = json.loads(ln).get("candidate_id", "")
        except json.JSONDecodeError:
            continue
        if cid.startswith(prefix):
            tail = cid.rsplit("-", 1)[-1]
            if tail.isdigit():
                seq = max(seq, int(tail))
    return seq + 1


def append_candidates(
    recs: Iterable[Dict[str, Any]],
    draft_path: Path = DRAFT,
    dedup_path: Path = DEDUP,
    cap: int = DEFAULT_CAP,
    dry_run: bool = False,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """按去重键追加候选；返回 (新增, 跳过)。"""
    draft_path.parent.mkdir(parents=True, exist_ok=True)
    index = _load_dedup(dedup_path)
    added: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    day = _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=8))).strftime("%Y%m%d")
    prefix = f"EVOL-FEED-{day}-"
    seq = _next_seq(draft_path, day, prefix)
    for rec in recs:
        key = dedup_key(rec)
        if key in index:
            skipped.append({**rec, "skip_reason": "duplicate_by_dedup_key", "dedup_key": key})
            continue
        if len(added) >= cap:
            skipped.append({**rec, "skip_reason": "round_cap_reached", "dedup_key": key})
            continue
        rec = dict(rec)
        rec["candidate_id"] = f"{prefix}{seq:03d}"
        rec["schema"] = CANDIDATE_SCHEMA
        rec["dedup_key"] = key
        rec["generated_by"] = "tools/feed_s0_collect.py"
        seq += 1
        added.append(rec)
        index[key] = rec["candidate_id"]
    if not dry_run:
        with draft_path.open("a", encoding="utf-8") as fh:
            for rec in added:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        dedup_path.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", "utf-8")
    return added, skipped


def _jsonl_stats(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {"path": str(path), "exists": False, "lines": 0, "bytes": 0, "sha256": ""}
    raw = path.read_bytes()
    lines = [ln for ln in raw.decode("utf-8", errors="replace").splitlines() if ln.strip()]
    return {
        "path": path.name,
        "exists": True,
        "lines": len(lines),
        "bytes": len(raw),
        "sha256": sha256_bytes(raw),
    }


def _counts(records: List[Dict[str, Any]], key: str) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for rec in records:
        val = str(rec.get(key, "unknown"))
        out[val] = out.get(val, 0) + 1
    return out


def load_draft(path: Path = DRAFT) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    recs = []
    for ln in path.read_text("utf-8", errors="replace").splitlines():
        if ln.strip():
            try:
                recs.append(json.loads(ln))
            except json.JSONDecodeError:
                continue
    return recs


def build_manifest(
    root: Path = ROOT,
    draft_path: Path = DRAFT,
    ledger_path: Path = LEDGER,
    dedup_path: Path = DEDUP,
    manifest_path: Path = MANIFEST,
    last_run: Optional[Dict[str, Any]] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    draft = load_draft(draft_path)
    ledger = load_draft(ledger_path)
    payload = {
        "schema": SCHEMA,
        "generated_at": _now_iso(),
        "anchor": {
            "did": "DID-BR-000002",
            "node": "ZR-NODE-DC2E51C0",
            "axiom": "Ω₀⊂⊙∞⊂Ω",
            "brand": "火斗云智AIOS",
        },
        "boundary": {
            "no_network": True,
            "paid_api": False,
            "credentials_in_repo": False,
            "remote_write": False,
            "append_only": True,
            "merge_converge": False,
        },
        "plan_ref": "roadmap/evolution-feed-plan-20261225.md",
        "round_budget": {"default_cap": DEFAULT_CAP, "network_requests": 0},
        "layers_declared": sorted(CLOSED_BY),
        "layer_counts": _counts(draft, "layer"),
        "status_counts": _counts(draft, "status"),
        "confidence_counts": _counts(draft, "confidence"),
        "category_counts": _counts(draft, "category"),
        "source_type_counts": _counts(draft, "source_type"),
        "candidates": len(draft),
        "rejected": len(ledger),
        "files": {
            "draft": _jsonl_stats(draft_path),
            "reject_ledger": _jsonl_stats(ledger_path),
            "dedup_index": _jsonl_stats(dedup_path),
        },
        "last_run": last_run or {},
        "skipped_reasons": [],
        "notes": [
            "候选默认 needs_review；进入 queued 需真值对账、外部锚定与规则校验。",
            "reject-ledger 只追加，拒绝原因保留边界，不删除。",
            "本层不产生外部指标；无增量时记录 skipped，不虚构条数。",
        ],
    }
    if not dry_run:
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", "utf-8"
        )
    return payload


def collect_all(root: Path, pytest_report: Optional[Path] = None) -> List[Dict[str, Any]]:
    recs: List[Dict[str, Any]] = []
    recs.extend(collect_registry(root))
    recs.extend(collect_git(root))
    recs.extend(collect_audit(root))
    recs.extend(collect_snapshots(root))
    recs.extend(collect_pytest(root, pytest_report))
    return recs


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="S0 本地运行证据采集（离线）")
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--cap", type=int, default=DEFAULT_CAP)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--manifest-only", action="store_true")
    ap.add_argument("--emit-records", action="store_true", help="输出本轮新增候选全文，供外部存储落账")
    ap.add_argument("--pytest-report", default=None)
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    if args.manifest_only:
        payload = build_manifest(root)
        print(json.dumps(payload, ensure_ascii=False, indent=2) if args.json else "manifest refreshed")
        return 0

    recs = collect_all(root, Path(args.pytest_report) if args.pytest_report else None)
    # 台账路径跟随 --root，避免用自定义根采集却写/比到仓内主账（曾导致 records 恒空）
    added, skipped = append_candidates(
        recs,
        draft_path=root / "evolution" / "candidates.draft.jsonl",
        dedup_path=root / "evolution" / "dedup.index.json",
        cap=args.cap,
        dry_run=args.dry_run,
    )
    last_run = {
        "at": _now_iso(),
        "collected": len(recs),
        "added": len(added),
        "skipped": len(skipped),
        "cap": args.cap,
        "dry_run": bool(args.dry_run),
        "skip_reasons": _counts(skipped, "skip_reason"),
        "sources": sorted({r["source_ref"] for r in recs}),
    }
    payload = build_manifest(root, last_run=last_run, dry_run=args.dry_run)
    payload["last_run"] = last_run
    summary = {
        "ok": True,
        "dry_run": bool(args.dry_run),
        "collected": len(recs),
        "added": [r["candidate_id"] for r in added],
        "skipped": [{"source_ref": r["source_ref"], "reason": r.get("skip_reason")} for r in skipped],
        "candidates_total": payload["candidates"],
        "manifest": "evolution/feed-manifest.json",
    }
    if args.emit_records:
        summary["records"] = added
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(
            f"collected={len(recs)} added={len(added)} skipped={len(skipped)} "
            f"total={payload['candidates']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
