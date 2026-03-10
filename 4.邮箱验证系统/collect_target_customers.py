#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
2. 目标客户信息收集 — 域名验证 + 优先邮箱选择
===============================================
功能：
  1. 读取目标客户收集表（含个人邮箱、公司邮箱双列）
  2. 公司邮箱优先，个人邮箱作为备选
  3. 对两个邮箱分别做域名 MX 有效性验证
  4. 自动选择：公司有效→用公司；公司无效→个人有效→用个人；都无效→跳过
  5. **已联系客户规则**：若该客户之前用过某邮箱联系，本脚本优先沿用该邮箱，不改变（用 --history 或 --history-from-db 传入）
  6. 输出 输出/目标联系人_占位符.csv

列名兼容：公司邮箱/company_email | 个人邮箱/personal_email | 联系人/称呼 | 公司名/品牌 | 国家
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

SCRIPT_DIR = Path(__file__).resolve().parent
INPUT_DIR = SCRIPT_DIR / "输入"
OUTPUT_DIR = SCRIPT_DIR / "输出"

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


def first_match(row, cols, default=""):
    for c in cols:
        if c in row.index:
            v = row.get(c, "")
            if pd.notna(v) and str(v).strip():
                return str(v).strip()
    return default


def check_mx(domain: str, cache: dict, timeout=5) -> tuple:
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


def load_history(args) -> dict:
    """
    加载「客户→已使用邮箱」映射。key 为 品牌/公司名 归一化（小写、去空），value 为邮箱。
    来源：--history CSV 或 --history-from-db outreach.db
    """
    result = {}
    if args.history_from_db:
        db_path = Path(args.history_from_db)
        if not db_path.is_absolute():
            db_path = (SCRIPT_DIR.parent / db_path).resolve()  # 相对项目根目录
        if db_path.exists():
            try:
                import sqlite3
                conn = sqlite3.connect(str(db_path))
                rows = conn.execute(
                    "SELECT brand_name, contact_email FROM emails WHERE contact_email IS NOT NULL AND contact_email != ''"
                ).fetchall()
                conn.close()
                for brand, email in rows:
                    if brand and email:
                        key = str(brand).strip().lower()
                        result[key] = str(email).strip().lower()
                print(f"   已加载历史邮箱: {db_path.name} 共 {len(result)} 条")
            except Exception as e:
                print(f"   ⚠ 读取 DB 失败: {e}")
    if args.history:
        hist_path = Path(args.history)
        if not hist_path.is_absolute():
            hist_path = (SCRIPT_DIR.parent / hist_path).resolve()  # 相对项目根
        if hist_path.exists():
            try:
                hdf = pd.read_csv(hist_path, encoding="utf-8-sig", on_bad_lines="skip").fillna("")
                brand_col = next((c for c in ["品牌", "识别品牌", "brand_name", "公司名", "公司"] if c in hdf.columns), None)
                email_col = next((c for c in ["邮箱", "email", "Email"] if c in hdf.columns), hdf.columns[0] if len(hdf.columns) else None)
                if brand_col and email_col:
                    for _, r in hdf.iterrows():
                        k = str(r.get(brand_col, "")).strip().lower()
                        e = str(r.get(email_col, "")).strip().lower()
                        if k and e and "@" in e:
                            result[k] = e
                    print(f"   已加载历史邮箱: {hist_path.name} 共 {len(result)} 条")
            except Exception as e:
                print(f"   ⚠ 读取历史 CSV 失败: {e}")
    return result


