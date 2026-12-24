"""SHA-256 只追加哈希链 + 多父 Merkle-DAG 骨架与完整性校验。

块结构：
- block_id: 稳定标识
- payload: 任意 JSON 可序列化对象
- parents: 父块 id 列表（线性链为单父；DAG 可多父）
- hash: sha256(block_id + canonical(payload) + sorted(parent_hashes))

支持：线性追加、多父追加、导出链根、verify 检出篡改块、断裂父边与重复 id。
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

GENESIS_HASH = "0" * 64


def _canonical(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _parent_key(parent_hashes: List[str]) -> str:
    return "|".join(sorted(parent_hashes))


def block_hash(block_id: str, payload: Any, previous_hash: str) -> str:
    """线性链块哈希（保留既有 API，单父前序哈希）。"""
    digest = hashlib.sha256()
    digest.update(block_id.encode("utf-8"))
    digest.update(_canonical(payload).encode("utf-8"))
    digest.update(previous_hash.encode("utf-8"))
    return digest.hexdigest()


def _dag_hash(block_id: str, payload: Any, parent_hashes: List[str]) -> str:
    digest = hashlib.sha256()
    digest.update(block_id.encode("utf-8"))
    digest.update(_canonical(payload).encode("utf-8"))
    digest.update(_parent_key(parent_hashes).encode("utf-8"))
    return digest.hexdigest()


@dataclass
class ChainBlock:
    block_id: str
    payload: Any
    previous_hash: str
    hash: str
    parents: List[str] = field(default_factory=list)


@dataclass
class ChainVerification:
    ok: bool
    chain_root: str
    tampered: List[str] = field(default_factory=list)
    missing: List[str] = field(default_factory=list)
    detail: List[str] = field(default_factory=list)


class MerkleChain:
    """只追加哈希链 / 多父 Merkle-DAG 骨架。"""

    def __init__(self) -> None:
        self._blocks: List[ChainBlock] = []
        self._by_id: Dict[str, ChainBlock] = {}

    @property
    def height(self) -> int:
        return len(self._blocks)

    @property
    def chain_root(self) -> str:
        return self._blocks[-1].hash if self._blocks else GENESIS_HASH

    def append(self, block_id: str, payload: Any) -> ChainBlock:
        parents = [self._blocks[-1].block_id] if self._blocks else []
        return self.append_dag(block_id, payload, parents)

    def append_dag(
        self, block_id: str, payload: Any, parents: List[str]
    ) -> ChainBlock:
        if block_id in self._by_id:
            raise ValueError(f"块标识重复: {block_id}")
        parent_hashes: List[str] = []
        for parent_id in parents:
            if parent_id not in self._by_id:
                raise ValueError(f"父块不存在: {parent_id}")
            parent_hashes.append(self._by_id[parent_id].hash)
        previous = parent_hashes[0] if len(parent_hashes) == 1 else GENESIS_HASH
        block = ChainBlock(
            block_id=block_id,
            payload=payload,
            previous_hash=previous,
            hash=_dag_hash(block_id, payload, parent_hashes),
            parents=list(parents),
        )
        self._blocks.append(block)
        self._by_id[block_id] = block
        return block

    def blocks(self) -> List[ChainBlock]:
        return list(self._blocks)

    def verify(self, blocks: Optional[List[ChainBlock]] = None) -> ChainVerification:
        source = blocks if blocks is not None else self._blocks
        tampered: List[str] = []
        missing: List[str] = []
        detail: List[str] = []

        if not source:
            return ChainVerification(ok=True, chain_root=GENESIS_HASH, detail=["空链"])

        seen_ids: List[str] = []
        known: Dict[str, ChainBlock] = {}
        for idx, block in enumerate(source):
            seen_ids.append(block.block_id)
            known[block.block_id] = block
            parent_hashes: List[str] = []
            for parent_id in block.parents:
                if parent_id not in known:
                    missing.append(parent_id)
                    detail.append(f"块 {block.block_id} 引用缺失父块 {parent_id}")
                    continue
                parent_hashes.append(known[parent_id].hash)
            expected = _dag_hash(block.block_id, block.payload, parent_hashes)
            if block.hash != expected:
                tampered.append(block.block_id)
                detail.append(f"块 {block.block_id} 哈希不匹配（payload 或哈希被篡改）")
            if len(block.parents) <= 1:
                prev = GENESIS_HASH if not block.parents else (
                    known[block.parents[0]].hash if block.parents[0] in known else GENESIS_HASH
                )
                if block.previous_hash != prev:
                    tampered.append(block.block_id)
                    detail.append(f"块 {block.block_id} 前序哈希断裂（位置 {idx}）")

        if len(seen_ids) != len(set(seen_ids)):
            missing.append("duplicate_block_id")
            detail.append("存在重复块标识")

        root = source[-1].hash if source else GENESIS_HASH
        return ChainVerification(
            ok=not tampered and not missing,
            chain_root=root,
            tampered=sorted(set(tampered)),
            missing=missing,
            detail=detail,
        )

    def export(self) -> Dict[str, Any]:
        return {
            "chain_root": self.chain_root,
            "height": self.height,
            "blocks": [
                {
                    "block_id": b.block_id,
                    "payload": b.payload,
                    "previous_hash": b.previous_hash,
                    "parents": b.parents,
                    "hash": b.hash,
                }
                for b in self._blocks
            ],
        }
