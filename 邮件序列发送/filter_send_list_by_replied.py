#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
过滤已回复邮箱：从发件名单中剔除「已回复」联系人，生成待发列表；已回复的单独导出便于跟进。

用法：
  python filter_send_list_by_replied.py send_list_filled.csv 已回复邮箱.csv
  python filter_send_list_by_replied.py leads.csv 已回复邮箱.csv -o 待发名单.csv --replied-out 已回复名单.csv

输入：
  - 发件名单 CSV（含 邮箱 列，或首列为邮箱）
  - 已回复邮箱列表：CSV 或纯文本，每行一个邮箱（列名可为 邮箱/email 或任意，脚本取第一个含 @ 的列或整行）

输出：
  - 待发名单 CSV（原名单去掉已回复后的子集，列与原名单一致）
  - 可选：已回复名单 CSV（被剔除的联系人，便于专人跟进）
"""

import argparse
import csv
from pathlib import Path


EMAIL_KEYS = ["邮箱", "email", "Email", "EMAIL", "目标客户", "目标邮箱"]


def load_emails_from_file(path: Path) -> set:
    """从 CSV 或纯文本中读取所有邮箱，返回 set。"""
    emails = set()
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        try:
            reader = csv.DictReader(f)
            cols = reader.fieldnames or []
            email_col = next((c for c in EMAIL_KEYS if c in cols), None)
            if email_col:
                for row in reader:
                    e = (row.get(email_col) or "").strip()
                    if e and "@" in e:
                        emails.add(e.lower())
            else:
                for row in reader:
                    for v in row.values():
                        v = (v or "").strip()
                        if v and "@" in v:
                            emails.add(v.lower())
        except csv.Error:
            f.seek(0)
            for line in f:
                line = line.strip()
                if line and "@" in line and not line.startswith("#"):
                    emails.add(line.split(",")[0].strip().lower())
    return emails


def main():
    parser = argparse.ArgumentParser(
        description="从发件名单中剔除已回复邮箱，输出待发名单；可选输出已回复名单便于跟进。"
    )
    parser.add_argument("send_list", type=str, help="发件名单 CSV（如 send_list_filled.csv 或 leads.csv）")
    parser.add_argument("replied_file", type=str, help="已回复邮箱列表（CSV 或每行一个邮箱的 txt）")
    parser.add_argument("-o", "--output", type=str, default=None, help="待发名单输出路径，默认：待发名单.csv")
    parser.add_argument("--replied-out", type=str, default=None, help="已回复名单（被剔除的人）输出路径，不指定则不生成")
    args = parser.parse_args()

    list_path = Path(args.send_list)
    replied_path = Path(args.replied_file)
    if not list_path.exists():
        print(f"发件名单不存在: {list_path}")
        return 1
    if not replied_path.exists():
        print(f"已回复文件不存在: {replied_path}")
        return 1

    replied_set = load_emails_from_file(replied_path)
    print(f"已回复邮箱数: {len(replied_set)}")

    with open(list_path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    if not fieldnames:
        print("发件名单无列名。")
        return 1

    email_col = next((c for c in EMAIL_KEYS if c in fieldnames), fieldnames[0])
    pending = []
    replied_rows = []
    for r in rows:
        email = (r.get(email_col) or "").strip()
        if not email or "@" not in email:
            continue
        if email.lower() in replied_set:
            replied_rows.append(r)
        else:
            pending.append(r)

    out_path = Path(args.output) if args.output else Path(list_path).parent / "待发名单.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(pending)
    print(f"待发名单: {len(pending)} 行 -> {out_path}")

    if args.replied_out and replied_rows:
        replied_out_path = Path(args.replied_out)
        replied_out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(replied_out_path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            w.writerows(replied_rows)
        print(f"已回复名单（可专人跟进）: {len(replied_rows)} 行 -> {replied_out_path}")

    return 0


if __name__ == "__main__":
    exit(main())
