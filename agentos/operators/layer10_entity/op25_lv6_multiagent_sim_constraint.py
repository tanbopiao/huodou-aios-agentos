"""算子 25 · Lv6 多主体仿真约束（PARKED-NONBLOCKING）。

仿真运行时与 MDAG 持久化通道未授权；本地只校验角色锚点 / 特征描述符一致性，
``mdag_ref`` 恒为 None；不连接仿真运行时，不写入持久化通道。
"""

from __future__ import annotations

from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import get_input, make_parked_result


class Op25Lv6MultiagentSimConstraint(Operator):
    operator_id = 25

    def run(self, context: Context) -> OperatorResult:
        agents: List[Dict[str, Any]] = get_input(context, "agents", [])

        violations: List[Dict[str, Any]] = []
        for agent in agents:
            agent_id = str(agent.get("agent_id", ""))
            anchor = str(agent.get("anchor", ""))
            traits = agent.get("traits", []) or []
            if not anchor:
                violations.append({"agent_id": agent_id, "detail": "缺少角色锚点"})
            if not traits:
                violations.append({"agent_id": agent_id, "detail": "缺少特征描述符"})

        anchors_ok = not violations

        result = make_parked_result(self, context)
        result.outputs["anchors_ok"] = anchors_ok
        result.outputs["violations"] = violations
        result.outputs["mdag_ref"] = None
        result.extra["simulation_runtime_parked"] = True
        return result
