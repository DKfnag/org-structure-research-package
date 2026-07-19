---
name: org-structure-research
version: "1.1"
description: >-
  Systematically research a company's organizational structure for B2B sales intelligence.
  Builds org charts, employee profiles, decision-chain analysis, IT system detection,
  and battle-card outputs. Industrial B2B edition with factory decision-role framework.
  Use when the user asks to research a company for sales preparation, supplier evaluation,
  or competitive intelligence.
triggers:
  - org structure
  - organizational structure
  - org chart
  - 组织架构
  - 员工画像
  - business line
  - team structure
  - company hierarchy
  - who works at
  - key people at
  - 工厂调研
  - 采购决策链
  - 谁是关键决策人
  - IIoT 销售线索
  - 对接工厂
  - B2B 客户画像
  - manufacturing org
  - factory decision maker
  - industrial buyer
---

# Org Structure Research (Industrial B2B Edition)

Orchestrate end-to-end research of a company's organizational structure for B2B sales intelligence. Covers: company overview, leadership discovery, department identification, employee discovery, IT system environment detection, decision temperature scoring, and sales battle-card output.

**Edition**: 1.1 (Industrial B2B Enhanced) — factory decision-chain framework, ERP/MES detection, decision temperature model, speedrun SOP.

---

## When to Use This Skill

- User asks to research a company's **org structure** or **org chart**
- User wants **employee profiles** per **business line** or department
- User asks "who are the key people at [company]" or "调研 [company] 的组织架构"
- User needs to map a factory's **procurement decision chain** before a sales visit
- User is preparing for **IIoT/MES/ERP system sales** and needs buyer power map
- User evaluates a **channel partner**'s organizational capabilities
- Output should include: **company overview + department breakdown + key people + IT system profile + decision temperature + battle card**

---

## Sub-Skills and Tools to Invoke

| Phase | Sub-Skill / Tool | Purpose |
|-------|------------------|---------|
| Company overview | `company-research`, `web_search` | Company metadata, funding, headcount, product lines |
| Leadership discovery | `people-search`, `web_search` | CEO, CTO, VP, Director discovery |
| Department identification | Web search + careers/job pages | Infer departments from job listings, About page, news |
| IT system detection | `web_search`, `web_fetch` | Infer ERP/MES/WMS from job posts, tender announcements |
| Employee discovery | `people-search`, LinkedIn tools, browser | List employees by department/title |
| Employee profiling | LinkedIn profiles, Twitter tools | Build per-person profile (role, background, social) |
| Decision temperature | LLM synthesis | Score 1-10 per person, recommend approach |
| Social relationships | **`social-network-mapper`** | Mutual follows, interactions, graph visualization |
| Org chart | Diagram tools | Visual org chart from hierarchy data |
| Battle card generation | `render_battlecard.py`, LLM synthesis | One-pager sales battle card + power map |
| IT system detection | **`detect_it_systems.py`**（本 skill 自带） | 自动检出 ERP/MES/MOM/WMS/SCADA/QMS/OA + 集成机会 |
| Power map | **`render_powermap.py`**（本 skill 自带） | Mermaid 四色组织图 + ASCII 兜底 |
| 拜访路线规划 | **`plan_route.py`**（本 skill 自带） | TSP 多客户最优访问顺序 + 总距离（haversine 直线） |
| 地图标记同步 | **`sync_to_amap.py`**（本 skill 自带） | 桥接高德 amap-gui CLI：画驾车路线 / 客户分布 / WIA 导入 |

---

## Built-in Scripts（本 skill 自带，优先调用）

`scripts/` 下自带 6 个 Python 脚本——**机械活交给脚本，判断交给 LLM**。研究过程中优先调用，保证一致性、可追溯、可 diff。纯标准库，零第三方依赖；`sync_to_amap.py` 额外调用本地 amap-gui CLI（不引 Python 第三方包）。

### `case_schema.py` — 数据契约（被其他脚本共享）
所有中间结果（公司/部门/人员/系统/温度/信源）落到统一的 `Case` 结构。每个 phase 往 Case 里 append 一类数据，最后由 render 脚本统一读取渲染。无需命令行调用，是数据形状约定。

### `detect_it_systems.py` — IT 系统环境检测
把招聘 JD / 新闻 / 招标拼接文本喂进去，自动检出 ERP/MES/MOM/WMS/WCS/SCADA/QMS/OA/PLM/BI，每条带 confidence / 原文 evidence / integration_opportunity。
```bash
python3 scripts/detect_it_systems.py --input raw_text.txt --output systems.json
# 输出可直接作为 Case.it_systems
```

