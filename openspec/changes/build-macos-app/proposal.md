## Why

当前 PhotoTidy 需要用户安装 Python 依赖并手动运行脚本才能启动，使用门槛较高。为了让普通用户也能直接使用，需要将项目打包成独立的 macOS 桌面应用（.app），并发布到 GitHub Release 供下载。

## What Changes

- 添加 PyInstaller 打包配置，将 Python + PyWebView + Vue 前端构建产物打包为独立 macOS .app
- 配置打包脚本，正确处理静态资源（frontend 构建产物到 gui/static/）
- 添加 GitHub Actions 工作流（可选），实现自动打包和 Release 发布
- 更新 README，补充下载安装说明

## Capabilities

### New Capabilities
- `macos-app-bundle`: 将 PhotoTidy 打包为独立的 macOS 应用程序包
- `github-release`: 通过 GitHub Release 分发打包后的应用

### Modified Capabilities
- 无现有 spec 需要修改

## Impact

- 新增 `build/` 或 `dist/` 打包输出目录（已加入 .gitignore）
- 新增打包脚本（如 `build_app.py` 或 `.spec` 文件）
- 可选：新增 `.github/workflows/release.yml`
- 无 API 或业务逻辑变更
