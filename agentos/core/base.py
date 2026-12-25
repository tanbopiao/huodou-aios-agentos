"""算子基类、结果 / 上下文 / 产物数据类。

设计要点：
- Operator 子类只实现 ``run(context) -> OperatorResult``；元数据（id/code/name_zh/...）
  由注册表从 seed JSON 绑定，算子代码内不另写第二份台账。
- OperatorResult 携带状态、输出产物、降级说明与审计依据；凭据原文绝不进入结果。
"""

from __future__ import annotations

import abc
import dataclasses
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Artifact:
    """层间传递的单个产物对象。"""

    key: str
    payload: Any
    producer_id: int
    schema_name: Optional[str] = None
    notes: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "key": self.key,
            "payload": self.payload,
            "producer_id": self.producer_id,
            "schema_name": self.schema_name,
            "notes": self.notes,
        }


@dataclass
class OperatorResult:
    """算子执行结果。"""

    operator_id: int
    code: str
    status: str
    outputs: Dict[str, Any] = field(default_factory=dict)
    artifacts: List[Artifact] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    degraded: bool = False
    blocking_reason: Optional[str] = None
    # PREACTIVE 专用：闭环状态必须保持 preactive，禁止 measured 结论。
    evolution_state: Optional[str] = None
    extra: Dict[str, Any] = field(default_factory=dict)

    def add_warning(self, message: str) -> None:
        self.warnings.append(message)

    def add_artifact(self, artifact: Artifact) -> None:
        self.artifacts.append(artifact)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "operator_id": self.operator_id,
            "code": self.code,
            "status": self.status,
            "outputs": self.outputs,
            "artifacts": [a.to_dict() for a in self.artifacts],
            "warnings": self.warnings,
            "degraded": self.degraded,
            "blocking_reason": self.blocking_reason,
            "evolution_state": self.evolution_state,
            "extra": self.extra,
        }


@dataclass
class OperatorMetadata:
    """从 seed JSON 加载的算子元数据（不可变绑定）。"""

    id: int
    code: str
    name_zh: str
    layer: int
    description: str
    depends_on: List[int]
    status: str
    modes: Dict[str, Any]
    input_schema: Dict[str, Any]
    output_schema: Dict[str, Any]
    local_state: str
    blocking_reason: Optional[str]

    @classmethod
    def from_seed(cls, raw: Dict[str, Any]) -> "OperatorMetadata":
        return cls(
            id=int(raw["id"]),
            code=str(raw["code"]),
            name_zh=str(raw["name_zh"]),
            layer=int(raw["layer"]),
            description=str(raw.get("description", "")),
            depends_on=[int(x) for x in raw.get("depends_on", [])],
            status=str(raw["status"]),
            modes=dict(raw.get("modes", {})),
            input_schema=dict(raw.get("input_schema", {})),
            output_schema=dict(raw.get("output_schema", {})),
            local_state=str(raw.get("local_state", "")),
            blocking_reason=raw.get("blocking_reason"),
        )


class Operator(abc.ABC):
    """所有算子的抽象基类。"""

    meta: OperatorMetadata

    def __init__(self, meta: OperatorMetadata) -> None:
        self.meta = meta

    # -- 便捷访问 -----------------------------------------------------------
    @property
    def id(self) -> int:
        return self.meta.id

    @property
    def code(self) -> str:
        return self.meta.code

    @property
    def status(self) -> str:
        return self.meta.status

    @property
    def layer(self) -> int:
        return self.meta.layer

    @abc.abstractmethod
    def run(self, context: "Context") -> OperatorResult:
        """执行算子；context 提供上游产物与配置访问。"""

    # -- 结果工厂 -----------------------------------------------------------
    def _make_result(
        self,
        outputs: Dict[str, Any],
        degraded: bool = False,
        warnings: Optional[List[str]] = None,
        evolution_state: Optional[str] = None,
        extra: Optional[Dict[str, Any]] = None,
        artifacts: Optional[List[Artifact]] = None,
    ) -> OperatorResult:
        return OperatorResult(
            operator_id=self.meta.id,
            code=self.meta.code,
            status=self.meta.status,
            outputs=outputs,
            artifacts=list(artifacts or []),
            degraded=degraded,
            warnings=list(warnings or []),
            blocking_reason=self.meta.blocking_reason,
            evolution_state=evolution_state,
            extra=dict(extra or {}),
        )
