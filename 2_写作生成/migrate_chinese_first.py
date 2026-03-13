#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
迁移脚本：为 campaigns 表添加 chinese_first 列
用于两阶段流程（先生成中文审阅，再生成各语言发送版）。
在 2_写作生成 目录下执行：python migrate_chinese_first.py
"""
import sqlite3
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DB_PATH = SCRIPT_DIR / "outreach.db"


def main():
    if not DB_PATH.exists():
        print(f"❌ 数据库不存在: {DB_PATH}")
        print("   请先运行 web_app 至少一次以创建数据库。")
        sys.exit(1)

    conn = sqlite3.connect(str(DB_PATH))
    cur = conn.execute("PRAGMA table_info(campaigns)")
    cols = {row[1] for row in cur.fetchall()}

    if "chinese_first" in cols:
        print("✓ campaigns 表已有 chinese_first 列，无需迁移。")
        conn.close()
        return 0

    try:
        conn.execute("ALTER TABLE campaigns ADD COLUMN chinese_first INTEGER NOT NULL DEFAULT 0")
        conn.commit()
        print("✓ 已添加 chinese_first 列到 campaigns 表。")
    except Exception as e:
        print(f"❌ 迁移失败: {e}")
        conn.rollback()
        conn.close()
        sys.exit(1)

    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
