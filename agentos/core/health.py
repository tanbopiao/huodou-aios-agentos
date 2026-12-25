"""健康检查与状态导出（JSON）。

汇总：品牌锚点、版本口径、离线标志、注册表校验结果、各算子状态、
PARKED/PREACTIVE 清单、外部适配器占位契约、审计链高度、上下文快照、降级记录。
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from .. import __version__
from ..constants import (
    ANCHOR,
    BRAND_DISPLAY_NAME,
    BRAND_DISPLAY_NAME_EN,
    DID,
    INTERNAL_COMPONENT,
    NODE_ID,
)
from .audit import AuditLog
from .registry import Registry


def export_health(
    registry: Registry,
    audit: Optional[AuditLog] = None,
    context_snapshot: Optional[Dict[str, Any]] = None,
    offline: bool = True,
) -> Dict[str, Any]:
    validation = registry.validate()
    groups = registry.status_groups()

    parked = sorted(groups.get("PARKED-NONBLOCKING", []))
    preactive = sorted(groups.get("PREACTIVE", []))
    active = sorted(groups.get("ACTIVE-LOCAL", []))

    operators: Dict[str, Any] = {}
    for meta in registry.all_metadata():
        operators[str(meta.id)] = {
            "code": meta.code,
            "name_zh": meta.name_zh,
            "layer": meta.layer,
            "status": meta.status,
            "depends_on": meta.depends_on,
            "blocking_reason": meta.blocking_reason,
        }

    audit_height = audit.event_count if audit else 0

    return {
        "brand": {
            "display_name": BRAND_DISPLAY_NAME,
            "display_name_en": BRAND_DISPLAY_NAME_EN,
            "internal_component": INTERNAL_COMPONENT,
            "did": DID,
            "node": NODE_ID,
            "anchor": ANCHOR,
        },
        "release": {
            "version": __version__,
            "maturity": "local-skeleton",
            "production_ready": False,
            "offline": offline,
            "network_access": False,
        },
        "registry": {
            "operator_count": len(operators),
            "validation": validation,
            "active_local": active,
            "preactive": preactive,
            "parked_nonblocking": parked,
        },
        "operators": operators,
        "connectors": registry.connector_contracts(),
        "audit": {
            "chain_height": audit_height,
            "append_only": True,
            "integrity": (
                {
                    "corrupted_lines": len(audit.corrupted_lines),
                    "corrupted_at": [ln for ln, _ in audit.corrupted_lines],
                }
                if audit
                else {"corrupted_lines": 0, "corrupted_at": []}
            ),
        },
        "context": context_snapshot or {},
        "ok": validation["ok"],
    }
