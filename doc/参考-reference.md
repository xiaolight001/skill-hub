---
include:
  - 目录与命名约束
  - 工具接入（cc switch）
  - 本仓库脚本清单
  - 解释器要求
  - 校验
  - 风险与对策
  - 开放问题登记

exclude:
  - 架构与数据流
  - 操作步骤
  - 决策理由
---

# skills-hub 参考

**查约束、查参数、查失败的后果时读这份**：每条规则后面都跟着它挡住的失效模式。
不走这里的内容：为什么这么定见 [`决策-decisions.md`](./决策-decisions.md)，怎么一步步做见 [`指南-cookbook.md`](./指南-cookbook.md)。

## 1. 目录与命名约束

| 约束 | 说明 |
|---|---|
| 平铺 | `SKILL.md` 位于 hub 根下一级；**不套 `skills/` 子层**（否则安装后路径变成 `.../<name>/skills/<name>`） |
| 目录名 | 小写 ASCII + 连字符，等于 frontmatter 的 `name`；必须以领域前缀开头（`agent-` `ui-` `doc-` `code-` `hw-` `debug-` `test-` `git-` `core-` `media-` `req-`），如 `debug-runtime` |
| 非 skill 目录 | 以下划线开头（`_meta/`），loader 与校验脚本按"是否有 `SKILL.md`"判定，不依赖命名 |
| 资源 | 允许 `scripts/`、`references/`、`assets/`，文件名可含中文（现状已有 `规格.md`），但目录名保持 ASCII |
| 收录门槛 | 判据只在 [`AGENTS.md`](../AGENTS.md)「不要做」完整陈述一次，此处不复制 |
| description | 必须以 `【短中文名】` 加一个半角空格开头（括号内至少含汉字、不含空白），之后只写触发场景；整行是 YAML plain scalar，不得含 `: `、` #` 或制表符；由 `validate.py` 检查 |

## 2. 工具接入（cc switch）

宿主不引入 hub 的任何文件，也不建桩或 junction；工具通过 cc switch 接入：