### `render_battlecard.py` — 销售作战卡渲染
读 Case + extras（LLM 填的痛点/接触建议/风险/证明材料），输出固定版式作战卡 markdown。
```bash
python3 scripts/render_battlecard.py --case case.json --extras extras.json --date 2026-07-18 --output battlecard.md
```

### `render_powermap.py` — 权力地图渲染
读人员 + 汇报边 + 温度，输出 Mermaid（D/T/B/U 四色，可渲染成图）+ ASCII 兜底。
```bash
python3 scripts/render_powermap.py --people people.json --edges edges.json --company "双环传动" --format both --output powermap.md
```

### `plan_route.py` — 多客户拜访路线排序（TSP）
读 N 个客户（含坐标），haversine 直线距离 + 暴力(N≤8)/最近邻+2-opt(N>8) 求最优访问顺序，输出 ordered_clients + total_distance_km + legs。城市内直线距离与驾车距离高度相关，排序够准；真实驾车路线由 sync_to_amap 调高德呈现。
```bash
python3 scripts/plan_route.py --input clients.json --output route_plan.json
# clients.json: {"start":{name,location}, "clients":[{name,location},...]}
# 输出含 ordered_clients / total_distance_km / legs，直接作为 sync_to_amap --mode route 的输入
```

### `sync_to_amap.py` — 高德 amap-gui CLI 桥接
把路线/客户同步到本地 amap-gui 地图容器或手机端地图小程序。三模式：`route`（画驾车路线，需 amap-gui start）、`markers`（聚焦显示客户分布，需 amap-gui start）、`wia-csv`（生成手机端地图小程序批量导入 CSV，纯本地）。
```bash
amap-gui start  # 先启动地图容器（route/markers 模式必需）
python3 scripts/sync_to_amap.py --mode route --input route_plan.json
python3 scripts/sync_to_amap.py --mode markers --input case.json
python3 scripts/sync_to_amap.py --mode wia-csv --input case.json --output customers.csv  # → wia.amap.com 批量导入
```

---

## Research SOP

> **数据契约**：研究过程所有中间结果落到 `scripts/case_schema.py` 的 `Case` 结构（company / departments / people / it_systems / sources）。每个 phase 往 Case 里 append 一类数据，case.json 可增量保存、断点续跑，最后由 render 脚本统一渲染。

### Phase 1: Clarify Scope

Before heavy tool use:

1. **Confirm company**: Legal name, common name, parent entity.
2. **Confirm depth**: Overview only vs. full employee list vs. key people + profiles.
3. **Confirm outputs**: Org chart, employee profiles, battle card, power map.
4. **Confirm constraints**: Public sources only; no auth-required LinkedIn unless user has browser/session.

### Phase 2: Company Overview

1. Run parallel web searches:
   - `"[Company] company overview funding employees products"`
   - `"[Company] 招聘 数字化 IT 岗位"` (job postings)
   - `"[Company] 2025 2026 年报 营收"` (annual report)
2. Extract: company name, legal entity, estimated headcount, funding stage, main product lines, headquarters.
3. Begin **IT system environment detection** (see Phase 3.5 below).

### Phase 3: Leadership & Department Discovery

1. **Leadership**:
   - Search: `"[Company] CEO 董事长 高管团队"`
   - Search: `"[Company] 副总裁 VP 总监 组织架构"`
   - Produce leadership table: name, title, salary (if public), background.

2. **Departments / business lines**:
   - Infer from job listings (careers page).
   - Infer from titles in search results.
   - Cross-check with company blog, press, "team" or "about" pages.

3. **Factory Decision-Role Classification** — for each key person found, classify into one of:

| Role | Typical Titles | Concern | Signal Sources |
|------|---------------|---------|----------------|
| **Strategic Driver (D)** | GM, Plant Manager, Group CIO/CTO | ROI, digital strategy, competitor moves | Annual reports, government subsidies, keynote speeches |
| **Technical Gatekeeper (T)** | IT Manager, Automation Engineer, Equipment Director | System compatibility (U8/K3/SAP), interface standards, maintenance cost | Job posting requirements, tech blogs |
| **Budget Approver (B)** | CFO, Procurement VP | TCO, payment terms, supplier qualifications | Tender announcements, supply chain news |
| **End User (U)** | Workshop Director, Team Leader, Operator | Ease of use, impact on piece-rate wages, training cost | Factory employee posts on social media |
| **External Influencer** | Industry consultant, System integrator, Equipment vendor | Ecosystem compatibility, integration difficulty | Partner websites, industry whitepapers |

