"""AgentOS 命令行入口：registry / validate / run / health / status。

用法：
    python -m agentos.cli registry list
    python -m agentos.cli validate
    python -m agentos.cli run
    python -m agentos.cli health
    python -m agentos.cli status
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from .core.audit import AuditLog
from .core.health import export_health
from .core.pipeline import Pipeline
from .core.registry import Registry, get_registry

# 导入算子实现并注册（副作用：填充 registry._classes）
from . import operators  # noqa: F401


def _build_registry() -> Registry:
    return get_registry()


def cmd_registry_list(args: argparse.Namespace) -> int:
    registry = _build_registry()
    groups = registry.status_groups()
    header = f"{'ID':>3} {'CODE':<34} {'L':>2} {'STATUS':<22} DEP"
    print(header)
    print("-" * len(header))
    for meta in registry.all_metadata():
        dep = ",".join(str(d) for d in meta.depends_on) or "-"
        print(
            f"{meta.id:>3} {meta.code:<34} {meta.layer:>2} {meta.status:<22} {dep}"
        )
    print("-" * len(header))
    print(
        f"total={len(groups and registry.all_metadata())} "
        f"active={len(groups.get('ACTIVE-LOCAL', []))} "
        f"preactive={len(groups.get('PREACTIVE', []))} "
        f"parked={len(groups.get('PARKED-NONBLOCKING', []))}"
    )
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    registry = _build_registry()
    result = registry.validate()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


def _synthetic_inputs() -> Dict[str, Any]:
    """内置合成夹具（虚构数据，标注 SYNTHETIC）。"""
    return {
        "fragments": [
            {"id": "F1", "text": "节点 ZR-NODE-DC2E51C0 心跳每小时记录一次", "kind_hint": "fact"},
            {"id": "F2", "text": "漂移率可能随版本迭代上升", "kind_hint": None},
            {"id": "F3", "text": "建议优先加固审计链完整性", "kind_hint": None},
        ],
        "external_sources": [
            {"source_id": "S1", "fact": "节点心跳记录"},
            {"source_id": "S2", "fact": "版本迭代"},
        ],
        "baseline": [
            {"id": "V1", "vector": [1.0, 0.0, 0.0]},
            {"id": "V2", "vector": [0.0, 1.0, 0.0]},
        ],
        "current": [
            {"id": "V1", "vector": [1.05, 0.02, 0.0]},
            {"id": "V2", "vector": [0.05, 1.0, 0.03]},
        ],
        "edges": [
            {"source": "A", "target": "B", "weight": 0.7},
            {"source": "B", "target": "C", "weight": 0.6},
        ],
        "aliases": [{"alias": "节点", "canonical": "ZR-NODE-DC2E51C0"}],
        "options": [
            {"option_id": "O1", "interest": 0.8, "risk": 0.3, "cost": 0.4},
            {"option_id": "O2", "interest": 0.6, "risk": 0.5, "cost": 0.6},
        ],
        "risk_signals": [
            {"option_id": "O1", "category": "technical", "level": "yellow"},
            {"option_id": "O2", "category": "financial", "level": "orange"},
        ],
        "branches": [
            {"branch_id": "BR1", "violations": ["rule_mismatch"]},
            {"branch_id": "BR2", "violations": []},
        ],
        "threshold": 1,
        "rule_domains": [
            {"agent_id": "A1", "rules": ["truth:no_hallucination", "audit:append_only"]}
        ],
        "allowed_domains": {"A1": ["truth", "audit"]},
        "_marker": "[SYNTHETIC-FICTIONAL]",
    }


def cmd_run(args: argparse.Namespace) -> int:
    audit = AuditLog()
    pipeline = Pipeline(audit=audit, mode=args.mode)
    context = pipeline.run(_synthetic_inputs())
    summary = {
        "mode": pipeline.mode,
        "executed": len(context.results),
        "degradations": context.degradations,
        "audit_height": audit.event_count,
        "context": context.snapshot(),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def cmd_health(args: argparse.Namespace) -> int:
    registry = _build_registry()
    audit = AuditLog()
    health = export_health(registry, audit)
    print(json.dumps(health, ensure_ascii=False, indent=2))
    return 0 if health["ok"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agentos", description="火斗云智AIOS AgentOS 骨架 CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_reg = sub.add_parser("registry", help="算子注册表")
    p_reg.add_subparsers(dest="registry_command", required=True).add_parser("list")

    sub.add_parser("validate", help="拓扑完整性校验")
    p_run = sub.add_parser("run", help="内置合成夹具跑一遍流水线")
    p_run.add_argument("--mode", choices=["light", "deep"], default="light")
    sub.add_parser("health", help="导出 JSON 健康状态")
    sub.add_parser("status", help="导出 JSON 状态（health 别名）")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "registry":
        return cmd_registry_list(args)
    if args.command == "validate":
        return cmd_validate(args)
    if args.command == "run":
        return cmd_run(args)
    if args.command in ("health", "status"):
        return cmd_health(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
