#!/usr/bin/env python3
"""AgentOS 轮次跑批器 · 并入既有 3 小时自治循环（不新增定时任务）。

口径：
- 每轮只认领一个轮次（round-state.json 中首个 PENDING/GATES-PASS），不并发。
- 只做「机器可判定」部分：测试 / 拓扑校验 / 健康 / 凭据扫描 / 文档一致性 / 养料采集。
  需要写作的实质内容轮（needs_authoring=true）只跑闸门，状态停在 GATES-PASS，等人工/会话补齐。
- 同日同轮已有回执即跳过（幂等，零写入）。
- 默认不联网、不推远端；--push 才提交推送（邮箱/身份取环境变量，无则用节点常量）。

用法：
  python3 tools/round_runner.py --repo . --dry-run
  python3 tools/round_runner.py --repo .                 # 跑闸门并写回执
  python3 tools/round_runner.py --repo . --round R4 --push
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agentos.core.iteration import RoundIteration

TZ = dt.timezone(dt.timedelta(hours=8))
STATE_REL = "roadmap/round-state.json"
RECEIPT_DIR = "receipts"
CRED_PAT = re.compile(
    r"sk-[A-Za-z0-9]{8,}|BEGIN [A-Z ]*PRIVATE KEY|glpat-[A-Za-z0-9_-]{16,}"
    r'|token["\':= ]{1,4}[A-Za-z0-9_.\-]{16,}|password["\':= ]{1,4}[^\s"\']{8,}'
    r"|zy-hap-[A-Za-z0-9]{16,}|X-Capture-Token[:\"',= ]+[A-Za-z0-9_\-]{12,}"
    r"|DgnMb[A-Za-z0-9]{18,}",
    re.IGNORECASE,
)
DUMMY_MARK = ("abcdefghij", "sk-test", "example", "dummy", "xxxx", "placeholder", "REDACTED")
SKIP_DIRS = {".git", ".venv", "data", "__pycache__", ".pytest_cache", "build", "dist", "wheels"}


def now() -> str:
    return dt.datetime.now(TZ).strftime("%Y-%m-%dT%H:%M:%S+08:00")


def run(cmd, cwd, timeout=600):
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, "TIMEOUT %ss" % timeout


def gate_pytest(repo):
    rc, out = run([sys.executable, "-m", "pytest", "-q"], repo, 900)
    tail = [l for l in out.strip().split("\n") if l.strip()][-1:] or [""]
    return {"name": "pytest", "pass": rc == 0, "rc": rc, "tail": tail[0][:160]}


def gate_cli(repo, sub):
    rc, out = run([sys.executable, "-m", "agentos.cli", sub], repo, 300)
    ok = rc == 0 and '"ok": true' in out
    detail = ""
    for line in out.split("\n"):
        if '"ok"' in line or '"offline"' in line or '"network_access"' in line:
            detail += line.strip() + " "
    return {"name": "cli-" + sub, "pass": ok, "rc": rc, "tail": detail[:200]}


def gate_credscan(repo):
    hits = []
    scanned = 0
    for root, dirs, files in os.walk(repo):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            p = os.path.join(root, f)
            if os.path.getsize(p) > 2_000_000:
                continue
            try:
                text = open(p, encoding="utf-8", errors="ignore").read()
            except OSError:
                continue
            scanned += 1
            for i, line in enumerate(text.split("\n"), 1):
                if CRED_PAT.search(line) and not any(m in line.lower() for m in DUMMY_MARK):
                    hits.append("%s:%d" % (os.path.relpath(p, repo), i))
    return {"name": "cred-scan", "pass": not hits, "scanned": scanned, "hits": hits[:10],
            "tail": "scanned=%d hits=%d" % (scanned, len(hits))}


def gate_doc_consistency(repo):
    """算子数 / 测试命令 / 版本口径在多处一致。"""
    issues = []
    try:
        ops = json.load(open(os.path.join(repo, "registry_seed/operators_27.json"), encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        ops = None
        issues.append("operators_27.json 不可读: %s" % e)
    decl = None
    if ops is not None:
        if isinstance(ops, dict):
            decl = ops.get("count") or (len(ops.get("operators") or ops.get("items") or []) or None)
        elif isinstance(ops, list):
            decl = len(ops)
        if decl != 27:
            issues.append("算子声明数=%s（期望 27）" % decl)
    try:
        man = json.load(open(os.path.join(repo, "manifest.json"), encoding="utf-8"))
        if man.get("test_command") and man.get("test_returncode") not in (0, None):
            issues.append("manifest.test_returncode=%s" % man.get("test_returncode"))
        if man.get("repo_head"):
            # 清单锚定的是「生成时的 HEAD」，天然落后一次提交；只要求它是 HEAD 的祖先
            rc, _ = run(["git", "merge-base", "--is-ancestor", man["repo_head"], "HEAD"], repo, 60)
            if rc != 0:
                issues.append("manifest.repo_head 非当前 HEAD 祖先（清单与代码已分叉，需刷新）")
    except Exception as e:  # noqa: BLE001
        issues.append("manifest.json 不可读: %s" % e)
    if not os.path.exists(os.path.join(repo, "docs/LOCAL-DEPLOY-CHECKLIST.md")):
        issues.append("缺 docs/LOCAL-DEPLOY-CHECKLIST.md")
    return {"name": "doc-consistency", "pass": not issues, "issues": issues,
            "tail": "operators=%s issues=%d" % (decl, len(issues))}


def gate_metadata_consistency(repo):
    """R10：CHANGELOG / 版本号 / 清单指纹 / 轮次回执 四处交叉校验。

    防的是"闸门空转即绿灯"：没有这层校验，R10 只要 pytest 绿就会被判 DONE，
    而版本、清单、回执可以互相矛盾。
    """
    import hashlib

    issues = []

    def read(p):
        return open(os.path.join(repo, p), encoding="utf-8").read()

    # 1) 版本口径：pyproject 与包内 __version__ 必须一致
    m = re.search(r'^version\s*=\s*"([^"]+)"', read("pyproject.toml"), re.MULTILINE)
    ver = m.group(1) if m else None
    m2 = re.search(r'__version__\s*=\s*"([^"]+)"', read("agentos/__init__.py"))
    ver2 = m2.group(1) if m2 else None
    if not ver or ver != ver2:
        issues.append("版本不一致 pyproject=%s init=%s" % (ver, ver2))

    # 2) CHANGELOG 必须存在且包含当前版本段落
    if not os.path.exists(os.path.join(repo, "CHANGELOG.md")):
        issues.append("缺 CHANGELOG.md")
    elif ver and ("## %s" % ver) not in read("CHANGELOG.md"):
        issues.append("CHANGELOG 缺当前版本段：%s" % ver)

    # 3) 清单：文件数与抽样指纹必须与实际一致（清单自身不计入）
    try:
        man = json.load(open(os.path.join(repo, "manifest.json"), encoding="utf-8"))
        # -z：非 ASCII 路径不做转义，避免中文文件名比对失败
        rc, out = run(["git", "ls-files", "-z"], repo, 60)
        tracked = [p for p in out.split("\0") if p.strip() and p.strip() != "manifest.json"]
        entries = {e["path"]: e for e in man.get("files", [])}
        if rc != 0:
            issues.append("git ls-files 失败")
        else:
            # 已跟踪文件必须全部登记在清单里（未跟踪的新文件在提交前不计为漂移）
            unlisted = [p for p in tracked if p not in entries]
            if unlisted:
                issues.append("已跟踪文件未入清单 %d 个（需 refresh_manifest）：%s"
                              % (len(unlisted), ",".join(unlisted[:3])))
            if man.get("file_count") != len(entries):
                issues.append("清单 file_count=%s 与条目数=%d 自相矛盾"
                              % (man.get("file_count"), len(entries)))
        sample = [p for p in ("README.md", "pyproject.toml", "agentos/__init__.py") if p in entries]
        for rel in sample:
            digest = hashlib.sha256(open(os.path.join(repo, rel), "rb").read()).hexdigest()
            if digest != entries[rel].get("sha256"):
                issues.append("指纹漂移 %s（需 refresh_manifest）" % rel)
    except Exception as e:  # noqa: BLE001
        issues.append("manifest 不可读: %s" % e)

    # 4) 回执：round-state 标注 DONE 的轮次必须有 receipt 文件
    try:
        st = json.load(open(os.path.join(repo, STATE_REL), encoding="utf-8"))
        for r in st.get("rounds", []):
            ref = r.get("last_receipt") or r.get("receipt")
            if r.get("status") == "DONE" and ref and not os.path.exists(os.path.join(repo, ref)):
                issues.append("%s 标 DONE 但缺回执 %s" % (r["id"], ref))
    except Exception as e:  # noqa: BLE001
        issues.append("round-state 不可读: %s" % e)

    return {"name": "metadata-consistency", "pass": not issues, "version": ver,
            "issues": issues[:10], "tail": "version=%s issues=%d" % (ver, len(issues))}


def gate_feed(repo, cap=12):
    tool = os.path.join(repo, "tools/feed_s0_collect.py")
    if not os.path.exists(tool):
        return {"name": "feed-s0", "pass": True, "skipped": "采集器缺失", "tail": "SKIP"}
    rc, out = run([sys.executable, tool, "--json", "--cap", str(cap)], repo, 300)
    tail = [l for l in out.strip().split("\n") if l.strip()][-1:]
    return {"name": "feed-s0", "pass": rc == 0, "rc": rc, "tail": (tail[0] if tail else "")[:180]}


def gate_feed_s1(repo):
    """S1 本地档案养料层：采集器可跑、离线、可按上限去重追加。"""
    tool = os.path.join(repo, "tools/feed_s1_collect.py")
    if not os.path.exists(tool):
        return {"name": "feed-s1", "pass": False, "skipped": "采集器缺失", "tail": "FAIL 采集器缺失"}
    src = open(tool, encoding="utf-8").read()
    banned = [m for m in ("import urllib", "import requests", "import socket",
                          "import http.client", "from urllib") if m in src]
    if banned:
        return {"name": "feed-s1", "pass": False, "tail": "FAIL 采集器含网络调用 %s" % banned}
    rc, out = run([sys.executable, tool, "--dry-run", "--json", "--cap", "8"], repo, 300)
    line = out.strip().split("\n")[-1] if out.strip() else ""
    ok = False
    if rc == 0 and line.startswith("{"):
        try:
            d = json.loads(line)
            ok = (d.get("layer") == "S1" and d.get("boundary", {}).get("no_network") is True
                  and (d.get("appended", 0) + d.get("duplicates", 0)) > 0)
        except json.JSONDecodeError:
            ok = False
    return {"name": "feed-s1", "pass": ok, "rc": rc,
            "tail": ("PASS " if ok else "FAIL ") + line[:140]}


def run_git_push(repo):
    """推送 main。令牌经临时凭据助手注入，不进 remote URL、不进日志，用完即删。"""
    tok_file = os.environ.get("ATOMGIT_TOKEN_FILE") or os.path.expanduser(
        "~/.kernel/atomgit.huodou-aios.token")
    if not os.path.exists(tok_file):
        return 1, "令牌文件缺失 %s（跳过推送）" % tok_file
    raw = open(tok_file, encoding="utf-8").read()
    token = ""
    for line in raw.split("\n"):
        if line.strip().startswith("ATOMGIT_TOKEN="):
            token = line.split("=", 1)[1].strip()
            break
    token = token or raw.strip().split("\n")[0].strip()
    if not token:
        return 1, "凭据件为空"
    helper = os.path.join(tempfile.mkdtemp(prefix="ao-push-"), "cred.sh")
    with open(helper, "w", encoding="utf-8") as fh:
        fh.write("#!/bin/sh\ntest \"$1\" = get || exit 0\necho username=oauth2\n"
                 "echo password=%s\n" % token)
    os.chmod(helper, 0o700)
    try:
        p = subprocess.run(
            ["git", "-c", "credential.helper=", "-c", "credential.helper=!%s" % helper,
             "push", "origin", "HEAD:main"],
            cwd=repo, capture_output=True, text=True, timeout=300)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, "TIMEOUT push"
    finally:
        try:
            shutil.rmtree(os.path.dirname(helper), ignore_errors=True)
        except OSError:
            pass


def gate_wheel_smoke(repo):
    """R5：本地 wheel 构建 + 干净 venv 安装 + CLI 冒烟（全程离线优先）。"""
    import glob
    tmp = tempfile.mkdtemp(prefix="ao-wheel-")
    dist = os.path.join(tmp, "dist")
    os.makedirs(dist, exist_ok=True)
    rc, out = run([sys.executable, "-m", "pip", "wheel", ".", "--no-deps", "-w", dist], repo, 600)
    wheels = glob.glob(os.path.join(dist, "*.whl"))
    if rc != 0 or not wheels:
        return {"name": "wheel-build", "pass": False, "rc": rc,
                "tail": ("build 失败: " + out.strip().split(chr(10))[-1][:120])}
    venv_dir = os.path.join(tmp, "venv")
    rc, out = run([sys.executable, "-m", "venv", "--system-site-packages", venv_dir], repo, 300)
    if rc != 0:
        return {"name": "wheel-venv", "pass": False, "rc": rc, "tail": "venv 创建失败"}
    py = os.path.join(venv_dir, "bin", "python")
    rc, out = run([py, "-m", "pip", "install", "--no-index", "--no-deps", wheels[0]], repo, 600)
    if rc != 0:
        return {"name": "wheel-install", "pass": False, "rc": rc,
                "tail": "离线安装失败: " + out.strip().split(chr(10))[-1][:120]}
    rc, out = run([py, "-m", "agentos.cli", "health"], repo, 300)
    ok = rc == 0 and '"ok": true' in out and '"offline": true' in out
    shutil.rmtree(tmp, ignore_errors=True)
    return {"name": "wheel-smoke", "pass": ok, "rc": rc,
            "tail": "wheel=%s cli-health=%s" % (os.path.basename(wheels[0]), "OK" if ok else "FAIL")}


def load_state(repo):
    return json.load(open(os.path.join(repo, STATE_REL), encoding="utf-8"))


def save_state(repo, state):
    state["generated_at"] = now()
    with open(os.path.join(repo, STATE_REL), "w", encoding="utf-8") as fh:
        json.dump(state, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def pick_round(state, want=None):
    rounds = state["rounds"]
    if want:
        for r in rounds:
            if r["id"] == want:
                return r
        raise SystemExit("未找到轮次 %s" % want)
    selection = RoundIteration(state).select()
    if selection.selected is None:
        return None
    selected_id = selection.selected.round_id
    for r in rounds:
        if r["id"] == selected_id:
            return r
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--round", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--push", action="store_true")
    ap.add_argument("--with-feed", action="store_true",
                    help="顺带跑 S0 养料主账采集（默认关：运行期累积走 scripts/agentos_feed_round.py）")
    ap.add_argument("--cap", type=int, default=12)
    a = ap.parse_args()

    repo = os.path.abspath(a.repo)
    state = load_state(repo)
    rnd = pick_round(state, a.round)
    if rnd is None:
        print("AO=SKIP 全部轮次已收口（无 PENDING）")
        return 0

    attempts = 0
    today = dt.datetime.now(TZ).strftime("%Y%m%d")
    receipt_name = "AIOS-ROUND-%s-%s.json" % (rnd["id"], today)
    receipt_path = os.path.join(RECEIPT_DIR, receipt_name)
    if os.path.exists(os.path.join(repo, receipt_path)):
        prev = {}
        try:
            prev = json.load(open(os.path.join(repo, receipt_path), encoding="utf-8"))
        except Exception:  # noqa: BLE001
            prev = {}
        prev_status = prev.get("status_after")
        attempts = int(prev.get("attempts") or 1)
        # BLOCKED 可有限重claim（同一日内最多 2 次），其余状态一律幂等跳过，绝不重试风暴
        if prev_status != "BLOCKED" or attempts >= 2:
            print("AO=SKIP %s 今日回执已存在（%s status=%s attempts=%d）"
                  % (rnd["id"], receipt_name, prev_status, attempts))
            return 0
        print("AO=RETRY %s 上次 BLOCKED（attempts=%d），本次为第 %d 次重claim"
              % (rnd["id"], attempts, attempts + 1))

    gates = [gate_pytest(repo), gate_cli(repo, "validate"), gate_cli(repo, "health"),
             gate_doc_consistency(repo), gate_credscan(repo)]
    if rnd.get("gate") == "wheel-smoke":
        gates.append(gate_wheel_smoke(repo))
    if rnd.get("gate") == "metadata-consistency":
        gates.append(gate_metadata_consistency(repo))
    if rnd.get("gate") == "feed-s1":
        gates.append(gate_feed_s1(repo))
    if a.with_feed:
        gates.append(gate_feed(repo, a.cap))
    all_pass = all(g.get("pass") for g in gates)

    summary = " ".join("%s=%s" % (g["name"], "PASS" if g.get("pass") else "FAIL") for g in gates)
    print("AO ROUND=%s %s" % (rnd["id"], summary))

    if a.dry_run:
        print("AO=DRY-RUN 未写回执、未改状态")
        return 0 if all_pass else 1

    if all_pass and not rnd.get("needs_authoring"):
        status = "DONE"          # 闸门类轮次：全绿即收口
    elif all_pass:
        status = "GATES-PASS"    # 需实质内容的轮次：闸门过、等内容补齐
    else:
        status = "BLOCKED"
    rnd["last_run"] = now()
    rnd["last_receipt"] = receipt_path
    rnd["status"] = status if rnd["status"] != "DONE" else rnd["status"]

    receipt = {
        "schema": "AGENTOS-ROUND-RECEIPT-V1",
        "anchor": state["anchor"],
        "round": {"id": rnd["id"], "code": rnd.get("code"), "task": rnd.get("task")},
        "run_at": now(),
        "scheduler": state["scheduler"],
        "gates": [{k: v for k, v in g.items() if k != "tail"} | {"tail": g.get("tail", "")} for g in gates],
        "all_pass": all_pass,
        "status_after": rnd["status"],
        "attempts": attempts + 1,
        "boundary": state["boundary"],
        "notes": "闸门类轮次自动判定；needs_authoring 轮次需实质内容补齐后才置 DONE。",
    }
    os.makedirs(os.path.join(repo, RECEIPT_DIR), exist_ok=True)
    with open(os.path.join(repo, receipt_path), "w", encoding="utf-8") as fh:
        json.dump(receipt, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    save_state(repo, state)
    print("AO=WROTE %s status=%s" % (receipt_path, rnd["status"]))

    if a.push:
        rc, _ = run(["git", "add", "-A"], repo, 120)
        rc, out = run(["git", "-c", "user.name=ZR-NODE-DC2E51C0",
                       "-c", "user.email=zr@zongyuan.local",
                       "commit", "-m", "chore(AO): %s 轮次闸门回执 %s"
                       % (rnd["id"], rnd["status"])], repo, 180)
        if rc == 0:
            rc2, out2 = run_git_push(repo)
            print("AO=PUSH", "OK" if rc2 == 0 else "FAIL " + out2.strip()[:160])
        else:
            print("AO=COMMIT 无可提交或失败:", out.strip()[:120])
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
