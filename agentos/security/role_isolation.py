"""角色元规则域隔离校验。

规则命名约定：``<DOMAIN>:<rule>``，例如 ``truth:no_hallucination``、
``governance:audit_only_append``。每个角色（agent）声明允许域集合；
规则所属域不在允许集合内即判定为跨域泄漏。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class Leak:
    agent_id: str
    leaked_rule: str
    rule_domain: str


@dataclass
class IsolationReport:
    isolated: bool
    cross_domain_leaks: List[Leak] = field(default_factory=list)


def parse_rule(rule: str) -> tuple[str, str]:
    if ":" in rule:
        domain, name = rule.split(":", 1)
        return domain.strip(), name.strip()
    return "undefined", rule


def check_isolation(
    rule_domains: List[Dict[str, object]],
    allowed_domains: Optional[Dict[str, List[str]]] = None,
) -> IsolationReport:
    """rule_domains: [{agent_id, rules: [...]}]；allowed_domains: agent_id -> [domain]。"""
    allowed_domains = allowed_domains or {}
    leaks: List[Leak] = []
    for entry in rule_domains:
        agent_id = str(entry["agent_id"])
        rules = entry.get("rules", [])
        allowed = set(allowed_domains.get(agent_id, []))
        for rule in rules:
            domain, _name = parse_rule(str(rule))
            if allowed and domain not in allowed:
                leaks.append(
                    Leak(agent_id=agent_id, leaked_rule=str(rule), rule_domain=domain)
                )
    return IsolationReport(isolated=not leaks, cross_domain_leaks=leaks)
