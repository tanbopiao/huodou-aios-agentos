"""本地运行时快照：预算、上下文、审计高度与完成判定的离线持久化。

快照只保存可 JSON 序列化的运行状态；外部数据库、远端账本和模型权重不进入本模块。
恢复前复算状态哈希，哈希不一致时抛出明确异常，不伪造连续性。
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Optional

from ..constants import DATA_DIR
from .audit import AuditLog
from .context import Context
from .runtime_gate import CompletionVerdict, RuntimeBudget


class SnapshotError(RuntimeError):
    """运行时快照缺失、格式非法或状态哈希校验失败。"""


def _canonical_json(payload: Dict[str, Any]) -> str:
    return json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _state_hash(payload: Dict[str, Any]) -> str:
    body = {k: v for k, v in payload.items() if k != "state_hash"}
    return hashlib.sha256(_canonical_json(body).encode("utf-8")).hexdigest()


class RuntimeSnapshotStore:
    """本地 JSON 快照读写器；默认落在项目 data 目录，不触网。"""

    def __init__(self, base_dir: Optional[Path] = None) -> None:
        self.base = Path(base_dir) if base_dir else DATA_DIR / "runtime_snapshots"
        self.base.mkdir(parents=True, exist_ok=True)

    def save(
        self,
        *,
        context: Context,
        budget: Optional[RuntimeBudget] = None,
        audit: Optional[AuditLog] = None,
        verdict: Optional[CompletionVerdict] = None,
        snapshot_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        audit_meta: Optional[Dict[str, Any]] = None
        if audit is not None:
            audit_meta = {
                "event_count": audit.event_count,
                "last_event": audit.last_event(),
            }

        payload: Dict[str, Any] = {
            "schema_version": 1,
            "saved_at": _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=8)))
            .isoformat(timespec="seconds"),
            "context": context.export_state(),
            "budget": budget.to_dict() if budget is not None else None,
            "audit": audit_meta,
            "completion": verdict.to_dict() if verdict is not None else None,
            "metadata": metadata or {},
        }
        state_hash = _state_hash(payload)
        payload["state_hash"] = state_hash

        safe_id = "".join(c for c in (snapshot_id or state_hash[:16]) if c.isalnum() or c in "_-")
        path = self.base / f"{safe_id}.json"
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)

        return {
            "path": str(path),
            "state_hash": state_hash,
            "audit_event_count": audit_meta["event_count"] if audit_meta else None,
            "result_count": len(context.results),
            "artifact_count": len(context.artifacts),
        }

    def load(
        self,
        path: Path | str,
        *,
        expected_audit_event_count: Optional[int] = None,
    ) -> Dict[str, Any]:
        snapshot_path = Path(path)
        if not snapshot_path.exists():
            raise SnapshotError(f"快照不存在: {snapshot_path}")

        with open(snapshot_path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)

        if raw.get("schema_version") != 1:
            raise SnapshotError("快照 schema_version 不支持")
        if "context" not in raw:
            raise SnapshotError("快照缺少 context 状态")

        expected_hash = raw.get("state_hash")
        actual_hash = _state_hash(raw)
        if not expected_hash or expected_hash != actual_hash:
            raise SnapshotError("快照状态哈希校验失败，拒绝恢复")

        if expected_audit_event_count is not None:
            snapshot_count = (raw.get("audit") or {}).get("event_count")
            if snapshot_count != expected_audit_event_count:
                raise SnapshotError(
                    "审计高度与快照不符，拒绝恢复: "
                    f"快照记录 {snapshot_count}，期望 {expected_audit_event_count}"
                )

        budget = RuntimeBudget.from_dict(raw["budget"]) if raw.get("budget") else None
        context = Context.restore_state(raw["context"])
        return {
            "raw": raw,
            "budget": budget,
            "context": context,
            "audit": raw.get("audit"),
            "completion": raw.get("completion"),
            "state_hash": actual_hash,
        }
