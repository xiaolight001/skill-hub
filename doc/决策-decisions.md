---
include:
  - 方案取舍
  - 被否决的替代方案
  - 决策 D1 至 D18
  - 旧决策归档
  - 两项决定说明

exclude:
  - 现行规范
  - 操作步骤
  - 实施进度与实测快照
---

# skills-hub 决策记录

记录"为什么这么定"与"否决了什么"。只增不改：废止时保留原文并加删除线。
现行规范见 [`架构-architecture.md`](./架构-architecture.md) 与 [`参考-reference.md`](./参考-reference.md)；生效时点见 [`快照-status.md`](./快照-status.md)；另一份决策分析见 [`决策-notes-method.md`](./决策-notes-method.md)。

## 1. 方案取舍

### 1.1 hub 如何内嵌（主决策）

| | 机制 | catalog 成本 | 可复现性 | 判定 |
|---|---|---|---|---|
| ~~A 单仓 + 指针桩~~ | hub 挂 `vendor/`，扫描根只放桩 | 只付启用的 N 行 | 强（桩随仓库走） | ~~采纳~~ 已归档：由 D16 取代 |
| B 单仓 + sparse-checkout | 只检出用到的目录 | 0 额外 | **弱**：sparse 配置存于 `.git/modules/...`，不随仓库分发 | ✗ 否决 |
| C 单仓 + `skills.json` 清单 | loader 读清单过滤 | 只付启用的 N 行 | 强 | ✗ 否决 |
| D 安装器 + lock（vendor 模式） | 脚本拷选中的 skill | 0 额外 | 中（依赖脚本） | ✗ 否决 |

**否决理由（各一句）**

- **B**：20 个项目 = 20 份互不相同的稀疏视图，却无法用仓库自身表达；clone/CI 都要补跑命令，换机器即丢配置。可复现性是硬伤。
- **C**：DSH / Cursor / CodeBuddy 都不认自定义清单，需要自研 shim，等于把"git 能表达的目录存在性"另造一套机制；且清单易与现实漂移，失效是静默的。
- **D**：丢失 submodule 语义（与 G2 冲突）；升级要改 lock 再提交，且副本问题以"精选版"形式回归。

