"""权力地图渲染器。

输入：人员（含角色 D/T/B/U + 决策温度）、汇报边、公司名。
输出：Mermaid flowchart（主，可在支持处渲染成图）+ ASCII 树（兜底）。

为什么脚本化：LLM 手画 ASCII 框图对不齐、宽度不一、温度上色靠猜。
Mermaid 节点+classDef 让角色分色、温度进标签，稳定可 diff。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import List, Tuple

# 直接 `python scripts/render_powermap.py` 运行时自举包根，使 `from scripts...` 可 import
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.case_schema import Person

# D/T/B/U 四色：D 绿(决策/推进)、T 蓝(技术)、B 橙(预算)、U 灰(使用)
ROLE_STYLES = {
    "D": "fill:#b6e3a6,stroke:#2e7d32,color:#1b5e20",
    "T": "fill:#a8c8e8,stroke:#1565c0,color:#0d47a1",
    "B": "fill:#f5d08a,stroke:#ef6c00,color:#e65100",
    "U": "fill:#e0e0e0,stroke:#616161,color:#212121",
}


def _node_label(p: Person) -> str:
    role = p.decision_role or "?"
    label = p.name
    if p.title:
        label += f"<br/>{p.title}"
    label += f" · {role}"
    if p.decision_temperature is not None:
        label += f" · {p.decision_temperature}/10"
    return label


def render_powermap_mermaid(people: List[Person],
                            reporting_edges: List[Tuple[str, str]],
                            company_name: str) -> str:
    name_to_id = {p.name: f"P{i}" for i, p in enumerate(people)}
    has_manager = {rep for _, rep in reporting_edges}

    lines = ["flowchart TD"]
    lines.append(f'    C0["{company_name}"]')

    for i, p in enumerate(people):
        lines.append(f'    P{i}["{_node_label(p)}"]')

    # 公司 → 顶层（无上级的人）
    for p in people:
        if p.name not in has_manager:
            lines.append(f"    C0 --> {name_to_id[p.name]}")

    # 汇报边：上级 --> 下属
    for mgr, rep in reporting_edges:
        m_id, r_id = name_to_id.get(mgr), name_to_id.get(rep)
        if m_id and r_id:
            lines.append(f"    {m_id} --> {r_id}")

    # 角色四色
    for role, style in ROLE_STYLES.items():
        lines.append(f"    classDef {role} {style}")
    for i, p in enumerate(people):
        if p.decision_role in ROLE_STYLES:
            lines.append(f"    class P{i} {p.decision_role}")

    return "\n".join(lines)


def _ascii_line(p: Person) -> str:
    role = p.decision_role or "?"
    temp = f" · {p.decision_temperature}/10" if p.decision_temperature is not None else ""
    title = f" — {p.title}" if p.title else ""
    return f"{p.name}{title} [{role}{temp}]"


def render_powermap_ascii(people: List[Person],
                          reporting_edges: List[Tuple[str, str]],
                          company_name: str) -> str:
    children = {}
    for mgr, rep in reporting_edges:
        children.setdefault(mgr, []).append(rep)
    has_manager = {rep for _, rep in reporting_edges}
    person_map = {p.name: p for p in people}
    roots = [p.name for p in people if p.name not in has_manager]

    lines = [f"{company_name}（根）"]

    def walk(names, depth):
        for n in names:
            p = person_map.get(n)
            if not p:
                continue
            indent = "    " * depth
            connector = "└── " if depth > 0 else ""
            lines.append(f"{indent}{connector}{_ascii_line(p)}")
            walk(children.get(n, []), depth + 1)

    walk(roots, 0)
    return "\n".join(lines)


def render_powermap(people: List[Person],
                    reporting_edges: List[Tuple[str, str]],
                    company_name: str) -> dict:
    return {
        "mermaid": render_powermap_mermaid(people, reporting_edges, company_name),
        "ascii": render_powermap_ascii(people, reporting_edges, company_name),
    }


def main(argv=None) -> int:
    """CLI: python3 scripts/render_powermap.py --people people.json --edges edges.json --company X --format both"""
    parser = argparse.ArgumentParser(description="渲染权力地图（Mermaid + ASCII）")
    parser.add_argument("--people", required=True, help="人员 JSON 文件")
    parser.add_argument("--edges", help="汇报边 JSON [[上级,下属],...]")
    parser.add_argument("--company", required=True, help="公司名")
    parser.add_argument("--format", choices=["mermaid", "ascii", "both"], default="both")
    parser.add_argument("--output", help="输出文件；省略则 stdout")
    args = parser.parse_args(argv)

    people = [Person(**p) for p in json.loads(Path(args.people).read_text(encoding="utf-8"))]
    edges = [tuple(e) for e in json.loads(Path(args.edges).read_text(encoding="utf-8"))] if args.edges else []
    parts = []
    if args.format in ("mermaid", "both"):
        parts.append(render_powermap_mermaid(people, edges, args.company))
    if args.format in ("ascii", "both"):
        parts.append(render_powermap_ascii(people, edges, args.company))
    md = "\n\n".join(parts)
    if args.output:
        Path(args.output).write_text(md, encoding="utf-8")
    else:
        print(md)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows 命令行直接运行时强制 UTF-8 输出
    sys.exit(main())
