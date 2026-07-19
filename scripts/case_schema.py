"""Case 数据契约 —— org-structure-research 的结构化中间产物。

贯穿 8 个 Phase：每个 phase 往 Case 里 append 一类数据，最后由渲染器
读 Case 生成作战卡 / 报告 / 权力地图。脚本管数据，LLM 管判断。
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict, fields
from typing import Optional

# --- 合法枚举 --------------------------------------------------------------
VALID_DECISION_ROLES = {"D", "T", "B", "U"}  # 战略/技术/预算/使用
VALID_IT_TYPES = {"ERP", "MES", "MOM", "WMS", "WCS", "SCADA", "QMS", "OA", "PLM", "BI"}
VALID_CONFIDENCE = {"HIGH", "MEDIUM", "LOW"}


def _norm_confidence(v: str) -> str:
    n = str(v).strip().upper()
    if n not in VALID_CONFIDENCE:
        raise ValueError(f"confidence 必须是 HIGH/MEDIUM/LOW，收到: {v!r}")
    return n


# --- 数据类 ----------------------------------------------------------------
@dataclass
class Company:
    name: str
    legal_name: Optional[str] = None
    headcount_estimate: Optional[str] = None
    funding_stage: Optional[str] = None
    product_lines: list = field(default_factory=list)
    careers_url: Optional[str] = None
    about_url: Optional[str] = None
    digital_maturity: Optional[str] = None  # low / medium / high
    address: Optional[str] = None          # 中文地址串，如 "浙江省杭州市西湖区..."
    location: Optional[dict] = None        # {"lng": float, "lat": float} 高德 GCJ02 坐标


@dataclass
class Department:
    name: str
    inferred_from: Optional[str] = None  # job_listings | titles | about_page
    key_lead_name: Optional[str] = None


@dataclass
class ITSystem:
    type: str
    name: str
    confidence: str
    integration_opportunity: Optional[str] = None
    vendor: Optional[str] = None          # 厂商（用友/金蝶/SAP/自研...），来自 detect_it_systems
    evidence: list = field(default_factory=list)  # 原文证据片段，可追溯

    def __post_init__(self):
        self.type = str(self.type).strip().upper()
        if self.type not in VALID_IT_TYPES:
            raise ValueError(
                f"ITSystem.type 必须是 {sorted(VALID_IT_TYPES)} 之一，收到: {self.type!r}"
            )
        self.confidence = _norm_confidence(self.confidence)


@dataclass
class Person:
    name: str
    title: Optional[str] = None
    department: Optional[str] = None
    decision_role: Optional[str] = None  # D/T/B/U
    decision_temperature: Optional[int] = None  # 1-10
    linkedin_url: Optional[str] = None
    twitter_handle: Optional[str] = None
    github_handle: Optional[str] = None
    profile_summary: Optional[str] = None

    def __post_init__(self):
        if self.decision_role is not None:
            r = str(self.decision_role).strip().upper()
            if r not in VALID_DECISION_ROLES:
                raise ValueError(
                    f"decision_role 必须是 {sorted(VALID_DECISION_ROLES)} 之一，收到: {self.decision_role!r}"
                )
            self.decision_role = r


@dataclass
class Source:
    claim: str
    url: Optional[str] = None
    confidence: str = "MEDIUM"

    def __post_init__(self):
        self.confidence = _norm_confidence(self.confidence)


# --- 顶层聚合 --------------------------------------------------------------
@dataclass
class Case:
    company: Optional[Company] = None
    departments: list = field(default_factory=list)
    it_systems: list = field(default_factory=list)
    people: list = field(default_factory=list)
    sources: list = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict) -> "Case":
        return cls(
            company=Company(**data["company"]) if data.get("company") else None,
            departments=[Department(**d) for d in data.get("departments", [])],
            it_systems=[ITSystem(**s) for s in data.get("it_systems", [])],
            people=[Person(**p) for p in data.get("people", [])],
            sources=[Source(**s) for s in data.get("sources", [])],
        )

    def to_dict(self) -> dict:
        return {
            "company": asdict(self.company) if self.company else None,
            "departments": [asdict(d) for d in self.departments],
            "it_systems": [asdict(s) for s in self.it_systems],
            "people": [asdict(p) for p in self.people],
            "sources": [asdict(s) for s in self.sources],
        }
