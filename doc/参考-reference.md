---
include:
  - 目录与命名约束
  - 指针桩规范
  - 桩模板
  - 解释器要求
  - 校验规则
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
| 平铺 | `SKILL.md` 位于 hub 根下一级；**不套 `skills/` 子层**（否则挂载后路径变成 `.../skills/skills/x`） |
| 目录名 | 小写 ASCII + 连字符，等于 frontmatter 的 `name`；如 `runtime-debug` |
| 非 skill 目录 | 以下划线开头（`_meta/`），loader 与校验脚本按"是否有 `SKILL.md`"判定，不依赖命名 |
| 资源 | 允许 `scripts/`、`references/`、`assets/`，文件名可含中文（现状已有 `规格.md`），但目录名保持 ASCII |
| 挂载点 | `vendor/skills-hub`：不含裸 `skills` 路径段，避免 `**/skills/*/SKILL.md` 类 glob 命中 |
| 工具目录 | `.cursor/skills`、`.github/skills` 是 junction，**必须加入 `.gitignore`**，不提交 |
| 收录门槛 | 判据只在 [`AGENTS.md`](../AGENTS.md)「不要做」完整陈述一次，此处不复制 |

## 2. 指针桩规范

桩是**唯一一层**间接，且必须**直指 hub 正文**（不再经过 `agent/skills` 中转，避免两次跳转）。

规则：

