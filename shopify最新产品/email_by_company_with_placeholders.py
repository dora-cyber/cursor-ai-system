#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
按公司批量化生成邮件（每公司一条内容），带变量定位符 {{company_name}}、{{contact_name}}，
并展开为「每邮箱一行」的待发列表，便于给同一公司的多个邮箱集体发送。

输入 CSV 支持两种格式：
  A) 一行一公司：公司名, 邮箱列表(分号分隔), 联系人列表(分号分隔), 产品信息...
  B) 一行一邮箱：公司名, 邮箱, 联系人, 产品信息...（同公司多行）

使用前：pip install openai python-dotenv；.env 中设置 OPENAI_API_KEY。
"""

import csv
import os
import re
import sys
from pathlib import Path
from collections import defaultdict

try:
    from openai import OpenAI
except ImportError:
    print("请先安装: pip install openai")
    sys.exit(1)

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


# ---------- 配置 -----------
INPUT_CSV = "companies_for_email.csv"   # 你的「按公司+邮箱」输入表
OUTPUT_BY_COMPANY = "emails_by_company.csv"
OUTPUT_SEND_LIST = "send_list.csv"

# 格式 A 的列名（一行一公司，多邮箱在一列）
COL_COMPANY = "公司名"
COL_EMAILS = "邮箱列表"      # 多个邮箱用 EMAIL_SEP 分隔
COL_CONTACTS = "联系人列表"  # 与邮箱一一对应，可选
COL_ROLES = "职位列表"        # 与邮箱一一对应，可选；职位定制化
COL_PRODUCT_CODE = "产品编码"
COL_PRODUCT_LINK = "产品链接"
COL_IMAGE_URL = "处理后图片URL"
COL_SELLING_POINTS = "卖点"
COL_DEGREE = "定制程度"      # 高/中/低，程度定制化

# 格式 B 的列名（一行一邮箱）
COL_EMAIL_SINGLE = "邮箱"
COL_CONTACT_SINGLE = "联系人"
COL_ROLE_SINGLE = "职位"

EMAIL_SEP = ";"   # 邮箱列表、联系人列表的分隔符（也接受逗号）

# 试跑：只处理前 N 家公司
MAX_COMPANIES = None   # 例如 5

MODEL = "gpt-4o-mini"


def detect_format(fieldnames: list) -> str:
    """判断是格式 A（有邮箱列表）还是格式 B（有单列邮箱）。"""
    if not fieldnames:
        return "b"
    if COL_EMAILS in fieldnames or "邮箱列表" in fieldnames:
        return "a"
    if COL_EMAIL_SINGLE in fieldnames or "邮箱" in fieldnames:
        return "b"
    return "b"


def parse_company_rows_format_a(rows: list, fieldnames: list) -> dict:
    """格式 A：每行 = 一公司，邮箱/联系人/职位列表为分号分隔。返回 {公司名: {recipients: [(email, contact, role)], ...}}"""
    companies = {}
    for row in rows:
        name = (row.get(COL_COMPANY) or row.get("公司名") or "").strip()
        if not name:
            continue
        raw_emails = row.get(COL_EMAILS) or row.get("邮箱列表") or ""
        raw_contacts = row.get(COL_CONTACTS) or row.get("联系人列表") or ""
        raw_roles = row.get(COL_ROLES) or row.get("职位列表") or ""
        emails = [e.strip() for e in re.split(r"[;,]", raw_emails) if e.strip()]
        contacts = [c.strip() for c in re.split(r"[;,]", raw_contacts) if c.strip()]
        roles = [r.strip() for r in re.split(r"[;,]", raw_roles) if r.strip()]
        if not emails:
            continue
        while len(contacts) < len(emails):
            contacts.append("")
        contacts = contacts[:len(emails)]
        while len(roles) < len(emails):
            roles.append("")
        roles = roles[:len(emails)]
        companies[name] = {
            "recipients": list(zip(emails, contacts, roles)),
            "product_code": row.get(COL_PRODUCT_CODE) or row.get("产品编码") or "",
            "product_link": row.get(COL_PRODUCT_LINK) or row.get("产品链接") or "",
            "image_url": row.get(COL_IMAGE_URL) or row.get("处理后图片URL") or "",
            "selling_points": row.get(COL_SELLING_POINTS) or row.get("卖点") or "",
            "degree": (row.get(COL_DEGREE) or row.get("定制程度") or "中").strip() or "中",
        }
    return companies


def parse_company_rows_format_b(rows: list, fieldnames: list) -> dict:
    """格式 B：多行同一公司名，每行一个邮箱。返回 {公司名: {recipients: [(email, contact, role)], ...}}"""
    companies = defaultdict(lambda: {"recipients": [], "product_code": "", "product_link": "", "image_url": "", "selling_points": "", "degree": "中"})
    for row in rows:
        name = (row.get(COL_COMPANY) or row.get("公司名") or "").strip()
        email = (row.get(COL_EMAIL_SINGLE) or row.get("邮箱") or "").strip()
        contact = (row.get(COL_CONTACT_SINGLE) or row.get("联系人") or "").strip()
        role = (row.get(COL_ROLE_SINGLE) or row.get("职位") or "").strip()
        if not name or not email:
            continue
        companies[name]["recipients"].append((email, contact, role))
        if not companies[name]["product_code"]:
            companies[name]["product_code"] = row.get(COL_PRODUCT_CODE) or row.get("产品编码") or ""
            companies[name]["product_link"] = row.get(COL_PRODUCT_LINK) or row.get("产品链接") or ""
            companies[name]["image_url"] = row.get(COL_IMAGE_URL) or row.get("处理后图片URL") or ""
            companies[name]["selling_points"] = row.get(COL_SELLING_POINTS) or row.get("卖点") or ""
            companies[name]["degree"] = (row.get(COL_DEGREE) or row.get("定制程度") or "中").strip() or "中"
    return dict(companies)


def build_prompt(
    company_name: str,
    product_code: str,
    product_link: str,
    image_url: str,
    selling_points: str,
    roles: list,
    degree: str,
) -> str:
    """生成带变量定位符 + 职位/程度定制化的 prompt。"""
    degree_instruction = {
        "高": "Highly personalize: mention the company and the recipient's role explicitly, tailor tone to decision-makers.",
        "中": "Moderate personalization: reference company and role where natural, keep professional.",
        "低": "Professional but generic: minimal personalization, focus on product value.",
    }.get(degree, degree_instruction["中"])

    parts = [
        f"Company name: {company_name}",
        f"Product code: {product_code}",
        f"Product link: {product_link}",
        f"Customization degree: {degree} — {degree_instruction}",
    ]
    if image_url:
        parts.append(f"Image URL: {image_url}")
    if selling_points.strip():
        parts.append(f"Selling points: {selling_points}")
    if roles and any(r for r in roles):
        roles_str = ", ".join(r or "decision maker" for r in roles if r)
        parts.append(f"Recipient roles (use {{contact_role}} in body where relevant): {roles_str}")

    info = "\n".join(parts)
    return (
        "Write a short B2B cold email in English to promote this lash/beauty product. "
        "You MUST use these exact placeholders (do not replace them with real values):\n"
        "- {{company_name}} where the company name should appear\n"
        "- {{contact_name}} where the recipient's name or greeting appears (e.g. Hi {{contact_name}},)\n"
        "- {{contact_role}} where the recipient's job role is relevant (e.g. As a {{contact_role}}, ...)\n\n"
        "Output exactly in this format (no other text):\n"
        "Subject: <one line subject; you may use {{company_name}}, {{contact_name}}, or {{contact_role}}>\n\n"
        "<email body, 2-4 sentences>\n\n"
        "Information:\n" + info
    )


def parse_subject_body(text: str) -> tuple:
    """从模型输出中解析出 Subject 和正文。"""
    text = (text or "").strip()
    subject = ""
    body = text
    if text.lower().startswith("subject:"):
        first_line, _, rest = text.partition("\n")
        subject = first_line[8:].strip()
        body = rest.strip()
    else:
        lines = text.split("\n")
        if lines:
            subject = lines[0].strip()
            body = "\n".join(lines[1:]).strip() if len(lines) > 1 else ""
    return subject, body


def main():
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("请在环境变量或 .env 中设置 OPENAI_API_KEY")
        sys.exit(1)

    input_path = Path(INPUT_CSV)
    if not input_path.exists():
        print(f"输入文件不存在: {input_path}")
        print("请准备 CSV，支持两种格式：")
        print("  A) 公司名, 邮箱列表, 联系人列表, 产品编码, 产品链接, 卖点（多邮箱用分号分隔）")
        print("  B) 公司名, 邮箱, 联系人, 产品编码, 产品链接, 卖点（同公司多行）")
        sys.exit(1)

    with open(input_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    fmt = detect_format(fieldnames)
    if fmt == "a":
        companies = parse_company_rows_format_a(rows, fieldnames)
    else:
        companies = parse_company_rows_format_b(rows, fieldnames)

    if not companies:
        print("未解析到任何公司/邮箱，请检查 CSV 列名与格式")
        sys.exit(1)

    company_names = list(companies.keys())
    if MAX_COMPANIES is not None:
        company_names = company_names[:MAX_COMPANIES]

    client = OpenAI(api_key=api_key)
    by_company = []
    send_list = []

    for i, company_name in enumerate(company_names):
        data = companies[company_name]
        recipients = data["recipients"]  # list of (email, contact, role)
        roles = [r[2] for r in recipients]
        prompt = build_prompt(
            company_name,
            data["product_code"],
            data["product_link"],
            data["image_url"],
            data["selling_points"],
            roles,
            data.get("degree", "中"),
        )
        try:
            resp = client.chat.completions.create(
                model=MODEL,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=600,
            )
            raw = (resp.choices[0].message.content or "").strip()
            subject, body = parse_subject_body(raw)
        except Exception as e:
            subject = "[Error]"
            body = f"[API Error: {e}]"

        by_company.append({"公司名": company_name, "主题": subject, "邮件正文": body})
        for email, contact, role in recipients:
            send_list.append({
                "公司名": company_name,
                "邮箱": email,
                "联系人": contact,
                "职位": role,
                "主题": subject,
                "邮件正文": body,
            })
        print(f"  Company {i + 1}/{len(company_names)}: {company_name} -> {len(recipients)} recipient(s)")

    out_dir = input_path.parent
    by_company_path = out_dir / OUTPUT_BY_COMPANY
    with open(by_company_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["公司名", "主题", "邮件正文"])
        w.writeheader()
        w.writerows(by_company)

    send_list_path = out_dir / OUTPUT_SEND_LIST
    with open(send_list_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["公司名", "邮箱", "联系人", "职位", "主题", "邮件正文"])
        w.writeheader()
        w.writerows(send_list)

    print(f"Done. Wrote {len(by_company)} companies -> {by_company_path}")
    print(f"        {len(send_list)} send rows -> {send_list_path}")
    print("发送时：对每行将 邮件正文/主题 中的 {{company_name}}、{{contact_name}}、{{contact_role}} 替换为该行的 公司名、联系人、职位 后再发送。")


if __name__ == "__main__":
    main()
