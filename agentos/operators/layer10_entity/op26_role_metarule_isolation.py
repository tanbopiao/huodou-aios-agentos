"""算子 26 · 角色元规则隔离（ACTIVE-LOCAL）。

检出跨域规则泄漏，输出隔离标志与泄漏清单。
"""

from __future__ import annotations

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from ...security.role_isolation import check_isolation
from .._helpers import get_input


class Op26RoleMetaruleIsolation(Operator):
    operator_id = 26

    def run(self, context: Context) -> OperatorResult:
        rule_domains = get_input(context, "rule_domains", [])
        allowed = get_input(context, "allowed_domains", {})
        report = check_isolation(rule_domains, allowed)

        leaks = [
            {"agent_id": leak.agent_id, "leaked_rule": leak.leaked_rule}
            for leak in report.cross_domain_leaks
        ]
        return self._make_result({"isolated": report.isolated, "cross_domain_leaks": leaks})
