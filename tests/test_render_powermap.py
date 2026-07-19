"""render_powermap 测试 —— 锁定权力地图渲染契约。

Mermaid 主输出（可在支持处渲染成图），ASCII 树兜底（Mermaid 不可用时降级）。
替代 LLM 手画对不齐的 ASCII 框图。
"""
from scripts.case_schema import Person
from scripts.render_powermap import (
    render_powermap_mermaid, render_powermap_ascii, render_powermap,
)

PEOPLE = [
    Person(name="吴长鸿", title="董事长", decision_role="D", decision_temperature=9),
    Person(name="张民", title="总经理", decision_role="D", decision_temperature=8),
    Person(name="张戎", title="研究院院长", decision_role="T", decision_temperature=7),
    Person(name="王佩群", title="财务总监", decision_role="B"),
]
# (上级, 下属)
EDGES = [("吴长鸿", "张民"), ("吴长鸿", "张戎"), ("吴长鸿", "王佩群")]


def test_mermaid_has_company_root_and_flowchart():
    m = render_powermap_mermaid(PEOPLE, EDGES, "双环传动")
    assert "双环传动" in m
    assert "flowchart" in m


def test_mermaid_each_person_is_node_with_label():
    m = render_powermap_mermaid(PEOPLE, EDGES, "双环传动")
    for p in PEOPLE:
        assert p.name in m
    assert "董事长" in m
    assert "9/10" in m  # 温度进标签
    assert "7/10" in m


def test_mermaid_reporting_edges_become_arrows():
    m = render_powermap_mermaid(PEOPLE, EDGES, "双环传动")
    assert "-->" in m
    # 3 条汇报边 + 至少 1 条 C0→root 连接
    assert m.count("-->") >= 4


def test_mermaid_role_classdef_for_dtbu():
    """D/T/B/U 四个角色各有 classDef 样式，节点按角色上色。"""
    m = render_powermap_mermaid(PEOPLE, EDGES, "双环传动")
    for role in ("D", "T", "B", "U"):
        assert f"classDef {role}" in m
    assert "class P" in m  # 至少有 class 赋值


def test_ascii_lists_all_people():
    a = render_powermap_ascii(PEOPLE, EDGES, "双环传动")
    for p in PEOPLE:
        assert p.name in a


def test_ascii_shows_hierarchy_indentation():
    """下属缩进在上级下方：张民(下属)行有前导空白，且排在吴长鸿之后。"""
    a = render_powermap_ascii(PEOPLE, EDGES, "双环传动")
    assert a.index("吴长鸿") < a.index("张民")
    zhang_line = next(line for line in a.splitlines() if "张民" in line)
    assert zhang_line != zhang_line.lstrip(), "下属行应有缩进"


def test_render_powermap_returns_both_formats():
    out = render_powermap(PEOPLE, EDGES, "双环传动")
    assert set(out.keys()) == {"mermaid", "ascii"}
    assert "flowchart" in out["mermaid"]
    assert "吴长鸿" in out["ascii"]


def test_cli_renders_powermap(tmp_path):
    """CLI: python3 scripts/render_powermap.py --people people.json --edges edges.json --company ... --format mermaid"""
    import json
    from scripts.render_powermap import main

    people_json = tmp_path / "people.json"
    people_json.write_text(json.dumps([
        {"name": "吴长鸿", "title": "董事长", "decision_role": "D", "decision_temperature": 9},
        {"name": "张民", "title": "总经理", "decision_role": "D", "decision_temperature": 8},
    ]), encoding="utf-8")
    edges_json = tmp_path / "edges.json"
    edges_json.write_text(json.dumps([["吴长鸿", "张民"]]), encoding="utf-8")
    out = tmp_path / "powermap.md"

    rc = main(["--people", str(people_json), "--edges", str(edges_json),
               "--company", "双环传动", "--format", "mermaid", "--output", str(out)])

    assert rc == 0
    text = out.read_text(encoding="utf-8")
    assert "flowchart" in text
    assert "吴长鸿" in text


def test_script_runs_standalone_via_command_line(tmp_path):
    """真实命令行 `python scripts/render_powermap.py`（非 -m）必须可用。"""
    import json
    import subprocess
    import sys
    from pathlib import Path

    people = tmp_path / "p.json"
    people.write_text(json.dumps([
        {"name": "甲", "title": "CEO", "decision_role": "D", "decision_temperature": 8}
    ]), encoding="utf-8")
    root = Path(__file__).resolve().parent.parent
    r = subprocess.run(
        [sys.executable, str(root / "scripts" / "render_powermap.py"),
         "--people", str(people), "--company", "某公司", "--format", "mermaid"],
        capture_output=True, text=True, cwd=str(root), encoding="utf-8")
    assert r.returncode == 0, f"命令行直接运行失败: {r.stderr}"
    assert "flowchart" in r.stdout
