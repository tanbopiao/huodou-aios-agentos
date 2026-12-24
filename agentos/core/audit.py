"""只追加审计事件 JSONL。

事件结构化字段：主体(subject) / 时间(timestamp) / 对象(object) / 动作(action) /
结果(result) / 依据(evidence)。写入前对事件做敏感字段剥离，凭据原文零回显。
"""

from __future__ import annotations

import datetime as _dt
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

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
    """追加写 JSONL 审计日志（本地文件，不触网）。"""

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path else DATA_DIR / "audit" / "events.jsonl"
        self.path.parent.mkdir(parents=True, exist_ok=True)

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
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False) + "\n")
        return event

    def read_all(self) -> List[Dict[str, Any]]:
        if not self.path.exists():
            return []
        events: List[Dict[str, Any]] = []
        with open(self.path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    events.append(json.loads(line))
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
            "events": events,
        }
