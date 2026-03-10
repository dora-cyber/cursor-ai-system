#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
试点测试 — 用你的 4 个邮箱生成待发 CSV
用法: python 生成试点CSV.py email1@x.com email2@x.com email3@x.com email4@x.com

会读取 2_写作生成/输出/邮件_公司介绍.md 作为模板，生成 输入/待发邮件.csv
"""
import csv
import re
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
MAIL_FILE = ROOT / "2_写作生成" / "输出" / "邮件_公司介绍.md"
OUTPUT_CSV = SCRIPT_DIR / "输入" / "待发邮件.csv"

# 试点用的虚构公司和人名（可自行修改）
PILOT_NAMES = [
    ("测试人A", "测试公司Alpha"),
    ("测试人B", "测试公司Beta"),
    ("测试人C", "测试公司Gamma"),
    ("测试人D", "测试公司Delta"),
]

EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")


def parse_mail_file(path):
    """从 邮件_*.md 解析 Subject 和正文"""
    text = path.read_text(encoding="utf-8")
    subject = ""
    body_lines = []
    for i, line in enumerate(text.splitlines()):
        if line.startswith("**Subject:**") or line.startswith("Subject:"):
            subject = re.sub(r"^\*\*Subject:\*\*\s*|\*\*|^Subject:\s*", "", line).strip()
            continue
        if line.strip() == "---" and i < 5:
            continue
        if subject and (line.strip() or body_lines):  # 跳过开头的空行，保留正文中的空行
            body_lines.append(line)
    body = "\n".join(body_lines).strip()
    return subject, body


def main():
    import sys
    emails = [e.strip().lower() for e in sys.argv[1:5] if "@" in e]
    if len(emails) != 4:
        print("用法: python 生成试点CSV.py email1@x.com email2@x.com email3@x.com email4@x.com")
        print("示例: python 生成试点CSV.py doraliu@unibeautycosmetics.com liudora677@gmail.com 你邮箱3 你邮箱4")
        return 1
    invalid = [e for e in emails if not EMAIL_RE.match(e)]
    if invalid:
        print(f"⚠ 无效邮箱: {invalid}")
        return 1
    if not MAIL_FILE.exists():
        print(f"❌ 找不到模板: {MAIL_FILE}")
        return 1
    subject, body = parse_mail_file(MAIL_FILE)
    if not subject or not body:
        print("❌ 无法从模板解析主题或正文")
        return 1
    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["邮箱", "主题", "正文", "联系人", "公司名"])
        for i, email in enumerate(emails):
            name, company = PILOT_NAMES[i] if i < len(PILOT_NAMES) else (f"测试人{i+1}", f"测试公司{i+1}")
            w.writerow([email, subject, body, name, company])
    print(f"✅ 已生成: {OUTPUT_CSV}")
    print(f"   4 封待发，收件人: {', '.join(emails)}")
    print("\n下一步:")
    print("  1. cd 3_邮件群发")
    print("  2. python import_emails.py   # 导入草稿")
    print("  3. python review.py         # 审阅")
    print("  4. python send.py           # 发送（或先用 python send.py --dry-run 试跑）")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
