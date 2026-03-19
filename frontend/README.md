# 照片整理工具 · 前端

Vue 3 + Vite + Tailwind，设计风格为 **Botanical / Organic Serif**（大地色、圆角、纸纹、Playfair Display + Source Sans 3）。

## 开发

```bash
npm install
npm run dev    # 开发服务器，默认代理 /api 到 127.0.0.1:8765
```

需先启动后端：在项目根目录执行 `python -m photo_tool` 或单独起 Flask（见主项目 README）。

## 构建

```bash
npm run build
```

产物输出到 `../photo_tool/gui/static/`，桌面端直接使用该目录作为静态资源。

## 设计令牌

- **颜色**：`background` #F9F8F4、`foreground` #2D3A31、`primary` #8C9A84、`interactive` #C27B66 等（见 `tailwind.config.js`）
- **字体**：标题 `font-display`（Playfair Display），正文 `font-sans`（Source Sans 3）
- **纸纹**：全局 `paper-grain` 叠加层（`src/styles/main.css`）
- **圆角 / 阴影**：卡片 `rounded-3xl`、按钮 `rounded-full`，阴影 `shadow-soft` 系列
