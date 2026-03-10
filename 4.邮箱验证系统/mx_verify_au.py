#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
澳洲目标客户 + 环球搜导出 — 邮箱 MX 有效性验证
输入：澳洲目标客户 生成.xlsx、环球搜导出_25729825_20260309121112.xlsx
输出：澳洲客户_邮箱验证结果.xlsx、澳洲客户_MX有效邮箱.xlsx
"""

import re
import time
import pandas as pd
from pathlib import Path

try:
    import dns.resolver
    import dns.exception
except ImportError:
    print("请先安装 dnspython：pip install dnspython")
    exit(1)

# ─────────────────────────────────────────
# 配置
# ─────────────────────────────────────────
INPUT_FILES = [
    "/Users/dora/Downloads/澳洲目标客户 生成.xlsx",
    "/Users/dora/Downloads/环球搜导出_25729825_20260309121112.xlsx",
]
OUTPUT_DIR = "/Users/dora/Desktop/假睫毛客户汇总"
OUTPUT_FULL = "澳洲客户_邮箱验证结果.xlsx"
OUTPUT_VALID = "澳洲客户_MX有效邮箱.xlsx"
DELAY = 0.3
TIMEOUT = 5

EMAIL_COL = "邮件地址"
EMAIL_RE = re.compile(r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$')

_cache = {}

def check_mx(domain: str) -> tuple:
    if domain in _cache:
        return _cache[domain]
    try:
        resolver = dns.resolver.Resolver()
        resolver.lifetime = TIMEOUT
        answers = resolver.resolve(domain, 'MX')
        records = sorted([str(r.exchange).rstrip('.') for r in answers])
        result = ('valid', ', '.join(records[:2]))
    except dns.resolver.NXDOMAIN:
        result = ('nxdomain', '')
    except dns.resolver.NoAnswer:
        result = ('no_mx', '')
    except dns.exception.Timeout:
        result = ('timeout', '')
    except Exception as e:
        result = ('error', str(e)[:50])
    _cache[domain] = result
    return result

def main():
    # 合并两个文件的邮箱
    all_rows = []
    seen_emails = set()
    for fp in INPUT_FILES:
        p = Path(fp)
        if not p.exists():
            print(f"⚠️ 跳过（文件不存在）：{fp}")
            continue
        df = pd.read_excel(fp, engine='openpyxl').fillna('')
        for _, row in df.iterrows():
            email = str(row.get(EMAIL_COL, '')).strip().lower()
            if not email or '@' not in email or email in seen_emails:
                continue
            seen_emails.add(email)
            all_rows.append({
                '来源': p.stem[:20],
                '邮箱': email,
                '网址': row.get('网址', ''),
            })

    df = pd.DataFrame(all_rows)
    total = len(df)
    print(f"📂 合并去重后共 {total} 条邮箱\n")

    df['格式状态'] = ''
    df['MX状态'] = ''
    df['MX服务器'] = ''
    df['最终结论'] = ''

    valid_count = invalid_count = 0

    for i, row in df.iterrows():
        email = row['邮箱']

        if not EMAIL_RE.match(email):
            df.at[i, '格式状态'] = 'format_invalid'
            df.at[i, '最终结论'] = 'invalid'
            invalid_count += 1
            continue

        domain = email.split('@')[1]
        df.at[i, '格式状态'] = 'ok'

        mx_status, mx_records = check_mx(domain)
        df.at[i, 'MX状态'] = mx_status
        df.at[i, 'MX服务器'] = mx_records

        if mx_status == 'valid':
            df.at[i, '最终结论'] = 'valid'
            valid_count += 1
        else:
            df.at[i, '最终结论'] = 'invalid'
            invalid_count += 1

        if (i + 1) % 50 == 0 or (i + 1) == total:
            print(f"  [{i+1:4d}/{total}] ✅ valid={valid_count}  ❌ invalid={invalid_count}")
        time.sleep(DELAY)

    print(f"\n{'─'*50}")
    print(f"✅ valid（有MX记录，可发信）：{valid_count}")
    print(f"❌ invalid（无MX或格式错误）：{invalid_count}")
    print(f"{'─'*50}")

    Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
    full_path = Path(OUTPUT_DIR) / OUTPUT_FULL
    valid_path = Path(OUTPUT_DIR) / OUTPUT_VALID

    df.to_excel(full_path, index=False)
    print(f"\n💾 完整结果：{full_path}")

    valid_df = df[df['最终结论'] == 'valid'].copy()
    valid_df.to_excel(valid_path, index=False)
    print(f"💾 仅 valid：{valid_path}  共 {len(valid_df)} 条")
    print("\n✅ 完成！")

if __name__ == '__main__':
    main()
