#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
1. 邮箱验证 — MX 域名验证
=========================
对联系人列表中的邮箱进行 MX 记录验证，排除无效、个人、临时邮箱。

输入：输入/ 下的 CSV 或 Excel（第一个文件），需含「邮箱」列
输出：输出/mx_verify_result.xlsx、输出/mx_valid_only.xlsx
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
PERSONAL_DOMAINS = {
    'gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com',
    'icloud.com', 'qq.com', '163.com', '126.com', 'sina.com',
    'foxmail.com', 'live.com', 'msn.com', 'me.com', 'ymail.com',
}
DISPOSABLE_DOMAINS = {
    'tempmail.com', 'guerrillamail.com', '10minutemail.com', 'mailinator.com',
    'throwaway.email', 'temp-mail.org', 'fakeinbox.com',
}
DELAY, TIMEOUT = 0.3, 5
_cache = {}


def check_mx(domain: str) -> tuple:
    """返回 (mx_status, mx_records)，mx_status: valid | no_mx | nxdomain | timeout | error"""
    if domain in _cache:
        return _cache[domain]
    try:
        r = dns.resolver.Resolver()
        r.lifetime = TIMEOUT
        ans = r.resolve(domain, 'MX')
        recs = sorted([str(x.exchange).rstrip('.') for x in ans])
        _cache[domain] = ('valid', ', '.join(recs[:2]))
    except dns.resolver.NXDOMAIN:
        _cache[domain] = ('nxdomain', '')
    except dns.resolver.NoAnswer:
        _cache[domain] = ('no_mx', '')
    except dns.exception.Timeout:
        _cache[domain] = ('timeout', '')
    except Exception as e:
        _cache[domain] = ('error', str(e)[:50])
    return _cache[domain]


def main():
    parser = argparse.ArgumentParser(description="MX 邮箱验证 — 输出 mx_verify_result.xlsx、mx_valid_only.xlsx")
    parser.add_argument("input", nargs="?", default=None, help="输入 CSV/Excel；不指定则取 输入/ 下第一个文件")
    parser.add_argument("-o", "--output-dir", default=None, help="输出目录（默认: 输出/）")
    args = parser.parse_args()

    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if args.input:
        path = Path(args.input)
        if not path.is_absolute():
            path = (SCRIPT_DIR / path).resolve()
    else:
        files = list(INPUT_DIR.glob("*.csv")) + list(INPUT_DIR.glob("*.xlsx"))
        if not files:
            print(f"❌ 请在 输入/ 放入联系人 CSV 或 Excel")
            print(f"   路径: {INPUT_DIR}")
            return 1
        path = files[0]

    if not path.exists():
        print(f"❌ 找不到: {path}")
        return 1

    out_dir = Path(args.output_dir) if args.output_dir else OUTPUT_DIR
    if not out_dir.is_absolute():
        out_dir = (SCRIPT_DIR / out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"📂 读取: {path.name}")
    if str(path).lower().endswith(".xlsx"):
        df = pd.read_excel(path, engine="openpyxl").fillna("")
    else:
        df = pd.read_csv(path, encoding="utf-8-sig", on_bad_lines="skip").fillna("")

    EMAIL_ALIASES = ["邮箱", "email", "Email", "E-mail", "邮箱地址"]
    email_col = next((c for c in EMAIL_ALIASES if c in df.columns), df.columns[0] if len(df.columns) else "邮箱")
    print(f"   邮箱列: {email_col}")

    df['格式状态'] = ''
    df['MX状态'] = ''
    df['MX服务器'] = ''
    df['最终结论'] = ''
    total = len(df)
    valid_count = invalid_count = skip_count = 0

    for i, row in df.iterrows():
        email = str(row.get(email_col, '')).strip().lower()
        if not EMAIL_RE.match(email):
            df.at[i, '格式状态'] = 'format_invalid'
            df.at[i, '最终结论'] = 'invalid'
            invalid_count += 1
            continue

        domain = email.split("@")[1].lower()
        if domain in PERSONAL_DOMAINS:
            df.at[i, '格式状态'] = 'personal'
            df.at[i, '最终结论'] = 'personal'
            skip_count += 1
            continue
        if domain in DISPOSABLE_DOMAINS:
            df.at[i, '格式状态'] = 'disposable'
            df.at[i, '最终结论'] = 'invalid'
            invalid_count += 1
            continue

        df.at[i, '格式状态'] = 'ok'
        mx_status, mx_records = check_mx(domain)
        df.at[i, 'MX状态'] = mx_status
        df.at[i, 'MX服务器'] = mx_records
        df.at[i, '最终结论'] = 'valid' if mx_status == 'valid' else 'invalid'
        if mx_status == 'valid':
            valid_count += 1
        else:
            invalid_count += 1

        if (i + 1) % 50 == 0 or (i + 1) == total:
            print(f"  [{i+1}/{total}] valid={valid_count} invalid={invalid_count} skip={skip_count}")
        time.sleep(DELAY)

    df.to_excel(out_dir / "mx_verify_result.xlsx", index=False)
    valid_df = df[df['最终结论'] == 'valid'].copy()
    valid_df.to_excel(out_dir / "mx_valid_only.xlsx", index=False)

    print(f"\n✅ 输出: {out_dir}")
    print(f"   mx_verify_result.xlsx  |  mx_valid_only.xlsx  ({len(valid_df)} 条有效)")
    return 0


if __name__ == "__main__":
    exit(main())
