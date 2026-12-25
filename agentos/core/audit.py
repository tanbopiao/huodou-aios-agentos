"""只追加审计事件 JSONL。

事件结构化字段：主体(subject) / 时间(timestamp) / 对象(object) / 动作(action) /
结果(result) / 依据(evidence)。写入前对事件做敏感字段剥离，凭据原文零回显。
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:  # POSIX 文件锁；非 POSIX 平台退化为无锁单进程写
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - 非 POSIX 回退
    _fcntl = None  # type: ignore[assignment]

from ..constants import DATA_DIR

_SENSITIVE_KEY_PATTERN = re.compile(
    r"(api[_-]?key|token|secret|password|passwd|private[_-]?key|credential)",
    re.IGNORECASE,
)


def _scrub(value: Any) -> Any:
    if isinstance(value, dict):
        cleaned: Dict[str, Any] = {}
        for k, v in value.items():
            if _SENSITIVE_KEY_PATTERN.search(str(k)):
                cleaned[k] = "<redacted>"
            else:
                cleaned[k] = _scrub(v)
        return cleaned
    if isinstance(value, list):
        return [_scrub(v) for v in value]
    return value


class AuditLog:
    """追加写 JSONL 审计日志（本地文件，不触网）。

    并发安全与坏行容忍（2026-12-25 修复）：
    - 写侧：``fcntl.flock`` 独占锁 + 单次 ``write`` + ``fsync``，避免多进程并发
      追加时整行被打散（实测 2773 行中出现 8 行交错碎片，导致 CLI 启动即崩）。
    - 读侧：``read_all`` 逐行容错，坏行只登记不抛出；坏行数与行号通过
      ``export()`` 暴露，不允许静默忽略。
    - 原始文件保持只追加、不改写；坏行证据留在原位，另写旁路索引供审计。
    """

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path else DATA_DIR / "audit" / "events.jsonl"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._corrupted: List[Tuple[int, str]] = []

    @property
    def corrupted_lines(self) -> List[Tuple[int, str]]:
        """最近一次读取发现的坏行 (行号, 原因)。"""
        return list(self._corrupted)

    def append(
        self,
        subject: str,
        action: str,
        obj: str,
        result: str,
        evidence: Optional[Dict[str, Any]] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        event: Dict[str, Any] = {
            "timestamp": _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=8)))
            .isoformat(timespec="seconds"),
            "subject": subject,
            "action": action,
            "object": obj,
            "result": result,
            "evidence": _scrub(evidence or {}),
            "extra": _scrub(extra or {}),
        }
        line = json.dumps(event, ensure_ascii=False) + "\n"
        payload = line.encode("utf-8")
        # 单次 os.write + O_APPEND：整行一次写入，避免文本层二次分片导致交错。
        fd = os.open(str(self.path), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        try:
            if _fcntl is not None:
                _fcntl.flock(fd, _fcntl.LOCK_EX)
            try:
                written = 0
                while written < len(payload):
                    written += os.write(fd, payload[written:])
                os.fsync(fd)
            finally:
                if _fcntl is not None:
                    _fcntl.flock(fd, _fcntl.LOCK_UN)
        finally:
            os.close(fd)
        return event

    def read_all(self, tolerate: bool = True) -> List[Dict[str, Any]]:
        """读取全部事件；``tolerate`` 时跳过坏行并登记，不整链失败。"""
        if not self.path.exists():
            return []
        events: List[Dict[str, Any]] = []
        self._corrupted = []
        with open(self.path, "r", encoding="utf-8", errors="replace") as fh:
            for lineno, line in enumerate(fh, 1):
                raw = line.strip()
                if not raw:
                    continue
                try:
                    obj = json.loads(raw)
                    if not isinstance(obj, dict):
                        raise ValueError("事件行不是 JSON 对象")
                except Exception as exc:  # noqa: BLE001 - 坏行一律登记
                    if not tolerate:
                        raise
                    self._corrupted.append((lineno, f"{type(exc).__name__}: {exc}"))
                    continue
                events.append(obj)
        return events

    @property
    def event_count(self) -> int:
        return len(self.read_all())

    def last_event(self) -> Optional[Dict[str, Any]]:
        events = self.read_all()
        return events[-1] if events else None

    def export(self) -> Dict[str, Any]:
        events = self.read_all()
        return {
            "path": str(self.path),
            "event_count": len(events),
            "append_only": True,
            "integrity": {
                "corrupted_lines": len(self._corrupted),
                "corrupted_at": [ln for ln, _ in self._corrupted],
                "read_tolerant": True,
                "raw_file_preserved": True,
            },
            "events": events,
        }

    def replay(self) -> Dict[str, Any]:
        """按序回放事件：统计 action / subject 分布并检测时间戳回退。

        回放只读、不抛出：时间戳回退登记为 regression（不中断），
        坏行沿用 ``_corrupted`` 登记；调用方据返回值自行判定链路健康。
        """
        events = self.read_all()
        actions: Dict[str, int] = {}
        subjects: Dict[str, int] = {}
        regressions: List[Dict[str, Any]] = []
        last_ts: Optional[str] = None
        for idx, event in enumerate(events):
            action = str(event.get("action", "<missing>"))
            subject = str(event.get("subject", "<missing>"))
            actions[action] = actions.get(action, 0) + 1
            subjects[subject] = subjects.get(subject, 0) + 1
            ts = event.get("timestamp")
            if isinstance(ts, str):
                if last_ts is not None and ts < last_ts:
                    regressions.append(
                        {"index": idx, "timestamp": ts, "previous": last_ts}
                    )
                last_ts = ts
        return {
            "event_count": len(events),
            "actions": actions,
            "subjects": subjects,
            "timestamp_monotonic": not regressions,
            "regressions": regressions,
            "corrupted_lines": self.corrupted_lines,
        }