def main():
    parser = argparse.ArgumentParser(
        description="目标客户收集表 → 域名验证 → 优先邮箱选择 → 输出占位符 CSV"
    )
    parser.add_argument("input", nargs="?", default=None,
                        help="输入 CSV/Excel；不指定则在 输入/ 中查找")
    parser.add_argument("-o", "--output", default=None,
                        help="输出路径（默认: 输出/目标联系人_占位符.csv）")
    parser.add_argument("--skip-personal", action="store_true",
                        help="仅使用公司邮箱，gmail 等个人邮箱不参与备选")
    parser.add_argument("--no-verify", action="store_true",
                        help="跳过 MX 验证（快速测试用）")
    parser.add_argument("--history", default=None,
                        help="已联系客户邮箱表 CSV（列：品牌/公司名 + 邮箱），优先沿用历史邮箱不改变")
    parser.add_argument("--history-from-db", default=None,
                        help="outreach.db 路径，从 DB 导出已使用邮箱作为历史（3_邮件群发 或 unibeauty_v2 的 outreach.db）")
    args = parser.parse_args()

    if args.input:
        path = Path(args.input)
        if not path.is_absolute():
            path = (SCRIPT_DIR / path).resolve()
    else:
        INPUT_DIR.mkdir(parents=True, exist_ok=True)
        candidates = list(INPUT_DIR.glob("目标客户收集*.csv")) + list(INPUT_DIR.glob("*.csv"))
        path = candidates[0] if candidates else SCRIPT_DIR / "目标客户收集_标准格式.csv"

    if not path.exists():
        print(f"❌ 找不到文件: {path}")
        print("   请将客户表放入 输入/ 或指定路径")
        return 1

    out_path = Path(args.output) if args.output else OUTPUT_DIR / "目标联系人_占位符.csv"
    if not out_path.is_absolute():
        out_path = (SCRIPT_DIR / out_path).resolve()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    history = load_history(args)

    print(f"📂 读取: {path.name}")
    if str(path).lower().endswith(".xlsx"):
        df = pd.read_excel(path, engine="openpyxl").fillna("")
    else:
        df = pd.read_csv(path, encoding="utf-8-sig", on_bad_lines="skip").fillna("")

    company_email_col = next((c for c in COMPANY_EMAIL_COLS if c in df.columns), None)
    personal_email_col = next((c for c in PERSONAL_EMAIL_COLS if c in df.columns), None)

    if not company_email_col and not personal_email_col:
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

        candidates = []
        if company_email and is_valid_email(company_email):
            candidates.append(("公司", company_email))
        if personal_email and is_valid_email(personal_email) and personal_email != company_email:
            candidates.append(("个人", personal_email))

        if not candidates:
            skip_count += 1
            continue

        candidate_emails = {e for _, e in candidates}
        brand_key = (first_match(r, BRAND_COLS, "") or first_match(r, COMPANY_COLS, "")).strip().lower()

        # 已联系客户规则：若该客户之前用过某邮箱，优先沿用，不改变
        chosen = None
        chosen_source = ""
        if brand_key and history and brand_key in history:
            prev_email = history[brand_key]
            if prev_email in candidate_emails:
                chosen = prev_email
                chosen_source = "历史"

        if not chosen:
            for source, email in candidates:
                domain = email.split("@")[1].lower()
                if domain in DISPOSABLE_DOMAINS:
                    continue
                if source == "个人" and domain in PERSONAL_DOMAINS and args.skip_personal:
                    continue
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

        if not chosen or chosen in seen_emails:
            skip_count += 1
            continue
        seen_emails.add(chosen)

        # 联系人：有列用列；无则从邮箱前缀提取（如 john.doe@x.com → John）
        contact_raw = first_match(r, NAME_COLS, "")
        if contact_raw:
            contact = contact_raw
        else:
            local = chosen.split("@")[0]
            # 取第一段（. 或 - 分隔），首字母大写
            first_part = local.replace(".", "-").split("-")[0]
            contact = first_part.capitalize() if first_part else "there"
        # 公司名=品牌：同一概念，互作备选
        brand = first_match(r, BRAND_COLS, first_match(r, COMPANY_COLS, ""))
        company = first_match(r, COMPANY_COLS, brand)
        country = first_match(r, COUNTRY_COLS, "AU")
        country = "NZ" if country and ("nz" in str(country).lower() or "zealand" in str(country).lower()) else "AU"

        rows.append({
            "邮箱": chosen,
            "联系人": contact or "there",
            "品牌": brand or company or "your company",
            "公司名": company or brand or "your company",  # 公司名=品牌 等同
            "国家": country,
        })
        valid_count += 1

        if (i + 1) % 20 == 0 or (i + 1) == total:
            print(f"  [{i+1}/{total}] 有效={valid_count} 跳过={skip_count}")

    if not rows:
        print("❌ 无有效联系人，请检查邮箱格式或使用 --skip-personal 关闭以允许个人邮箱备选")
        return 1

    out_df = pd.DataFrame(rows)
    out_df.to_csv(out_path, index=False, encoding="utf-8-sig")

    print(f"\n✅ 已输出: {out_path}  共 {len(out_df)} 条")
    print("   下一步: python 合并待发.py（项目根目录）")
    return 0


if __name__ == "__main__":
    exit(main())
