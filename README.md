# PhotoTidy 照片整理工具

用于整理本地照片的桌面工具：修正 EXIF 拍摄时间、按拍摄时间批量重命名、验证照片是否损坏并支持多选删除损坏文件。

## 功能

- **修正时间**：支持三种方式
  - 偏移量（如相机快 2 小时，整体加 2h）
  - 从文件名解析日期时间并写入 EXIF
  - 手动指定统一时间
- **批量重命名**：按 EXIF 拍摄时间重命名为 `YYYY-MM-DD_HH-MM-SS` 格式，可选保留原文件名、无 EXIF 时使用文件修改时间。
- **验证损坏**：扫描目录下图片，用 Pillow 完整解码检测损坏；支持多选或一键将损坏文件**移至回收站**（可从回收站恢复）。
- **模糊检测**：基于 Laplacian 方差检测模糊/失焦照片，得分越低越模糊；可设阈值（建议 50～200），支持缓存与进度，扫描后可多选将模糊照片移至回收站。
- **重复检测**：找出**内容完全相同**的图片（文件名、EXIF 时间可不同），以重复组展示缩略图与时间信息，便于去重。
- **相似检测**：找出**近重复**照片（同一张图的不同副本、缩略图、轻微裁剪/压缩），以相似组展示；可设阈值 0～20，越大越宽松（建议 8～12）。两者共用 phash 缓存与进度。

## 下载安装

直接从 [GitHub Releases](https://github.com/soyouwantme/PhotoTidy/releases) 下载对应平台的打包版本：

- **macOS**：下载 `PhotoTidy-macOS.zip`，解压后将 `PhotoTidy.app` 拖到「应用程序」文件夹
  - 首次打开若提示「无法验证开发者」，请**右键点击应用 → 选择「打开」**，或在「系统设置 > 隐私与安全性」中允许
- **Windows**：下载 `PhotoTidy-Windows.zip`，解压后运行 `PhotoTidy/PhotoTidy.exe`

## 从源码运行

如需修改代码或参与开发，可从源码运行：

推荐使用 **conda** 管理环境，避免污染系统 Python。

### 1. 创建 conda 环境并安装依赖

```bash
conda create -n phototidy python=3.11 -y
conda run -n phototidy pip install -r requirements.txt
```

### 2. 启动桌面窗口

```bash
# 方式一：一键构建前端并启动（推荐）
sh ./run_app.sh

# 方式二：直接启动后端（需先手动构建前端）
conda run -n phototidy python -m photo_tool
```

启动后会打开一个桌面窗口，所有操作在界面中完成。建议先对重要照片做备份；删除损坏文件会移至回收站，可从回收站恢复。

### 前端开发与构建

界面为 Vue 3 + Vite 构建，产物输出到 `photo_tool/gui/static/`。若修改了前端代码，需先构建后再运行桌面端：

```bash
# 在 frontend 目录安装依赖（仅首次）
cd frontend && npm install

# 构建到 gui/static
npm run build

# 开发时可单独跑前端（需后端已启动在 8765 端口）
npm run dev
```

## 技术说明

- 界面：PyWebView + 本地 Flask 后端 + **Vue 3 + Vite** 构建的静态资源（Tailwind CSS、Botanical 设计风格）
- EXIF：piexif
- 图片校验：Pillow
- 模糊检测：numpy + scipy（Laplacian 方差）
- 相似检测：imagehash（phash）
- 支持的图片格式：`.jpg` / `.jpeg` / `.png` / `.tiff` / `.tif`（HEIC 可后续扩展）

## 项目结构

```
photo_tool/
  exif.py      # EXIF 读写与时间格式
  fix_time.py  # 修正时间逻辑
  rename.py    # 批量重命名逻辑
  verify.py    # 验证损坏与删除
  blur.py      # 模糊检测（Laplacian 方差）
  similar.py   # 相似检测（phash 与缓存）
  gui/         # PyWebView 窗口与选目录 API
  gui/
    server.py  # Flask API
    static/    # 前端构建产物（由 frontend 输出）
frontend/      # Vue 3 + Vite 前端工程
  src/
    components/  # 通用 UI 组件
    views/       # 各功能页
    composables/ # useApi、useChooseDir 等
```

## 时区说明

EXIF 时间通常不包含时区。偏移量修正按「本地时间」加减，请根据相机实际设置理解。

## 许可证

本项目采用 [GPL-3.0](LICENSE) 许可证开源。
