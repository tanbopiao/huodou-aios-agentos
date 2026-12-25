"""算子 18 · Merkle DAG 哈希链（ACTIVE-LOCAL）。

将归档块追加进只追加哈希链，导出链根、块哈希与完整性标志。
"""

from __future__ import annotations

from typing import Any, Dict, List

from ...core.base import Artifact, Operator, OperatorResult
from ...core.context import Context
from ...security.merkle_dag import MerkleChain
from .._helpers import get_input, upstream


class Op18MerkleDagChain(Operator):
    operator_id = 18

    def run(self, context: Context) -> OperatorResult:
        blocks: List[Dict[str, Any]] = get_input(context, "blocks", [])
        if not blocks:
            items = upstream(context, 17, "items", [])
            blocks = [
                {"block_id": f"B{idx:03d}", "payload": item}
                for idx, item in enumerate(items)
            ]

        chain = MerkleChain()
        for block in blocks:
            chain.append(str(block.get("block_id", "")), block.get("payload", {}))

        verification = chain.verify()
        block_hashes = [
            {"block_id": b.block_id, "hash": b.hash} for b in chain.blocks()
        ]

        # 2026-12-25（R1 补齐）：归档算子必须把快照登记为产物，
        # 否则"产物归档"只停在上下文里，证据链无可哈希对象，完成判定永远缺产物。
        snapshot = {
            "schema": "AGENTOS-MERKLE-DAG-SNAPSHOT-V1",
            "chain_root": chain.chain_root,
            "block_count": len(block_hashes),
            "block_hashes": block_hashes,
            "integrity_ok": verification.ok,
        }
        artifact = Artifact(
            key="merkle_dag_snapshot",
            payload=snapshot,
            producer_id=self.meta.id,
            schema_name="AGENTOS-MERKLE-DAG-SNAPSHOT-V1",
            notes="只追加哈希链快照；chain_root 为可复算证据锚点",
        )

        return self._make_result(
            {
                "chain_root": chain.chain_root,
                "block_hashes": block_hashes,
                "integrity_ok": verification.ok,
            },
            warnings=verification.detail,
            artifacts=[artifact],
        )