### Phase 3.5: IT System Environment Detection (Industrial Edition)

Infer the target company's existing IT systems:

```
System inference tree:
├── ERP
│   ├── 用友 U8/T+ → cDefine custom fields, ST_CurrentStock inventory
│   ├── 金蝶 K/3, 云星空 → BOS platform extensibility
│   ├── SAP/Oracle → ABAP/interface standards
│   └── 黑湖小工单 → MQTT/API connectivity
├── MES/SCADA → self-built vs purchased (technical autonomy indicator)
├── WMS/WCS → deployed? (warehouse automation indicator)
└── OA/Collaboration → 钉钉/飞书/企业微信 (organizational toolchain)
```

Detection methods:
1. Search job postings for keywords: "熟悉用友", "金蝶运维", "U8 开发", "SAP"
2. Search tender announcements for recent IT procurement
3. Check tech blogs (CSDN/知乎) for employees' system integration posts
4. **自动检测（优先）**：把上面搜集到的 JD/新闻/招标文本拼成一个文件，调用脚本一次性检出：
   ```bash
   python3 scripts/detect_it_systems.py --input collected.txt --output systems.json
   ```
   输出含 type/name/confidence/evidence/integration_opportunity，直接作为 Phase 8 的 Case.it_systems。hedging 词（"待确认/推测"）自动降低置信度，互斥业务系统（如 D-MOM + MOM）自动合并去重。

### Phase 4: Employee Discovery by Department

For each department (or for "key people" only if scope is limited):

1. Search: `"[Company] [Department] engineer"` / `"[Company] [Role]"`
2. Deduplicate by name; attach department from title heuristics.
3. Output: **Employee list** with name, inferred department, title, sources.

### Phase 4.5: Decision Temperature Scoring (Industrial Edition)

For each key person, score their openness to external digital solutions:

```yaml
decision_temperature:
  score: 1-10  # 1=conservative, 10=actively pushing
  signals:
    positive:
      - Recent digital transformation speech/article
      - Job posts with "工业互联网" "智能制造" keywords
      - Company received tech-upgrade subsidy
      - LinkedIn/脉脉 profile marked "Open to innovation"
    negative:
      - Recent layoffs/budget cuts
      - Just deployed competitor's system
      - Publicly expressed "AI replacement anxiety"
    neutral:
      - Traditional manufacturer with no digital history
      - Frequent leadership changes
  recommended_approach:
    - First contact method (tech exchange / executive visit / trade show invite)
    - Pain point angle (cost reduction / efficiency / compliance / competitive pressure)
    - Evidence to prepare (ROI calculation / industry case / tech demo)
```

### Phase 5: Employee Profile Building

For each key person:
1. **LinkedIn**: Profile → experience, education, skills.
2. **Twitter/X**: If handle known, get profile + recent posts.
3. **GitHub**: If handle/name matches, search repos/contributions.
4. Merge into **profile object**.

### Phase 6: Social Relationship Mapping (Optional)

Invoke **`social-network-mapper`** with key people's social handles.

### Phase 7: Org Chart & Power Map Visualization

1. Build **hierarchy data**: company → departments → key individuals.
2. Generate **org chart**.
3. Additionally generate **Buyer Power Map**:

```
        ┌──────────────┐
        │   CEO/GM      │  ◄── Strategic Decision Maker (D)
        └──────┬───────┘
               │
    ┌──────────┼──────────┐
    │          │          │
    ▼          ▼          ▼
┌───────┐ ┌───────┐ ┌───────┐
│VP Ops │ │IT Mgr │ │ CFO   │
│(U)    │ │(T)    │ │(B)    │
└───────┘ └───────┘ └───────┘

Legend: D=Decision Maker, T=Technical Gatekeeper, B=Budget Approver, U=End User
Solid line = confirmed reporting | Dashed = inferred
Color depth = decision temperature (dark=positive, light=conservative)
```

