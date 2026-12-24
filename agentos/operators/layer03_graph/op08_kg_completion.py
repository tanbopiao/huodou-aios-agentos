"""算子 08 · 知识图谱补全（PARKED-NONBLOCKING）。

链接预测模型与向量检索资源未授权；本地仅统计孤立节点与图密度，
``predicted_links`` 恒为空，不产出预测链接（不伪造生产结论）。
"""

from __future__ import annotations

from collections import Counter
from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import make_parked_result, upstream


class Op08KgCompletion(Operator):
    operator_id = 8

    def run(self, context: Context) -> OperatorResult:
        triples: List[Dict[str, Any]] = upstream(context, 7, "triples", [])

        node_degree: Counter[str] = Counter()
        edges = 0
        for triple in triples:
            subject = str(triple.get("subject", ""))
            object_ = str(triple.get("object", ""))
            if subject:
                node_degree[subject] += 1
            if object_:
                node_degree[object_] += 1
            if subject and object_:
                edges += 1

        orphan_nodes = sorted(node for node, degree in node_degree.items() if degree == 1)
        node_count = len(node_degree)
        density = (
            round(edges / (node_count * (node_count - 1)), 4) if node_count > 1 else None
        )

        result = make_parked_result(self, context)
        # 本地可计算的离线统计；预测链接仍为空占位。
        result.outputs["orphan_nodes"] = orphan_nodes
        result.outputs["density"] = density
        result.outputs["predicted_links"] = []
        result.extra["local_statistics"] = {
            "node_count": node_count,
            "edge_count": edges,
        }
        return result
