# org-structure-research

> Industrial B2B Sales Intelligence Skill  
> Version 1.1  
> Author: 方德凯 (Fang Dekai) · 杭州引量科技

**30分钟 · 一家工厂 · 完整决策链情报**

"Turn 'Who do I talk to?' into 'Here's your battle card.'"

---

## 概述

`org-structure-research` 是一个 AI Agent Skill，用于系统化调研企业组织架构，输出可直接用于 B2B 销售的决策链情报。工业增强版新增了工厂决策角色框架、ERP/MES 系统环境检测、决策温度评分和销售作战卡格式。

### 能力一览

| 能力 | 说明 |
|------|------|
| 公司全景 | 官网、年报、招聘、新闻 并行搜索 |
| 决策链发现 | CEO/CTO/VP + 5层决策角色分类 (D-T-B-U) |
| 系统环境检测 | 自动推断 ERP/MES/WMS/OA 技术栈 |
| 决策温度评分 | 1-10 量化评估 + 升温/降温信号 + 接触策略 |
| 销售作战卡 | 一页纸标准化输出 |
| 权力地图 | 可视化采购决策层级 |

---

## 安装

### 方法 1：直接复制到 agent（推荐）

```bash
# 将整个 org-structure-research 文件夹复制到目标 agent 的 skills 目录
cp -r org-structure-research/ <agent-core-path>/skills/
```

### 方法 2：通过 marketplace 安装

从 skill marketplace 安装 `org-structure-research` 基础版，再用本包的 `SKILL.md` 覆盖。

### 依赖

本 Skill 依赖以下子 Skill（需预先安装）：
- `company-research` — 公司搜索
- `people-search` — 人员搜索
- `social-network-mapper` — 社交图谱（可选）

无需额外运行时依赖。

---

## 使用

### 基础用法

```
调研 [公司名] 的组织架构，需要销售情报——谁是决策者、用什么系统、决策温度如何
```

### 快速模式（30 分钟极速版）

Skill 内置 Speedrun SOP，会自动压缩到 5 个阶段、30 分钟完成。

### 输出物

1. **公司概览** — 规模、产品线、数字化成熟度
2. **决策链** — 关键人物 + D-T-B-U 角色标注
3. **系统环境** — 已部署的 ERP/MES/WMS 清单
4. **决策温度** — 每人 1-10 分 + 信号来源 + 接触策略
5. **销售作战卡** — 一页纸，可直接带上门的完整情报
6. **权力地图** — 可视化决策层级

---

## 实测数据

3 次真实企业验证：

| 测试目标 | 行业 | 规模 | 关系 | 耗时 |
|---------|------|------|------|------|
| 双环传动 | 汽车零部件 | ¥91亿 | 潜在客户 | 18 min |
| 汇川技术 | 工业自动化 | ¥430亿 | 生态伙伴 | 15 min |
| 黑湖科技 | 工业 SaaS | ¥70亿 | 直接竞品 | 15 min |

平均耗时：**16 分钟** | 传统方式：4-6 小时 | 效率提升：**93%**

完整报告见 [`examples/`](examples/) 目录。

---

## 文件结构

```
org-structure-research/
├── SKILL.md                  ← Skill 主体（完整版）
├── README.md                 ← 本文件
├── CHANGELOG.md              ← 版本记录
└── examples/                 ← 实测案例
    ├── 双环传动-销售情报报告.md
    ├── 汇川技术-销售情报报告.md
    └── 黑湖科技-竞合战略情报报告.md
```

---

## 适用场景

- ✅ 工业 SaaS / IIoT 销售团队售前调研
- ✅ B2B 大客户采购决策链分析
- ✅ 渠道合作伙伴评估
- ✅ 竞品对标与竞合策略制定
- ✅ 制造业、汽车、自动化、食品、纺织等行业

---

## 自定义

Skill 的工业决策角色框架和系统检测规则在 `SKILL.md` 中标注了 `(Industrial Edition)` 标记。如需适配其他行业，修改 Phase 3.5 的检测模板和 Phase 4.5 的评分信号即可。

---

## 许可

本 Skill 由方德凯（杭州引量科技）基于 marketplace 基础版深度定制。可自由使用、修改、分发。如需商用支持或定制开发，请联系作者。

---

## 作者

**方德凯 (Fang Dekai)**  
杭州引量科技创始人 · Evomake  
8 年工业数字化经验 | 服务 200+ 工厂 | 全栈开发者
