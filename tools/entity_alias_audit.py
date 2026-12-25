#!/usr/bin/env python3
"""本地实体 / 别名 / 冲突巡检（R8 · C3）。

离线纯标准库 CLI：读入实体清单 JSON（全部为虚构巡检数据），输出可复算报告。

输入格式（文件路径或 stdin）::

    {"entities": [
        {"id": "E1", "name": "样例甲", "aliases": ["甲"], "attributes": {"tier": "A"}},
        {"id": "E2", "name": "样例乙", "aliases": ["甲"], "attributes": {}}
    ]}

检出两类冲突：
- ``alias_collision``：同一别名（或实体名）映射到多个不同实体 id；
- ``attribute_conflict``：同一实体 id 在输入中出现多次，同一属性键取值不一致。

用法::

    python3 tools/entity_alias_audit.py entities.json
    python3 tools/entity_alias_audit.py entities.json --out receipts/entity-audit.json
    cat entities.json | python3 tools/entity_alias_audit.py

退出码：0 = 无冲突；1 = 有冲突；2 = 输入非法。
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Dict, List

SCHEMA = "AGENTOS-ENTITY-ALIAS-AUDIT-V1"


def audit_entities(entities: List[Dict[str, Any]]) -> Dict[str, Any]:
    """对实体清单做确定性巡检，返回可复算报告。"""
    alias_map: Dict[str, List[str]] = {}
    seen: Dict[str, Dict[str, Any]] = {}
    attribute_conflicts: List[Dict[str, Any]] = []

    for entity in entities:
        entity_id = str(entity.get("id", "")).strip()
        if not entity_id:
            continue
        name = str(entity.get("name", "")).strip()
        aliases = [str(a).strip() for a in (entity.get("aliases") or []) if str(a).strip()]
        attributes = dict(entity.get("attributes") or {})

        if entity_id in seen:
            previous = seen[entity_id]
            for key in sorted(set(previous["attributes"]) | set(attributes)):
                old_value = previous["attributes"].get(key)
                new_value = attributes.get(key)
                if key in previous["attributes"] and key in attributes and old_value != new_value:
                    attribute_conflicts.append(
                        {
                            "type": "attribute_conflict",
                            "entity_id": entity_id,
                            "attribute": key,
                            "values": [old_value, new_value],
                        }
                    )
            previous["attributes"].update(attributes)
            previous["names"].add(name)
            previous["aliases"].update(aliases)
        else:
            seen[entity_id] = {
                "attributes": dict(attributes),
                "names": {name} if name else set(),
                "aliases": set(aliases),
            }

    # 别名映射：实体名与别名都指向实体 id
    for entity_id, info in seen.items():
        for label in sorted(info["names"] | info["aliases"]):
            if label:
                alias_map.setdefault(label, [])
                if entity_id not in alias_map[label]:
                    alias_map[label].append(entity_id)

    alias_collisions = [
        {
            "type": "alias_collision",
            "label": label,
            "entity_ids": sorted(ids),
        }
        for label, ids in sorted(alias_map.items())
        if len(set(ids)) > 1
    ]

    conflicts = sorted(
        alias_collisions + attribute_conflicts,
        key=lambda c: json.dumps(c, ensure_ascii=False, sort_keys=True),
    )
    return {
        "schema": SCHEMA,
        "entity_count": len(seen),
        "alias_map": {label: sorted(set(ids)) for label, ids in sorted(alias_map.items())},
        "conflicts": conflicts,
        "conflict_count": len(conflicts),
    }


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="本地实体/别名/冲突巡检（离线）")
    parser.add_argument("input", nargs="?", help="实体清单 JSON 文件路径；缺省读 stdin")
    parser.add_argument("--out", help="报告输出文件路径；缺省写 stdout")
    args = parser.parse_args(argv)

    try:
        if args.input:
            with open(args.input, "r", encoding="utf-8") as fh:
                payload = json.load(fh)
        else:
            payload = json.load(sys.stdin)
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": f"输入非法: {exc}"}, ensure_ascii=False), file=sys.stderr)
        return 2

    entities = payload.get("entities") if isinstance(payload, dict) else None
    if not isinstance(entities, list):
        print(
            json.dumps({"error": "输入缺少 entities 数组"}, ensure_ascii=False),
            file=sys.stderr,
        )
        return 2

    report = audit_entities(entities)
    output = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(output)
        print(f"report written: {args.out}", file=sys.stderr)
    else:
        print(output, end="")
    return 1 if report["conflict_count"] else 0


if __name__ == "__main__":
    sys.exit(main())
