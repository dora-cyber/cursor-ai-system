#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
邮箱 MX 验证：对发件名单中的每个邮箱检查 MX 记录是否存在，输出带「是否有效」列的表，并可导出仅有效邮箱名单。

用法：
  python validate_email_mx.py leads.csv
  python validate_email_mx.py leads.csv -o leads_with_mx.csv --valid-only mx_valid_only.csv

依赖：pip install dnspython（或系统有 dig/nslookup 也可用 socket+getaddrinfo 做简单检查，本脚本用 dns.resolver 查 MX）。
"""

import argparse
import csv
import re
from pathlib import Path

EMAIL_KEYS = ["邮箱", "email", "Email", "EMAIL", "目标客户", "目标邮箱"]


def check_mx(domain: str) -> bool:
    """检查域名是否有 MX 记录；无则视为无效。"""
    if not domain or "@" not in domain:
        return False
    domain = domain.strip().split("@")[-1].lower()
    if not domain or "." not in domain:
        return False
    try:
        import dns.resolver
        dns.resolver.resolve(domain, "MX")
        return True
    except Exception:
        return False


def main():
    parser = argparse.ArgumentParser(
        description="对发件名单中的邮箱做 MX 验证，输出带 mx_valid 列的表；可选导出仅有效名单。"
    )
    parser.add_argument("input", type=str, help="发件名单 CSV")
    parser.add_argument("-o", "--output", type=str, default=None, help="输出路径（原表 + mx_valid 列），默认：原文件名_mx.csv")
    parser.add_argument("--valid-only", type=str, default=None, help="仅保留 MX 有效的行导出到此文件（可选）")
    parser.add_argument("--no-dns", action="store_true", help="不安装 dnspython 时用简单格式检查（只验格式不查 MX）")
    args = parser.parse_args()

    inp = Path(args.input)
    if not inp.exists():
        print(f"文件不存在: {inp}")
        return 1

    try:
        import dns.resolver
    except ImportError:
        if not args.no_dns:
            print("请安装: pip install dnspython")
            print("或加 --no-dns 仅做格式检查（不查 MX）。")
            return 1
        dns = None

    with open(inp, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    if not fieldnames:
        print("CSV 无列名。")
        return 1

    email_col = next((c for c in EMAIL_KEYS if c in fieldnames), fieldnames[0])
    new_fieldnames = fieldnames + ["mx_valid"]
    results = []
    valid_rows = []
    n = len(rows)
    for i, r in enumerate(rows):
        email = (r.get(email_col) or "").strip()
        if not email or "@" not in email:
            r["mx_valid"] = "no_email"
            results.append(r)
            continue
        if args.no_dns:
            ok = bool(re.match(r"^[^@]+@[^@]+\.[^@]+$", email))
            r["mx_valid"] = "yes" if ok else "invalid_format"
        else:
            ok = check_mx(email)
            r["mx_valid"] = "yes" if ok else "no_mx"
        results.append(r)
        if r["mx_valid"] == "yes":
            valid_rows.append(r)
        if (i + 1) % 50 == 0 or i == n - 1:
            print(f"  已检查 {i + 1}/{n}")

    out_path = args.output
    if not out_path:
        out_path = inp.parent / (inp.stem + "_mx.csv")
    else:
        out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=new_fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(results)
    print(f"已写入（含 mx_valid 列）: {out_path}，有效 {len(valid_rows)} / {len(results)}")

    if args.valid_only and valid_rows:
        valid_path = Path(args.valid_only)
        valid_path.parent.mkdir(parents=True, exist_ok=True)
        with open(valid_path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            w.writeheader()
            w.writerows(valid_rows)
        print(f"仅有效邮箱名单: {len(valid_rows)} 行 -> {valid_path}")

    return 0


if __name__ == "__main__":
    exit(main())
