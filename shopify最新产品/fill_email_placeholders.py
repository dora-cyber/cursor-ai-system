#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
读 send_list.csv，将每行的 主题、邮件正文 中的 {{company_name}}、{{contact_name}}、{{contact_role}} 替换为该行实际值，
输出 send_list_filled.csv，可直接用于群发（每行一封，无需再替换）。
"""

import csv
import sys
from pathlib import Path


def fill(s: str, company_name: str, contact_name: str, contact_role: str = "") -> str:
    if not s:
        return s
    s = s.replace("{{company_name}}", company_name or "")
    s = s.replace("{{contact_name}}", contact_name if contact_name else "there")
    s = s.replace("{{contact_role}}", contact_role if contact_role else "decision maker")
    return s


def main():
    input_path = Path(sys.argv[1] if len(sys.argv) > 1 else "send_list.csv")
    output_path = input_path.parent / "send_list_filled.csv"

    if not input_path.exists():
        print(f"文件不存在: {input_path}")
        sys.exit(1)

    rows = []
    with open(input_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        for row in reader:
            company = row.get("公司名") or ""
            contact = row.get("联系人") or ""
            role = row.get("职位") or ""
            row["主题_已替换"] = fill(row.get("主题") or "", company, contact, role)
            row["邮件正文_已替换"] = fill(row.get("邮件正文") or "", company, contact, role)
            rows.append(row)
        if "主题_已替换" not in fieldnames:
            fieldnames.extend(["主题_已替换", "邮件正文_已替换"])

    with open(output_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    print(f"Done. Wrote {len(rows)} rows to {output_path}")
    print("群发时可用：邮箱, 主题_已替换, 邮件正文_已替换")


if __name__ == "__main__":
    main()
