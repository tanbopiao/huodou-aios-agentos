"""A2 元学习：离线教训账本与本地证据提炼器。

边界：
- 账本为本地追加式 JSONL；不触网、不调用付费模型、不复制外部业务原文。
- 每条教训绑定来源、可复算证据哈希、置信度、标签与离线边界；重复证据只追加同一记录。
- 提炼输入仅限审计回放、上下文降级记录与元循环 A2 学习结论；外部资料仍只能作方法参考。
"""

from __future__ import annotations

import copy
import datetime as _dt
import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:  # POSIX 文件锁；非 POSIX 平台退化为无锁单进程写
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - 非 POSIX 回退
    _fcntl = None  # type: ignore[assignment]

from ..constants import DATA_DIR
from .context import Context
from .audit import AuditLog
from .meta_loop import MetaLoopResult

SCHEMA = "AGENTOS-LESSON-LEDGER-V1"
ALLOWED_SOURCES = {"audit", "context", "meta_loop"}
ALLOWED_STATUS = {"active", "superseded"}
_SENSITIVE_KEY_PATTERN = re.compile(
    r"(api[_-]?key|token|secret|password|passwd|private[_-]?key|credential)",
    re.IGNORECASE,
)


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def _sha256_json(value: Any) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def _scrub(value: Any) -> Any:
    if isinstance(value, dict):
        cleaned: Dict[str, Any] = {}
        for key, item in value.items():
            if _SENSITIVE_KEY_PATTERN.search(str(key)):
                cleaned[key] = "<redacted>"
            else:
                cleaned[key] = _scrub(item)
        return cleaned
    if isinstance(value, list):
        return [_scrub(item) for item in value]
    return value


@dataclass
class LessonRecord:
    lesson_id: str
    created_at: str
    source: str
    source_ref: str
    observation: str
    lesson: str
    confidence: float
    evidence_hash: str
    tags: List[str] = field(default_factory=list)
    status: str = "active"
    boundary: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema": SCHEMA,
            "lesson_id": self.lesson_id,
            "created_at": self.created_at,
            "source": self.source,
            "source_ref": self.source_ref,
            "observation": self.observation,
            "lesson": self.lesson,
            "confidence": self.confidence,
            "evidence_hash": self.evidence_hash,
            "tags": list(self.tags),
            "status": self.status,
            "boundary": copy.deepcopy(self.boundary),
        }


