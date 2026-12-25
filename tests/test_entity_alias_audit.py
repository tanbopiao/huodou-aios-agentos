"""R8（C3）本地实体 / 别名 / 冲突巡检测试。

全部使用虚构巡检数据（[SYNTHETIC-FICTIONAL]），验证：
1. 别名撞车检出（同一别名映射多个实体 id）；
2. 属性冲突检出（同一实体 id 重复出现且属性取值不一致）；
3. 干净输入零冲突、退出码 0；
4. 输出确定性（两次运行结果逐字节一致）。
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TOOL_PATH = PROJECT_ROOT / "tools" / "entity_alias_audit.py"

_spec = importlib.util.spec_from_file_location("entity_alias_audit", TOOL_PATH)
entity_alias_audit = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(entity_alias_audit)


def _run_cli(payload: dict, tmp_path: Path, out: bool = False):
    input_path = tmp_path / "entities.json"
    input_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    cmd = [sys.executable, str(TOOL_PATH), str(input_path)]
    if out:
        report_path = tmp_path / "report.json"
        cmd += ["--out", str(report_path)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if out:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    else:
        report = json.loads(proc.stdout)
    return proc.returncode, report


def test_alias_collision_detected(tmp_path) -> None:
    payload = {
        "entities": [
            {"id": "E1", "name": "样例甲", "aliases": ["共享别名"], "attributes": {}},
            {"id": "E2", "name": "样例乙", "aliases": ["共享别名"], "attributes": {}},
        ]
    }
    code, report = _run_cli(payload, tmp_path)
    assert code == 1
    collisions = [c for c in report["conflicts"] if c["type"] == "alias_collision"]
    assert len(collisions) == 1
    assert collisions[0]["label"] == "共享别名"
    assert collisions[0]["entity_ids"] == ["E1", "E2"]


def test_attribute_conflict_detected(tmp_path) -> None:
    payload = {
        "entities": [
            {"id": "E1", "name": "样例甲", "aliases": [], "attributes": {"tier": "A"}},
            {"id": "E1", "name": "样例甲", "aliases": [], "attributes": {"tier": "B"}},
        ]
    }
    code, report = _run_cli(payload, tmp_path)
    assert code == 1
    conflicts = [c for c in report["conflicts"] if c["type"] == "attribute_conflict"]
    assert len(conflicts) == 1
    assert conflicts[0]["entity_id"] == "E1"
    assert conflicts[0]["attribute"] == "tier"
    assert conflicts[0]["values"] == ["A", "B"]


def test_clean_input_has_zero_conflicts_and_exit_zero(tmp_path) -> None:
    payload = {
        "entities": [
            {"id": "E1", "name": "样例甲", "aliases": ["甲"], "attributes": {"tier": "A"}},
            {"id": "E2", "name": "样例乙", "aliases": ["乙"], "attributes": {"tier": "B"}},
        ]
    }
    code, report = _run_cli(payload, tmp_path)
    assert code == 0
    assert report["conflict_count"] == 0
    assert report["entity_count"] == 2
    # 实体名与别名都进入映射
    assert report["alias_map"] == {
        "样例甲": ["E1"],
        "甲": ["E1"],
        "样例乙": ["E2"],
        "乙": ["E2"],
    }


def test_output_is_deterministic_across_runs(tmp_path) -> None:
    payload = {
        "entities": [
            {"id": "E2", "name": "样例乙", "aliases": ["共享别名"], "attributes": {"tier": "B"}},
            {"id": "E1", "name": "样例甲", "aliases": ["共享别名"], "attributes": {"tier": "A"}},
            {"id": "E1", "name": "样例甲", "aliases": [], "attributes": {"tier": "A", "zone": "北"}},
        ]
    }
    code1, report1 = _run_cli(payload, tmp_path / "run1" if False else tmp_path)
    code2, report2 = _run_cli(payload, tmp_path)
    assert code1 == code2 == 1
    assert report1 == report2
    # --out 与 stdout 两种输出通道结果一致
    code3, report3 = _run_cli(payload, tmp_path, out=True)
    assert code3 == 1
    assert report3 == report1
