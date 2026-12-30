# Unity 映射指南

适用于 UGUI（配合 TextMeshPro）与 UI Toolkit（USS）。

## 令牌导入

- 从 `tokens.json` 生成项目内资产：每个主题一份 `ScriptableObject` 或静态 C# 常量类，以及 UI Toolkit 使用的 USS 变量文件；场景与 Prefab 只引用资产，不手填色值。
- 主题切换时替换主题资产并刷新绑定组件；不维护两份预制体。
- 生成脚本放在宿主项目内，令牌变动后重新生成，不在项目里手抄令牌。

## 颜色

- 十六进制转 `Color`：`ColorUtility.TryParseHtmlString("#0039C8", out var c)`，建议在生成阶段产出常量。
- `rgba(...)` 值拆成 `Color(r/255, g/255, b/255, a)`；`bg-mask` 用于全屏遮罩 `Image.color`。
- 项目使用 Linear 色彩空间时，UI 颜色按令牌原值传入 `Graphic.color` 或 USS，不做二次 Gamma 转换。
- 禁用态同时替换背景、文字与图标颜色，不只设置 `CanvasGroup.alpha`。

## 字体

- `primitive.font.sans` 映射为包含中文字符集的 TextMeshPro 字体资产，并配置系统字体回退；不向技能仓库提交字体文件。
- 字号：令牌 px 值除以 Canvas 参考分辨率换算系数；TMP 可用 `fontSize` 直接使用换算后的像素字号。
- 字重：TMP 通过字体资产或 `fontWeight` 模拟，需要真实字重的标题使用对应字重资产。

## 尺寸与布局

- `primitive.spacing.*`、`primitive.radius.*`、`primitive.size.*` 的 px 值作为 UI 单位，配合 `CanvasScaler`（Scale With Screen Size）使用。
- 间距通过 `HorizontalLayoutGroup` / `VerticalLayoutGroup` 的 `spacing` 与 `padding`，或 UI Toolkit 的 `margin` / `padding` 设置，不手动摆放像素位置。
- 控件高度取 `size.control-sm/md/lg`；图标尺寸取 `size.icon-sm/md/lg`。

## 圆角与阴影

- UGUI 无原生圆角：使用 9-slice 圆角 Sprite（按 `radius.*` 生成），或 UI Toolkit 的 `border-radius`。
- 阴影：UGUI 用 9-slice 阴影 Sprite 或独立 `Image` 近似 `semantic.shadow.*`；不叠加实时模糊。UI Toolkit 使用 `box-shadow` 等价属性。
- 遮罩使用 `mask` / `RectMask2D` 时保持与令牌圆角一致。

## 状态映射

| 令牌语义 | UGUI | UI Toolkit |
|---|---|---|
| 默认 | `Selectable` 默认颜色 | 基础规则 |
| hover | `ColorBlock.highlightedColor` | `:hover` |
| 按下 | `ColorBlock.pressedColor` | `:active` |
| 选中 | `ColorBlock.selectedColor` | 自定义类或 `:checked` |
| 禁用 | `ColorBlock.disabledColor` 与 `interactable = false` | `:disabled` |
| 聚焦 | 焦点环 `Image` / `Outline` | `:focus` |

- `ColorBlock` 的 `colorMultiplier` 保持 1，`fadeDuration` 取 `motion.duration-fast` 的秒值。
- 焦点环在 UGUI 中通过额外描边 `Image` 或自定义 `Material` 实现，颜色取 `semantic.color.focus-ring`。
- 复选框、单选框、开关使用 `Toggle` 与自定义 9-slice 图形；进度与滑块使用 `Slider` 替换 `fillRect` 与 `handleRect` 图形。

## 控件对照

| 控件 | UGUI（TextMeshPro） | UI Toolkit |
|---|---|---|
| 按钮 | `Button` + `Image` | `Button` + USS |
| 输入框 | `TMP_InputField` | `TextField` |
| 下拉 | `TMP_Dropdown` | `DropdownField` |
| 复选 / 单选 | `Toggle` + `ToggleGroup` | `Toggle` / `RadioButton` |
| 开关 | `Toggle` 定制图形 | `Toggle` 定制样式 |
| 滑块 | `Slider` | `Slider` |
| 表格 / 树 | `ScrollRect` + 布局组 | `ListView` / `TreeView` |
| 弹窗 / 抽屉 | `Canvas` 叠加层 + `CanvasGroup` | 覆盖层 `VisualElement` |
| 提示 | 自绘 `CanvasGroup` 淡入淡出 | `VisualElement` + 过渡 |
