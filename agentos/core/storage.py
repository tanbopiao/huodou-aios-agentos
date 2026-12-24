"""本地文件 / JSON 存储适配器；外部数据库与向量库接口占位（PARKED）。

本地适配器只读写项目内 data 目录下的 JSON / JSONL；
外部数据库、向量检索、远端账本等能力未实现，调用即抛明确异常（非静默降级）。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..constants import DATA_DIR


class StorageUnavailableError(Exception):
    """外部存储（数据库 / 向量库 / 远端账本）未实现，处于 PARKED 边界。"""


class LocalJsonStore:
    """目录隔离的本地 JSON 键值存储。"""

    def __init__(self, base_dir: Optional[Path] = None) -> None:
        self.base = Path(base_dir) if base_dir else DATA_DIR / "local_store"
        self.base.mkdir(parents=True, exist_ok=True)

    def _path(self, namespace: str, key: str) -> Path:
        safe_namespace = "".join(c for c in namespace if c.isalnum() or c in "_-")
        sub = self.base / safe_namespace
        sub.mkdir(parents=True, exist_ok=True)
        safe_key = "".join(c for c in key if c.isalnum() or c in "_-")
        return sub / f"{safe_key}.json"

    def put(self, namespace: str, key: str, value: Any) -> Path:
        path = self._path(namespace, key)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(value, fh, ensure_ascii=False, indent=2)
        return path

    def get(self, namespace: str, key: str, default: Any = None) -> Any:
        path = self._path(namespace, key)
        if not path.exists():
            return default
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)

    def list_namespace(self, namespace: str) -> Dict[str, Any]:
        safe_namespace = "".join(c for c in namespace if c.isalnum() or c in "_-")
        sub = self.base / safe_namespace
        if not sub.exists():
            return {}
        result: Dict[str, Any] = {}
        for path in sub.glob("*.json"):
            with open(path, "r", encoding="utf-8") as fh:
                result[path.stem] = json.load(fh)
        return result

    def delete(self, namespace: str, key: str) -> bool:
        """删除本地键；不存在返回 False。仅作用于本地隔离目录。"""
        path = self._path(namespace, key)
        if path.exists():
            path.unlink()
            return True
        return False


class LocalJsonlStore:
    """本地追加式 JSONL 存储（状态台账 / 事件流，离线、不触网）。"""

    def __init__(self, base_dir: Optional[Path] = None, name: str = "state") -> None:
        self.base = Path(base_dir) if base_dir else DATA_DIR / "local_store"
        self.base.mkdir(parents=True, exist_ok=True)
        self.path = self.base / f"{name}.jsonl"

    def append(self, record: Dict[str, Any]) -> None:
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    def read_all(self) -> List[Dict[str, Any]]:
        if not self.path.exists():
            return []
        records: List[Dict[str, Any]] = []
        with open(self.path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    records.append(json.loads(line))
        return records


# ---------------------------------------------------------------------------
# 外部存储占位接口（PARKED-NONBLOCKING）：不持有连接串 / 凭据明文
# ---------------------------------------------------------------------------


class ExternalDatabaseAdapter:
    """关系 / 业务数据库适配器占位。"""

    status = "PARKED-NONBLOCKING"
    pending_authorization = "AIOS-7"

    def __init__(self, connection_ref: Optional[str] = None) -> None:
        self.connection_ref = connection_ref  # 仅引用名，不含凭据

    def contract(self) -> Dict[str, Any]:
        return {
            "name": "external_database",
            "status": self.status,
            "pending_authorization": self.pending_authorization,
            "methods": ["query"],
            "holds_credential": False,
            "network_connection": False,
        }

    def query(self, *args: Any, **kwargs: Any) -> Any:
        raise StorageUnavailableError(
            "外部业务数据库处于 PARKED-NONBLOCKING：骨架未实现连接与查询。"
        )


class VectorStoreAdapter:
    """向量库 / RAG 检索适配器占位。"""

    status = "PARKED-NONBLOCKING"
    pending_authorization = "AIOS-9"

    def contract(self) -> Dict[str, Any]:
        return {
            "name": "vector_store_rag",
            "status": self.status,
            "pending_authorization": self.pending_authorization,
            "methods": ["upsert", "search"],
            "holds_credential": False,
            "network_connection": False,
        }

    def upsert(self, *args: Any, **kwargs: Any) -> Any:
        raise StorageUnavailableError(
            "向量库与嵌入检索处于 PARKED-NONBLOCKING：骨架未实现。"
        )

    def search(self, *args: Any, **kwargs: Any) -> Any:
        raise StorageUnavailableError(
            "向量库检索处于 PARKED-NONBLOCKING：骨架未实现。"
        )


class RemoteLedgerAdapter:
    """远端账本 / 飞书资源对账适配器占位。"""

    status = "PARKED-NONBLOCKING"
    pending_authorization = "AIOS-16"

    def contract(self) -> Dict[str, Any]:
        return {
            "name": "remote_ledger",
            "status": self.status,
            "pending_authorization": self.pending_authorization,
            "methods": ["reconcile"],
            "holds_credential": False,
            "network_connection": False,
        }

    def reconcile(self, *args: Any, **kwargs: Any) -> Any:
        raise StorageUnavailableError(
            "远端账本连接器处于 PARKED-NONBLOCKING：未授权，不做远端比对。"
        )
