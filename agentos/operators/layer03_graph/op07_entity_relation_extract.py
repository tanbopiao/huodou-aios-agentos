"""算子 07 · 实体关系抽取（ACTIVE-LOCAL）。

规则动词抽取实体 + 关系三元组；跨文档归一在 op09 完成。
"""

from __future__ import annotations

import hashlib
from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import upstream

_VERBS = (
    ("导致", "causes"),
    ("引起", "causes"),
    ("影响", "affects"),
    ("属于", "belongs_to"),
    ("是", "is_a"),
    ("关联", "relates_to"),
)


class Op07EntityRelationExtract(Operator):
    operator_id = 7

    def run(self, context: Context) -> OperatorResult:
        entries: List[Dict[str, Any]] = upstream(context, 3, "truth_entries", [])
        triples: List[Dict[str, Any]] = []

        for entry in entries:
            summary = entry.get("summary", "")
            for marker, relation in _VERBS:
                if marker in summary:
                    parts = summary.split(marker, 1)
                    if len(parts) == 2 and parts[0].strip() and parts[1].strip():
                        triples.append(
                            {
                                "subject": parts[0].strip(),
                                "relation": relation,
                                "object": parts[1].strip(),
                            }
                        )
        return self._make_result({"triples": triples})

    @staticmethod
    def _stable_id(name: str) -> str:
        return hashlib.sha256(name.encode("utf-8")).hexdigest()[:10]