**自动渲染（优先）**：不必手画上面的 ASCII 框，把人员、汇报边、决策温度交给脚本生成 Mermaid + ASCII：
```bash
python3 scripts/render_powermap.py --people people.json --edges edges.json --company "[Company]" --format both --output powermap.md
```
people.json 每项 `{name, title, decision_role, decision_temperature}`；edges.json 为 `[[上级, 下属], ...]`。Mermaid 输出在支持 Mermaid 的环境直接渲染成四色组织图，ASCII 为兜底。

### Phase 8: Synthesis & Report

Output structure:
1. **Executive summary** (company + org at a glance)
2. **Company overview** (funding, size, product lines, digital maturity)
3. **IT system environment** (detected ERP / MES / OA systems + integration opportunities)
4. **Organization structure** (departments + key leads + decision-role classification)
5. **Decision temperature assessment** (per-person scores + signals + recommended approach)
6. **Sales Battle Card** (one-pager, see §Battle Card below)
7. **Buyer Power Map** (visualization)
8. **Sources and limitations** (with confidence levels)

Quality: cite sources, note confidence [HIGH/MEDIUM/LOW], state gaps.

**自动渲染作战卡与权力地图（优先）**：第 6、7 项输出直接调用脚本生成，不必手填模板：
```bash
python3 scripts/render_battlecard.py --case case.json --extras extras.json --date 2026-07-18 --output battlecard.md
python3 scripts/render_powermap.py --people people.json --edges edges.json --company "[Company]" --output powermap.md
```

---

## Battle Card Format (One-Pager)

```
┌─────────────────────────────────────────────────────────┐
│  🎯 [Company Name] Sales Battle Card          [Date]   │
├─────────────────────────────────────────────────────────┤
│  Key Decision Maker: [Name/Title]                        │
│  Technical Gatekeeper: [Name/Title]                      │
│  Budget Owner: [Dept]         Decision Temp: [Score/10]  │
│                                                          │
│  Existing Systems: [ERP] [MES] [WMS] ...                 │
│  Integration Opportunity: [System] → [Replaceable/Compat]│
│                                                          │
│  Core Pain Points (from public signals):                 │
│  1. [Pain Point 1]                                       │
│  2. [Pain Point 2]                                       │
│                                                          │
│  Recommended First Contact:                              │
│  - Angle: [Topic/Angle]                                  │
│  - Contact: [Name/Title] (Reason: [why them])           │
│  - Opening line: [One sentence]                           │
└─────────────────────────────────────────────────────────┘
```

> 上面的模板是**字段说明**。实际产出优先调用 `render_battlecard.py` 自动渲染（保证版式一致、字段不丢），仅在无法调用脚本时才按此模板手填。

---

## Speedrun SOP (30 min)

For time-constrained scenarios:

| Time | Action | Tools |
|------|--------|-------|
| 0-5 min | Quick company overview (web_search × 3: official site + corporate registry + job site) | web_search |
| 5-12 min | Leadership capture (CEO/CTO/VP targeted search) | web_search, people-search |
| 12-18 min | Department inference (job postings analysis + official org page) | web_fetch × 5 |
| 18-22 min | IT system detection (job postings + tender keywords) | grep + web_search |
| 22-27 min | Decision temperature scoring + battle card generation | LLM synthesis |
| 27-30 min | Output one-pager report | In-chat rendering |

Verified speed: 3 real-world tests, average 16 minutes.

---

## 拜访路线规划（高德地图对接）

调研产出客户后，外勤执行前：把明天要拜访的客户排最优顺序、电脑画线、手机打卡。

### 前置：安装 amap-gui + 申请高德 key

1. `npm install -g @amap-lbs/amap-gui`（需 Node.js）
2. 一条命令配置 key（**推荐，引导式向导**）：
   ```bash
   python3 scripts/setup_amap.py
   ```
   自动开浏览器到高德控制台 → 引导你申请 **Web端(JS API)** key + 安全密钥 → 粘贴回终端 → 写入 `.env`（被 gitignore 忽略，不入库）→ 轻量验证。需先完成个人认证（未认证配额 = 0）。
   - 非交互（CI/脚本）：`python3 scripts/setup_amap.py --key KEY --secret SECRET`
   - 查现状：`python3 scripts/setup_amap.py --check`
3. `amap-gui start` 启动本地地图容器（route/markers 模式必需；wia-csv 不需要）

> 高德 key 是**开发者凭证**（非用户 OAuth），必须本人申请——这是地图 API 行业惯例（同 OpenAI key）。setup 向导把申请摩擦降到一条命令，但无法做到"扫码自动授权"。

