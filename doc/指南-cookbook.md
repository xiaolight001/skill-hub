---
include:
  - 新增 skill
  - 项目启用
  - 更新来源
  - 退役
  - 私有 skill
  - 迁移单个项目与回滚

exclude:
  - 架构说明
  - 规则与失败模式
  - 决策理由
---

# skills-hub 指南

**要动手做某件事时读这份**：每节是可执行步骤，末尾给验证命令。
不走这里的内容：规则见 [`参考-reference.md`](./参考-reference.md)，为什么这么规定见 [`决策-decisions.md`](./决策-decisions.md)。

## 1. 新增 skill（在 hub）

```powershell
cd <hub-root>
# 手工创建 hw-stm32-can/SKILL.md，frontmatter 与正文按 参考-reference.md 的「目录与命名约束」填写
# description 必须以 【短中文名】 加一个空格开头，且整行是合法的 YAML plain scalar
python _meta/validate.py
python doc-management/scripts/index_docs.py lint .
git add hw-stm32-can; git commit -m "feat(hw-stm32-can): 初版"
git push
```

## 2. 项目启用（首次接入）

宿主项目**不需要改任何文件**，全程在 cc switch 里操作（人工）：

1. 打开 cc switch → **Skills** → 右上角 **＋ 添加 Skill** 下拉里的 **仓库管理**。

   ![cc switch 仓库管理入口](./assets/cc-switch-仓库管理入口.png)

2. 在「管理技能仓库」的 **仓库 URL** 填 `xiaolight001/skill-hub`（或 `https://github.com/xiaolight001/skill-hub`），分支留空用默认分支，点 **＋ 添加仓库**。

   ![添加技能仓库](./assets/cc-switch-添加技能仓库.png)

3. 确认该仓库已勾选启用（列表显示「识别到 15 个技能」），回到 Skills 页 **立即重新同步** 或该仓库的 **检查更新**，让 cc switch 安装本机副本并链接进各工具的 skill 目录。
4. 项目专属 skill 如需可见，把宿主 `agent/skills` 也配成来源。

### 新机器 / 干净克隆

项目仓库里没有 hub 的任何文件，正常克隆即可，不需要递归初始化子模块：

```powershell
git clone <project-url> <project-dir>
Set-Location <project-dir>
```

仓库是公开的，拉取不需要认证。cc switch 的来源配置不在仓库内，换机器后由人工重配一次并刷新。

### 宿主 README

把接入步骤写进项目 README，新环境才不会静默缺技能：

````markdown
共享技能由 cc switch 直接以 GitHub 仓库 `xiaolight001/skill-hub` 为技能来源，项目里不引入 hub 文件。
在 cc switch 里把该仓库配成技能来源并刷新即可。
````

## 3. 更新来源

仓库推送新内容后，本机副本不会自动变新，需在 cc switch 里刷新该来源（人工操作）。

- 没有按项目 pin 的版本：刷新后本机所有项目同时用新版本。
- 需要回退时，在 cc switch 侧换回旧提交对应的内容，或在本仓库 `git revert` 后推送再刷新。
- 本仓库不记录版本，宿主仓库不需要提交。

## 4. 退役

hub 侧删目录 + 推送；在 cc switch 里刷新来源后该 skill 自动消失，宿主项目无需改动。

## 5. 私有 / 项目专属 skill

三类形态都合法，按"是否需要跟上游走"选：

| 形态 | 适用 | 位置 | 更新方式 |
|---|---|---|---|
| **本地实体** | 自己写的、只此一地 | `agent/skills/<name>/SKILL.md` 及资源 | 直接改，随项目提交 |
| **独立 submodule** | 上游有自己的仓库，想跟着上游 | `agent/skills/<name>/`（gitlink） | `git -C agent/skills/<name> pull` 再 bump |
| **资产目录（非 skill）** | 无 `SKILL.md` 的配套文件 | `agent/skills/<name>-ext/` | 随项目 |

规则：

- 私有 skill **不进 hub**；放在宿主 `agent/skills`，在 cc switch 中额外指向该目录即可被工具看到。
- 判断标准见 [`AGENTS.md`](../AGENTS.md)「不要做」：是否依赖上游专属设施，与被几个项目使用无关。`easyeda-api` 是上游 submodule，含 `node_modules`，会被 Hub 的依赖目录校验拒绝 → 私有。
- 若某私有 skill 后来需要多个项目共享，且不依赖宿主专属设施：整体迁进 hub，原项目删除本地副本，并在决策记录里补一条。

## 6. 迁移单个项目（清单与回滚）

**清单**

1. `git rm -r` 旧实体副本（先确认已进 hub）。
2. 如项目有私有 skill，保留在 `agent/skills` 并在 cc switch 中额外配置来源。
3. `git rm -r --cached` 掉 `.cursor/skills`、`.github/skills` 里的旧实体副本并删除本地目录。
4. 在 cc switch 里把 `xiaolight001/skill-hub` 配成技能来源并刷新（人工操作，见 [§2](#2-项目启用首次接入)）。
5. 实机验证一次 skill 命中。
6. 提交并推送。

**回滚**：`git revert` 该次提交 + 恢复实体目录；hub 不受影响。
