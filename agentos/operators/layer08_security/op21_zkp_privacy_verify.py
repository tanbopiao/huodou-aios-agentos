"""算子 21 · ZKP 隐私校验（PARKED-NONBLOCKING）。

完整证明电路与可信设置未引入；本地只做承诺哈希一致性校验（``security.zkp``），
证明生成 / 证明校验接口保持占位；不引入可信设置，不输出零知识证明结论。
"""

from __future__ import annotations

from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from ...security.zkp import verify_commitments
from .._helpers import get_input, make_parked_result


class Op21ZkpPrivacyVerify(Operator):
    operator_id = 21

    def run(self, context: Context) -> OperatorResult:
        commitments: List[Dict[str, Any]] = get_input(context, "commitments", [])
        proof: Dict[str, Any] = get_input(context, "proof", {})
        public_inputs = proof.get("public_inputs", {}) if isinstance(proof, dict) else {}

        checks = verify_commitments(commitments, public_inputs)
        violations = [
            f"{check.subject_id}: {violation}"
            for check in checks
            for violation in check.violations
        ]
        verified = all(check.verified for check in checks) if commitments else False

        result = make_parked_result(self, context)
        result.outputs["verified"] = verified
        result.outputs["violations"] = violations
        result.extra["proof_generation_parked"] = True
        return result
