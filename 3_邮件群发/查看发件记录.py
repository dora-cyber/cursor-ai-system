#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
查看发件记录 — 留痕查看
python 查看发件记录.py
"""
from pathlib import Path
import sqlite3

DB = Path(__file__).resolve().parent / "outreach.db"


def main():
    if not DB.exists():
        print("❌ 尚未导入过邮件，无记录。")
        return
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row

    # 汇总
    rows = conn.execute("""
        SELECT status, COUNT(*) as cnt FROM emails GROUP BY status
    """).fetchall()
    print("\n【发件状态汇总】")
    for r in rows:
        print(f"  {r['status']}: {r['cnt']} 封")

    # 已发送
    sent = conn.execute("""
        SELECT contact_email, contact_name, company_name, subject, sent_at
        FROM emails WHERE status='sent' ORDER BY sent_at DESC
    """).fetchall()
    if sent:
        print(f"\n【已发送 {len(sent)} 封】")
        for r in sent:
            print(f"  {r['sent_at']} | {r['contact_email']} | {r['company_name'] or '-'}")
            print(f"    Subject: {(r['subject'] or '')[:60]}...")

    # 操作日志
    logs = conn.execute("""
        SELECT sl.action, sl.created_at, e.contact_email
        FROM send_log sl LEFT JOIN emails e ON sl.email_id=e.id
        ORDER BY sl.created_at DESC LIMIT 20
    """).fetchall()
    if logs:
        print(f"\n【最近操作记录】")
        for r in logs:
            print(f"  {r['created_at']} | {r['action']} | {r['contact_email'] or '-'}")

    print()
    conn.close()


if __name__ == "__main__":
    main()
