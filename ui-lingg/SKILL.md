---
name: ui-lingg
description: 【界面风格】 创建、调整或评审 lingg 产品界面风格时使用，例如为 Web、Python 桌面或 Unity 界面设计控件样式、统一配色与深浅主题、接入设计令牌，以及需要控件状态、间距、圆角、字体等视觉规范的情况。
---

# lingg UI

lingg 产品的标准界面风格。颜色、字体、间距、圆角、阴影与动效以 `tokens.json` 为唯一真源，`preview.html` 为视觉基准。

## 核心约束

1. 开始界面设计、实现或评审前，先按「任务路由」读取对应文件，不得跳过 `tokens.json` 与 `references/foundations.md`。
2. 不得在业务样式中硬编码颜色、字号、间距、圆角、阴影；颜色与阴影取语义令牌，控件几何优先取组件令牌，未覆盖时取原始尺度令牌。
3. 主题通过切换语义令牌取值实现：浅色与深色共用同一组令牌名，不得为深色另建一套命名。
4. 修改令牌数值时，只改 `tokens.json`，运行 `scripts/sync_preview.py` 重新生成 `preview/tokens-data.js`（加 `--check` 可只校验是否同步），再检查受影响文档。

## 令牌结构

`tokens.json` 分三层，引用写法为 `{层.路径}`：

| 层 | 内容 | 消费方 |
|---|---|---|
| `primitive` | 原始色阶与尺度：字体、字号、字重、行高、间距、圆角、尺寸、动效、层级 | 仅供下层引用，或组件未覆盖的几何值 |
| `semantic` | 按 `light` / `dark` 定义语义颜色与阴影 | 控件颜色与阴影直接取用 |
| `component` | 控件几何与尺寸：高度、内边距、宽度、控件圆角映射与字号 | 控件实现直接取用 |

- `{semantic.color.primary-default}` 按当前主题解析为 `semantic.light` 或 `semantic.dark` 中的值；组件几何令牌与主题无关。
- 规范中的令牌名省略层前缀：`menu.item-height` 即 `component.menu.item-height`，`primary-default` 即 `semantic.color.primary-default`，`spacing.4` 即 `primitive.spacing.4`。
- `preview.html` 通过 `preview/preview.js` 按 Web 映射规则把令牌解析为 CSS 变量，数据来自 `preview/tokens-data.js`；该文件是 `tokens.json` 的生成副本，只由 `scripts/sync_preview.py` 写入，不手工编辑。

## 任务路由

| 任务 | 先读 |
|---|---|
| 新项目接入或跨平台实现 | `tokens.json` → 对应平台映射指南 → `references/foundations.md` → 控件规范 |
| 通用视觉规则（状态、焦点、排版、图标、间距、圆角、阴影、动效） | `tokens.json` → `references/foundations.md` |
| 实现或调整具体控件 | `references/foundations.md` → 对应控件规范 |
| 评审现有界面或交付前验证 | `references/review.md` → `preview.html` |
| 调整规范或令牌 | `tokens.json` → `scripts/sync_preview.py` → 受影响的通用规则、控件规范或平台指南 |

## 文件地图

| 文件 | 内容 |
|---|---|
| `tokens.json` | 三层设计令牌，唯一真源 |
| `preview.html` | 全组件视觉基准，浏览器直接打开；样式、脚本与令牌数据位于 `preview/` |
| `scripts/sync_preview.py` | 校验令牌引用并生成或检查 `preview/tokens-data.js` |
| `references/foundations.md` | 跨控件通用规则：排版、图标、状态与焦点、间距、圆角与阴影、动效、浮层层级 |
| `references/review.md` | 验证最小检查、评审方法、机械校验与汇报要求 |
| `references/controls/base.md` | 按钮、链接、标签、徽标、分割线、分栏 |
| `references/controls/form.md` | 输入框、数字输入、多行输入、下拉、复选、单选、开关、滑块、日期时间、上传、表单 |
| `references/controls/feedback.md` | 提示条、Toast、对话框、抽屉、气泡确认、Tooltip、进度、加载、骨架屏、空状态 |
| `references/controls/data.md` | 卡片、表格、树形控件 |
| `references/controls/navigation.md` | 标签页、菜单、侧边导航、面包屑、分页、步骤条 |
| `references/platforms/web.md` | Web（HTML/CSS 与框架）实现 |
| `references/platforms/python.md` | Python 桌面（Tkinter、PyQt/PySide）实现 |
| `references/platforms/unity.md` | Unity（UGUI、UI Toolkit）实现 |

## 典型路径

- 新项目接入：读 `tokens.json`、平台映射指南与 `references/foundations.md`，先生成令牌变量层，再按控件规范实现页面。
- 评审现有界面：按 `references/review.md` 执行，并对照 `preview.html` 与对应控件规范列出差异。
- 规范调整：先与用户确认新值，修改 `tokens.json`，运行 `scripts/sync_preview.py` 同步预览数据，再更新受影响的通用规则、控件规范或平台指南，最后运行仓库校验。
