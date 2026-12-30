---
include:
  - 现状体检
  - 迁移计划与进度
  - 外部技能收录记录
  - notes 方法取舍实测

exclude:
  - 现行规范
  - 决策理由
  - 变更记录
---

# skills-hub 状态快照

**时点材料**：写下来那天为真，之后不随设计变化而更新。判断"现在该怎么做"读 [`架构-architecture.md`](./架构-architecture.md) 与 [`参考-reference.md`](./参考-reference.md)。
事故叙事单独放在 [`事故-postmortem.md`](./事故-postmortem.md)；版本变更见 [`变更史-changelog.md`](./变更史-changelog.md)。

> **2026-12-30 时点注**：以下涉及指针桩、junction、bootstrap、doctor 的记录均为当时状态；这些机制已由 [决策 D16](./决策-decisions.md#2-决策记录) 取消。其中提到的 `vendor/skills-hub` submodule 部署也已由 [决策 D17](./决策-decisions.md#2-决策记录) 取消，改由 cc switch 直接以 GitHub 仓库为技能来源。（`快照` 里的 submodule 只作历史记录保留，不再更新。）

## 1. 现状体检（迁移前快照）

> 2026-10-22 实测；v0.5 复核修正，修正项见 [变更史](变更史-changelog.md#1-变更记录)。仅作对比基线，现在的结构见 [架构](架构-architecture.md#3-架构)。

| 观测项 | 结果 |
|---|---|
| `SKILL.md` 文件总数 | **75 原始 / 57 有效**（18 个落在 `node_modules`、`.venv`、`video`、`旧项目参考` 内，是 Playwright / FastAPI 等第三方包自带，不属于 skill 层） |
| 有效文件总体积 | 123.8 KB（平均 2.17 KB，最大 `easyeda-api` 31.5 KB） |
| skill 目录形态 | **5 类**：`agent/skills`、`.cursor/skills`、`.github/skills`、`.codebuddy/skills`、`.reasonix/skills` |
| 工具目录分布 | `.cursor` 8 个项目、`agent` 5 个、`.github` 4 个、`.codebuddy` 1 个（idpm-frontend2）、`.reasonix` 1 个（logo） |
| 已有 submodule | `v2x-sandbox/agent/skills/easyeda-api`（真 gitlink `160000`，指向 GitHub 上游）；**决定：作为项目专属 skill 保留原地，不入 hub（[easyeda-api 处置](决策-decisions.md#4-决定说明easyeda-api-的处置)）** |
| 副本一致性 | **修正 v0.4 的"已漂移"判断**：`.cursor/`、`.github/` 下 250–320 B 的文件是**桩**，与 `agent/` 正文不同属设计使然，**不是漂移**。真实差异只有两类：① **EOL**（`runtime-debug` 的 `.cursor` 桩为 LF、`.github` 桩为 CRLF，正文逐字相同）；② **集合不对称**（`netview` 只在 `agent`+`.github`，`promo-film` 只在 `agent`+`.cursor`） |
| 桩（pointer stub） | 已自发存在：`.cursor/skills/*/SKILL.md` 多数是 0.2–0.3 KB 的"读取并执行 `agent/skills/xxx/SKILL.md`" |
| 本机链接能力 | **junction 可建且无需提权**（`mklink /J` 实测成功）；**无 symlink 权限**（`mklink /D` 报权限不足、非管理员、开发者模式未开）。Windows Python 可能将 junction 目标返回为 `Global\`、`\??\` 或 `\\?\` 前缀，比较前必须归一化（R15） |
| 目标环境 | Windows；管理脚本在 Python 3.9+ 上运行，由本机已配置的解释器执行，不绑定具体安装路径（[解释器要求](参考-reference.md#4-解释器要求)） |

## 2. 迁移计划与进度（2026-10-22 起）

| 阶段 | 内容 | 完成判据 |
|---|---|---|
| P0 | 建 hub 骨架（`_meta/`、README、`.gitattributes`），推送 GitHub | hub `validate -Scope Hub` 通过；干净克隆后 submodule 初始化、bootstrap、doctor、`validate -Scope Project` 通过；工具加载测试见 [开放问题登记](参考-reference.md#7-开放问题登记) O1（未验证） |
| P1a | 试点 `v2x-sandbox`：迁 `doc-management`（迁移时名 `doc-index`）与 `runtime-debug`；`easyeda-api`、`easyeda-api-ext` 保持原地；`.cursor` / `.github` 改 junction | `doctor` 全绿；工具发现兼容性本轮按用户决定跳过，不视为已验证 |
| P1b | 已完成：`chip-verify`、`netview`、`promo-film`、`stm32-cubemx` 已迁入 hub；`stm32-debug` 含 v2x 专属硬件资料与固件脚本路径，按用户决定保留在 `v2x-sandbox` | 4 个技能在 Hub 校验通过；`stm32-debug` 仍为项目内正文 |
| P2 | 批量迁移其余项目中需要共享的 skill（`idpm-frontend2` / `zhu-rh-idpm-frontend` / `XiaoLight` / `zhang-l-*` 优先；不由复用次数决定取舍，不需要共享的留在项目内） | 每个项目：`doctor` 全绿 + 旧副本删除 |
| P3 | 清理：删除已迁走的实体副本、更新 `AGENTS.md` 里 `agent/` 的描述、清掉 `.codebuddy`/`.reasonix` 的试验残留 | **只统计五个扫描根**：`SKILL.md` 数量收敛到"hub 数 + 桩数 + 私有数"。**不可用递归全库计数**——`node_modules` / `.venv` / `video` 内另有 18 个第三方 `SKILL.md`，永远收敛不了 |

## 3. 外部技能收录记录（2026-10-22 起）

已收录 `agent-experience`、`error-handling`、`responsive-ui`、`ci-test-reliability`、`stacked-prs`、`prose-leakage`、`grill`；筛选判据见 [`AGENTS.md`](../AGENTS.md)「不要做」，依赖 `pnpm change-scope`、Cordis 插件体系、双语站点流水线或 Agent Notes 目录约定的 13 个技能未收。

## 4. notes 方法取舍实测（2026-10-24）

### 4.1 拆分前的单一设计文档实测

| 指标 | 数值 | 含义 |
|---|---|---|
| 体积 | 468 行 / 45.9 KB / 16 章 / 24 小节 | 单文件承载全部设计 |
| 决策条数 | 14 条（D1–D14，D10 已废止） | 需要可追溯管理的对象 |
| **`§N` 章节引用** | **52 处** | **没有任何机制校验其有效性** |
| 决策编号引用 | 18 处 | 同上，纯文本 |
| 硬编码日期 | 21 处 | 每次推进都可能过期 |
| 变更记录 | 13 条 | 与决策表、正文并存 |

### 4.2 已发生的故障

事故经过与根因见 [`事故-postmortem.md`](./事故-postmortem.md#1-规则废止未同步2026-10-24)。

### 4.3 升级阈值实测

按现行判据（`doc-management/决策记录模式.md` 的「启用条件」）实测：拆分前的单一设计文档 621 行 / 14 条决策；三种状态并存未出现、并发维护者 1 人、静默失效 1 次（D10 涉及 5 处引用）、同一主题二次推翻 0 次——**0 条满足**，当时判断搬 notes 是过度设计。

### 4.4 当时列出的三件事与结果

1. 把设计文档的 `§N` 引用改成小节锚点 → 已做：46 处转为链接，锚点校验 0 缺失。
2. 在设计文档顶部加一条规则（决策废止时同步搜索引用；同一规则只在一处完整陈述）→ 已做：规则现写在 `doc-management/SKILL.md`。
3. 记录触发条件 → 已落到 `doc-management/决策记录模式.md` 的「启用条件」。

后续：设计文档于同日按文档时态三拆，随后再按用途分层为架构 / 参考 / 指南 / 决策 / 快照 / 变更史，见 [`变更史-changelog.md`](./变更史-changelog.md#1-变更记录)。
