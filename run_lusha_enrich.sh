#!/bin/bash
# 一键运行 Lusha 邮箱补全（使用项目内虚拟环境）
cd "$(dirname "$0")"
.venv/bin/python3 lusha_enrich_emails.py