### 流程（电脑规划 + 手机外勤两条腿）

**自动排序（优先）**：把要拜访的客户坐标交给 plan_route 求 TSP 最优顺序：
```bash
python3 scripts/plan_route.py --input clients.json --output route_plan.json
# 输出含 ordered_clients / total_distance_km / legs，直接作为 sync_to_amap --mode route 的输入
```

**电脑端画线**：amap-gui 地图容器画出明天驾车路线 + 客户分布：
```bash
amap-gui start && python3 scripts/sync_to_amap.py --mode route --input route_plan.json
python3 scripts/sync_to_amap.py --mode markers --input case.json
```

**手机端打卡**：生成 WIA 批量导入 CSV → 手动上传 wia.amap.com → 手机高德 App 看客户 / 规划拜访 / 打卡 / 轨迹：
```bash
python3 scripts/sync_to_amap.py --mode wia-csv --input case.json --output customers.csv
# → 浏览器开 wia.amap.com → 批量导入 customers.csv
```

> ⚠️ 高德路径规划（CLI/API）**不自动排最优顺序**——必须先 plan_route 排序再喂给 amap-gui。waypoints 实测**只支持地名（POI 关键词）逗号分隔，不支持坐标**（传坐标会被当搜索词模糊匹配到无关 POI）；最多 16，仅 driving。WIA 未开放批量 API，手机端同步只能"脚本生成 CSV + 手动上传"。城市内 haversine 直线排序够准，真实驾车路线由 amap-gui route 呈现。

---

## Data Model Conventions

- **Company**: name, legal_name, headcount_estimate, funding_stage, product_lines, careers_url, about_url, digital_maturity, address, location ({"lng","lat"} 高德 GCJ02 坐标).
- **Department**: name, inferred_from (job_listings | titles | about_page), key_lead_name.
- **Person**: name, title, department, decision_role (D/T/B/U), decision_temperature (1-10), linkedin_url, twitter_handle, github_handle, profile_summary.
- **IT System**: type (ERP/MES/WMS/OA), name, confidence, integration_opportunity.
- **Org chart**: tree of (node_name, node_type: company | department | person, children[]).

---

## Information Source Priority

1. **Official**: Company website (about, team, careers), press releases, annual reports.
2. **Structured**: LinkedIn (public), Crunchbase, corporate registries.
3. **Social**: Twitter/X (profiles, mutual follows, interactions).
4. **Secondary**: News, blogs, GitHub — for cross-check and enrichment.

When sources conflict, state both and label confidence.

---

## Cross-Validation and Inference Rules

- **Department from title**: "Software Engineer" → Engineering; "Product Manager" → Product; "Head of Growth" → Growth/Marketing.
- **Industry-specific**: "车间主任" → Production; "设备科长" → Equipment; "质量经理" → Quality.
- **ERP detection**: "U8" / "用友" → Yonyou U8; "金蝶" → Kingdee; "SAP" → SAP.
- **Deduplication**: Match by normalized name + company; prefer LinkedIn as canonical.
- **Missing data**: Clearly mark "unknown" or "inferred"; do not invent.

---

## Error Handling

- **No company results**: Broaden query (legal name, parent company, product name).
- **No people results**: Try product name + "team", or company + "LinkedIn".
- **Auth-required LinkedIn**: Offer browser-use or manual export.
- **Rate limits**: Batch requests; use sub-agents for large sets.
- **No IT system data**: Mark as "unconfirmed", note that greenfield detection is itself intelligence.

---

## Output Checklist

- [ ] Company overview with sources
- [ ] IT system environment detection
- [ ] Department list and key leads (with decision-role labels)
- [ ] Decision temperature assessment per key person
- [ ] Employee list per business line
- [ ] Sales battle card (one-pager)
- [ ] Buyer power map (visual)
- [ ] Optional: social graph summary
- [ ] Optional: org chart diagram file
- [ ] Final report with citations and confidence notes

---

## Related Skills

- **social-network-mapper** — Mutual follows, interactions, graph visualization.
- **company-research** — Company-level search.
- **people-search** — People discovery.
- Diagram tools — Org chart and diagram output.

---

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2025-12 | Original marketplace release — general org research |
| 1.1 | 2026-04 | Industrial B2B enhancement: factory decision roles, IT system detection, decision temperature scoring, battle card format, speedrun SOP |
