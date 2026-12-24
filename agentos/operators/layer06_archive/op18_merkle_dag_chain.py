"""算子 18 · Merkle DAG 哈希链（ACTIVE-LOCAL）。

将归档块追加进只追加哈希链，导出链根、块哈希与完整性标志。
"""

from __future__ import annotations

from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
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

        return self._make_result(
            {
                "chain_root": chain.chain_root,
                "block_hashes": block_hashes,
                "integrity_ok": verification.ok,
            },
            warnings=verification.detail,
        )