> 曾考虑"C 的窄用途"——把第三方 skill 单列为 per-skill submodule。`easyeda-api` 的处置最终落在"项目专属 skill 就地保留"（[easyeda-api 处置](决策-decisions.md#4-决定说明easyeda-api-的处置)），不需要第二个挂载点，因此该分支不启用。
>
> 2026-12-30 补记：指针桩机制已取消，改由 cc switch 直接指向 hub（D16）。

### 1.2 多工具目录如何适配（次决策）

| | 机制 | 物理副本 | clone 即用 | 主要短板 | 判定 |
|---|---|---|---|---|---|
| ~~B1 junction~~ | `.cursor/skills`、`.github/skills` 为目录联接，指向 `agent/skills` | **1 份** | ❌ 需一次 bootstrap | 联接点不进 git；仓库搬家后目标失效 | ~~采纳~~ 已归档：由 D16 取代 |
| B2 生成式多份桩 | 每个工具目录各放一份 6 行桩，脚本生成 + 校验 | 3 份 | ✅ | 文件数 ×N，description 三处重复 | ✗ |
| B3 提交式 symlink | git `120000` 链接 | 0 额外 | ⚠️ | **本机无权限**：会落成文本文件，工具看到的是文件不是目录 | ✗ 不可行 |
| B4 地址文件指路 | 工具目录里放一个文本，写明 `agent/skills` 地址 | 0 | ✅ | 失去原生 skill catalog，靠模型自觉 | ✗ |

> 2026-12-30 补记：junction 机制已取消，由 cc switch 直接指向 hub 作为技能来源（D16）。

## 2. 决策记录

| # | 决策 | 依据 |
|---|---|---|
| D1 | 采用单仓 hub，而非 per-skill 多仓 | 单人维护 20 项目，仓库数成本 O(1) vs O(N)（可维护性） |
| ~~D2~~ | 已归档：hub 用 submodule 内嵌，不用安装器/lock | 由 D17 取代（2026-12-30 取消 submodule，改由 cc switch 直接拉取 GitHub 仓库） |
| ~~D3~~ | 已归档：hub 挂 `vendor/skills-hub`，不挂 `agent/skills` | 由 D17 取代（2026-12-30 取消挂载点，宿主项目不再含 hub 文件） |
| ~~D4~~ | 已归档：用指针桩做启用清单，不用 `skills.json` | 由 D16 取代（2026-12-30 取消桩层） |
| ~~D5~~ | 已归档：桩只允许一层，直指 hub | 由 D16 取代（2026-12-30 取消桩层） |
| ~~D6~~ | 已归档：默认 pin commit，不跟随分支 | 由 D17 取代（2026-12-30 取消 submodule，版本由 cc switch 刷新来源控制） |
| D7 | hub 根平铺，不套 `skills/` 子层 | 挂载路径语义正确（`.../skills-hub/stm32-debug`） |
| D8 | 托管 GitHub，仓库手动创建 | 原为 Gitee（国内拉取速度），2026-12-30 迁移至 GitHub；不由脚本代建，避免权限与命名耦合 |
| D9 | `easyeda-api` 定为项目专属 skill，不入 hub | 它是第三方上游 submodule（475 个受跟踪文件，含 `node_modules`，会被 Hub 的依赖目录校验拒绝）；留在项目内更便于跟随上游更新（[easyeda-api 处置](决策-decisions.md#4-决定说明easyeda-api-的处置)） |
| ~~D10~~ | 已废止：不再以"≥2 个项目复用"作为收录门槛 | 用户 2026-10-22 决定移除该门槛；改以"是否依赖上游专属设施"作为技术判断依据，判据见 [`AGENTS.md`](../AGENTS.md)「不要做」 |
| ~~D11~~ | 已归档：工具目录用 **junction**，不用 symlink、不用多份桩 | 由 D16 取代（2026-12-30 取消 junction，改由 cc switch 直接指向 hub） |
| ~~D12~~ | 已归档：桩层放在**项目内**，不放 hub 内 | 由 D16 取代（2026-12-30 取消桩层） |
| ~~D13~~ | 已归档：禁用 `git clean -xdf`（本项目群内） | 原因为 junction 会被穿透；junction 已取消，此条随之归档 |
| **D14** | `code-map` 只派生可机械重算的结构事实（模块、公开面、依赖边、入口点），不含文件职责与设计意图 | 照搬 aoci 的逐文件语义索引需要模型参与：描述写错无法校验、每次改动要重跑，与"零自研工具链 + 幂等脚本"冲突（可维护性 / 一致性） |
| **D15** | 收录外部 skill 只取正文协议，宿主专属的触发与调用声明不进 hub | `disable-model-invocation`、`agents/openai.yaml` 这类字段在本仓库没有消费方：校验不拦额外键、宿主也不读，写进去等于静默失效；用户触发约束改由 description 的触发措辞承担（一致性） |
| **D16** | 取消宿主加桩与 junction，改由 cc switch 直接指向 `vendor/skills-hub` 作为技能来源 | 桩层与 junction 维护成本高（bootstrap / doctor / 排除规则 / 搬家重跑）；cc switch 已在用，由人工操作接入即可。代价是接受全量暴露、废止按需暴露目标；项目专属 skill 仍在宿主 `agent/skills` 由 cc switch 额外指向。同步决定 description 加 `[短中文名] ` 前缀，由 validate 校验。**2026-12-30 追加**：`name` 统一为「领域前缀-对象」，前缀白名单 `agent- ui- doc- code- hw- debug- test- git- core- media- req-` 由 validate 校验；全部 15 个 skill 已重命名，无旧名别名，宿主 cc switch 配置需同步改名（人工处理）。**2026-12-30 再追加**：`vendor/skills-hub` 挂载点已由 D17 取消，来源改为 GitHub 仓库本身 |
| **D17** | 取消 `vendor/skills-hub` submodule 部署，完全改用 cc switch 以 GitHub 仓库 `xiaolight001/skill-hub` 为技能来源 | cc switch 的 `skill-backups` 元数据已记录该仓库为来源（`readmeUrl` 指向 GitHub），它自己就把每个 skill 安装到 `~/.cc-switch/skills/<name>` 并以目录链接接进各工具；宿主侧再挂一份 submodule 只是多一份副本与一条版本链。取消后宿主项目零改动、无 `.gitmodules`、无 bump 动作；代价是失去按项目 pin（D6 归档），升级改为在 cc switch 刷新来源。同步：skill 内的脚本路径从 `vendor/skills-hub/<name>/scripts/...` 改为 skill 目录内相对路径 `scripts/...`；`架构`/`参考`/`指南`/`术语`/`AGENTS`/`README` 去掉挂载点、gitlink、bump 表述 |
| **D18** | `description` 前缀改为 `【短中文名】`，整行必须是合法 YAML plain scalar | 原反引号前缀 `` `短中文名` `` 在 YAML plain scalar 中是保留起始字符，Copilot 运行时解析 frontmatter 失败，15 个 skill 全部被静默跳过；validate 原先只用正则取行，未校验 YAML 合法性。改为全角括号前缀后不再触发 YAML indicator，validate 同步检查 `: `、` #`、制表符等敏感序列 |

## 3. 决定说明：桩层为什么放在项目内（已归档）

> 2026-12-30 归档：桩层与 junction 已由 D16 取消，以下原文保留作历史记录。

| 变体 | 结构 | 结果 | 判定 |
|---|---|---|---|
| **V1 项目内** | `<项目>/agent/skills/<name>/SKILL.md`（实体桩） | 每个项目一套启用清单 | ✅ **采纳** |
| V2 hub 内 | `vendor/skills-hub/agent/skills/...`，项目里 `agent` 链过去 | 20 个项目共享同一份清单 = 全量暴露 | ✗ |
| V3 hub 存 profile | 清单在 hub，项目侧生成桩 | 跨仓库耦合，改一个项目要动 hub 并 bump 全体 | ✗ |

理由：

1. **启用清单是项目属性。** 放进 hub 等于让 hub 知道"哪个项目要哪些 skill"，调一个项目的技能集要跨两个仓库提两次提交。
2. **版本归属清晰。** 桩随项目 commit，正文随 submodule gitlink；`git diff` 里"这个项目新增了 stm32-can"与"hub 升级了 stm32-can"是两次不同的 diff。合并进 hub 就分不清了。
3. **链接不跨 submodule 边界。** junction 的目标是 `agent/skills`，一旦 hub 未初始化或 deinit，链接链进 `vendor/` 就会失效；而链接在项目内闭合时，两条路径永远互相成立。
4. **私有 skill 顺带受益。** `easyeda-api` 落在 `agent/skills`，junction 让它自动对 Cursor / Copilot 可见，不必另建桩。

## 4. 决定说明：`easyeda-api` 的处置

**决定：作为 `v2x-sandbox` 的项目专属 skill 保留原地，hub 不收录。**

| 曾经考虑 | 否决原因 |
|---|---|
| subtree 收进 hub | 会让 hub 承担上游同步职责，而且上游是第三方 submodule（475 个受跟踪文件，含 `node_modules`），会被 Hub 的依赖目录校验拒绝 |
| 挂 `vendor/skills-ext` 作为第二挂载点 | 为 1 个 skill 增加一套挂载与更新动作，违背 G4 与简洁性 |
| 纯复制进 hub | 丢失上游来源，且未来多项目使用时每处都是副本 |

保留现状的代价（已知并接受）：

- 它仍是 `agent/skills` 下的 gitlink，`git submodule update --init` 的行为与现在一致。
- 它在 catalog 里占 1 条（31.5 KB 正文不进上下文，符合 F1）。
- `.cursor/` / `.github/` 里那两份旧副本**必须删除**（2026-12-30 后由 cc switch 直接指向 hub 与宿主 `agent/skills`，不再建 junction）。
