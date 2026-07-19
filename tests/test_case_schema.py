"""case_schema 测试 —— 用双环传动真实数据驱动数据契约设计。"""
import pytest

from scripts.case_schema import Case, Company, ITSystem, Person, Department


def test_case_roundtrip_preserves_key_fields():
    """dict -> Case -> 关键字段不丢。"""
    data = {
        "company": {
            "name": "双环传动",
            "legal_name": "浙江双环传动机械股份有限公司",
            "headcount_estimate": "5000-9999",
            "funding_stage": "上市 (002472.SZ)",
            "product_lines": ["乘用车齿轮", "新能源驱动齿轮", "工业机器人减速器"],
            "digital_maturity": "high",
        },
        "departments": [
            {"name": "研究院", "inferred_from": "年报高管名单", "key_lead_name": "张戎"},
        ],
        "it_systems": [
            {"type": "ERP", "name": "用友 U9 Cloud", "confidence": "HIGH",
             "integration_opportunity": "ST_CurrentStock / cDefine 自定义字段"},
            {"type": "MOM", "name": "D-MOM (自研)", "confidence": "HIGH",
             "integration_opportunity": "AI 同事工作站增强层（非替代）"},
        ],
        "people": [
            {"name": "吴长鸿", "title": "董事长", "department": "集团",
             "decision_role": "D", "decision_temperature": 9},
        ],
        "sources": [
            {"claim": "营收 ¥91.12 亿", "url": "cninfo.com.cn", "confidence": "HIGH"},
        ],
    }
    case = Case.from_dict(data)
    out = case.to_dict()

    assert out["company"]["legal_name"] == "浙江双环传动机械股份有限公司"
    assert out["company"]["product_lines"][0] == "乘用车齿轮"
    assert out["it_systems"][0]["name"] == "用友 U9 Cloud"
    assert out["it_systems"][1]["integration_opportunity"].startswith("AI 同事")
    assert out["people"][0]["decision_role"] == "D"
    assert out["people"][0]["decision_temperature"] == 9
    assert out["departments"][0]["key_lead_name"] == "张戎"
    assert out["sources"][0]["confidence"] == "HIGH"


def test_decision_role_must_be_valid_dtbu():
    """decision_role 只接受 D/T/B/U，其它抛 ValueError。"""
    with pytest.raises(ValueError):
        Person(name="X", title="Y", decision_role="Z")


def test_it_system_type_must_be_known():
    """ITSystem.type 只接受 ERP/MES/MOM/WMS/WCS/SCADA/OA/PLM/BI。"""
    with pytest.raises(ValueError):
        ITSystem(type="CRM", name="某CRM", confidence="HIGH")
    # 合法的能构造
    ok = ITSystem(type="ERP", name="U8", confidence="HIGH")
    assert ok.type == "ERP"


def test_confidence_must_be_high_medium_low():
    """confidence 只接受 HIGH/MEDIUM/LOW（大小写不敏感）。"""
    with pytest.raises(ValueError):
        ITSystem(type="ERP", name="U8", confidence="PRETTY_SURE")
    assert ITSystem(type="ERP", name="U8", confidence="medium").confidence == "MEDIUM"


def test_qms_is_valid_type_since_detector_emits_it():
    """detect_it_systems 会产出 QMS，case_schema 必须接受（契约对齐）。"""
    assert ITSystem(type="QMS", name="QMS", confidence="HIGH").type == "QMS"


def test_all_detect_output_types_accepted_by_case_schema():
    """防回归元测试：检测器产出的每一个 type，Case 都必须能收。
    端到端把 detect 输出塞进 Case.it_systems，type 不一致就直接崩。"""
    from scripts.detect_it_systems import MODEL_RULES, GENERIC_RULES
    from scripts.case_schema import VALID_IT_TYPES
    detect_types = {r[1] for r in MODEL_RULES} | {r[1] for r in GENERIC_RULES}
    bad = detect_types - VALID_IT_TYPES
    assert not bad, f"detect 产出但 case_schema 拒收的 type: {bad}"


def test_it_system_accepts_vendor_and_evidence_from_detector():
    """detect 输出含 vendor/evidence，Case.from_dict 必须照单全收（契约对齐）。"""
    data = {"it_systems": [
        {"type": "ERP", "name": "U9 Cloud", "vendor": "用友", "confidence": "HIGH",
         "integration_opportunity": "ST_CurrentStock / cDefine",
         "evidence": ["要求熟悉用友 U9 cloud 系统"]},
    ]}
    case = Case.from_dict(data)
    s = case.it_systems[0]
    assert s.vendor == "用友"
    assert s.evidence == ["要求熟悉用友 U9 cloud 系统"]


def test_it_system_accepts_every_detector_output_key():
    """防回归元测试：detect 输出的每个 key，ITSystem 都能收。"""
    import dataclasses as _dc
    from scripts.detect_it_systems import detect_it_systems
    sample = detect_it_systems("要求熟悉用友 U9 cloud 系统")
    assert sample, "样本应至少检出一条"
    out_keys = set(sample[0].keys())
    valid_keys = {f.name for f in _dc.fields(ITSystem)}
    bad = out_keys - valid_keys
    assert not bad, f"detect 输出但 ITSystem 拒收的 key: {bad}"


def test_company_accepts_address_and_location():
    """Company 接受 address + location 字段（高德对接：地理编码与可视化用）。"""
    c = Company(name="双环传动", address="浙江省杭州市西湖区",
                location={"lng": 120.15, "lat": 30.28})
    assert c.address == "浙江省杭州市西湖区"
    assert c.location == {"lng": 120.15, "lat": 30.28}


def test_company_address_location_roundtrip_through_case():
    """Case.from_dict → to_dict，address/location 不丢。"""
    data = {"company": {"name": "双环传动",
                        "address": "浙江省杭州市西湖区",
                        "location": {"lng": 120.1, "lat": 30.2}}}
    out = Case.from_dict(data).to_dict()
    assert out["company"]["address"] == "浙江省杭州市西湖区"
    assert out["company"]["location"] == {"lng": 120.1, "lat": 30.2}


def test_company_address_location_optional_backward_compatible():
    """旧 Case 数据（无 address/location）仍能构造，新字段默认 None。"""
    c = Company(name="老客户")
    assert c.address is None
    assert c.location is None
