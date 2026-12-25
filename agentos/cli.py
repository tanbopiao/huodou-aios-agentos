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

import hashlib

from .core.audit import AuditLog
from .core.health import export_health
from .core.iteration import RoundIteration
from .core.meta_loop import MetaLoop
from .core.pipeline import Pipeline
from .core.repair_round import RepairRound
from .core.registry import Registry, get_registry
from .core.runtime_gate import BudgetConfig, CompletionJudge, RuntimeBudget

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


def _artifact_digest(artifact) -> str:
    """产物规范化哈希：payload 按键排序序列化后取 sha256。

    约定：产物哈希是"证据绑定"的锚点，必须可复算、与机器相关因素无关
    （不含时间戳、内存地址、随机序），否则下游无法独立复核。
    """
    payload = json.dumps(
        artifact.payload, ensure_ascii=False, sort_keys=True, default=str
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _evidence_block(context, audit, budget, tests_green: bool) -> dict:
    """R1 · E2E 证据绑定：产物哈希 / 来源算子 / 审计事件数 / 预算状态 / 阻塞清单。

    与 CompletionJudge 共用同一份证据，避免"报告说完成、判定说未完成"的双口径。
    """
    artifacts = [
        {
            "key": a.key,
            "producer_id": a.producer_id,
            "schema_name": a.schema_name,
            "sha256": _artifact_digest(a),
        }
        for a in context.artifacts
    ]
    blockers = sorted(str(k) for k in (context.degradations or {}).keys())
    verdict = CompletionJudge().evaluate(
        artifacts=artifacts,
        evidence=artifacts,
        blockers=blockers,
        tests_green=tests_green,
        config_valid=True,
    )
    return {
        "schema": "AGENTOS-E2E-EVIDENCE-BINDING-V1",
        "artifacts": artifacts,
        "artifacts_count": len(artifacts),
        "audit_height": audit.event_count,
        "budget": budget.status() if budget else None,
        "blockers": blockers,
        "tests_green": tests_green,
        "completion": verdict.to_dict(),
    }


def cmd_run(args: argparse.Namespace) -> int:
    audit = AuditLog()
    # 预算轮次缺省值必须覆盖注册表算子数：骨架期默认 12 轮会把 27 算子流水线
    # 在第 12 轮截断，输出看似"跑完"实为预算停止，属真实缺陷（2026-12-25 修）。
    registry = _build_registry()
    op_count = sum(len(v) for v in registry.by_layer().values())
    max_rounds = args.budget_rounds if args.budget_rounds else max(12, op_count + 2)
    budget = RuntimeBudget(
        BudgetConfig(
            max_rounds=max_rounds,
            timeout_seconds=args.budget_seconds,
        )
    )
    pipeline = Pipeline(audit=audit, mode=args.mode, budget=budget)
    context = pipeline.run(_synthetic_inputs())
    summary = {
        "mode": pipeline.mode,
        "executed": len(context.results),
        "degradations": context.degradations,
        "audit_height": audit.event_count,
        "context": context.snapshot(),
        "evidence": _evidence_block(context, audit, budget, args.tests_green),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def cmd_meta_loop(args: argparse.Namespace) -> int:
    audit = AuditLog()
    registry = _build_registry()
    op_count = sum(len(v) for v in registry.by_layer().values())
    budget = RuntimeBudget(
        BudgetConfig(
            max_rounds=max(12, op_count + 2),
            timeout_seconds=args.budget_seconds,
        )
    )
    pipeline = Pipeline(registry=registry, audit=audit, budget=budget)
    context = pipeline.run(_synthetic_inputs())
    loop = MetaLoop(
        pipeline=pipeline,
        audit=audit,
        context=context,
        config={"runtime": {"network_access": False}},
    )
    result = loop.run({**_synthetic_inputs(), "tests_green": args.tests_green})
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    return 0


def cmd_repair_round(args: argparse.Namespace) -> int:
    audit = AuditLog()
    registry = _build_registry()
    op_count = sum(len(v) for v in registry.by_layer().values())
    budget = RuntimeBudget(
        BudgetConfig(
            max_rounds=max(12, op_count + 2),
            timeout_seconds=args.budget_seconds,
        )
    )
    pipeline = Pipeline(registry=registry, audit=audit, budget=budget)
    context = pipeline.run(_synthetic_inputs())
    validation = registry.validate()
    checks = [
        {
            "name": "registry_topology",
            "pass": validation["ok"],
            "blockers": validation["errors"],
            "evidence": validation,
        }
    ]
    repair = RepairRound(audit=audit)
    result = repair.run(checks, context=context)
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    return 0


def cmd_iterate(args: argparse.Namespace) -> int:
    repo_root = Path(__file__).resolve().parents[1]
    state_path = Path(args.state) if args.state else repo_root / "roadmap" / "round-state.json"
    if state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
    else:
        state = {"rounds": []}
    result = RoundIteration(state).select()
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    return 0


def cmd_health(args: argparse.Namespace) -> int:
    registry = _build_registry()
    audit = AuditLog()
    health = export_health(registry, audit)
    print(json.dumps(health, ensure_ascii=False, indent=2))
    return 0 if health["ok"] else 1


def cmd_model_status(args: argparse.Namespace) -> int:
    from .core.connectors.byom import BYOMModelAdapter

    adapter = BYOMModelAdapter()
    print(json.dumps(adapter.contract(), ensure_ascii=False, indent=2))
    return 0


def cmd_model_check(args: argparse.Namespace) -> int:
    from .core.connectors.byom import BYOMModelAdapter

    adapter = BYOMModelAdapter()
    try:
        result = adapter.check()
    except Exception as exc:  # noqa: BLE001 - CLI 边界统一转 JSON 输出
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agentos", description="火斗云智AIOS AgentOS 骨架 CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_reg = sub.add_parser("registry", help="算子注册表")
    p_reg.add_subparsers(dest="registry_command", required=True).add_parser("list")

    sub.add_parser("validate", help="拓扑完整性校验")
    p_run = sub.add_parser("run", help="内置合成夹具跑一遍流水线")
    p_run.add_argument("--mode", choices=["light", "deep"], default="light")
    p_run.add_argument(
        "--budget-rounds",
        type=int,
        default=None,
        help="运行时预算：最大轮次（缺省按注册表算子数推导，避免钳制流水线截断）",
    )
    p_run.add_argument("--budget-seconds", type=float, default=180.0, help="运行时预算：超时秒数")
    p_run.add_argument(
        "--tests-green",
        action="store_true",
        help="调用方已确认 pytest 全绿时传入；缺省不假定测试通过（完成判定会列出该缺项）",
    )
    p_meta = sub.add_parser("meta-loop", help="运行 A1–A9 元自治循环并导出 JSON")
    p_meta.add_argument("--budget-seconds", type=float, default=180.0, help="运行时预算：超时秒数")
    p_meta.add_argument(
        "--tests-green",
        action="store_true",
        help="调用方已确认 pytest 全绿时传入；缺省不假定测试通过",
    )
    p_repair = sub.add_parser("repair-round", help="运行 A8 闸门红本地修复轮并导出 JSON")
    p_repair.add_argument("--budget-seconds", type=float, default=180.0, help="运行时预算：超时秒数")
    p_iterate = sub.add_parser("iterate", help="按依赖与重试上限自驱认领下一轮并导出 JSON")
    p_iterate.add_argument("--state", help="轮次状态 JSON 路径；缺省使用仓库 roadmap/round-state.json")
    sub.add_parser("health", help="导出 JSON 健康状态")
    sub.add_parser("status", help="导出 JSON 状态（health 别名）")
    p_model = sub.add_parser("model", help="自备模型（BYOM）可选插件")
    p_model_sub = p_model.add_subparsers(dest="model_command", required=True)
    p_model_sub.add_parser("status", help="插件契约与启用状态（离线，不触网）")
    p_model_sub.add_parser("check", help="对你的模型端点做一次连通自检（显式触网）")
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
    if args.command == "meta-loop":
        return cmd_meta_loop(args)
    if args.command == "repair-round":
        return cmd_repair_round(args)
    if args.command == "iterate":
        return cmd_iterate(args)
    if args.command in ("health", "status"):
        return cmd_health(args)
    if args.command == "model":
        if args.model_command == "status":
            return cmd_model_status(args)
        return cmd_model_check(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
