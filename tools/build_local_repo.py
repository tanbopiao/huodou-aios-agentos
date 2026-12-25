"""Build the local-only AgentOS standalone Git snapshot.

This script copies the verified AgentOS project, roadmap, backlog and receipts
into a local repository. It does not create a remote, push, publish or read
credentials. Run from the repository root:

    python3 tools/build_local_repo.py
    python3 -m pytest -q
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path("/home/user/Doubao/chats/38460135910755330")
PROJ = ROOT / "agentos-project"
REPO = ROOT / "agentos-standalone-repo"
EVOLUTION = ROOT / "进化规划"

COPY_DIRS = [
    "agentos",
    "tests",
    "dataset",
    "docs",
    "deploy",
    "config",
    "examples",
    "registry_seed",
]
COPY_ROOT_FILES = ["conftest.py", "pyproject.toml", "requirements-dev.txt"]
IGNORE = shutil.ignore_patterns("__pycache__", "*.py[cod]", ".pytest_cache", "data")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def main() -> int:
    if not PROJ.exists():
        # 旧工程工作区已不存在：本脚本只作历史重建留档，日常刷新改用 refresh_manifest.py
        print(json.dumps({
            "ok": False,
            "reason": "legacy_workspace_absent",
            "missing": str(PROJ),
            "hint": "python3 tools/refresh_manifest.py --with-tests",
        }, ensure_ascii=False, indent=2))
        return 2
    preserved = {".git", "tools", "README.md", "manifest.json", ".gitignore"}
    if REPO.exists():
        # Preserve .git, tools and hand-written repo metadata on rebuild.
        for child in REPO.iterdir():
            if child.name in preserved:
                continue
            shutil.rmtree(child) if child.is_dir() else child.unlink()
    else:
        REPO.mkdir(parents=True)

    for dirname in COPY_DIRS:
        shutil.copytree(PROJ / dirname, REPO / dirname, ignore=IGNORE)

    for filename in COPY_ROOT_FILES:
        shutil.copy2(PROJ / filename, REPO / filename)

    receipts = REPO / "receipts"
    receipts.mkdir(exist_ok=True)
    for receipt in ROOT.glob("AIOS-AGENTOS-*-RECEIPT-20261224.*"):
        shutil.copy2(receipt, receipts / receipt.name)
    for receipt in ROOT.glob("AIOS-STANDALONE-REPO-RECEIPT-20261224.*"):
        shutil.copy2(receipt, receipts / receipt.name)
    for receipt in [
        PROJ / "RECEIPT-AGENTOS-20261224.md",
        PROJ / "RECEIPT-AGENTOS-20261224.json",
    ]:
        shutil.copy2(receipt, receipts / receipt.name)

    roadmap = REPO / "roadmap"
    roadmap.mkdir(exist_ok=True)
    for pattern in (
        "aios-agentos-packaging-roadmap-20261224.*",
        "aios-backlog-20261224.*",
    ):
        for source in EVOLUTION.glob(pattern):
            shutil.copy2(source, roadmap / source.name)

    whitepaper = REPO / "docs" / "whitepaper"
    whitepaper.mkdir(parents=True, exist_ok=True)
    for wp in ROOT.glob("火斗云智AIOS-AgentOS-技术白皮书-*V1.0.*"):
        shutil.copy2(wp, whitepaper / wp.name)

    # Remove the unused src placeholder created during initial scaffolding.
    src = REPO / "src"
    if src.exists():
        shutil.rmtree(src)

    ignore_file = REPO / ".gitignore"
    ignore_file.write_text(
        "__pycache__/\n*.py[cod]\n.pytest_cache/\ndata/\n*.env\n.venv/\nbuild/\ndist/\n*.egg-info/\n.DS_Store\n",
        encoding="utf-8",
    )

    files: list[dict[str, object]] = []
    skip_parts = {".git", "__pycache__", ".pytest_cache"}
    for path in sorted(REPO.rglob("*")):
        if not path.is_file() or skip_parts.intersection(path.parts):
            continue
        rel = path.relative_to(REPO)
        files.append(
            {
                "path": str(rel),
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
        )

    manifest = {
        "schema": "AGENTOS-STANDALONE-REPO-MANIFEST-V1",
        "generated_at": datetime.now(timezone(timedelta(hours=8))).isoformat(),
        "anchor": {
            "did": "DID-BR-000002",
            "node": "ZR-NODE-DC2E51C0",
            "axiom": "Ω₀⊂⊙∞⊂Ω",
            "brand": "火斗云智AIOS",
        },
        "remote": None,
        "remote_push": False,
        "visibility": "local-only",
        "boundary": {
            "external_write": False,
            "paid_api": False,
            "new_scheduled_task": False,
            "credentials_in_repo": False,
        },
        "file_count": len(files),
        "files": files,
    }
    (REPO / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    test = subprocess.run(
        ["python3", "-m", "pytest", "-q"],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=180,
    )
    manifest["test_command"] = "python3 -m pytest -q"
    manifest["test_returncode"] = test.returncode
    manifest["test_tail"] = (test.stdout + test.stderr)[-500:]
    (REPO / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(json.dumps({
        "repo": str(REPO),
        "files": len(files),
        "test_returncode": test.returncode,
        "test_tail": manifest["test_tail"][-200:],
    }, ensure_ascii=False, indent=2))
    return test.returncode


if __name__ == "__main__":
    raise SystemExit(main())
