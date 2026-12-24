"""算子 10 · 因果链溯源回溯（ACTIVE-LOCAL）。

反向回溯因果链并标注边强度权重。
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import get_input, upstream


class Op10CausalTraceback(Operator):
    operator_id = 10

    def run(self, context: Context) -> OperatorResult:
        entities: List[Dict[str, Any]] = upstream(context, 9, "entities", [])
        edges: List[Dict[str, Any]] = get_input(context, "edges", [])

        graph: Dict[str, List[tuple[str, float]]] = defaultdict(list)
        for edge in edges:
            graph[edge["source"]].append((edge["target"], float(edge.get("weight", 0.5))))

        chains: List[Dict[str, Any]] = []
        entity_ids = [e["global_id"] for e in entities] or list(graph.keys())

        for start in entity_ids:
            path: List[str] = [start]
            strengths: List[float] = []
            current = start
            visited = {start}
            while current in graph:
                nxt, weight = graph[current][0]
                if nxt in visited:
                    break
                path.append(nxt)
                strengths.append(weight)
                visited.add(nxt)
                current = nxt
            if len(path) > 1:
                chains.append({"path": path, "edge_strengths": strengths})

        return self._make_result({"chains": chains})