1. **6 行以内**（去末尾空行后的总行数，由 `validate.py --scope Project` 检查），只保留 frontmatter 与一句指令。
2. `description` 只写"什么时候用"，不写"怎么做"。不设字数上限：写清触发场景比压缩长度更能提升选择准确率；但重复正文或写实现步骤会浪费 catalog 预算。
3. 桩里的正文路径暂按仓库根相对路径书写；**只有通过 [开放问题登记](参考-reference.md#7-开放问题登记) O1 的实际加载测试后，才能认定该路径语义受支持**。不同工具可能按 workspace、当前目录或桩文件目录解析，不能仅凭文档假设一致。
4. **桩集合 = 项目的启用清单**。启用 = 加目录，停用 = 删目录，不需要第二份配置。
5. 桩只用于指向 hub。**项目专属 skill 不写桩**，直接在 `agent/skills/<name>/` 放实体（或 submodule）。
6. 桩的 `name` / `description` 必须与 hub 正文 frontmatter 一致（由 `_meta/validate.py` 校验）。

## 3. 桩模板

模板正文维护在 [`_meta/templates/stub.md`](../_meta/templates/stub.md)，此处不复制副本。

## 4. 解释器要求

管理脚本直接调用 `python`（PATH 中的解释器即可），命令与文档都不含固定路径，换机器、换人都不需要改配置或初始化。

- 版本下限 **Python 3.9**：junction 用 `os.lstat().st_reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT` 判断，不依赖 3.12 才有的 `os.path.isjunction`。
- 低于 3.9 时脚本启动即打印原因并以退出码 2 结束，不会抛 `AttributeError`。
- 需要为某个 shell 或 CI 指定解释器时，用该环境自身的激活方式（如 `conda activate`）或写绝对路径调用，不需要在仓库内放配置文件。

## 5. 校验

`_meta/validate.py` 有两个明确范围，避免项目校验递归进入整个 submodule 或第三方目录。扫描根由**调用时当前工作目录**决定，而不是脚本所在目录；根目录与 scope 不匹配时脚本必须报错退出：

- `--scope Hub`：当前目录必须是 hub 根；只检查其**直接子目录**中的 skill，并在该 skill 目录内检查 `SKILL.md` frontmatter 和资源。跳过 `_meta`、`.git` 和非 skill 根目录。
- `--scope Project`：只检查宿主 `agent/skills` 下直接子目录中的 `SKILL.md`。普通项目专属 skill 检查 frontmatter（description 只要求非空）；若正文包含 `vendor/skills-hub/<name>/SKILL.md` 指针，则只解析并检查该指向文件及桩/正文的 `name`、`description` 一致性。不得全局递归扫描 `vendor/skills-hub`、其他 submodule、`node_modules`、`.venv` 或仓库其余目录。

检查项：

| 检查 | 失败后果 |
|---|---|
| 范围内每个直接 skill 目录，frontmatter `name` == 目录名 | AI 选错/找不到 |
| `description` 非空，且只描述使用场景 | 空描述导致无法选择；写实现细节会误导触发 |
| Hub 范围内 skill 文本不出现盘符绝对路径、`http://localhost` 等机器专属路径 | skill 换项目即失效（P2 复发） |
| Hub 范围内不含已知构建产物或无关二进制（`*.pyc`、`node_modules/`、`*.zip`、`*.ttf` 等） | 防止误把本地产物或无关文件收进 hub |
| Project 范围内每个 hub 桩目标存在，且桩/正文 `name`、`description` 一致 | 静默失效 |
| Hub 范围内每个顶层目录要么有 `SKILL.md`，要么是允许的非 skill 目录（`doc`、`_meta`） | 新建 skill 忘写 `SKILL.md` 时静默不生效 |
| Project 范围内桩不超过 6 行 | 桩演变成正文副本，catalog 成本失控 |

Hub 文档的内部链接与锚点由 `doc-management` 的 `lint` 检查（唯一实现，不重复放进 `validate.py`）：在 hub 根跑 `python doc-management/scripts/index_docs.py lint .`。说明性链接（指向不存在的文件）必须放进代码块或行内代码；代码块外的链接按真实链接校验，断链即失败。

校验只覆盖结构契约：**通过不代表内容正确**。`description` 是否命中触发场景、正文判据是否成立，仍由人判断。

`_meta/doctor.py`（环境层，在项目根跑）：

| 检查 | 说明 |
|---|---|
| `vendor/skills-hub` 已初始化 | 防止"忘了 `--recursive`" |
| 每个工具目录是 junction，且 `Target` 归一化（去掉 `Global\` / `\??\` 前缀）后 == 当前 `agent/skills` 绝对路径 | 捕获"未 bootstrap"与"仓库搬家后断链"；直接比字符串会因前缀恒不等 |
| `.cursor/skills`、`.github/skills` 被 `.gitignore` 覆盖 | 防止联接点被提交 |
| 桩指向的 hub 目录存在 | 捕获"hub 已删、桩未删" |

本地提交前手动运行 `validate.py`。暂不配置 CI 或 Git hook；junction 相关检查由本地 `doctor.py` 完成。

## 6. 风险与对策

| 编号 | 风险 | 对策 |
|---|---|---|
| R1 | 桩的 description 与正文漂移 | validate 校验一致性；按 [`_meta/templates/stub.md`](../_meta/templates/stub.md) 手动创建桩 |
| R2 | 忘记 bump，长期停在旧版 | 桩里不写版本；需要升级时由宿主项目显式 bump |
| R3 | loader 用 `**/SKILL.md` 通配，扫到 `vendor/skills-hub` 全量 | 先确认 loader 的 glob 形态；确认会卷入时才把挂载点改为点目录 `.skills-hub`（需同步全部宿主项目，见 [开放问题登记](参考-reference.md#7-开放问题登记) O4） |
| R4 | 桩 → 正文两次读取带来的延迟 | 每项目只留一层桩（[指针桩规范](参考-reference.md#2-指针桩规范)），已消除双跳 |
| R5 | 无关的大型文件或构建产物误入 hub | 收录时人工审阅；基础校验排除已知构建产物与无关二进制 |
| R6 | Windows 换行/中文文件名导致 diff 噪音 | `.gitattributes`：`* text=auto`，`*.py text eol=lf`，`*.md text eol=lf` |
| R7 | 同一 skill 被两个项目"就地改" | 桩是只读指针；改 skill 只能进 hub 提交，规则写在 [`AGENTS.md`](../AGENTS.md) |
| R8 | GitHub 私有仓库在新环境 clone 缺凭证 | 本机凭据管理器保存一次；README 写明首次 `submodule update --init` 需登录 |
| R9 | 远程分支名与本地不一致（`main` vs `master`） | 不配 `submodule.<name>.branch`，也不硬编码分支名 |
| R10 | GitHub 仓库改名/误删，20 个项目 URL 同时失效 | 每个项目独立 `.gitmodules`，脚本可批量改 URL；任意一台已克隆的开发机都可作为备份 |
| **R11** | junction 未建立（新克隆 / 新工具），工具侧**静默**看不到任何 skill | `doctor.py` 必检；项目 README/AGENTS.md 写明"clone 后跑 bootstrap"；检查真实 junction 类型与目标 |
| **R12** | 仓库搬家/改盘符后 junction 指向旧绝对路径 | `doctor` 比对 `Target` 与真实 `agent/skills`；检测到不一致即重跑 bootstrap |
| **R13** | `git clean -xdf` 穿透 junction 删除真实内容 | 明令禁止；用 `git clean -fd`；`.gitignore` 里给这两个路径加注释说明 |
| **R14** | 同一份桩经三条路径被同一工具重复索引（catalog 出现重复项） | 实测每个工具是否对 junction 去重；若重复，改为只 junction 该工具真正需要的路径，或退回 B2 |
| **R15** | Windows junction API 返回的目标带 `Global\`、`\??\` 或 `\\?\` 前缀，按字符串直接比较会误判为"断链" | 比较前归一化（Python 脚本中的 `normalize_target`）；本机 junction 已通过 Python 3.12 实测 |
| **R16** | 迁移时用 Robocopy / 资源管理器拖拽"复制目录"代替导出，把**未跟踪**内容一起搬进 hub | 实测 `promo-film` 工作区 **105 MB / 2800 文件**，tracked 仅 21 个（`template/app/node_modules` 被 `template/.gitignore` 忽略）。迁移必须用 `git ls-files` 列表 + `git archive` 导出，禁止复制目录 |
| **R17** | 新机器默认 `python` 版本过低，junction 相关脚本无法运行 | 版本下限为 3.9，junction 用 `st_reparse_tag` 判断；低于 3.9 时脚本启动即打印原因并以退出码 2 结束（[解释器要求](参考-reference.md#4-解释器要求)） |

## 7. 开放问题登记

长期未决项与实测缺口。已收敛的一条整条移除，结论并入上面的约束或 [`决策-decisions.md`](./决策-decisions.md)。

| 编号 | 未决项 | 触发条件 | 动作 |
|---|---|---|---|
| O1 | 三个工具（Cursor / Copilot / DSH）是否跟随 junction、是否重复索引同一桩、能否按桩中路径加载正文（R14） | 实机发现异常 | 停止扩展迁移，先实测一次 skill 命中（本轮按用户决定跳过，不记为通过） |
| O2 | `.github/skills` 是否真的被 Copilot 读取 | 实测 Copilot 不读 | 不建这条 junction，少一个链接、少一条 `doctor` 检查 |
| O3 | hub 内无 LICENSE 文件；已收录的第三方技能均来自 MIT 仓库，各 `SKILL.md` 末尾注明来源与上游文件 | 公开或跨组织复用前 | 补 MIT 许可全文与版权行 |
| O4 | 挂载点是否改为点目录 `.skills-hub`（R3） | 实测发现工具用 `**/SKILL.md` 通配扫到 hub 全量 | 改挂载点并同步全部宿主项目 |
| O5 | `squareline-spj-operator` 是否收录：57 文件 / 11.6 MB，含二进制样本与 zip | 需要跨项目共享时 | 先剥离产物再评估；当前维持项目内使用 |
