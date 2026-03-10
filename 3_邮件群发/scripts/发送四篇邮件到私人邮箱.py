#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
将 4 篇邮件发送到指定私人邮箱（序列模式：每隔一天发一封）

收件人：liudora677@gmail.com, doraliu@unibeautycosmetics.com
联系人：Dora | 公司：Unibeauty
序列：第 1 篇今天发，第 2 篇明天，第 3 篇后天，第 4 篇大后天
"""
import csv
from pathlib import Path
from datetime import date, timedelta

BASE = Path(__file__).resolve().parent.parent
ROOT = BASE.parent
MAIL_DIR = ROOT / "2_写作生成" / "输出"
OUTPUT_CSV = BASE / "输入" / "待发邮件.csv"

RECIPIENTS = [
    ("liudora677@gmail.com", "Dora", "Unibeauty"),
    ("doraliu@unibeautycosmetics.com", "Dora", "Unibeauty"),
]

MAIL_FILES = [
    "邮件_01_公司介绍.md",
    "邮件_02_软磁吸产品介绍.md",
    "邮件_03_澳洲法令与产品合规.md",
    "邮件_04_平台费与工厂直供.md",
]

# 每隔几天发一封（1=每天一封，2=每隔一天发一封）
INTERVAL_DAYS = 1


def parse_mail(path):
    text = path.read_text(encoding="utf-8")
    lines = text.split("\n")
    subject = ""
    for line in lines:
        if line.startswith("**Subject:**") or line.startswith("Subject:"):
            subject = line.replace("**Subject:**", "").replace("Subject:", "").strip().strip("**")
            break
    # 正文：第一个 --- 之后到文件末尾（含签名）
    parts = text.split("---", 2)
    if len(parts) >= 3:
        body = (parts[1] + "\n\n---\n\n" + parts[2]).strip()
    elif len(parts) >= 2:
        body = parts[1].strip()
    else:
        body = text
    return subject, body


def main():
    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    today = date.today()
    rows = []
    for day_idx, mail_file in enumerate(MAIL_FILES):
        path = MAIL_DIR / mail_file
        if not path.exists():
            print(f"⚠ 找不到: {path}")
            continue
        subject, body = parse_mail(path)
        scheduled = (today + timedelta(days=day_idx * INTERVAL_DAYS)).isoformat()
        for email, name, company in RECIPIENTS:
            rows.append({
                "邮箱": email,
                "主题": subject,
                "正文": body,
                "联系人": name,
                "公司名": company,
                "序列日": str(day_idx + 1),
                "计划发送日": scheduled,
            })
    with open(OUTPUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["邮箱", "主题", "正文", "联系人", "公司名", "序列日", "计划发送日"])
        w.writeheader()
        w.writerows(rows)
    print(f"✅ 已生成: {OUTPUT_CSV}")
    print(f"   共 {len(rows)} 封（4 篇 × 2 个收件人），每隔 {INTERVAL_DAYS} 天发一封")
    print(f"   计划：第1篇 {today}，第2篇 {today + timedelta(days=INTERVAL_DAYS)}，...")
    print("\n下一步:")
    print("  cd 3_邮件群发")
    print("  python import_emails.py")
    print("  python review.py")
    print("  python send.py")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
