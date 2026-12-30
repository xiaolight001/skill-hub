# 跨控件通用规则

所有控件共用以下规则；控件规范只补充角色特有的尺寸、令牌与例外。

## 文字与排版

| 角色 | 字号 | 字重 | 行高 | 颜色 |
|---|---|---|---|---|
| 展示标题 | `fontSize.4xl` | `fontWeight.semibold` | `lineHeight.tight` | `text-primary` |
| 页面标题 | `fontSize.3xl` | `fontWeight.semibold` | `lineHeight.tight` | `text-primary` |
| 区块标题 | `fontSize.2xl` | `fontWeight.semibold` | `lineHeight.snug` | `text-primary` |
| 卡片标题 | `fontSize.lg` | `fontWeight.semibold` | `lineHeight.snug` | `text-primary` |
| 正文 | `fontSize.md` | `fontWeight.regular` | `lineHeight.normal` | `text-primary` |
| 辅助说明 | `fontSize.sm` | `fontWeight.regular` | `lineHeight.normal` | `text-secondary` |
| 弱说明 | `fontSize.sm` | `fontWeight.regular` | `lineHeight.normal` | `text-tertiary` |
| 标注 | `fontSize.xs` | `fontWeight.regular` | `lineHeight.snug` | `text-tertiary` |

- 字体族统一取系统字体栈 `primitive.font.sans`；代码、路径、版本号取 `primitive.font.mono`；不引入外部字体文件。
- 行内文字颜色按语义直接取：主内容 `text-primary`，次要 `text-secondary`，弱化 `text-tertiary`，禁用 `text-disabled`，链接 `text-link`。
- 展示标题与页面标题使用 `letterSpacing.tight`。
- 单段说明不超过 3 行，长说明拆为多条短句或改用弱说明角色。

## 图标

- 线性描边风格，圆角端点与圆角连接，24 网格下描边宽度 1.75。
- 尺寸只取 `size.icon-sm`（16px）、`size.icon-md`（20px）、`size.icon-lg`（24px）。
- 颜色跟随相邻文字的语义颜色（`currentColor`）；仅图标按钮必须提供 Tooltip 与可访问名称，触屏设备不得用 Tooltip 承载必要信息。
- 弱化图标（装饰、前缀、空状态等独立图标）：颜色 `text-tertiary`。

## 状态与焦点

- 可交互控件必须具备 default、hover、active、focus-visible、disabled 状态；按控件语义支持 loading、error、selected、expanded 等扩展状态。
- focus-visible：使用 `focus-ring` 外发光 3px；不得以 `outline: none` 去除后不提供替代；指针点击不显示聚焦环。
- hover 与 active：只改变背景、边框、文字颜色或阴影，不改变尺寸与圆角；hover 样式仅在支持悬停的设备生效，触屏下保留同等可见的按下反馈。
- disabled：不可聚焦或触发，文字使用 `text-disabled`，背景按控件规范；不得用整体降低透明度代替禁用令牌，也不得代替错误提示或不可用原因说明。
- loading：保持原尺寸与布局，触发元素禁止重复点击；图标位替换为当前尺寸的 Spinner，参见 `controls/feedback.md`。
- 过渡：状态变化使用 `motion.duration-fast` 配 `motion.easing-standard`；浮层进出使用 `motion.duration-normal` 或 `motion.duration-slow`；遵循 `prefers-reduced-motion` 关闭非必要动画。

## 常用组合

控件规范引用以下命名组合，不再重复令牌对：

- 主填充：背景 `primary-default`，前景 `on-primary`。
- 主弱填充：背景 `primary-subtle`，前景 `primary-text`。
- 导航选中：背景 `bg-selected`，前景 `primary-text`，字重 `fontWeight.medium`。
- 禁用组合：背景 `bg-subtle`，文字 `text-disabled`。

## 间距与分组

- 同组元素间距小于组间间距；使用分割线或独立背景时，分组关系仍需清楚。
- 间距取 `spacing.*` 令牌，不按文案长度或卡片面积临时增减；相同关系复用相同间距。
- 换行、元信息或独立操作增加时，增大外层间距以维持分组，不缩放内部元素。

## 圆角与阴影

- 圆角按角色选择：小细节 `radius.xs`，常规控件 `radius.md`，卡片与浮层容器 `radius.xl`，胶囊与圆形 `radius.full`；状态变化不改变圆角。
- 平面容器（画布、面板、表格）不使用阴影；卡片默认 `shadow.sm`，可点击卡片悬停 `shadow.md`；下拉菜单与气泡使用 `shadow.md` 或 `shadow.lg`；对话框、抽屉与 Toast 使用 `shadow.lg` 或 `shadow.xl`。
- 已有边框的卡片或浮层不得再叠加中性边框与阴影，避免出现双线边；边框与阴影的组合按控件规范。

## 层级与浮层

- 层级遵循 `primitive.zIndex` 令牌：下拉菜单 `zIndex.dropdown`，遮罩 `zIndex.overlay`，对话框与抽屉 `zIndex.modal`，气泡确认 `zIndex.popover`，Toast `zIndex.toast`，Tooltip `zIndex.tooltip`。
- 浮层内容不得被父容器裁切或遮挡相邻操作；空间不足时按控件规范翻转方向，关闭交互由各控件规范定义。