class LessonsLedger:
    """追加式本地教训账本（JSONL，离线、可回放、按证据哈希去重）。"""

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path else DATA_DIR / "lessons" / "lessons.jsonl"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._corrupted: List[Tuple[int, str]] = []

    @property
    def corrupted_lines(self) -> List[Tuple[int, str]]:
        return list(self._corrupted)

    def read_all(self, tolerate: bool = True) -> List[Dict[str, Any]]:
        if not self.path.exists():
            return []
        records: List[Dict[str, Any]] = []
        self._corrupted = []
        with open(self.path, "r", encoding="utf-8", errors="replace") as fh:
            for lineno, line in enumerate(fh, 1):
                raw = line.strip()
                if not raw:
                    continue
                try:
                    record = json.loads(raw)
                    if not isinstance(record, dict):
                        raise ValueError("教训记录不是 JSON 对象")
                except Exception as exc:  # noqa: BLE001 - 坏行登记，不静默吞掉
                    if not tolerate:
                        raise
                    self._corrupted.append((lineno, f"{type(exc).__name__}: {exc}"))
                    continue
                records.append(record)
        return records

    def add(
        self,
        *,
        source: str,
        source_ref: str,
        observation: str,
        lesson: str,
        confidence: float,
        tags: Optional[List[str]] = None,
        status: str = "active",
    ) -> Tuple[Dict[str, Any], bool]:
        """写入一条教训；同证据哈希已存在时返回既有记录，不重复追加。"""
        if source not in ALLOWED_SOURCES:
            raise ValueError(f"unsupported lesson source: {source}")
        if status not in ALLOWED_STATUS:
            raise ValueError(f"unsupported lesson status: {status}")
        if not 0.0 <= float(confidence) <= 1.0:
            raise ValueError("confidence must be within [0, 1]")

        evidence_payload = {
            "source": source,
            "source_ref": str(source_ref),
            "observation": str(observation),
            "lesson": str(lesson),
            "tags": sorted(str(tag) for tag in (tags or [])),
        }
        evidence_hash = _sha256_json(_scrub(evidence_payload))
        lesson_id = f"LESSON-{evidence_hash[:12]}"

        existing = self.read_all()
        for record in existing:
            if record.get("evidence_hash") == evidence_hash:
                return record, False

        record = LessonRecord(
            lesson_id=lesson_id,
            created_at=_dt.datetime.now(_dt.timezone(_dt.timedelta(hours=8)))
            .isoformat(timespec="seconds"),
            source=source,
            source_ref=str(source_ref),
            observation=str(observation),
            lesson=str(lesson),
            confidence=float(confidence),
            evidence_hash=evidence_hash,
            tags=sorted(str(tag) for tag in (tags or [])),
            status=status,
            boundary={
                "offline": True,
                "network_connection": False,
                "external_reference_only": False,
                "append_only": True,
            },
        )
        record_dict = _scrub(record.to_dict())
        payload = (json.dumps(record_dict, ensure_ascii=False) + "\n").encode("utf-8")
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
        return record_dict, True

    def extract_from_audit(self, audit: AuditLog) -> List[Dict[str, Any]]:
        """从审计回放结果提炼时间戳回退与坏行教训。"""
        replay = audit.replay()
        created: List[Dict[str, Any]] = []

        for regression in replay.get("regressions", []):
            record, added = self.add(
                source="audit",
                source_ref=f"regression:index:{regression.get('index')}",
                observation=(
                    f"审计事件 #{regression.get('index')} 出现时间戳回退；"
                    "回放证据链必须标注 regression，不能视为单调连续。"
                ),
                lesson="审计顺序与时间戳需随回放结果一并复核；存在回退时保留标记，不把证据链写成连续无缺。",
                confidence=0.8,
                tags=["audit", "timestamp-regression", "evidence-chain"],
            )
            if added:
                created.append(record)

        for lineno, reason in audit.corrupted_lines:
            record, added = self.add(
                source="audit",
                source_ref=f"corrupted-line:{lineno}",
                observation=f"审计日志第 {lineno} 行解析失败：{reason}",
                lesson="坏行需登记位置与原因并保留原始文件；修复前不得声称审计链完整无损。",
                confidence=0.85,
                tags=["audit", "corrupted-line", "integrity"],
            )
            if added:
                created.append(record)
        return created

    def extract_from_context(self, context: Context) -> List[Dict[str, Any]]:
        """从上下文降级记录提炼算子级教训。"""
        created: List[Dict[str, Any]] = []
        for operator_id, warnings in sorted(context.degradations.items()):
            warning_ref = _sha256_json({"operator_id": operator_id, "warnings": warnings})[:12]
            record, added = self.add(
                source="context",
                source_ref=f"operator:{operator_id}:{warning_ref}",
                observation=f"算子 {operator_id} 存在降级记录：{len(warnings)} 条警告。",
                lesson="降级算子的上游产物必须先复核缺口与原因；修复前不得把其输出当作完整真值。",
                confidence=0.7,
                tags=["context", "degradation", "operator-boundary"],
            )
            if added:
                created.append(record)
        return created

    def extract_from_meta_result(self, result: MetaLoopResult) -> List[Dict[str, Any]]:
        """把元循环 A2 学习结论固化为账本记录。"""
        created: List[Dict[str, Any]] = []
        learnings = result.state.get("learnings", [])
        for learning in learnings:
            kind = str(learning.get("kind", "unknown"))
            record, added = self.add(
                source="meta_loop",
                source_ref=f"learning:{kind}",
                observation=str(learning.get("lesson", kind)),
                lesson=str(learning.get("lesson", kind)),
                confidence=0.7,
                tags=["meta-loop", "a2-learn", kind],
            )
            if added:
                created.append(record)
        return created

    def extract_all(
        self,
        *,
        audit: Optional[AuditLog] = None,
        context: Optional[Context] = None,
        meta_result: Optional[MetaLoopResult] = None,
    ) -> List[Dict[str, Any]]:
        created: List[Dict[str, Any]] = []
        if audit is not None:
            created.extend(self.extract_from_audit(audit))
        if context is not None:
            created.extend(self.extract_from_context(context))
        if meta_result is not None:
            created.extend(self.extract_from_meta_result(meta_result))
        return created

    def export(self) -> Dict[str, Any]:
        records = self.read_all()
        return {
            "schema": SCHEMA,
            "path": str(self.path),
            "record_count": len(records),
            "append_only": True,
            "offline": True,
            "integrity": {
                "corrupted_lines": len(self._corrupted),
                "corrupted_at": [lineno for lineno, _ in self._corrupted],
                "raw_file_preserved": True,
            },
            "records": records,
        }
