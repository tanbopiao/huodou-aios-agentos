"""凭据 600 权限约束、指纹 / 末四位展示、禁止明文回显与落盘。

- 凭据原文只在调用方内存中短暂存在；本模块对外只暴露指纹（SHA-256 截断）与末四位。
- 任何日志 / 结果 / 落盘记录都不得包含凭据原文。
- 权限标签（600 口径）：owner_read / owner_write / deny_group / deny_other。
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Dict, Optional

from ..constants import CREDENTIAL_MASK, CREDENTIAL_TAIL_LENGTH


class CredentialPolicyError(Exception):
    """违反凭据零回显 / 权限约束。"""


@dataclass(frozen=True)
class CredentialRef:
    """凭据引用：仅指纹 + 末四位 + 权限标签，不含原文。"""

    credential_id: str
    fingerprint: str
    tail: str
    permissions: Dict[str, bool]

    def masked_display(self) -> str:
        return f"{CREDENTIAL_MASK}{self.tail}"

    def to_dict(self) -> Dict[str, object]:
        return {
            "credential_id": self.credential_id,
            "fingerprint": self.fingerprint,
            "tail": self.tail,
            "masked": self.masked_display(),
            "permissions": self.permissions,
        }


# 600 权限口径：仅属主可读写，组 / 其他拒绝
PERMISSIONS_600: Dict[str, bool] = {
    "owner_read": True,
    "owner_write": True,
    "deny_group": True,
    "deny_other": True,
}


def _fingerprint(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()[:16]


def register(credential_id: str, secret: str) -> CredentialRef:
    """登记凭据引用；不保存 secret。重复调用以同一指纹为准。"""
    if not secret:
        raise CredentialPolicyError("凭据原文不能为空")
    tail = secret[-CREDENTIAL_TAIL_LENGTH:] if len(secret) >= CREDENTIAL_TAIL_LENGTH else secret
    return CredentialRef(
        credential_id=credential_id,
        fingerprint=_fingerprint(secret),
        tail=tail,
        permissions=dict(PERMISSIONS_600),
    )


def assert_no_secret(value: object, field_name: str = "value") -> None:
    """递归断言给定对象不含疑似凭据原文；命中即抛异常。"""
    _scan(value, path=field_name)


def _scan(value: object, path: str) -> None:
    if isinstance(value, dict):
        for k, v in value.items():
            if re.search(r"(api[_-]?key|token|secret|password|private)", str(k), re.I):
                raise CredentialPolicyError(f"敏感键不得出现在输出中: {path}.{k}")
            _scan(v, f"{path}.{k}")
    elif isinstance(value, list):
        for idx, v in enumerate(value):
            _scan(v, f"{path}[{idx}]")
    elif isinstance(value, str):
        if re.search(r"(sk-|ghp_|gho_|xox|AKIA)[A-Za-z0-9_-]{12,}", value):
            raise CredentialPolicyError(f"疑似凭据原文不得进入输出: {path}")


def check_permission(ref: CredentialRef, action: str) -> bool:
    """600 权限辅助：仅属主读写动作放行。"""
    allowed = {"read", "write"}
    return action in allowed and ref.permissions["owner_read" if action == "read" else "owner_write"]
