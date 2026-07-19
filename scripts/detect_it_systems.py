"""IT 系统环境检测器（工业版核心脚本）。

输入：任意信源拼接的原始文本（招聘 JD / 新闻 / 博客 / 招标片段）。
输出：检测到的系统列表，每条带 type / name / vendor / confidence /
      evidence(原文片段) / integration_opportunity。

为什么脚本化：纯关键词匹配 + 查表，LLM 在这里易漏检、易幻觉、每次结果不一致。
字典可审计、可 diff、可复跑。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

# --- 置信度等级 ------------------------------------------------------------
_CONF_RANK = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}
_RANK_CONF = {v: k for k, v in _CONF_RANK.items()}

# hedging 词：命中句里出现 → 置信度降一级
HEDGING_WORDS = ["待确认", "推测", "疑似", "未明确", "尚不确定", "预计", "或为", "可能为"]

# 型号级规则：精确型号命中即定 type+name+vendor+集成机会，置信 HIGH。
# (regex, type, name, vendor, integration_opportunity)
MODEL_RULES = [
    (r"U9\s*[Cc]loud", "ERP", "用友 U9 Cloud", "用友",
     "ST_CurrentStock 现存量表 / cDefine 自定义字段，已有成熟对接方案"),
    (r"用友\s*U9", "ERP", "用友 U9 Cloud", "用友",
     "ST_CurrentStock 现存量表 / cDefine 自定义字段，已有成熟对接方案"),
    (r"(?<![A-Za-z])U8(?![A-Za-z])", "ERP", "用友 U8", "用友",
     "cDefine 自定义字段 + ST_CurrentStock 库存表"),
    (r"NC\s*[Cc]loud", "ERP", "用友 NC Cloud", "用友", "集团级多组织接口"),
    (r"T\+", "ERP", "用友 T+", "用友", "开放 API / 轻量对接"),
    (r"金蝶\s*[CK]?[/-]?\s*3|(?<![A-Za-z])K/?3(?![A-Za-z])", "ERP", "金蝶 K/3", "金蝶",
     "BOS 平台二次开发扩展"),
    (r"金蝶(?:云)?星空|云星空", "ERP", "金蝶云星空", "金蝶", "BOS 平台扩展"),
    (r"金蝶\s*苍穹", "ERP", "金蝶苍穹", "金蝶", "苍穹 PaaS 开放平台"),
    (r"(?<![A-Za-z])SAP(?![A-Za-z])", "ERP", "SAP", "SAP",
     "ABAP / RFC / IDoc 接口标准"),
    (r"Oracle(?:\s*(?:EBS|JDE))?", "ERP", "Oracle", "Oracle", "标准 WebService 接口"),
    (r"鼎捷(?:易飞|易成|E10)?", "ERP", "鼎捷", "鼎捷", "二次开发接口"),
    (r"D-?MOM", "MOM", "D-MOM", "自研",
     "作为 AI 同事工作站的增强层（非替代），走开放 API 对接"),
    (r"黑湖(?:小工单|.*?(?:MES|系统))?", "MES", "黑湖小工单", "黑湖",
     "MQTT / 开放 API 连接"),
]

# 通用系统词：单独命中 → 置信 MEDIUM。英文缩写用 A-Za-z 环视避开中文误伤。
# (regex, type, name)
GENERIC_RULES = [
    (r"(?<![A-Za-z])MES(?![A-Za-z])|制造执行系统", "MES", "MES"),
    (r"(?<![A-Za-z])MOM(?![A-Za-z])|制造运营", "MOM", "MOM"),
    (r"(?<![A-Za-z])SCADA(?![A-Za-z])", "SCADA", "SCADA"),
    (r"设备数据采集", "SCADA", "设备数据采集"),
    (r"(?<![A-Za-z])WMS(?![A-Za-z])|仓储管理(?:系统)?", "WMS", "WMS"),
    (r"(?<![A-Za-z])WCS(?![A-Za-z])|仓储控制(?:系统)?", "WCS", "WCS"),
    (r"(?<![A-Za-z])QMS(?![A-Za-z])|质量管理(?:系统)?", "QMS", "QMS"),
    (r"(?<![A-Za-z])PLM(?![A-Za-z])|产品生命周期", "PLM", "PLM"),
    (r"(?<![A-Za-z])BI(?![A-Za-z])|商业智能|数据看板", "BI", "BI"),
    (r"钉钉", "OA", "钉钉"),
    (r"飞书", "OA", "飞书"),
    (r"企业微信", "OA", "企业微信"),
    (r"泛微", "OA", "泛微"),
    (r"致远(?:OA|协同)?", "OA", "致远"),
]

_SENT_SPLIT = re.compile(r"[。！？\n]+")


def _split_sentences(text: str) -> List[str]:
    return [s.strip() for s in _SENT_SPLIT.split(text) if s.strip()]


def _with_hedging(base: str, sentence: str) -> str:
    """命中句含 hedging 词 → 置信度降一级。"""
    if any(w in sentence for w in HEDGING_WORDS):
        return _RANK_CONF[max(0, _CONF_RANK[base] - 1)]
    return base


def _hit(type_, name, vendor, confidence, opp, sentence):
    return {
        "type": type_, "name": name, "vendor": vendor,
        "confidence": confidence, "integration_opportunity": opp,
        "evidence": [sentence],
    }


# 互斥业务系统：一家工厂同类型通常只一套主系统 → 按 type 聚合，只留置信最高。
# OA 协同工具例外（钉钉+企业微信 并存常见）→ 按 name 保留。
EXCLUSIVE_TYPES = {"ERP", "MES", "MOM", "WMS", "WCS", "SCADA", "QMS", "PLM", "BI"}


def _better(a: dict, b: dict) -> dict:
    """两个同 type 命中取胜者（置信高者；平手留 a），合并 evidence。"""
    if _CONF_RANK[b["confidence"]] > _CONF_RANK[a["confidence"]]:
        a, b = b, a
    for e in b["evidence"]:
        if e not in a["evidence"]:
            a["evidence"].append(e)
    return a


def _dedupe(hits):
    """两阶段去重：
    1) 按 (type, name) 合并同型号多次提及（evidence 去重，置信取高）；
    2) 互斥业务系统按 type 聚合，只留置信最高那条；OA 等按 name 保留。
    """
    by_name = {}
    for h in hits:
        key = (h["type"], h["name"])
        if key not in by_name:
            by_name[key] = {**h, "evidence": list(h["evidence"])}
            continue
        ex = by_name[key]
        if _CONF_RANK[h["confidence"]] > _CONF_RANK[ex["confidence"]]:
            ex["confidence"] = h["confidence"]
            ex["integration_opportunity"] = h["integration_opportunity"] or ex["integration_opportunity"]
            ex["vendor"] = h["vendor"] or ex["vendor"]
        for e in h["evidence"]:
            if e not in ex["evidence"]:
                ex["evidence"].append(e)

    exclusive, others = {}, []
    for h in by_name.values():
        if h["type"] in EXCLUSIVE_TYPES:
            t = h["type"]
            exclusive[t] = _better(exclusive[t], h) if t in exclusive else h
        else:
            others.append(h)
    return list(exclusive.values()) + others


def detect_it_systems(text: str) -> List[dict]:
    """从原始文本检测已部署的 IT 系统。返回检测列表（已去重）。"""
    if not text or not text.strip():
        return []
    sentences = _split_sentences(text)
    hits = []

    # 1. 型号级规则（HIGH）
    model_covered = set()  # (sentence, type) 已被型号命中，跳过同句同类 generic
    for regex, typ, name, vendor, opp in MODEL_RULES:
        pat = re.compile(regex)
        for sent in sentences:
            if pat.search(sent):
                hits.append(_hit(typ, name, vendor, _with_hedging("HIGH", sent), opp, sent))
                model_covered.add((sent, typ))

    # 2. 通用词规则（MEDIUM）
    for regex, typ, name in GENERIC_RULES:
        pat = re.compile(regex)
        for sent in sentences:
            if (sent, typ) in model_covered:
                continue
            if pat.search(sent):
                hits.append(_hit(typ, name, "", _with_hedging("MEDIUM", sent), "", sent))

    return _dedupe(hits)


def main(argv=None) -> int:
    """CLI 入口：python3 scripts/detect_it_systems.py --input jd.txt --output systems.json"""
    parser = argparse.ArgumentParser(description="从原始文本检测 IT 系统环境")
    parser.add_argument("--input", help="输入文本文件（招聘JD/新闻/招标拼接）；省略则读 stdin")
    parser.add_argument("--output", help="输出 JSON 文件；省略则写 stdout")
    args = parser.parse_args(argv)

    text = Path(args.input).read_text(encoding="utf-8") if args.input else sys.stdin.read()
    payload = json.dumps(detect_it_systems(text), ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(payload, encoding="utf-8")
    else:
        print(payload)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows 命令行直接运行时强制 UTF-8 输出
    sys.exit(main())
