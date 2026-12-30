# Web 映射指南

适用于 HTML/CSS 及其上的框架（React、Vue 等）。

## 令牌到 CSS 变量

变量名为令牌路径去掉层名（`primitive` / `semantic` / `component`），各段转为短横线命名后拼接：

| 令牌路径 | CSS 变量 |
|---|---|
| `primitive.font.sans` | `--font-sans` |
| `primitive.fontSize.md` | `--font-size-md` |
| `primitive.spacing.4` | `--spacing-4` |
| `primitive.radius.md` | `--radius-md` |
| `primitive.size.control-md` | `--size-control-md` |
| `primitive.motion.duration-fast` | `--motion-duration-fast` |
| `primitive.zIndex.dropdown` | `--z-index-dropdown` |
| `primitive.color.blue.500` | `--color-blue-500` |
| `semantic.color.primary-default` | `--color-primary-default` |
| `semantic.shadow.md` | `--shadow-md` |
| `component.menu.item-height` | `--menu-item-height` |
| `component.control.height-md` | `--control-height-md` |

- 生成分为三块：非主题变量（字体、字号、字重、行高、字距、间距、圆角、尺寸、动效、层级、原始色阶）与组件几何令牌写入 `:root`；浅色语义令牌写入 `:root`；深色语义令牌写入 `[data-theme="dark"]`。
- 生产项目的构建脚本应在生成阶段按主题解析语义令牌的 `{...}` 引用并输出静态值，浏览器运行时不解析引用。
- `preview/preview.js` 中的变量生成逻辑可作为命名规则的实现对照；预览页在浏览器加载时完成同样的解析。

## 主题切换

- 在根元素设置 `data-theme="light"` 或 `data-theme="dark"`，切换主题只改该属性，不修改组件类名与样式。
- 默认浅色；需要跟随系统时，在首次渲染前读取 `prefers-color-scheme` 并写入属性，避免首屏闪烁。

## 基础样式

```css
body {
  background: var(--color-bg-canvas);
  color: var(--color-text-primary);
  font-family: var(--font-sans);
  font-size: var(--font-size-md);
  line-height: var(--line-height-normal);
}
```

- 滚动条滑块取 `--color-scrollbar-thumb`；细滚动条宽度 8px，圆角取 `--radius-full`。

## 框架接入

- React、Vue 等项目将变量层作为全局样式引入一次；组件样式只写 `var(--color-primary-default)` 等令牌，不复制色值。
- 使用 Tailwind 等工具时，将变量表映射到主题扩展配置，不另建近似色板。
- 暗色模式不通过 `dark:` 变体逐个覆盖色值，统一由变量层切换。
- 第三方组件库需要覆写主题时，把对应令牌映射到其主题变量，避免出现第二套色值来源。
