"""审计链完整性回归（R0 热修 2026-12-25）。

锁住三件事实：
1. 坏行不得让整条审计链不可读——``read_all`` 容错并登记行号，CLI 不因历史碎片崩溃。
2. 严格模式（``tolerate=False``）必须抛出，供修复工具判定链路是否需要隔离。
3. 多进程并发追加不得写出坏行——写侧靠 ``flock`` + 单次 write + fsync 保证整行原子。
"""

import json
import multiprocessing as mp
from pathlib import Path

import pytest

from agentos.core.audit import AuditLog


def _worker(path: str, worker_id: int, count: int) -> None:
    log = AuditLog(Path(path))
    for i in range(count):
        log.append(
            subject=f"w{worker_id}",
            action="concurrent_append",
            obj=f"event-{i}",
            result="ok",
            evidence={"worker": worker_id, "seq": i},
        )


def test_corrupted_lines_are_tolerated_and_counted(tmp_path):
    log = AuditLog(tmp_path / "events.jsonl")
    log.append("s", "a", "o", "ok")
    with open(log.path, "a", encoding="utf-8") as fh:
        fh.write('{"timestamp": "2026-12-25T13:04:19+08:00", "subject": "pipeline"\n')  # 半行
        fh.write("]{not json}\n")
    log.append("s2", "a2", "o2", "ok")

    events = log.read_all()
    assert len(events) == 2, "容错读取应只保留完整事件"
    assert events[0]["subject"] == "s" and events[-1]["subject"] == "s2"
    assert [ln for ln, _ in log.corrupted_lines] == [2, 3]

    payload = log.export()
    assert payload["event_count"] == 2
    assert payload["integrity"]["corrupted_lines"] == 2
    assert payload["integrity"]["corrupted_at"] == [2, 3]
    assert payload["integrity"]["raw_file_preserved"] is True


def test_strict_mode_raises_on_corruption(tmp_path):
    log = AuditLog(tmp_path / "events.jsonl")
    log.path.write_text("not-json\n", encoding="utf-8")
    with pytest.raises(Exception):
        log.read_all(tolerate=False)


def test_concurrent_appends_stay_line_valid(tmp_path):
    path = tmp_path / "events.jsonl"
    workers, per_worker = 4, 25
    procs = [
        mp.Process(target=_worker, args=(str(path), w, per_worker))
        for w in range(workers)
    ]
    for p in procs:
        p.start()
    for p in procs:
        p.join()
        assert p.exitcode == 0

    log = AuditLog(path)
    events = log.read_all()
    assert len(events) == workers * per_worker
    assert log.corrupted_lines == []
    for ev in events:
        assert json.loads(json.dumps(ev))["action"] == "concurrent_append"
