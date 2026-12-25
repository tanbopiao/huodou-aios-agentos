"""就地刷新仓库 `manifest.json`（文件清单 + 指纹 + 测试基线 + 养料摘要）。

替代历史 `tools/build_local_repo.py` 的快照复制路径：后者依赖已不存在的旧工作区
目录，仅用于「从工程目录重建整仓」；日常增量提交后刷新清单请用本脚本。

约定：
- 清单不收录 `manifest.json` 自身（避免自引用哈希无法收敛），`self_excluded=true`。
- 跳过 `.git`、`__pycache__`、`.pytest_cache`，以及 `.gitignore` 中声明的实例层
  （`data/`、`build/`、`dist/`、`*.egg-info`、`.venv`）。
- 保留既有 `remote` / `visibility` / `boundary` 口径；不执行任何远端写操作。

用法：
    python3 tools/refresh_manifest.py --json
    python3 tools/refresh_manifest.py --check            # 只校验指纹，漂移则 exit 1
    python3 tools/refresh_manifest.py --with-tests        # 顺带记录 pytest 基线
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "manifest.json"
SCHEMA = "AGENTOS-STANDALONE-REPO-MANIFEST-V1"
SKIP_PARTS = {".git", "__pycache__", ".pytest_cache", "data", "build", "dist", ".venv"}
SKIP_SUFFIX = {".pyc", ".pyo"}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _now_iso() -> str:
    return _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=8))).isoformat(
        timespec="seconds"
    )


def iter_repo_files(root: Path) -> List[Path]:
    out: List[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel_parts = path.relative_to(root).parts
        if SKIP_PARTS.intersection(rel_parts):
            continue
        if path.suffix in SKIP_SUFFIX:
            continue
        if path.name == MANIFEST.name and path.parent == root:
            continue
        out.append(path)
    return out


def build_entries(root: Path) -> List[Dict[str, Any]]:
    entries = []
    for path in iter_repo_files(root):
        rel = path.relative_to(root).as_posix()
        entries.append(
            {"path": rel, "bytes": path.stat().st_size, "sha256": sha256_file(path)}
        )
    return entries


def _feed_summary(root: Path) -> Dict[str, Any]:
    path = root / "evolution" / "feed-manifest.json"
    if not path.exists():
        return {"status": "absent"}
    try:
        data = json.loads(path.read_text("utf-8"))
    except json.JSONDecodeError:
        return {"status": "unreadable"}
    return {
        "status": "present",
        "candidates": data.get("candidates", 0),
        "rejected": data.get("rejected", 0),
        "status_counts": data.get("status_counts", {}),
        "layer_counts": data.get("layer_counts", {}),
        "boundary": data.get("boundary", {}),
    }


def refresh(
    root: Path = ROOT,
    with_tests: bool = False,
    commit: Optional[str] = None,
    write: bool = True,
) -> Dict[str, Any]:
    old: Dict[str, Any] = {}
    if MANIFEST.exists():
        try:
            old = json.loads(MANIFEST.read_text("utf-8"))
        except json.JSONDecodeError:
            old = {}
    entries = build_entries(root)
    payload: Dict[str, Any] = {
        "schema": SCHEMA,
        "generated_at": _now_iso(),
        "anchor": old.get(
            "anchor",
            {
                "did": "DID-BR-000002",
                "node": "ZR-NODE-DC2E51C0",
                "axiom": "Ω₀⊂⊙∞⊂Ω",
                "brand": "火斗云智AIOS",
            },
        ),
        "remote": old.get("remote"),
        "remote_push": old.get("remote_push", False),
        "visibility": old.get("visibility", "local-only"),
        "boundary": old.get(
            "boundary",
            {
                "external_write": False,
                "paid_api": False,
                "new_scheduled_task": False,
                "credentials_in_repo": False,
            },
        ),
        "self_excluded": True,
        "file_count": len(entries),
        "files": entries,
        "evolution_feed": _feed_summary(root),
    }
    if commit:
        payload["repo_head"] = commit
    elif old.get("repo_head"):
        payload["repo_head"] = old["repo_head"]
    if with_tests:
        try:
            proc = subprocess.run(
                ["python3", "-m", "pytest", "-q"],
                cwd=root,
                capture_output=True,
                text=True,
                timeout=300,
            )
            payload["test_command"] = "python3 -m pytest -q"
            payload["test_returncode"] = proc.returncode
            payload["test_tail"] = (proc.stdout + proc.stderr)[-500:]
        except (OSError, subprocess.SubprocessError) as exc:  # pragma: no cover
            payload["test_command"] = "python3 -m pytest -q"
            payload["test_returncode"] = None
            payload["test_tail"] = f"not_run: {type(exc).__name__}"
    if write:
        MANIFEST.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", "utf-8"
        )
    return payload


def check(root: Path = ROOT) -> Dict[str, Any]:
    """校验清单指纹与工作区一致性。"""
    if not MANIFEST.exists():
        return {"ok": False, "reason": "manifest_absent", "drift": []}
    data = json.loads(MANIFEST.read_text("utf-8"))
    listed = {f["path"]: f["sha256"] for f in data.get("files", [])}
    actual = {
        e["path"]: e["sha256"] for e in build_entries(root)
    }
    drift = []
    for path, sha in sorted(actual.items()):
        if path not in listed:
            drift.append({"path": path, "issue": "unlisted"})
        elif listed[path] != sha:
            drift.append({"path": path, "issue": "hash_mismatch"})
    for path in sorted(set(listed) - set(actual)):
        drift.append({"path": path, "issue": "missing"})
    return {
        "ok": not drift,
        "listed": len(listed),
        "actual": len(actual),
        "drift": drift[:40],
        "drift_count": len(drift),
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="就地刷新 manifest.json")
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--with-tests", action="store_true")
    ap.add_argument("--commit", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    if args.check:
        result = check(root)
        print(
            json.dumps(result, ensure_ascii=False, indent=2)
            if args.json
            else f"ok={result['ok']} drift={result.get('drift_count', 0)}"
        )
        return 0 if result["ok"] else 1
    payload = refresh(root, with_tests=args.with_tests, commit=args.commit)
    summary = {
        "ok": True,
        "file_count": payload["file_count"],
        "evolution_feed": payload["evolution_feed"],
        "test_returncode": payload.get("test_returncode"),
    }
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(
            f"files={payload['file_count']} feed={payload['evolution_feed'].get('candidates')} "
            f"test_rc={payload.get('test_returncode')}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
