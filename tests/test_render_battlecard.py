"""render_battlecard 测试 —— 锁定作战卡版式契约。

脚本管版式（固定结构、字段不丢、顺序稳定），LLM 管 extras 里的判断内容。
"""
import pytest

from scripts.case_schema import Case, Company, Person, ITSystem
from scripts.render_battlecard import render_battlecard


@pytest.fixture
def shuanghuan_case():
    return Case(
        company=Company(name="双环传动", legal_name="浙江双环传动机械股份有限公司"),
        people=[
            Person(name="吴长鸿", title="董事长", department="集团",
                   decision_role="D", decision_temperature=9),
            Person(name="张戎", title="研究院院长", decision_role="T",
                   decision_temperature=7),
            Person(name="王佩群", title="财务总监", decision_role="B"),
        ],
        it_systems=[
            ITSystem(type="ERP", name="用友 U9 Cloud", confidence="HIGH",
                     integration_opportunity="ST_CurrentStock / cDefine 自定义字段"),
            ITSystem(type="MOM", name="D-MOM (自研)", confidence="HIGH",
                     integration_opportunity="AI 同事工作站增强层（非替代）"),
        ],
    )


@pytest.fixture
def shuanghuan_extras():
    return {
        "company_temperature": 7.5,
        "pain_points": [
            "770 万套新能源齿轮扩产 → 良率压力",
            "U9 与 D-MOM 之间数据闭环需人工介入",
        ],
        "contact_recommendations": [
            {"angle": "技术层切入（低阻力）",
             "contact": "韩同鹏（环智云创常务副总）",
             "reason": "对外分享双环案例，生态开放度高",
             "opening_line": "让 U9 和 D-MOM 之间的数据壁垒，变成一个 AI 同事就能对话完成的任务。"},
        ],
        "risks": ["环智云创是潜在竞品（自研 D-MOM + 对外输出数字化方案）"],
        "evidence_to_prepare": ["用友 U9 Cloud 数据对接 Demo", "汽车零部件行业落地案例"],
    }


def test_includes_company_name_and_date(shuanghuan_case, shuanghuan_extras):
    card = render_battlecard(shuanghuan_case, shuanghuan_extras, date="2026-07-18")
    assert "双环传动" in card
    assert "2026-07-18" in card


def test_lists_decision_maker_from_D_role(shuanghuan_case, shuanghuan_extras):
    card = render_battlecard(shuanghuan_case, shuanghuan_extras, date="2026-07-18")
    assert "吴长鸿" in card
    assert "董事长" in card
    assert "9/10" in card  # 决策温度必须出现在一把手行


def test_lists_technical_gatekeeper_from_T_role(shuanghuan_case, shuanghuan_extras):
    card = render_battlecard(shuanghuan_case, shuanghuan_extras, date="2026-07-18")
    assert "张戎" in card
    assert "研究院院长" in card


def test_lists_budget_owner_from_B_role(shuanghuan_case, shuanghuan_extras):
    card = render_battlecard(shuanghuan_case, shuanghuan_extras, date="2026-07-18")
    assert "王佩群" in card
    assert "财务总监" in card


def test_lists_existing_systems_with_confidence(shuanghuan_case, shuanghuan_extras):
    card = render_battlecard(shuanghuan_case, shuanghuan_extras, date="2026-07-18")
    assert "用友 U9 Cloud" in card
    assert "D-MOM (自研)" in card


def test_lists_integration_opportunities(shuanghuan_case, shuanghuan_extras):
    card = render_battlecard(shuanghuan_case, shuanghuan_extras, date="2026-07-18")
    assert "ST_CurrentStock" in card
    assert "AI 同事工作站增强层" in card


def test_includes_company_temperature(shuanghuan_case, shuanghuan_extras):
    card = render_battlecard(shuanghuan_case, shuanghuan_extras, date="2026-07-18")
    assert "7.5" in card


def test_includes_pain_points(shuanghuan_case, shuanghuan_extras):
    card = render_battlecard(shuanghuan_case, shuanghuan_extras, date="2026-07-18")
    assert "良率压力" in card
    assert "数据闭环需人工介入" in card


def test_includes_contact_recommendation_fields(shuanghuan_case, shuanghuan_extras):
    card = render_battlecard(shuanghuan_case, shuanghuan_extras, date="2026-07-18")
    assert "韩同鹏" in card
    assert "技术层切入" in card
    assert "生态开放度高" in card  # reason
    assert "AI 同事就能对话完成" in card  # opening line


def test_includes_risks_and_evidence_checklist(shuanghuan_case, shuanghuan_extras):
    card = render_battlecard(shuanghuan_case, shuanghuan_extras, date="2026-07-18")
    assert "环智云创是潜在竞品" in card
    assert "用友 U9 Cloud 数据对接 Demo" in card


def test_missing_extras_does_not_crash(shuanghuan_case):
    """extras 缺失时不应崩溃，缺失段落用占位说明。"""
    card = render_battlecard(shuanghuan_case, extras=None, date="2026-07-18")
    assert "双环传动" in card
    # 没有 pain_points 不该 KeyError
    assert "待补充" in card or "未提供" in card or "核心痛点" in card


def test_missing_role_falls_back_gracefully(shuanghuan_extras):
    """没有 D 角色人物时，一把手行给占位而非空。"""
    case = Case(company=Company(name="某公司"))
    card = render_battlecard(case, shuanghuan_extras, date="2026-07-18")
    assert "某公司" in card
    assert "待识别" in card or "未识别" in card or "暂无" in card


def test_cli_renders_battlecard_from_json(tmp_path):
    """CLI: python3 scripts/render_battlecard.py --case case.json --extras extras.json --date ... --out card.md"""
    import json
    from scripts.render_battlecard import main

    case_json = tmp_path / "case.json"
    case_json.write_text(json.dumps({
        "company": {"name": "某公司"},
        "people": [{"name": "张三", "title": "CEO", "decision_role": "D", "decision_temperature": 8}],
    }), encoding="utf-8")
    extras_json = tmp_path / "extras.json"
    extras_json.write_text(json.dumps({
        "company_temperature": 7.0,
        "pain_points": ["产能利用率压力"],
    }), encoding="utf-8")
    out = tmp_path / "card.md"

    rc = main(["--case", str(case_json), "--extras", str(extras_json),
               "--date", "2026-07-18", "--output", str(out)])

    assert rc == 0
    text = out.read_text(encoding="utf-8")
    assert "某公司" in text
    assert "张三" in text
    assert "产能利用率压力" in text
    assert "2026-07-18" in text


def test_script_runs_standalone_via_command_line(tmp_path):
    """真实命令行 `python scripts/render_battlecard.py`（非 -m）必须可用。
    直接运行脚本时 sys.path[0] 是 scripts/，需脚本自举包根才能 import case_schema。"""
    import json
    import subprocess
    import sys
    from pathlib import Path

    case = tmp_path / "c.json"
    case.write_text(json.dumps({"company": {"name": "端到端公司"}}), encoding="utf-8")
    root = Path(__file__).resolve().parent.parent
    r = subprocess.run(
        [sys.executable, str(root / "scripts" / "render_battlecard.py"),
         "--case", str(case), "--date", "2026-07-18"],
        capture_output=True, text=True, cwd=str(root), encoding="utf-8")
    assert r.returncode == 0, f"命令行直接运行失败: {r.stderr}"
    assert "端到端公司" in r.stdout
