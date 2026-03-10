#!/bin/bash
# 一键运行：用项目 venv 的 Python 安装依赖并执行上传
cd "$(dirname "$0")"
# 从本目录往上是 更新版shopify查找脚本 → cursor——ai系统构建，venv 在 cursor——ai系统构建 下
VENV_ROOT="$(cd "../.." && pwd)/venv"
if [[ ! -d "$VENV_ROOT" ]]; then
  echo "❌ 未找到虚拟环境: $VENV_ROOT"
  echo "   请先创建: python3 -m venv \"$(cd ../.. && pwd)/venv\""
  exit 1
fi
# 优先用 python3，没有则用 python
if [[ -x "$VENV_ROOT/bin/python3" ]]; then
  PY="$VENV_ROOT/bin/python3"
elif [[ -x "$VENV_ROOT/bin/python" ]]; then
  PY="$VENV_ROOT/bin/python"
else
  echo "❌ venv 中未找到 python3 或 python: $VENV_ROOT"
  exit 1
fi
echo "使用: $PY"
echo "正在检查依赖..."
"$PY" -m pip install -q -r requirements.txt
echo "开始上传..."
"$PY" upload_to_drive.py
