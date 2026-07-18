# Changelog

## 1.1 (2026-07-18) — Industrial B2B Edition

### Added
- **Factory Decision-Role Framework**: 5-tier role classification (D-T-B-U + External Influencer) for manufacturing procurement chains
- **IT System Environment Detection**: Automatic inference of ERP/MES/WMS/OA systems from job postings, tenders, and tech blogs
- **Decision Temperature Scoring**: Per-person 1-10 score with positive/negative/neutral signals and recommended approach
- **Sales Battle Card**: Standardized one-pager output format
- **Buyer Power Map**: Visual decision hierarchy with role labels and temperature color coding
- **Speedrun SOP**: 30-minute rapid research protocol for time-constrained scenarios
- **Industry-Specific Cross-Validation Rules**: ERP detection heuristics (U8, K3, SAP), factory role inferencing (车间主任→Production)
- **Example Case Templates**: 可斯达车用电机 reference case
- **Verified with 3 real companies** (automotive, automation, SaaS)

### Changed
- Merged trigger keywords: added 工厂调研, 采购决策链, IIoT 销售线索, B2B 客户画像
- Phase 3 extended with decision-role classification
- Phase 8 output structure extended with battle card and power map
- Data model extended with decision_role, decision_temperature, IT system fields

---

## 1.0 (2025-12) — Original Marketplace Release

### Added
- End-to-end org structure research orchestration
- 8-phase SOP with company overview, leadership discovery, department identification, employee discovery, profile building
- Social relationship mapping integration
- Org chart visualization
- Confidence-level citations
- Error handling for missing data and rate limits
