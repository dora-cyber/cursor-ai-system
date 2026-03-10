#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
3_邮件群发 — 导入待发邮件
将 输入/待发邮件.csv 或指定 CSV 导入为草稿，列：邮箱,主题,正文 或 邮箱,subject,body
可选列：联系人,公司名 或 contact_name,company_name
"""
import re
import csv
from pathlib import Path
from datetime import date
from db import init_db, get_conn, save_email

SCRIPT_DIR = Path(__file__).resolve().parent
INPUT_DIR = SCRIPT_DIR / "输入"
EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")


def main():
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    csvs = list(INPUT_DIR.glob("*.csv"))
    if not csvs:
        print(f"请在 输入/ 放入 待发邮件.csv")
        print(f"  格式：邮箱,主题,正文  或  email,subject,body")
        return 1
    path = csvs[0]
    print(f"📂 读取: {path.name}")
    init_db()
    conn = get_conn()
    today = date.today().isoformat()
    count = skip_invalid = skip_bounced = 0
    with open(path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames or []
        EMAIL_ALIASES = ["邮箱", "email", "Email", "EMAIL", "E-mail", "收件人"]
        SUBJ_ALIASES = ["主题", "subject", "Subject", "Subject Line", "邮件主题"]
        BODY_ALIASES = ["正文", "body", "Body", "内容", "content", "邮件正文"]
        NAME_ALIASES = ["联系人", "contact_name", "contact", "称呼", "姓名"]
        COMPANY_ALIASES = ["公司名", "company_name", "company", "公司", "品牌"]
        email_col = next((c for c in EMAIL_ALIASES if c in cols), cols[0] if cols else "邮箱")
        subj_col = next((c for c in SUBJ_ALIASES if c in cols), None)
        body_col = next((c for c in BODY_ALIASES if c in cols), None)
        if not subj_col or not body_col:
            print("  ⚠ 未找到「主题」或「正文」列，可识别的列名见 标准格式说明.md")
        subj_col = subj_col or "主题"
        body_col = body_col or "正文"
        name_col = next((c for c in NAME_ALIASES if c in cols), None)
        company_col = next((c for c in COMPANY_ALIASES if c in cols), None)
        DAY_ALIASES = ["序列日", "sequence_day", "day", "Day"]
        SCHED_ALIASES = ["计划发送日", "scheduled_date", "scheduled", "计划日"]
        day_col = next((c for c in DAY_ALIASES if c in cols), None)
        sched_col = next((c for c in SCHED_ALIASES if c in cols), None)
        for row in reader:
            email = str(row.get(email_col, "")).strip().lower()
            subj = str(row.get(subj_col, "")).strip()
            body = str(row.get(body_col, "")).strip()
            if not email or "@" not in email:
                skip_invalid += 1
                continue
            if not EMAIL_RE.match(email):
                skip_invalid += 1
                continue
            if not subj or not body:
                skip_invalid += 1
                continue
            # 该邮箱已退信/失效：不再导入，保护域名信誉
            bounced = conn.execute(
                "SELECT 1 FROM emails WHERE contact_email=? AND status='bounced' LIMIT 1",
                (email,)
            ).fetchone()
            if bounced:
                skip_bounced += 1
                continue
            # 同邮箱+主题 不去重：允许同一人多次收到相同邮件（按需重复发送）
            brand = email.split("@")[1]
            contact_name = str(row.get(name_col or "", "")).strip() or brand
            company_name = str(row.get(company_col or "", "")).strip() or brand
            seq_day = 1
            sched = today
            if day_col and row.get(day_col):
                try:
                    seq_day = int(str(row.get(day_col, "1")).strip()) or 1
                except ValueError:
                    pass
            if sched_col and row.get(sched_col):
                sched = str(row.get(sched_col, "")).strip() or today
            save_email(conn, brand, email, seq_day, sched, subj, body, "import", "import", contact_name, company_name)
            count += 1
    if skip_invalid:
        print(f"  ⚠ 跳过无效/空行: {skip_invalid} 条")
    if skip_bounced:
        print(f"  ⚠ 跳过已退信地址: {skip_bounced} 条（保护域名信誉）")
    if count == 0:
        print("❌ 导入 0 条，请检查 CSV 列名（邮箱、主题、正文）和编码（UTF-8 带 BOM）")
        return 1
    print(f"✅ 导入 {count} 封草稿。下一步: python review.py 审阅")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
