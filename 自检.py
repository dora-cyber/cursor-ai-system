#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自检 — 检查依赖与配置（不调用 API、不发邮件）
用法：python 自检.py
"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
errors = []

# 1. 依赖
try:
    import pandas
    import openpyxl
    import dns.resolver
    import anthropic
except ImportError as e:
    errors.append(f"依赖缺失: {e}\n  运行: pip install -r requirements.txt")

# 2. 模块导入
try:
    sys.path.insert(0, str(BASE / "2_写作生成"))
    from content import ROUTING, ANGLES
    assert "magnetic" in ROUTING
    assert "magnetic_hard_vs_soft" in ANGLES
except Exception as e:
    errors.append(f"2_写作生成/content: {e}")

try:
    import ast
    ast.parse((BASE / "合并待发.py").read_text(encoding="utf-8"))
except SyntaxError as e:
    errors.append(f"合并待发 语法: {e}")

# 3. 配置提示（.env 可选，也可用 export）
gmail_env = (BASE / "3_邮件群发" / ".env").exists()
anthro_env = (BASE / "2_写作生成" / ".env").exists()
warnings = []
if not gmail_env:
    warnings.append("3_邮件群发/.env 不存在（发信需 GMAIL_APP_PASSWORD）")
if not anthro_env:
    warnings.append("2_写作生成/.env 不存在（写邮件需 ANTHROPIC_API_KEY）")

# 4. 目录
for d in ["邮箱验证系统/输入", "邮箱验证系统/输出", "2_写作生成/输出", "3_邮件群发/输入"]:
    p = BASE / d
    if not p.exists():
        p.mkdir(parents=True, exist_ok=True)

# 输出
if errors:
    print("❌ 自检发现问题：\n")
    for e in errors:
        print(f"  • {e}")
    sys.exit(1)
print("✅ 自检通过：依赖 OK，模块可导入，目录就绪")
for w in warnings:
    print(f"  ⚠ {w}")
if not warnings:
    print("  .env 配置请按 长期使用检查清单 自行确认")
sys.exit(0)
