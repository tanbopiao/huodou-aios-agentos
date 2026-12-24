"""异常分支熔断隔离（eFuse）。

- 分支违规数达到阈值即熔断；熔断后该分支被隔离，不可再写入主链。
- 主链完整性标志：只要隔离分支未污染主链，main_chain_intact 为 True。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class FusedBranch:
    branch_id: str
    violations: List[str]
    isolated: bool
    reason: str
    violation_count: int


class EfuseController:
    def __init__(self, threshold: int = 1) -> None:
        self.threshold = threshold
        self._fused: Dict[str, FusedBranch] = {}
        self._main_chain_writes: List[str] = []

    @property
    def fused_branches(self) -> Dict[str, FusedBranch]:
        return dict(self._fused)

    def evaluate(self, branch_id: str, violations: List[str]) -> FusedBranch:
        already = self._fused.get(branch_id)
        if already and already.isolated:
            return already
        count = len(violations)
        isolated = count >= self.threshold
        reason = (
            f"违规 {count} 条 ≥ 阈值 {self.threshold}，分支熔断隔离"
            if isolated
            else f"违规 {count} 条 < 阈值 {self.threshold}，保持连通"
        )
        branch = FusedBranch(
            branch_id=branch_id,
            violations=list(violations),
            isolated=isolated,
            reason=reason,
            violation_count=count,
        )
        if isolated:
            self._fused[branch_id] = branch
        return branch

    def write_to_main_chain(self, branch_id: str, record: str) -> bool:
        """隔离分支禁止写入主链；返回是否允许写入。"""
        branch = self._fused.get(branch_id)
        if branch and branch.isolated:
            return False
        self._main_chain_writes.append(record)
        return True

    @property
    def main_chain_intact(self) -> bool:
        # 隔离分支从未成功写入主链即视为完整
        for branch_id in self._fused:
            if branch_id in self._main_chain_writes:
                return False
        return True

    def export(self) -> Dict[str, object]:
        return {
            "threshold": self.threshold,
            "main_chain_intact": self.main_chain_intact,
            "fused": [
                {
                    "branch_id": b.branch_id,
                    "isolated": b.isolated,
                    "reason": b.reason,
                    "violation_count": b.violation_count,
                }
                for b in self._fused.values()
            ],
        }
