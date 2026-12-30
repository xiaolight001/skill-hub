# 导航

## 标签页 Tabs

- 水平线型：容器高 `tabs.height`，标签间距 `tabs.gap`，底部 1px 分割线 `border-subtle`。
- 标签文字：默认 `text-secondary`，字号 `fontSize.md`；悬停与激活为 `text-primary`，激活时字重 `fontWeight.medium`；底部指示条高 `tabs.indicator-height`、颜色 `primary-default`。
- 禁用标签文字取 `text-disabled`，不可点击。
- 标签数量 2–6 个；溢出时横向滚动并在边缘做渐隐，不换行。
- 切换标签不改变页面地址时可保留滚动位置；标签内容区与标签栏间距 `spacing.4`。

## 菜单 Menu / 下拉菜单

- 面板：背景 `bg-elevated`，边框 1px `border-default`，圆角 `menu.radius`，阴影 `shadow.md`，内边距 `menu.padding`。
- 菜单项：高 `menu.item-height`，圆角 `menu.item-radius`，水平内边距 `spacing.3`，文字 `text-primary`，字号 `fontSize.sm`。
- 悬停或键盘选中背景 `bg-hover`；已选项文字 `primary-text`，右侧显示对勾，不使用填充高亮；危险项文字 `danger-default`；快捷键、说明等次要文字使用弱说明角色。
- 分组标题使用标注角色，不可点击；分割线 1px `border-subtle`，上下外边距 `spacing.1`。
- 触发方式：左键点击或回车打开；点击外部、Esc 或选中后关闭；支持方向键移动与回车执行。
- 规则：危险项放最后并用分割线隔开；菜单项文案简短，最多 1 个辅助图标在左侧。

## 侧边导航 Sidebar

- 容器：宽 `size.sidebar`，背景 `bg-surface`，右侧 1px 边框 `border-subtle`，内边距 `spacing.3`。
- 导航项：高 36px，圆角 `radius.md`，水平内边距 `spacing.3`，图标 `size.icon-md`，图标与文字间距 `spacing.2`，字号 `fontSize.sm`。
- 状态：默认文字 `text-secondary`；悬停背景 `bg-hover`、文字 `text-primary`；激活使用导航选中。
- 分组标题使用标注角色，与上一组间距 `spacing.4`。
- 窄屏（宽度小于 920px）收起为左侧抽屉：默认隐藏，顶部栏左侧放品牌 logo 与名称，右侧放展开按钮（`btn-ghost btn-icon`，图标 `i-menu`）；展开时抽屉宽 `size.sidebar`（不超过视口 85%），层级 `zIndex.modal`，配 `bg-mask` 遮罩，点击遮罩、关闭按钮、Esc 或选中导航项后收起；抽屉内品牌行右侧放关闭按钮。不保留无法辨认的截断文字。

## 面包屑 Breadcrumb

- 字号 `fontSize.sm`；分隔符使用 `text-tertiary`，左右间距 `spacing.1`。
- 中间层级为链接，颜色 `text-tertiary`，悬停 `text-secondary`；当前页为 `text-primary`、字重 `fontWeight.medium`，不可点击。
- 面包屑与页面标题间距 `spacing.2`。
- 层级超过 4 级时，将中间层级折叠为省略号，点击展开菜单。

## 分页 Pagination

- 页码按钮尺寸 32×32px，圆角 `radius.md`，字号 `fontSize.sm`，间距 `spacing.1`。
- 当前页使用主弱填充；悬停背景 `bg-hover`；禁用文字 `text-disabled`。
- 上一页与下一页为仅图标按钮，无更多页时禁用。
- 总条数使用辅助说明角色；每页条数选择器使用 Select sm。
- 省略号点击向前或向后跳 5 页；窄屏隐藏中间页码，仅保留上一页、下一页与当前页。

## 步骤条 Steps

- 水平排列，步骤间距 `spacing.4`，单步最小宽度 120px。
- 指示器直径 `steps.indicator-size`，数字字号 `fontSize.xs`、字重 `fontWeight.semibold`。
- 状态：等待取背景 `bg-subtle`、文字 `text-tertiary`；进行中使用主填充；已完成使用主弱填充并显示对勾图标。
- 连接线 1px、颜色 `border-default`；已完成步骤后的连接线取 `primary-border`。
- 标题使用正文角色；描述使用弱说明角色；标题与指示器间距 `spacing.2`。
- 仅已完成步骤可点击返回；步骤超过 4 个或宽度不足时改为垂直排列。
