#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
已发送清单 — 导出每个联系人的序列进度
========================================
每个邮箱：Day1/4/8 等列，已发=1、未发=0，一眼看出进行到哪个阶段。

用法：
  cd 3_邮件群发 && python export_sent_status.py
  python export_sent_status.py -o 已发送清单.csv
"""
import argparse
import csv
from pathlib import Path
from collections import defaultdict

from db import init_db, get_conn

SCRIPT_DIR = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description="导出已发送清单（每邮箱各阶段 1/0）")
    parser.add_argument("-o", "--output", default=None, help="输出 CSV 路径（默认: 输出/已发送清单.csv）")
    args = parser.parse_args()

    init_db()
    conn = get_conn()

    rows = conn.execute("""
        SELECT contact_email, contact_name, company_name, sequence_day, status, sent_at
        FROM emails
        ORDER BY contact_email, sequence_day
    """).fetchall()

    # 按 contact_email 聚合
    by_email = defaultdict(lambda: {"contact_name": "", "company_name": "", "days": {}})
    for r in rows:
        email = r["contact_email"]
        by_email[email]["contact_name"] = r["contact_name"] or ""
        by_email[email]["company_name"] = r["company_name"] or ""
        day = r["sequence_day"]
        sent = 1 if r["status"] == "sent" else 0
        by_email[email]["days"][day] = sent

    if not by_email:
        print("❌ 数据库中无邮件记录，请先运行 import_emails.py")
        return 1

    # 收集所有出现过的 sequence_day，排序
    all_days = sorted(set(d for rec in by_email.values() for d in rec["days"].keys()))
    day_cols = [f"Day{d}" for d in all_days] if all_days else ["Day1"]

    out_path = Path(args.output) if args.output else SCRIPT_DIR / "输出" / "已发送清单.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        fieldnames = ["邮箱", "联系人", "公司名"] + day_cols + ["当前阶段", "备注"]
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for email, rec in sorted(by_email.items()):
            row = {
                "邮箱": email,
                "联系人": rec["contact_name"],
                "公司名": rec["company_name"],
            }
            days = rec["days"]
            stage_parts = []
            for d in all_days:
                val = days.get(d, 0)
                row[f"Day{d}"] = val
                if val == 1:
                    stage_parts.append(f"Day{d}已发")
                else:
                    stage_parts.append(f"Day{d}待发")
            row["当前阶段"] = " | ".join(stage_parts)
            # 备注：全部已发=收齐；有退信单独标
            bounced = conn.execute(
                "SELECT 1 FROM emails WHERE contact_email=? AND status='bounced' LIMIT 1",
                (email,)
            ).fetchone()
            all_sent = all(v == 1 for v in days.values()) if days else False
            row["备注"] = "已退信" if bounced else ("已收齐" if all_sent else "")
            w.writerow(row)

    print(f"✅ 已导出: {out_path}  共 {len(by_email)} 个联系人")
    print("   1=已发  0=未发  |  当前阶段=各 Day 的发送状态")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
