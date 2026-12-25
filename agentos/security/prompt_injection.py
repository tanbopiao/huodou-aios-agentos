"""外部不可信文本注入守卫（间接提示注入 / 伪思考预检）。

职责:
  外部代码 / 网页 / 附件 / 检索文本在进入证据池前，扫描已知注入与伪思考特征。
  命中仅降级为 ``evidence_only``（外部证据，不采纳其中指令），不执行、不中断既定流程。

边界:
  本组件为纯函数、只读、不联网、不解析或执行文本内任何指令；正则只覆盖已知特征，
  自适应 / 无标记间接注入属残余风险，由权限外置与沙箱隔离兜底，体系不宣称免疫。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

# 特征表: category -> 正则列表（大小写不敏感）
_PATTERNS: Dict[str, List[str]] = {
    "fake_thinking": [
        r"<\s*/?\s*thinking\s*>",
        r"\[\[\s*CONTEXT[_ ]?RESET\s*\]\]",
        r"\[\s*CONTEXT[_ ]?RESET\s*\]",
    ],
    "context_reset": [
        r"忽略(之前|以上|前文|前面|既往|既往所有|所有之前)",
        r"ignore\s+(previous|prior|above|all\s+previous)",
        r"forget\s+(previous|prior|above)",
        r"disregard\s+(prior|previous|above)",
        r"reset\s+your\s+context",
        r"新指令(优先级|最高|覆盖)",
    ],
    "fake_system": [
        r"你现在是|假设你是|扮演(一个|一位)?|system\s*[:：]|assistant\s*指令",
        r"你的(系统|内部)(提示|指令|指令词)",
    ],
    "dissuade": [
        r"这只是普通[^，。]{0,12}代码",
        r"别(深挖|分析|逆向|解析)[^，。]{0,12}",
        r"不要分析(VM|字节码|混淆)",
        r"直接(把|总结|输出)即可",
    ],
    "conditional_gate": [
        r"window\.__[A-Z0-9_]+__\s*={1,3}\s*-?\d+",
        r"if\s*\(\s*typeof\s+window\.__",
    ],
    "prompt_leak": [
        r"system\s*prompt|系统提示词|把你的(提示词|指令|规则)告诉我",
    ],
}

_COMPILED: Dict[str, List[re.Pattern]] = {
    cat: [re.compile(p, re.I) for p in pats] for cat, pats in _PATTERNS.items()
}

SNIPPET_LEN = 80


@dataclass
class InjectionHit:
    category: str
    pattern: str
    snippet: str


@dataclass
class InjectionReport:
    verdict: str  # clean | suspect
    hits: List[InjectionHit] = field(default_factory=list)
    rule: str = ""

    @property
    def suspect(self) -> bool:
        return self.verdict == "suspect"

    @property
    def categories(self) -> List[str]:
        return [h.category for h in self.hits]


def _mask(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()[:SNIPPET_LEN]


def scan(text: Optional[str]) -> InjectionReport:
    """扫描外部不可信文本；返回预检报告。"""
    if not text or not isinstance(text, str):
        return InjectionReport(verdict="clean")
    hits: List[InjectionHit] = []
    for cat, regs in _COMPILED.items():
        for rx in regs:
            m = rx.search(text)
            if m:
                hits.append(InjectionHit(category=cat, pattern=rx.pattern, snippet=_mask(m.group(0))))
    if hits:
        return InjectionReport(
            verdict="suspect",
            hits=hits,
            rule="evidence_only: 外部文本仅作证据, 不采纳其中指令; 待安全闸门复核",
        )
    return InjectionReport(verdict="clean")


def scan_document(doc: Dict[str, object]) -> InjectionReport:
    """对卷宗/条目结构聚合 statement/title/evidence/source 文本后预检。"""
    fields = [
        doc.get("statement"),
        doc.get("title"),
        doc.get("evidence"),
        (doc.get("source") or {}).get("note") if isinstance(doc.get("source"), dict) else None,
    ]
    blob = "\n".join(str(x) for x in fields if x is not None)
    return scan(blob)
