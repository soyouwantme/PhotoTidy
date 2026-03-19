#!/usr/bin/env bash
set -e

# 一键打包前端并启动后端 GUI 服务

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

cd "$ROOT_DIR/frontend"
echo "构建前端（npm run build）..."
npm run build

cd "$ROOT_DIR"
echo "启动后端 GUI（python -m photo_tool）..."
python -m photo_tool

