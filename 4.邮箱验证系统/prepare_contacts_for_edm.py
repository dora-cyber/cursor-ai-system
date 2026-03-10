#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
占位符生成（单邮箱格式）— 可选
=====================================
从 mx_valid_only.xlsx 或联系人 CSV（单邮箱列）生成 目标联系人_占位符.csv。
若已有 个人+公司 双邮箱，请用 collect_target_customers.py。

列名兼容：邮箱/email | 称呼/全名/客户名/联系人 | 识别品牌/公司名称 | 公司名/company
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
    print("请先安装: pip install dnspython")
    exit(1)

EMAIL_RE = re.compile(r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$')
EMAIL_COLS = ["邮箱", "email", "Email", "EMAIL"]
NAME_COLS = ["称呼", "全名", "客户名", "联系人", "contact_name", "name", "Name"]
BRAND_COLS = ["识别品牌", "品牌", "brand", "Brand", "公司名称"]
COMPANY_COLS = ["公司名称", "公司名", "公司", "company", "Company"]
COUNTRY_COLS = ["国家", "country", "Country"]


def first_match(row, cols, default=""):
    for c in cols:
        if c in row.index:
            v = row.get(c, "")
            if pd.notna(v) and str(v).strip():
                return str(v).strip()
    return default


def load_history(script_dir, args):
    """加载 客户→已使用邮箱 映射。--history CSV 或 --history-from-db"""
    result = {}
    if args.history_from_db:
        db_path = Path(args.history_from_db)
        if not db_path.is_absolute():
            db_path = (script_dir.parent / args.history_from_db).resolve()
        if db_path.exists():
            try:
                import sqlite3
                conn = sqlite3.connect(str(db_path))
                for brand, email in conn.execute("SELECT brand_name, contact_email FROM emails WHERE contact_email IS NOT NULL AND contact_email != ''").fetchall():
                    if brand and email:
                        result[str(brand).strip().lower()] = str(email).strip().lower()
                conn.close()
                print(f"   已加载历史邮箱(DB): {len(result)} 条")
            except Exception as e:
                print(f"   ⚠ 读取 DB 失败: {e}")
    if args.history:
        p = Path(args.history)
        if not p.is_absolute():
            p = (script_dir.parent / args.history).resolve()
        if p.exists():
            try:
                h = pd.read_csv(p, encoding="utf-8-sig", on_bad_lines="skip").fillna("")
                bc = next((c for c in ["品牌", "识别品牌", "brand_name", "公司名"] if c in h.columns), None)
                ec = next((c for c in ["邮箱", "email"] if c in h.columns), h.columns[0] if len(h.columns) else None)
                if bc and ec:
                    for _, r in h.iterrows():
                        k = str(r.get(bc, "")).strip().lower()
                        e = str(r.get(ec, "")).strip().lower()
                        if k and e and "@" in e:
                            result[k] = e
                    print(f"   已加载历史邮箱(CSV): {len(result)} 条")
            except Exception as e:
                print(f"   ⚠ 读取历史 CSV 失败: {e}")
    return result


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


def main():
    parser = argparse.ArgumentParser(
        description="MX 验证联系人 → 输出目标占位符数据（供 unibeauty_v2 使用）"
    )
    SCRIPT_DIR = Path(__file__).resolve().parent
    INPUT_DIR = SCRIPT_DIR / "输入"
    OUTPUT_DIR = SCRIPT_DIR / "输出"

    parser.add_argument("input", nargs="?", default=None,
                        help="输入 CSV/Excel；不指定则取 输出/mx_valid_only.xlsx")
    parser.add_argument("-o", "--output", default=None,
                        help="输出占位符 CSV（默认: 输出/目标联系人_占位符.csv）")
    parser.add_argument("--no-verify", action="store_true",
                        help="跳过 MX 验证（输入已是 mx_valid_only 等验证通过结果）")
    parser.add_argument("--include-personal", action="store_true",
                        help="个人邮箱也纳入（默认跳过）")
    parser.add_argument("--brands-out", default=None,
                        help="额外输出 unibeauty_v2 brands 可导入的 JSON 路径")
    parser.add_argument("--route", default="magnetic",
                        help="unibeauty_v2 默认路由：magnetic(软磁吸)/strip/cluster 等")
    parser.add_argument("--history", default=None,
                        help="已联系客户邮箱表 CSV，优先沿用历史邮箱不改变")
    parser.add_argument("--history-from-db", default=None,
                        help="outreach.db 路径，从 DB 导出已使用邮箱作为历史")
    args = parser.parse_args()

    if args.input:
        path = Path(args.input)
        if not path.is_absolute():
            path = (SCRIPT_DIR / path).resolve()
    else:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        mx_valid = OUTPUT_DIR / "mx_valid_only.xlsx"
        if mx_valid.exists():
            path = mx_valid
        else:
            INPUT_DIR.mkdir(parents=True, exist_ok=True)
            files = list(INPUT_DIR.glob("*.csv")) + list(INPUT_DIR.glob("*.xlsx"))
            if not files:
                print(f"❌ 请先运行 mx_verify.py 生成 mx_valid_only.xlsx，或指定输入文件")
                return 1
            path = files[0]

    if not path.exists():
        print(f"❌ 找不到文件: {path}")
        return 1

    out_path = Path(args.output) if args.output else OUTPUT_DIR / "目标联系人_占位符.csv"
    if not out_path.is_absolute():
        out_path = (SCRIPT_DIR / out_path).resolve()

    PERSONAL = {
        'gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com',
        'icloud.com', 'qq.com', '163.com', '126.com', 'sina.com',
        'foxmail.com', 'live.com', 'msn.com', 'me.com'
    }

    history = load_history(SCRIPT_DIR, args)
    print(f"📂 读取: {path}")
    if str(path).lower().endswith(".xlsx"):
        df = pd.read_excel(path, engine="openpyxl").fillna("")
    else:
        df = pd.read_csv(path, encoding="utf-8-sig", on_bad_lines="skip").fillna("")

    email_col = next((c for c in EMAIL_COLS if c in df.columns), None)
    if not email_col:
        email_col = df.columns[0]
    print(f"   邮箱列: {email_col}")

    # 若 --no-verify：已验证结果，直接取有效行（有 最终结论=valid 则筛选，否则全取）
    if args.no_verify and "最终结论" in df.columns:
        df = df[df["最终结论"].astype(str).str.strip().str.lower() == "valid"]

    rows = []
    cache = {}
    seen = set()
    for i, r in df.iterrows():
        email = str(r.get(email_col, "")).strip().lower()
        if not email or "@" not in email:
            continue
        brand_key = (first_match(r, BRAND_COLS, "") or first_match(r, COMPANY_COLS, "")).strip().lower()
        # 已联系客户规则：若该客户之前用过某邮箱，沿用不改变
        if brand_key and brand_key in history:
            email = history[brand_key]
        if email in seen:
            continue
        seen.add(email)

        domain = email.split("@")[1]
        if not args.include_personal and domain in PERSONAL:
            continue

        if not EMAIL_RE.match(email):
            continue

        if not args.no_verify:
            status, _ = check_mx(domain, cache)
            if status != "valid":
                continue
            time.sleep(0.3)

        # 联系人：有列用列；无则从邮箱前缀提取（john.doe@x.com → John）
        contact_raw = first_match(r, NAME_COLS, "")
        if contact_raw:
            contact = contact_raw
        else:
            local = email.split("@")[0]
            first_part = local.replace(".", "-").split("-")[0]
            contact = first_part.capitalize() if first_part else "there"
        # 公司名=品牌：同一概念
        brand = first_match(r, BRAND_COLS, first_match(r, COMPANY_COLS, ""))
        company = first_match(r, COMPANY_COLS, brand)
        country = first_match(r, COUNTRY_COLS, "AU")

        rows.append({
            "邮箱": email,
            "联系人": contact or "there",
            "品牌": brand or company or "your company",
            "公司名": company or brand or "your company",
            "国家": "NZ" if "nz" in str(country).lower() or "zealand" in str(country).lower() else "AU",
        })

    out_df = pd.DataFrame(rows)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(out_path, index=False, encoding="utf-8-sig")
    print(f"\n✅ 目标联系人占位符: {out_path}  共 {len(out_df)} 条")

    if args.brands_out:
        import json
        brands = []
        for _, r in out_df.iterrows():
            brands.append({
                "brand_name": r["品牌"],
                "country": r["国家"],
                "route": args.route,
                "contacts": [r["邮箱"]],
                "contact_name": r["联系人"],
                "company_name": r["公司名"],
                "note": f"联系人: {r['联系人']} | {r['公司名']}",
            })
        out_b = Path(args.brands_out)
        out_b.write_text(json.dumps(brands, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"✅ brands 可导入 JSON: {out_b}")

    return 0


if __name__ == "__main__":
    exit(main())
