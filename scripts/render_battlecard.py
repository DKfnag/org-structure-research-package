"""销售作战卡渲染器。

输入：Case（事实：公司/人员角色/系统/温度）+ extras（LLM 判断：痛点/接触建议/风险）。
输出：固定版式的 markdown 作战卡。

为什么脚本化：LLM 手填模板会丢字段、顺序乱、版式每次不一样。
渲染脚本保证字段齐全、顺序稳定、可 diff。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import List, Optional

# 直接 `python scripts/render_battlecard.py` 运行时自举包根，使 `from scripts...` 可 import
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.case_schema import Case, Person

ROLE_CN = {"D": "战略决策者", "T": "技术守门人", "B": "预算审批者", "U": "最终使用者"}


def _find_role(people: List[Person], role: str) -> Optional[Person]:
    for p in people:
        if p.decision_role == role:
            return p
    return None


def _person_inline(p: Optional[Person]) -> str:
    """一把手/守门人/预算 行的统一格式：姓名（职位）[角色 · 温度/10]。"""
    if p is None:
        return "待识别"
    parts = [p.name]
    if p.title:
        parts.append(f"（{p.title}）")
    tag = p.decision_role or "?"
    if p.decision_temperature is not None:
        parts.append(f"[{tag} · {p.decision_temperature}/10]")
    else:
        parts.append(f"[{tag}]")
    return "".join(parts)


def render_battlecard(case: Case, extras: Optional[dict] = None,
                      date: Optional[str] = None) -> str:
    extras = extras or {}
    name = case.company.name if case.company else "（未填公司）"
    date = date or "（未填日期）"

    dm = _find_role(case.people, "D")
    tg = _find_role(case.people, "T")
    bo = _find_role(case.people, "B")

    temp = extras.get("company_temperature")
    temp_str = f"{temp}/10" if temp is not None else "待评"

    out: List[str] = []
    w = out.append
    w(f"# 🎯 {name} 销售作战卡")
    w(f"_{date}_")
    w("")
    w(f"**一把手（D·{ROLE_CN['D']}）**: {_person_inline(dm)}")
    w(f"**技术守门人（T·{ROLE_CN['T']}）**: {_person_inline(tg)}")
    w(f"**预算归属（B·{ROLE_CN['B']}）**: {_person_inline(bo)}")
    w(f"**公司决策温度**: {temp_str}")
    w("")

    w("## 现有系统")
    if case.it_systems:
        for s in case.it_systems:
            w(f"- **{s.type}**: {s.name}　({s.confidence})")
    else:
        w("- 待检测（greenfield 本身也是情报）")
    w("")

    w("## 集成机会")
    opps = [s for s in case.it_systems if s.integration_opportunity]
    if opps:
        for s in opps:
            w(f"- {s.name} → {s.integration_opportunity}")
    else:
        w("- 待补充")
    w("")

    w("## 核心痛点")
    pains = extras.get("pain_points") or []
    if pains:
        for i, p in enumerate(pains, 1):
            w(f"{i}. {p}")
    else:
        w("- 待补充（LLM 综合公开信号后填入）")
    w("")

    w("## 首次接触建议")
    contacts = extras.get("contact_recommendations") or []
    if contacts:
        for c in contacts:
            w(f"- **【{c.get('angle', '')}】** {c.get('contact', '')}")
            if c.get("reason"):
                w(f"  - 理由: {c['reason']}")
            if c.get("opening_line"):
                w(f"  - 话术: {c['opening_line']}")
    else:
        w("- 待补充")
    w("")

    w("## 风险提示")
    risks = extras.get("risks") or []
    for r in risks:
        w(f"- ⚠️ {r}")
    if not risks:
        w("- 待补充")
    w("")

    w("## 需准备的证明材料")
    evi = extras.get("evidence_to_prepare") or []
    for e in evi:
        w(f"- [ ] {e}")
    if not evi:
        w("- [ ] 待补充")

    return "\n".join(out)


def main(argv=None) -> int:
    """CLI: python3 scripts/render_battlecard.py --case case.json --extras extras.json --date 2026-07-18 --out card.md"""
    parser = argparse.ArgumentParser(description="渲染销售作战卡")
    parser.add_argument("--case", required=True, help="Case JSON 文件")
    parser.add_argument("--extras", help="extras JSON（痛点/接触建议/风险/证明材料）")
    parser.add_argument("--date", help="日期，如 2026-07-18")
    parser.add_argument("--output", help="输出 markdown 文件；省略则 stdout")
    args = parser.parse_args(argv)

    case = Case.from_dict(json.loads(Path(args.case).read_text(encoding="utf-8")))
    extras = json.loads(Path(args.extras).read_text(encoding="utf-8")) if args.extras else None
    md = render_battlecard(case, extras, date=args.date)
    if args.output:
        Path(args.output).write_text(md, encoding="utf-8")
    else:
        print(md)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows 命令行直接运行时强制 UTF-8 输出
    sys.exit(main())
