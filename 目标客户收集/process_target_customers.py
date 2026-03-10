#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
目标客户处理 — 域名验证 + 优先邮箱选择 + 输出占位符
===============================================================================
功能：
  1. 读取目标客户收集表（含个人邮箱、公司邮箱双列）
  2. 公司邮箱优先，个人邮箱作为备选
  3. 对两个邮箱分别做域名 MX 有效性验证
  4. 自动选择：公司有效→用公司；公司无效→个人有效→用个人；都无效→跳过
  5. 输出到 1_邮件检测/输出/目标联系人_占位符.csv（供下午群发、合并待发使用）

列名兼容：
  邮箱列：公司邮箱、company_email、个人邮箱、personal_email
  联系人：联系人、称呼、contact_name
  公司：公司名、公司名称、company
  品牌：品牌、识别品牌、brand
  国家：国家、country

用法：
  cd 目标客户收集
  python process_target_customers.py 目标客户收集_标准格式.csv
  python process_target_customers.py 你的客户表.csv -o ../1_邮件检测/输出/目标联系人_占位符.csv
"""

import re
import time
import argparse
import pandas as pd
from pathlib import Path

try:
    import dns.resolver
    import dns.exception
except ImportError:
    print("请先安装: pip install dnspython pandas openpyxl")
    exit(1)

EMAIL_RE = re.compile(r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$')
COMPANY_EMAIL_COLS = ["公司邮箱", "company_email", "工作邮箱", "business_email"]
PERSONAL_EMAIL_COLS = ["个人邮箱", "personal_email", "备用邮箱", "备用email"]
NAME_COLS = ["联系人", "称呼", "contact_name", "客户名", "全名"]
BRAND_COLS = ["品牌", "识别品牌", "brand"]
COMPANY_COLS = ["公司名", "公司名称", "公司", "company"]
COUNTRY_COLS = ["国家", "country"]

PERSONAL_DOMAINS = {
    'gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com',
    'icloud.com', 'qq.com', '163.com', '126.com', 'sina.com',
    'foxmail.com', 'live.com', 'msn.com', 'me.com', 'ymail.com',
}
DISPOSABLE_DOMAINS = {
    'tempmail.com', 'guerrillamail.com', '10minutemail.com', 'mailinator.com',
    'throwaway.email', 'temp-mail.org', 'fakeinbox.com',
}

BASE = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = BASE / "1_邮件检测" / "输出" / "目标联系人_占位符.csv"


def first_match(row, cols, default=""):
    for c in cols:
        if c in row.index:
            v = row.get(c, "")
            if pd.notna(v) and str(v).strip():
                return str(v).strip()
    return default


def check_mx(domain: str, cache: dict, delay=0.3, timeout=5) -> tuple:
    if domain in cache:
        return cache[domain]
    try:
        r = dns.resolver.Resolver()
        r.lifetime = timeout
        ans = r.resolve(domain, 'MX')
        recs = sorted([str(x.exchange).rstrip('.') for x in ans])
        cache[domain] = ('valid', ', '.join(recs[:2]))
    except dns.resolver.NXDOMAIN:
        cache[domain] = ('nxdomain', '')
    except dns.resolver.NoAnswer:
        cache[domain] = ('no_mx', '')
    except dns.exception.Timeout:
        cache[domain] = ('timeout', '')
    except Exception as e:
        cache[domain] = ('error', str(e)[:50])
    return cache[domain]


def is_valid_email(email: str) -> bool:
    if not email or "@" not in email:
        return False
    return bool(EMAIL_RE.match(email.strip()))


def main():
    parser = argparse.ArgumentParser(
        description="目标客户收集表 → 域名验证 → 优先邮箱选择 → 输出占位符 CSV"
    )
    parser.add_argument("input", nargs="?", default="目标客户收集_标准格式.csv",
                        help="输入 CSV/Excel（含个人邮箱、公司邮箱列）")
    parser.add_argument("-o", "--output", default=None,
                        help=f"输出路径（默认: 1_邮件检测/输出/目标联系人_占位符.csv）")
    parser.add_argument("--include-personal", action="store_true", default=True,
                        help="公司无效时允许个人邮箱作为备选（默认开启）")
    parser.add_argument("--skip-personal", action="store_true",
                        help="仅使用公司邮箱，gmail 等个人邮箱不参与备选")
    parser.add_argument("--no-verify", action="store_true",
                        help="跳过 MX 验证（快速测试用，不推荐生产环境）")
    args = parser.parse_args()

    path = Path(args.input)
    if not path.is_absolute():
        path = (Path(__file__).resolve().parent / path).resolve()
    if not path.exists():
        print(f"❌ 找不到文件: {path}")
        return 1

    out_path = Path(args.output) if args.output else DEFAULT_OUTPUT
    if not out_path.is_absolute():
        out_path = (Path(__file__).resolve().parent / out_path).resolve()

    print(f"📂 读取: {path.name}")
    if str(path).lower().endswith(".xlsx"):
        df = pd.read_excel(path, engine="openpyxl").fillna("")
    else:
        df = pd.read_csv(path, encoding="utf-8-sig", on_bad_lines="skip").fillna("")

    company_email_col = next((c for c in COMPANY_EMAIL_COLS if c in df.columns), None)
    personal_email_col = next((c for c in PERSONAL_EMAIL_COLS if c in df.columns), None)

    if not company_email_col and not personal_email_col:
        # 兼容单列「邮箱」格式
        email_col = next((c for c in ["邮箱", "email", "Email"] if c in df.columns), df.columns[0])
        company_email_col = email_col
        personal_email_col = None
        print("   检测到单邮箱列格式，将作为唯一邮箱验证")

    rows = []
    cache = {}
    seen_emails = set()
    total = len(df)
    valid_count = skip_count = 0

    for i, r in df.iterrows():
        company_email = str(r.get(company_email_col or "", "")).strip().lower() if company_email_col else ""
        personal_email = str(r.get(personal_email_col or "", "")).strip().lower() if personal_email_col else ""

        # 优先顺序：公司邮箱 > 个人邮箱
        candidates = []
        if company_email and is_valid_email(company_email):
            candidates.append(("公司", company_email))
        if personal_email and is_valid_email(personal_email) and personal_email != company_email:
            candidates.append(("个人", personal_email))

        if not candidates:
            skip_count += 1
            continue

        chosen = None
        chosen_source = ""
        for source, email in candidates:
            domain = email.split("@")[1].lower()
            if domain in DISPOSABLE_DOMAINS:
                continue
            if source == "个人" and domain in PERSONAL_DOMAINS and args.skip_personal:
                continue  # --skip-personal 时跳过 gmail 等个人域名
            if args.no_verify:
                chosen = email
                chosen_source = source
                break
            status, _ = check_mx(domain, cache)
            if status == "valid":
                chosen = email
                chosen_source = source
                break
            time.sleep(0.3)

        if not chosen:
            skip_count += 1
            continue

        if chosen in seen_emails:
            skip_count += 1
            continue
        seen_emails.add(chosen)

        contact = first_match(r, NAME_COLS, chosen.split("@")[0])
        brand = first_match(r, BRAND_COLS, first_match(r, COMPANY_COLS, "your company"))
        company = first_match(r, COMPANY_COLS, brand or "your company")
        country = first_match(r, COUNTRY_COLS, "AU")
        country = "NZ" if country and ("nz" in str(country).lower() or "zealand" in str(country).lower()) else "AU"

        rows.append({
            "邮箱": chosen,
            "联系人": contact or "there",
            "品牌": brand or company or "your company",
            "公司名": company or brand or "your company",
            "国家": country,
            "选用来源": chosen_source,
        })
        valid_count += 1

        if (i + 1) % 20 == 0 or (i + 1) == total:
            print(f"  [{i+1}/{total}] 有效={valid_count} 跳过={skip_count}")

    if not rows:
        print("❌ 无有效联系人，请检查邮箱格式或使用 --include-personal 允许个人邮箱备选")
        return 1

    out_df = pd.DataFrame(rows)
    # 合并待发.py 需要：邮箱、联系人、公司名（品牌可选）
    out_df = out_df[["邮箱", "联系人", "品牌", "公司名", "国家"]]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(out_path, index=False, encoding="utf-8-sig")

    print(f"\n✅ 已输出: {out_path}  共 {len(out_df)} 条")
    print("   下一步: python 合并待发.py  或  cd 3_邮件群发 && python import_emails.py")
    return 0


if __name__ == "__main__":
    exit(main())
