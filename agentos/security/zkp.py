"""承诺哈希校验在位；完整 ZKP 证明系统接口占位（PARKED）。

当前骨架只做承诺一致性校验：subject 的承诺值必须等于其公开输入的哈希承诺；
不实现零知识证明电路、可信设置与证明生成。
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


class ZKPNotImplementedError(Exception):
    """完整 ZKP 证明系统处于 PARKED-NONBLOCKING。"""


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def commitment(public_inputs: Dict[str, Any]) -> str:
    return hashlib.sha256(_canonical(public_inputs).encode("utf-8")).hexdigest()


@dataclass
class CommitmentCheck:
    subject_id: str
    verified: bool
    violations: List[str] = field(default_factory=list)


def verify_commitments(
    commitments: List[Dict[str, Any]], public_inputs: Dict[str, Any]
) -> List[CommitmentCheck]:
    """校验每条承诺与公开输入哈希一致。"""
    expected = commitment(public_inputs)
    results: List[CommitmentCheck] = []
    for entry in commitments:
        subject_id = entry["subject_id"]
        provided = entry.get("commitment", "")
        violations: List[str] = []
        if provided != expected:
            violations.append("承诺值与公开输入哈希不一致")
        results.append(
            CommitmentCheck(
                subject_id=subject_id,
                verified=not violations,
                violations=violations,
            )
        )
    return results


def prove(statement: Dict[str, Any]) -> str:
    raise ZKPNotImplementedError(
        "完整 ZKP 证明生成处于 PARKED-NONBLOCKING：骨架仅保留承诺哈希校验。"
    )


def verify_proof(proof: Dict[str, Any], public_inputs: Dict[str, Any]) -> bool:
    raise ZKPNotImplementedError(
        "完整 ZKP 证明校验处于 PARKED-NONBLOCKING：未引入证明电路与可信设置。"
    )
