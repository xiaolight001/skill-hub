# 反馈与浮层

## 提示条 Alert

- 变体：`info`、`success`、`warning`、`danger`，分别取 `<variant>-subtle` 背景、`<variant>-border` 边框、`<variant>-text` 前景与图标。
- 容器圆角 `alert.radius`，内边距 `alert.padding`，图标与内容间距 `alert.gap`。
- 左侧状态图标 `size.icon-md`；标题字重 `fontWeight.medium`，描述 `fontSize.sm`，可带一个文本操作（link 按钮）。
- 可关闭提示条右上角放关闭图标按钮；页面级横幅与内容同宽，内嵌提示条与所在容器同宽。

## Toast 轻提示

- 位置：页面顶部居中，距顶 `spacing.6`，多条堆叠间距 `spacing.2`，最多同时 3 条。
- 容器：背景 `bg-inverse`，前景 `text-inverse`，圆角 `toast.radius`，阴影 `shadow.lg`，内边距 `toast.padding-y` / `toast.padding-x`，字号 `fontSize.sm`。
- 左侧可用状态图标或状态色圆点；出现与消失动画使用 `motion.duration-normal` 配 `motion.easing-out`。
- 时长：默认 3s；含操作按钮或 `danger` 级别为 6s；不可撤销操作不用 Toast 承载确认。
- 同一时刻只保留最新操作结果，重复触发时替换现有同文案 Toast。

## 对话框 Modal

- 遮罩 `bg-mask`；面板背景 `bg-elevated`，圆角 `modal.radius`，阴影 `shadow.xl`，内边距 `modal.padding`。
- 宽度：`sm` 取 `modal.width-sm`，`md` 取 `modal.width-md`，`lg` 取 `modal.width-lg`；窄屏下宽度为视口减 `spacing.8`。
- 结构：标题使用卡片标题角色；右上角关闭图标按钮；标题与正文间距 `spacing.3`；底部按钮右对齐、间距 `spacing.2`。
- 底部按钮顺序：取消在左（ghost 或 secondary），确认在右（primary 或 danger）。
- 行为：打开时焦点进入面板并置于首个可交互元素；Esc 与点击遮罩可关闭（存在未保存内容时需确认）；关闭后焦点回到触发元素。
- 规则：确认类对话框只承载一句明确问题与必要说明，复杂编辑使用独立页面或抽屉。

## 抽屉 Drawer

- 默认从右侧滑出，宽度 `drawer.width`，窄屏为视口宽度；背景 `bg-elevated`，阴影 `shadow.xl`，内边距 `drawer.padding`，遮罩与对话框相同。
- 结构：头部标题与关闭按钮、可滚动主体、底部操作区（右对齐，间距 `spacing.2`）。
- 出现动画使用 `motion.duration-slow` 配 `motion.easing-out`，遮罩淡入 `motion.duration-normal`。
- 规则：用于保留页面上下文的较长表单或详情；不嵌套第二个抽屉。

## 气泡确认 Popconfirm

- 容器：背景 `bg-elevated`，边框 1px `border-default`，圆角 `popconfirm.radius`，阴影 `shadow.lg`，内边距 `popconfirm.padding`，宽 `popconfirm.width`。
- 内容：说明文字 `fontSize.sm`，底部操作右对齐、间距 `spacing.2`；确认按钮在右，破坏性操作用 `danger`。
- 相对触发元素定位，默认在下方，空间不足翻转至上方；点击外部或 Esc 关闭。
- 规则：仅用于确认型阻断（如删除单条记录），不承载输入或超过两行的说明。

## Tooltip 文字提示

- 容器：背景 `bg-inverse`，前景 `text-inverse`，圆角 `tooltip.radius`，内边距 `tooltip.padding-y` / `tooltip.padding-x`，字号 `tooltip.font-size`，最大宽度 240px，超出换行。
- 默认在触发元素上方居中，空间不足翻转；与触发元素间距 `spacing.2`。
- 触发：悬停或键盘聚焦后延迟 200ms 显示，离开或失焦立即隐藏。
- 仅承载纯文本辅助信息，不得放置按钮、输入等交互内容。

## 进度 Progress

- 轨道高 `progress.height`，圆角 `progress.radius`，背景 `bg-subtle`；进度条默认 `primary-default`，状态变体取 `success-default`、`warning-default`、`danger-default`。
- 宽度变化过渡 `motion.duration-slow` 配 `motion.easing-standard`。
- 百分比或状态文字位于轨道右侧或上方，`fontSize.xs` + `text-secondary`。
- 不确定时长的任务使用循环动画（周期约 1.4s，线性），不得伪造百分比进度。

## 加载 Spinner

- 圆环直径取 `size.icon-sm`、`size.icon-md`、`size.icon-lg`，描边 2px；轨道颜色 `border-default`，活动弧颜色 `primary-default`，周期 0.8s 线性旋转。
- 按钮内加载使用 `size.icon-sm`，随按钮文字前景色或 `currentColor`。
- 局部加载放在内容区域内，不遮挡已有内容；超过 3 秒的任务改用骨架屏或进度条。

## 骨架屏 Skeleton

- 条块背景 `bg-subtle`，圆角 `skeleton.radius`，脉冲动画周期 1.5s（透明度 0.5–1 往返）。
- 形状与真实内容对应：文本行为 `fontSize.md` 高度，圆形头像为 `spacing.10`，卡片占位沿用卡片圆角。
- 规则：加载完成后直接替换为内容，保持布局稳定；不使用大面积整屏闪烁。

## 空状态 Empty

- 布局：垂直居中，内边距 `spacing.8` / `spacing.4`，内容间距 `spacing.2`。
- 图标容器 48px 圆形，背景 `bg-subtle`，内置 `size.icon-lg` 弱化图标。
- 标题 `fontSize.md`、字重 `fontWeight.medium`、颜色 `text-primary`；说明使用弱说明角色。
- 可带一个主操作按钮，与说明间距 `spacing.4`。
- 仅用于确实无数据；加载失败使用 `danger` 提示条并提供重试。