- **技能来源**：在 cc switch 里把 GitHub 仓库 `xiaolight001/skill-hub` 配置为技能来源，由人工操作接入；本仓库不实现 cc switch。cc switch 把每个 skill 安装成本机副本（`~/.cc-switch/skills/<name>`），再以目录链接接进各工具的 skill 目录。
- **无挂载点**：仓库里没有 `vendor/skills-hub`、没有 `.gitmodules`、没有 lock 文件；`name` / `description` 一律从本仓库正文读取。
- **私有 skill**：宿主 `agent/skills` 作为第二个来源接入（见 [指南 §5](指南-cookbook.md#5-私有-项目专属-skill)）。
- **全量暴露**：cc switch 指向本仓库后，项目会看到全部 skill；这是接受的设计取舍，废止了原「按需暴露」目标。

## 3. 本仓库脚本清单

| 脚本 | 作用 |
|---|---|
| [`_meta/validate.py`](../_meta/validate.py) | Hub 范围结构校验：frontmatter、中文名前缀、资源与顶层目录布局 |

## 4. 解释器要求

管理脚本直接调用 `python`（PATH 中的解释器即可），命令与文档都不含固定路径，换机器、换人都不需要改配置或初始化。

- 版本下限 **Python 3.9**：脚本只用标准库，不依赖更高版本的 API。
- 低于 3.9 时脚本启动即打印原因并以退出码 2 结束，不会抛 `AttributeError`。
- 需要为某个 shell 或 CI 指定解释器时，用该环境自身的激活方式（如 `conda activate`）或写绝对路径调用，不需要在仓库内放配置文件。

## 5. 校验

`_meta/validate.py` 只有 Hub 范围：当前目录必须是 hub 根；只检查其**直接子目录**中的 skill，并在该 skill 目录内检查 `SKILL.md` frontmatter 和资源。跳过 `_meta`、`.git` 和非 skill 根目录。

检查项：

| 检查 | 失败后果 |
|---|---|
| 每个直接 skill 目录，frontmatter `name` == 目录名 | AI 选错/找不到 |
| `description` 以 `【短中文名】` 加空格开头、非空，且不含 YAML plain scalar 敏感序列 | 空描述导致无法选择；中文名缺失时无法在 catalog 区分；YAML 解析失败时 skill 被静默跳过 |
| skill 文本不出现盘符绝对路径、`http://localhost` 等机器专属路径 | skill 换项目即失效（P2 复发） |
| 不含已知构建产物或无关二进制（`*.pyc`、`node_modules/`、`*.zip`、`*.ttf` 等） | 防止误把本地产物或无关文件收进 hub |
| 每个顶层目录要么有 `SKILL.md`，要么是允许的非 skill 目录（`doc`、`_meta`） | 新建 skill 忘写 `SKILL.md` 时静默不生效 |

Hub 文档的内部链接与锚点由 `doc-management` 的 `lint` 检查（唯一实现，不重复放进 `validate.py`）：在 hub 根跑 `python doc-management/scripts/index_docs.py lint .`。说明性链接（指向不存在的文件）必须放进代码块或行内代码；代码块外的链接按真实链接校验，断链即失败。

校验只覆盖结构契约：**通过不代表内容正确**。`description` 是否命中触发场景、正文判据是否成立，仍由人判断。

本地提交前手动运行 `validate.py`。暂不配置 CI 或 Git hook。

## 6. 风险与对策

| 编号 | 风险 | 对策 |
|---|---|---|
| R1 | 忘记写中文名前缀 | validate 检查 `description` 以 `【短中文名】` 加空格开头 |
| R2 | 本机副本长期停在旧版 | 升级在 cc switch 里刷新来源完成（[指南 §3](指南-cookbook.md#3-更新来源)）；宿主仓库不记录版本 |
| R3 | 全量暴露导致 catalog 偏大 | 接受的设计取舍；新增 skill 时控制 `description` 文本长度 |
| R4 | cc switch 未配置本仓库为来源 | 宿主 README 写明接入步骤；接入由人工在 cc switch 完成 |
| R5 | 无关的大型文件或构建产物误入 hub | 收录时人工审阅；基础校验排除已知构建产物与无关二进制 |
| R6 | Windows 换行/中文文件名导致 diff 噪音 | `.gitattributes`：`* text=auto`，`*.py text eol=lf`，`*.md text eol=lf` |
| R7 | 同一 skill 被两个项目"就地改" | 改 skill 只能进 hub 提交，规则写在 [`AGENTS.md`](../AGENTS.md) |
| R8 | 新环境缺少 cc switch 来源配置 | 仓库公开、拉取无需认证；把本机配置的注册步骤写进宿主 README，由人工在 cc switch 里配一次 |
| R9 | （已消除）远程分支名与本地不一致 | 不再有 submodule 配置与硬编码分支名；cc switch 拉取默认分支 |
| R10 | GitHub 仓库改名/误删，来源全部失效 | 来源是单一仓库地址，改名需在 cc switch 里改一次；任意一台已克隆的开发机都可作为备份 |
| **R11** | cc switch 未接入或配置丢失，工具侧**静默**看不到任何 skill | 宿主 README 写明接入步骤；必要时在 cc switch 中复查来源 |
| **R12** | 仓库改名后 cc switch 中保存的仓库地址失效 | 改名后在 cc switch 里更新来源 |
| **R16** | 迁移时用 Robocopy / 资源管理器拖拽"复制目录"代替导出，把**未跟踪**内容一起搬进 hub | 实测 `media-promo-film` 工作区 **105 MB / 2800 文件**，tracked 仅 21 个（`template/app/node_modules` 被 `template/.gitignore` 忽略）。迁移必须用 `git ls-files` 列表 + `git archive` 导出，禁止复制目录 |
| **R17** | 新机器默认 `python` 版本过低，管理脚本无法运行 | 版本下限为 3.9；低于 3.9 时脚本启动即打印原因并以退出码 2 结束（[解释器要求](参考-reference.md#4-解释器要求)） |
| **R18** | `description` 是非法 YAML plain scalar，工具侧静默跳过整个 skill | 前缀用 `【】`，validate 检查 `description` 不含 `: `、` #` 与制表符 |

## 7. 开放问题登记

长期未决项与实测缺口。已收敛的一条整条移除，结论并入上面的约束或 [`决策-decisions.md`](./决策-decisions.md)。

| 编号 | 未决项 | 触发条件 | 动作 |
|---|---|---|---|
| O1 | cc switch 在目标工具中加载 hub skill 的实际效果（是否全量索引、是否按需读正文） | 实机发现异常 | 在目标工具里实测一次 skill 命中，并记录结论 |
| O2 | hub 内无 LICENSE 文件；已收录的第三方技能均来自 MIT 仓库，各 `SKILL.md` 末尾注明来源与上游文件 | 公开或跨组织复用前 | 补 MIT 许可全文与版权行 |
| O3 | `squareline-spj-operator` 是否收录：57 文件 / 11.6 MB，含二进制样本与 zip | 需要跨项目共享时 | 先剥离产物再评估；当前维持项目内使用 |
