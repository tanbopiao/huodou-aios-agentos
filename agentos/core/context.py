"""上下文 / 产物存取与层间状态传递。

上下文按 ``operator_id -> { output_key: value }`` 保存上游算子输出；
下游算子通过 ``context.get_output(op_id, key, default)`` 读取。
产物（Artifact）单独登记，供审计与健康检查导出。
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .base import Artifact, OperatorResult


@dataclass
class Context:
    mode: str = "light"
    config: Dict[str, Any] = field(default_factory=dict)
    # operator_id -> { output_key: output_value }
    _outputs: Dict[int, Dict[str, Any]] = field(default_factory=dict, repr=False)
    _artifacts: List[Artifact] = field(default_factory=list, repr=False)
    _results: List[OperatorResult] = field(default_factory=list, repr=False)
    # 降级记录：operator_id -> 缺失的上游产物 key
    _degradations: Dict[int, List[str]] = field(default_factory=dict, repr=False)
    _runtime_state: Optional[Dict[str, Any]] = field(default=None, repr=False)

    # -- 输出存取 -----------------------------------------------------------
    def record_result(self, result: OperatorResult) -> None:
        self._results.append(result)
        self._outputs[result.operator_id] = copy.deepcopy(result.outputs)
        self._artifacts.extend(result.artifacts)
        if result.degraded:
            self._degradations.setdefault(result.operator_id, [])
            self._degradations[result.operator_id].extend(result.warnings)

    def get_output(
        self, operator_id: int, key: str, default: Any = None
    ) -> Any:
        op_outputs = self._outputs.get(operator_id)
        if op_outputs is None:
            return default
        return copy.deepcopy(op_outputs.get(key, default))

    def has_output(self, operator_id: int, key: Optional[str] = None) -> bool:
        op_outputs = self._outputs.get(operator_id)
        if op_outputs is None:
            return False
        return True if key is None else key in op_outputs

    def record_missing_upstream(self, operator_id: int, missing: List[str]) -> None:
        self._degradations.setdefault(operator_id, []).extend(missing)

    def record_runtime_state(self, state: Optional[Dict[str, Any]]) -> None:
        self._runtime_state = copy.deepcopy(state) if state is not None else None

    # -- 产物 ---------------------------------------------------------------
    def add_artifact(self, artifact: Artifact) -> None:
        self._artifacts.append(artifact)

    def artifacts_for(self, operator_id: int) -> List[Artifact]:
        return [a for a in self._artifacts if a.producer_id == operator_id]

    # -- 状态查询 ------------------------------------------------------------
    def result_for(self, operator_id: int) -> Optional[OperatorResult]:
        """按算子 id 取最近一次执行结果；不存在返回 None。"""
        for result in reversed(self._results):
            if result.operator_id == operator_id:
                return result
        return None

    def degraded_operator_ids(self) -> List[int]:
        return sorted(self._degradations.keys())

    # -- 导出 ---------------------------------------------------------------
    @property
    def results(self) -> List[OperatorResult]:
        return list(self._results)

    @property
    def artifacts(self) -> List[Artifact]:
        return list(self._artifacts)

    @property
    def degradations(self) -> Dict[int, List[str]]:
        return {k: list(v) for k, v in self._degradations.items()}

    def snapshot(self) -> Dict[str, Any]:
        return {
            "mode": self.mode,
            "operator_ids": sorted(self._outputs.keys()),
            "result_count": len(self._results),
            "artifacts_count": len(self._artifacts),
            "degradations": self.degradations,
            "degraded_operator_ids": self.degraded_operator_ids(),
            "runtime_state": copy.deepcopy(self._runtime_state),
        }
