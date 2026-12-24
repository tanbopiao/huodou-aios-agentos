"""算子注册表：从 seed JSON 运行时加载元数据，并做完整性 / 拓扑校验。

校验规则（与任务规格一致）：
1. 共 27 个算子；
2. id 1..27 唯一且连续；
3. 依赖只引用上游（dep_id < 当前 id）；
4. 依赖图无环；
5. layer 与依赖层级一致（依赖算子的 layer <= 当前 layer；同层依赖允许）；
6. 层序不可倒置（按 layer 升序调度时，下游 layer 不小于上游 layer）；
7. 状态枚举合法、模式合法、schema 字段存在。

算子实现类通过 ``register_operator(operator_cls)`` 装饰器挂载；
注册表内部保存 ``operator_id -> class``，元数据始终来自 seed。
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Type

from ..constants import (
    DEFAULT_MODE,
    DRIFT_THRESHOLDS,
    EXPECTED_OPERATOR_COUNT,
    LAYER_ORDER,
    SEED_PATH,
    VALID_MODES,
    VALID_STATUSES,
)
from .base import Operator, OperatorMetadata

__all__ = ["Registry", "RegistryError", "get_registry"]


class RegistryError(Exception):
    """注册表完整性或拓扑校验失败。"""


class Registry:
    def __init__(self, seed_path: Optional[str] = None) -> None:
        self._seed_path = str(seed_path) if seed_path else str(SEED_PATH)
        self._meta: Dict[int, OperatorMetadata] = {}
        self._classes: Dict[int, Type[Operator]] = {}
        self._raw_seed: Dict[str, Any] = {}
        self._load_seed()

    # -- seed 加载 ----------------------------------------------------------
    def _load_seed(self) -> None:
        with open(self._seed_path, "r", encoding="utf-8") as fh:
            seed = json.load(fh)
        self._raw_seed = seed
        for raw in seed["operators"]:
            meta = OperatorMetadata.from_seed(raw)
            if meta.id in self._meta:
                raise RegistryError(f"算子 id 重复: {meta.id}")
            self._meta[meta.id] = meta

    @property
    def raw_seed(self) -> Dict[str, Any]:
        return self._raw_seed

    # -- 注册装饰器 ---------------------------------------------------------
    def register(self, operator_cls: Type[Operator]) -> Type[Operator]:
        # 类上由 pipeline 装配阶段绑定 meta；此处先记录占位 id 约定：
        # 子类以类属性 ``operator_id`` 或在 bind 阶段按 code 匹配。
        op_id = getattr(operator_cls, "operator_id", None)
        if op_id is None:
            raise RegistryError(
                f"算子类 {operator_cls.__name__} 缺少 operator_id 类属性"
            )
        if op_id not in self._meta:
            raise RegistryError(f"算子 id {op_id} 在 seed JSON 中不存在")
        self._classes[op_id] = operator_cls
        return operator_cls

    # -- 访问 ---------------------------------------------------------------
    def metadata(self, operator_id: int) -> OperatorMetadata:
        if operator_id not in self._meta:
            raise RegistryError(f"未知算子 id: {operator_id}")
        return self._meta[operator_id]

    def all_metadata(self) -> List[OperatorMetadata]:
        return [self._meta[i] for i in sorted(self._meta.keys())]

    def operator_class(self, operator_id: int) -> Optional[Type[Operator]]:
        return self._classes.get(operator_id)

    def instantiate(self, operator_id: int) -> Operator:
        meta = self.metadata(operator_id)
        cls = self._classes.get(operator_id)
        if cls is None:
            raise RegistryError(f"算子实现类未注册: id={operator_id} code={meta.code}")
        return cls(meta)

    # -- 完整性 / 拓扑校验 ---------------------------------------------------
    def validate(self) -> Dict[str, Any]:
        errors: List[str] = []
        warnings: List[str] = []

        # 1. 数量
        if len(self._meta) != EXPECTED_OPERATOR_COUNT:
            errors.append(
                f"算子数量 {len(self._meta)} != 期望 {EXPECTED_OPERATOR_COUNT}"
            )

        # 2. id 唯一且连续 1..27
        ids = sorted(self._meta.keys())
        expected_ids = list(range(1, EXPECTED_OPERATOR_COUNT + 1))
        if ids != expected_ids:
            errors.append(f"算子 id 序列异常: {ids}")

        # 3/5/6. 依赖合法性、层级一致、层序不倒置
        for meta in self.all_metadata():
            if meta.status not in VALID_STATUSES:
                errors.append(f"id={meta.id} 状态非法: {meta.status}")
            mode_default = meta.modes.get("default", DEFAULT_MODE)
            if mode_default not in VALID_MODES:
                errors.append(f"id={meta.id} 默认模式非法: {mode_default}")
            if not meta.input_schema or not meta.output_schema:
                errors.append(f"id={meta.id} schema 缺失")
            for dep_id in meta.depends_on:
                if dep_id not in self._meta:
                    errors.append(f"id={meta.id} 依赖不存在的算子 {dep_id}")
                    continue
                dep_meta = self._meta[dep_id]
                # 3. 上游 id 必须更小（编号即拓扑序）
                if dep_id >= meta.id:
                    errors.append(
                        f"id={meta.id} 依赖非上游算子 {dep_id}（依赖 id 必须小于当前 id）"
                    )
                # 5. 依赖层级不得高于当前层（同层允许）
                if dep_meta.layer > meta.layer:
                    errors.append(
                        f"id={meta.id}(L{meta.layer}) 依赖高层算子 {dep_id}(L{dep_meta.layer})"
                    )

        # 4. 无环（依赖边 dep -> current；按 id 升序天然无环，仍做 DFS 兜底）
        self._check_acyclic(errors)

        # 层序集合与 seed 一致
        seed_layers = [l["layer"] for l in self._raw_seed.get("layers", [])]
        if seed_layers != LAYER_ORDER:
            warnings.append("seed layers 与 constants LAYER_ORDER 不完全一致")

        return {
            "ok": not errors,
            "errors": errors,
            "warnings": warnings,
            "operator_count": len(self._meta),
            "layers": LAYER_ORDER,
            "drift_thresholds": DRIFT_THRESHOLDS,
        }

    def _check_acyclic(self, errors: List[str]) -> None:
        # 颜色法 DFS：0=未访问 1=访问中 2=完成
        color: Dict[int, int] = {i: 0 for i in self._meta}

        def visit(node: int, stack: List[int]) -> None:
            color[node] = 1
            meta = self._meta[node]
            for dep_id in meta.depends_on:
                if dep_id not in color:
                    continue
                if color[dep_id] == 1:
                    cycle = " -> ".join(str(x) for x in stack + [dep_id])
                    errors.append(f"依赖图存在环: {cycle}")
                    return
                if color[dep_id] == 0:
                    visit(dep_id, stack + [dep_id])
            color[node] = 2

        for op_id in self._meta:
            if color[op_id] == 0:
                visit(op_id, [op_id])

    # -- 分组导出 -----------------------------------------------------------
    def by_layer(self) -> Dict[int, List[OperatorMetadata]]:
        grouped: Dict[int, List[OperatorMetadata]] = {l: [] for l in LAYER_ORDER}
        for meta in self.all_metadata():
            grouped.setdefault(meta.layer, []).append(meta)
        for layer in grouped:
            grouped[layer].sort(key=lambda m: m.id)
        return grouped

    def status_groups(self) -> Dict[str, List[int]]:
        groups: Dict[str, List[int]] = {}
        for meta in self.all_metadata():
            groups.setdefault(meta.status, []).append(meta.id)
        return groups

    def topological_order(self) -> List[OperatorMetadata]:
        """按 layer 升序、层内 id 升序返回调度序列（与 pipeline 执行顺序一致）。"""
        ordered: List[OperatorMetadata] = []
        for layer in LAYER_ORDER:
            ordered.extend(
                sorted(
                    (m for m in self.all_metadata() if m.layer == layer),
                    key=lambda m: m.id,
                )
            )
        return ordered

    def connector_contracts(self) -> List[Dict[str, Any]]:
        """外部适配器占位契约摘要（不触网、不持有凭据），供健康检查与契约测试使用。"""
        return [
            {
                "name": "external_database",
                "status": "PARKED-NONBLOCKING",
                "blocked_capability": "业务数据库连接与查询",
                "pending_authorization": "AIOS-7",
            },
            {
                "name": "vector_store_rag",
                "status": "PARKED-NONBLOCKING",
                "blocked_capability": "向量库写入与检索增强",
                "pending_authorization": "AIOS-9",
            },
            {
                "name": "remote_ledger",
                "status": "PARKED-NONBLOCKING",
                "blocked_capability": "远端账本 / 飞书资源对账",
                "pending_authorization": "AIOS-16",
            },
            {
                "name": "mcp_gateway",
                "status": "PARKED-NONBLOCKING",
                "blocked_capability": "MCP 工具协议网关",
                "pending_authorization": "AIOS-6",
            },
            {
                "name": "a2a_agent_channel",
                "status": "PARKED-NONBLOCKING",
                "blocked_capability": "A2A 跨主体消息通道",
                "pending_authorization": "AIOS-6",
            },
        ]


# 进程级单例（pipeline / cli / tests 通过 get_registry 获取）
_registry: Optional[Registry] = None


def get_registry(seed_path: Optional[str] = None) -> Registry:
    global _registry
    if _registry is None or seed_path is not None:
        _registry = Registry(seed_path)
    return _registry
