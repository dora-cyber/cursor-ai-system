#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
发送前根据「已回复」名单过滤：排除已回复的邮箱，只输出待发送列表；
同时把已回复且在待发列表中的行写入「已回复待跟进.csv」，供专人跟进。

用法：
  python3 filter_send_list_by_replied.py [send_list_filled.csv] [已回复邮箱.csv]
若省略参数，默认：send_list_filled.csv、已回复邮箱.csv（或 replied_emails.txt，每行一个邮箱）。
"""

import csv
import sys
from pathlib import Path


def load_replied_emails(path: Path) -> set:
    """已回复邮箱列表：支持 CSV（首列为邮箱或列名为「邮箱」）或 TXT（每行一个邮箱）。"""
    emails = set()
    if not path.exists():
        return emails
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return emails
    # CSV: 有表头且含「邮箱」列，或首行为邮箱
    if path.suffix.lower() == ".csv":
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            fieldnames = reader.fieldnames or []
            if "邮箱" in fieldnames:
                for row in reader:
                    e = (row.get("邮箱") or "").strip().lower()
                    if e:
                        emails.add(e)
            else:
                for row in reader:
                    v = (list(row.values())[0] if row else "").strip().lower()
                    if v and "@" in v:
                        emails.add(v)
    else:
        for line in text.splitlines():
            e = line.strip().lower()
            if e and "@" in e:
                emails.add(e)
    return emails


def main():
    base = Path(__file__).parent
    send_path = Path(sys.argv[1]) if len(sys.argv) > 1 else base / "send_list_filled.csv"
    replied_path = Path(sys.argv[2]) if len(sys.argv) > 2 else base / "已回复邮箱.csv"
    if not replied_path.exists():
        replied_path = base / "replied_emails.txt"

    if not send_path.exists():
        print(f"待发列表不存在: {send_path}")
        print("请先运行 email_by_company_with_placeholders.py 和 fill_email_placeholders.py 生成 send_list_filled.csv")
        sys.exit(1)

    replied = load_replied_emails(replied_path)
    if replied:
        print(f"已回复名单: {replied_path}，共 {len(replied)} 个邮箱")
    else:
        print("未找到已回复名单或名单为空，将不过滤任何行。可创建 已回复邮箱.csv 或 replied_emails.txt（每行一个邮箱）。")

    to_send = []
    need_follow = []
    with open(send_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        for row in reader:
            email = (row.get("邮箱") or "").strip().lower()
            if not email:
                to_send.append(row)
                continue
            if email in replied:
                row["状态"] = "已回复"
                row["备注"] = "需专人跟进"
                need_follow.append(row)
            else:
                to_send.append(row)

    out_dir = send_path.parent
    to_send_path = out_dir / "send_list_to_send.csv"
    follow_path = out_dir / "已回复待跟进.csv"
    follow_fieldnames = list(fieldnames) + ["状态", "备注"] if "状态" not in fieldnames else fieldnames

    with open(to_send_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(to_send)

    if need_follow:
        with open(follow_path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=follow_fieldnames, extrasaction="ignore")
            w.writeheader()
            w.writerows(need_follow)
        print(f"待发送: {len(to_send)} 行 -> {to_send_path}")
        print(f"已回复待跟进: {len(need_follow)} 行 -> {follow_path}（专人介入）")
    else:
        print(f"待发送: {len(to_send)} 行 -> {to_send_path}")
        if replied:
            print("（本次无新「已回复」在待发列表中；已回复名单仅用于排除发送）")


if __name__ == "__main__":
    main()
