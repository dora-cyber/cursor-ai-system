#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
合并待发 — 桥接脚本
====================
将「邮箱验证系统」的目标联系人 + 「2_写作生成」的邮件内容 合并为「3_邮件群发」可导入的 CSV。

输入：
  - 邮箱验证系统/输出/目标联系人_占位符.csv
  - 2_写作生成/输出/ 下 邮件_*.md（单封或序列）

输出：
  - 3_邮件群发/输入/待发邮件.csv

用法：
  cd cursor——ai系统构建
  python 合并待发.py
  python 合并待发.py --contacts 路径 --mail 路径   # 单封邮件
  python 合并待发.py --mails "邮件_01.md,邮件_02.md,邮件_03.md"  # 序列邮件
  python 合并待发.py --mails "邮件_Day1.md,邮件_Day4.md,邮件_Day8.md" --day-offsets 0,4,8  # Day1/4/8 间隔
"""
import argparse
import csv
from pathlib import Path
from datetime import date, timedelta

BASE = Path(__file__).resolve().parent
CONTACTS_DEFAULT = BASE / "邮箱验证系统" / "输出" / "目标联系人_占位符.csv"
MAIL_DIR = BASE / "2_写作生成" / "输出"
OUTPUT_PATH = BASE / "3_邮件群发" / "输入" / "待发邮件.csv"


def parse_mail_file(path: Path) -> tuple:
    """解析 邮件_xxx.md，返回 (subject, body)。支持 Subject: xxx 或 **Subject:** xxx"""
    text = path.read_text(encoding="utf-8")
    lines = text.split("\n")
    if not lines:
        return "", ""
    first = lines[0].strip()
    first_lower = first.lower()
    if "subject:" in first_lower:
        idx = first_lower.find("subject:")
        after_label = first[idx + 8 :].strip()  # len("subject:") = 8
        subject = after_label.strip("*").strip()
        body = "\n".join(lines[1:]).strip()
    else:
        subject = ""
        body = text.strip()
    return subject, body


def replace_placeholders(text: str, contact_name: str, company_name: str) -> str:
    """
    替换正文中的占位符。无对应值时用合理默认，保证内容连贯。
    - {name} → 联系人（无则用 there）
    - {company} → 公司名/品牌（无则用 your company，company_name=brand 等同）
    """
    name_val = contact_name.strip() if contact_name else "there"
    company_val = company_name.strip() if company_name else "your company"
    return text.replace("{name}", name_val).replace("{company}", company_val)


def main():
    parser = argparse.ArgumentParser(description="合并联系人 + 邮件内容 → 待发邮件.csv")
    parser.add_argument("--contacts", default=None, help="目标联系人 CSV 路径")
    parser.add_argument("--mail", default=None, help="单封邮件 .md 路径")
    parser.add_argument("--mails", default=None, help="序列邮件：逗号分隔的 .md 路径")
    parser.add_argument("--day-offsets", default="0,1,2", help="每封间隔天数，逗号分隔，如 0,4,8 表示 Day1/4/8")
    parser.add_argument("--start-date", default=None, help="序列首封计划发送日 YYYY-MM-DD，默认今天")
    args = parser.parse_args()

    contacts_path = Path(args.contacts) if args.contacts else CONTACTS_DEFAULT
    if not contacts_path.exists():
        print(f"❌ 找不到联系人文件: {contacts_path}")
        print("   请先运行 邮箱验证系统 的 collect_target_customers.py 或 mx_verify + prepare_contacts_for_edm.py")
        return 1

    # 确定邮件文件列表（单封或序列）
    mail_paths = []
    if args.mails:
        for p in args.mails.split(","):
            path = (MAIL_DIR / p.strip()) if not Path(p.strip()).is_absolute() else Path(p.strip())
            if path.exists():
                mail_paths.append(path)
            else:
                print(f"❌ 找不到: {path}")
                return 1
        if not mail_paths:
            return 1
        print(f"📂 序列邮件: {[p.name for p in mail_paths]}")
    elif args.mail:
        mp = Path(args.mail)
        if not mp.exists():
            print(f"❌ 找不到邮件文件: {mp}")
            return 1
        mail_paths = [mp]
        print(f"📂 使用: {mp.name}")
    else:
        mds = sorted(MAIL_DIR.glob("邮件_*.md"), key=lambda p: p.name)
        if not mds:
            print(f"❌ 找不到邮件文件，请在 2_写作生成/输出/ 下生成邮件")
            return 1
        mail_paths = [mds[-1]]
        print(f"📂 使用最新: {mail_paths[0].name}")

    start = date.today()
    if args.start_date:
        try:
            start = date.fromisoformat(args.start_date.strip())
        except ValueError:
            print(f"⚠ --start-date 格式应为 YYYY-MM-DD，使用今天")

    try:
        day_offsets = [int(x.strip()) for x in args.day_offsets.split(",")]
    except ValueError:
        day_offsets = [0, 1, 2]
    if len(day_offsets) != len(mail_paths) if mail_paths else 0:
        day_offsets = list(range(len(mail_paths) if mail_paths else 1))

    # 解析所有邮件
    mails = []
    for mp in mail_paths:
        subj, body = parse_mail_file(mp)
        if not subj or not body:
            print(f"❌ {mp.name} 格式有误")
            return 1
        mails.append((subj, body))

    # 读联系人
    contacts = []
    with open(contacts_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames or []
        email_col = next((c for c in ["邮箱", "email", "Email", "E-mail"] if c in cols), cols[0] if cols else "邮箱")
        name_col = next((c for c in ["联系人", "contact_name", "称呼", "姓名", "全名"] if c in cols), None)
        company_col = next((c for c in ["公司名", "公司", "company_name", "公司名称", "品牌", "识别品牌"] if c in cols), None)
        for r in reader:
            email = str(r.get(email_col, "")).strip()
            if not email or "@" not in email:
                continue
            contact_name = str(r.get(name_col or "", "")).strip() or email.split("@")[0]
            company_name = str(r.get(company_col or "", "")).strip() or email.split("@")[1]
            contacts.append({"email": email, "contact_name": contact_name, "company_name": company_name})

    if not contacts:
        print("❌ 联系人文件无有效邮箱")
        return 1

    # 生成行：单封 = 1 行/人；序列 = N 行/人，计划发送日按 day_offsets
    rows = []
    for c in contacts:
        for day_idx, (subj, body) in enumerate(mails):
            offset = day_offsets[day_idx] if day_idx < len(day_offsets) else day_idx
            sched = (start + timedelta(days=offset)).isoformat()
            personalized_body = replace_placeholders(body, c["contact_name"], c["company_name"])
            rows.append({
                "邮箱": c["email"],
                "主题": subj,
                "正文": personalized_body,
                "联系人": c["contact_name"],
                "公司名": c["company_name"],
                "序列日": day_idx + 1,
                "计划发送日": sched,
            })

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["邮箱", "主题", "正文", "联系人", "公司名", "序列日", "计划发送日"])
        w.writeheader()
        w.writerows(rows)

    print(f"✅ 已生成: {OUTPUT_PATH}  共 {len(rows)} 条（{len(contacts)} 人 × {len(mails)} 封，每人每天一封）")
    print("   下一步: cd 3_邮件群发 && python import_emails.py")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
