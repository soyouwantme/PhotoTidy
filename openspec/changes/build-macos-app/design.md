## Context

PhotoTidy 是一个基于 Python + PyWebView + Vue 3 的桌面照片整理工具。当前运行方式需要用户安装 Python 依赖并通过命令行启动（`sh ./run_app.sh`）。为了降低使用门槛，需要将项目打包为独立的 macOS .app 应用程序。

项目结构：
- `photo_tool/` — Python 后端业务逻辑
- `photo_tool/gui/` — Flask 服务器 + PyWebView 窗口
- `photo_tool/gui/static/` — Vue 3 前端构建产物
- `frontend/` — Vue 3 源码（开发用，不打包）

## Goals / Non-Goals

**Goals:**
- 使用 PyInstaller 将 PhotoTidy 打包为独立的 macOS .app
- 正确包含前端静态资源（`gui/static/`）
- 通过 GitHub Release 发布打包后的应用
- 提供用户友好的应用信息（名称、图标、版本）

**Non-Goals:**
- 不支持 Windows/Linux 打包（可后续扩展）
- 不修改业务逻辑或功能代码
- 不实现自动更新机制

## Decisions

### 1. 使用 PyInstaller（而非 Py2app 或 Briefcase）
**理由**：PyInstaller 是社区最广泛使用的 Python 打包工具，跨平台支持好，文档完善，与 PyWebView 兼容性好。Py2app 仅支持 macOS，Briefcase 学习成本较高。

### 2. 使用 `.spec` 文件而非命令行参数
**理由**：`.spec` 文件可以精确定制打包行为（资源包含、图标、应用信息），便于版本控制和复现。命令行参数难以维护复杂配置。

### 3. 前端构建产物随源码提交
**理由**：`photo_tool/gui/static/` 已经是构建后的产物，且已跟踪在 git 中。打包时直接从该目录读取静态文件，无需在打包流程中重新构建前端。

### 4. 手动触发 GitHub Actions Release
**理由**：项目目前为个人维护，手动触发 `workflow_dispatch` 比自动触发更可控。后续可改为 tag 推送自动触发。

## Risks / Trade-offs

- **[Risk]** PyInstaller 打包的 .app 体积较大（~100MB+，包含 Python 运行时）
  → **Mitigation**：使用 UPX 压缩（可选），在 Release 中明确标注文件大小

- **[Risk]** macOS Gatekeeper 可能阻止未签名应用运行
  → **Mitigation**：在 README 中说明"右键打开"或"系统设置 > 隐私与安全性"中允许。代码签名需要 Apple Developer 账号，暂不处理。

- **[Risk]** 静态资源路径在打包后可能失效
  → **Mitigation**：使用 PyInstaller 的 `sys._MEIPASS` 检测运行环境，动态调整静态文件路径

## Migration Plan

1. 安装 PyInstaller 到 conda 环境
2. 创建 `PhotoTidy.spec` 配置文件
3. 修改 `photo_tool/gui/server.py` 中的静态文件路径以支持打包环境
4. 本地测试打包：`pyinstaller PhotoTidy.spec`
5. 验证 .app 能正常启动和运行
6. 创建 `.github/workflows/release.yml`
7. 手动触发 workflow 发布第一个 Release
