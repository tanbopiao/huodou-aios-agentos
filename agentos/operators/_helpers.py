"""算子共享辅助：上游产物读取、占位契约结果构造。

算子实现类通过 ``operator_id`` 类属性与 seed JSON 元数据绑定；
本模块不复制算子台账。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..core.base import Operator, OperatorResult
from ..core.context import Context


def get_input(context: Context, key: str, default: Any = None) -> Any:
    """读取顶层流水线输入（pipeline 将 inputs 挂到 operator_id=0）。"""
    return context.get_output(0, key, default)


def upstream(context: Context, op_id: int, key: str, default: Any = None) -> Any:
    return context.get_output(op_id, key, default)


def placeholder_output(output_schema: Dict[str, Any]) -> Dict[str, Any]:
    """按 output_schema 顶层键生成空占位契约（PARKED 算子使用）。"""
    output: Dict[str, Any] = {}
    for key, value in output_schema.items():
        if isinstance(value, list):
            output[key] = []
        elif isinstance(value, dict):
            output[key] = {}
        else:
            output[key] = None
    return output


def make_parked_result(operator: Operator, context: Context) -> OperatorResult:
    outputs = placeholder_output(operator.meta.output_schema)
    result = OperatorResult(
        operator_id=operator.meta.id,
        code=operator.meta.code,
        status=operator.meta.status,
        outputs=outputs,
        degraded=False,
        warnings=[operator.meta.blocking_reason or "算子处于 PARKED-NONBLOCKING 边界"],
        blocking_reason=operator.meta.blocking_reason,
        extra={"parked": True, "contract_only": True},
    )
    return result


def make_preactive_result(
    operator: Operator,
    outputs: Dict[str, Any],
    warnings: Optional[List[str]] = None,
) -> OperatorResult:
    """PREACTIVE 算子结果：evolution_state 强制 preactive，禁止 measured。"""
    return OperatorResult(
        operator_id=operator.meta.id,
        code=operator.meta.code,
        status=operator.meta.status,
        outputs=outputs,
        degraded=False,
        warnings=list(warnings or []),
        blocking_reason=operator.meta.blocking_reason,
        evolution_state="preactive",
        extra={"preactive": True, "closed_loop": False},
    )
