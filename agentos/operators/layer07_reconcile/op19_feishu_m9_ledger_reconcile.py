"""算子 19 · 飞书 M9 账本对账（PARKED-NONBLOCKING）。

飞书资源连接器与账本访问授权未就位；本地仅对两份离线快照做哈希比对，
不连接远端、不持有通道凭据；远端资源对账保持占位边界。
"""

from __future__ import annotations

from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import get_input, make_parked_result


class Op19FeishuM9LedgerReconcile(Operator):
    operator_id = 19

    def run(self, context: Context) -> OperatorResult:
        left: List[Dict[str, Any]] = get_input(context, "left_snapshot", [])
        right: List[Dict[str, Any]] = get_input(context, "right_snapshot", [])

        left_by_id = {str(item.get("resource_id", "")): item for item in left}
        right_by_id = {str(item.get("resource_id", "")): item for item in right}

        added = sorted(rid for rid in right_by_id if rid not in left_by_id)
        removed = sorted(rid for rid in left_by_id if rid not in right_by_id)
        modified: List[Dict[str, Any]] = []
        for rid in sorted(set(left_by_id) & set(right_by_id)):
            before = str(left_by_id[rid].get("hash", ""))
            after = str(right_by_id[rid].get("hash", ""))
            if before != after:
                modified.append({"resource_id": rid, "before": before, "after": after})

        reconciled = not (added or removed or modified)

        result = make_parked_result(self, context)
        result.outputs["added"] = added
        result.outputs["removed"] = removed
        result.outputs["modified"] = modified
        result.outputs["reconciled"] = reconciled
        result.extra["local_diff_only"] = True
        return result
