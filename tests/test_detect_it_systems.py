"""detect_it_systems 测试 —— 双环传动真实文本样本驱动字典设计。

样本里已知真相：用友 U9 Cloud (ERP) / D-MOM 自研 (MOM) / SCADA / WMS / QMS / 钉钉(OA,待确认)。
检测器必须命中这些，且置信度合理。
"""
import pytest

from scripts.detect_it_systems import detect_it_systems

# 模拟真实信源拼接：招聘 JD + 用友案例页 + 环智云创官网
SHUANGHUAN_TEXT = """
【招聘JD】双环传动-智能制造项目经理：
要求熟悉用友 U9 cloud 系统，有 MES/MOM 项目落地经验优先，了解 SCADA 设备数据采集。

【用友官网 U9 Cloud 案例】
双环已部署用友 U9 Cloud，实现多组织柔性管控、产供销一体化、千级供应商云对接。

【环智云创官网 www.huanzhiyc.com】
D-MOM 制造运营管理平台覆盖生产、工艺、质量、设备管理、数据采集。
WMS 与 QMS 集成于 D-MOM 平台。

【补充】日常协同使用钉钉（待确认）。
"""


def test_detects_u9_cloud_as_erp_with_vendor():
    results = detect_it_systems(SHUANGHUAN_TEXT)
    erp = [r for r in results if r["type"] == "ERP"]
    assert erp, "应检测到 ERP"
    assert any("U9" in r["name"] for r in erp)
    assert erp[0]["vendor"] == "用友"
    assert erp[0]["confidence"] == "HIGH"  # 厂商+型号双命中


def test_detects_d_mom_as_mom():
    results = detect_it_systems(SHUANGHUAN_TEXT)
    mom = [r for r in results if r["type"] == "MOM"]
    assert mom, "应检测到自研 D-MOM"
    assert any("D-MOM" in r["name"] for r in mom)


def test_detects_scada_and_wms():
    results = detect_it_systems(SHUANGHUAN_TEXT)
    types = {r["type"] for r in results}
    assert "SCADA" in types
    assert "WMS" in types


def test_u9_integration_opportunity_mentions_stock_fields():
    results = detect_it_systems(SHUANGHUAN_TEXT)
    erp = next(r for r in results if r["type"] == "ERP")
    opp = erp["integration_opportunity"] or ""
    assert "ST_CurrentStock" in opp or "cDefine" in opp


def test_evidence_carries_original_snippet():
    results = detect_it_systems(SHUANGHUAN_TEXT)
    erp = next(r for r in results if r["type"] == "ERP")
    assert erp["evidence"], "应附原文证据片段"
    assert any("U9" in e or "用友" in e for e in erp["evidence"])


def test_clean_text_returns_empty():
    assert detect_it_systems("这家公司做齿轮的，质量很好，没什么系统信息") == []


def test_kingdee_k3_and_cloud_detected():
    results = detect_it_systems("要求熟悉金蝶 K/3 及云星空 BOS 平台二次开发")
    blob = " ".join(r["name"] for r in results)
    assert "金蝶" in blob


def test_sap_detected():
    results = detect_it_systems("有 SAP ABAP 接口开发经验者优先录取")
    assert any(r["type"] == "ERP" and "SAP" in r["name"] for r in results)


def test_hedging_word_lowers_dingtalk_confidence():
    """'待确认/推测/可能' 这类修饰词把置信度降到 LOW。"""
    results = detect_it_systems("日常协同使用钉钉（待确认）")
    oa = [r for r in results if r["type"] == "OA"]
    assert oa, "应检测到 OA 协同"
    assert oa[0]["confidence"] == "LOW"


def test_collapses_redundant_same_type_business_systems():
    """业务系统同类冗余合并：D-MOM(HIGH)+MOM(MEDIUM)→只留 D-MOM；
    SCADA+设备数据采集(同句同 MEDIUM)→只留一条。一家工厂不会同时有两套 MOM。"""
    results = detect_it_systems(SHUANGHUAN_TEXT)
    mom = [r for r in results if r["type"] == "MOM"]
    scada = [r for r in results if r["type"] == "SCADA"]
    assert len(mom) == 1, f"MOM 应只 1 条，实际 {len(mom)}: {mom}"
    assert mom[0]["name"] == "D-MOM", "MOM 应保留置信最高的 D-MOM"
    assert len(scada) == 1, f"SCADA 应只 1 条，实际 {len(scada)}"


def test_oa_keeps_distinct_collaboration_tools():
    """OA 协同工具允许并存（钉钉+企业微信 在大公司常见），不合并。"""
    results = detect_it_systems("公司同时使用钉钉和企业微信")
    oa = [r for r in results if r["type"] == "OA"]
    assert len(oa) == 2


def test_cli_reads_file_and_writes_json(tmp_path):
    """CLI: python3 scripts/detect_it_systems.py --input jd.txt --output systems.json"""
    import json
    from scripts.detect_it_systems import main

    inp = tmp_path / "jd.txt"
    inp.write_text("要求熟悉用友 U9 cloud 系统，了解 SCADA 设备数据采集", encoding="utf-8")
    out = tmp_path / "systems.json"
    rc = main(["--input", str(inp), "--output", str(out)])

    assert rc == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    types = {d["type"] for d in data}
    assert "ERP" in types
    assert "SCADA" in types
