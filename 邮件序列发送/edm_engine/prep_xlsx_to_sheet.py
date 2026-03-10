#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据预处理：读 Excel（如假睫毛客户精筛表），从 D 列及之后拆出 客户名、公司名，
输出符合 Google Sheet 结构的 CSV，便于导入到 Sheet 作为唯一数据源。

用法：
  python prep_xlsx_to_sheet.py /path/to/假睫毛客户精筛表.xlsx
  python prep_xlsx_to_sheet.py /path/to/假睫毛客户精筛表.xlsx --output leads_for_sheet.csv

输出列：邮箱, 客户名, 公司名, 状态, 上次发送时间, 序列阶段, 发件邮箱
"""

import argparse
import re
import csv
from pathlib import Path

try:
    import pandas as pd
except ImportError:
    print("请安装: pip install pandas openpyxl")
    exit(1)


# 可能表示邮箱的列名（优先匹配）
EMAIL_KEYS = ["邮箱", "email", "Email", "联系邮箱", "品牌方邮箱", "联系人邮箱"]
# D 列及之后的非结构化文本中，用正则或分列提取 客户名 / 公司名
# 常见格式： "张三 / 某某公司"、"John, Acme Ltd"、"公司：xxx 联系人：yyy"
def parse_contact_company(text: str) -> tuple:
    """从一段非结构化文本中尽量拆出 (contact_name, company_name)。"""
    if not text or not str(text).strip():
        return "there", "your company"
    text = str(text).strip()
    # 尝试 "姓名/公司" 或 "姓名 - 公司" 或 "公司 姓名"
    m = re.search(r"([^/\-|]+)[/\-|]([^/\-|]+)", text)
    if m:
        a, b = m.group(1).strip(), m.group(2).strip()
        if len(a) < 2 and len(b) > 2:
            return b, a
        if len(b) < 2 and len(a) > 2:
            return a, b
        # 一般前面是姓名，后面是公司
        if any(k in b for k in ["公司", "Ltd", "Inc", "Co", "Corp", "Group"]):
            return a, b
        return b, a
    # 逗号分隔
    parts = [p.strip() for p in re.split(r"[,，]", text) if p.strip()]
    if len(parts) >= 2:
        return parts[0], parts[1]
    if len(parts) == 1:
        return parts[0], "your company"
    return "there", "your company"


def main():
    parser = argparse.ArgumentParser(description="Excel D 列及之后拆分为 客户名/公司名，输出 Sheet 用 CSV")
    parser.add_argument("xlsx", type=str, help="路径：假睫毛客户精筛表.xlsx")
    parser.add_argument("--output", "-o", type=str, default="leads_for_sheet.csv", help="输出 CSV 路径")
    parser.add_argument("--from-col", type=int, default=4, help="从第几列开始取非结构化文本（默认 4 = D 列）")
    args = parser.parse_args()

    path = Path(args.xlsx)
    if not path.exists():
        print(f"文件不存在: {path}")
        exit(1)

    df = pd.read_excel(path, engine="openpyxl", header=0)
    df = df.astype(str).fillna("")
    cols = list(df.columns)
    # 邮箱列
    email_col = None
    for k in EMAIL_KEYS:
        for i, c in enumerate(cols):
            if k in (c or ""):
                email_col = i
                break
        if email_col is not None:
            break
    if email_col is None:
        email_col = 0

    # D 列及之后合并成一段文本
    from_col = args.from_col - 1  # 0-based
    if from_col >= len(cols):
        from_col = max(0, len(cols) - 1)

    rows = []
    for _, r in df.iterrows():
        email = (r.iloc[email_col] or "").strip()
        if not email or "@" not in email:
            continue
        rest = " ".join(str(r.iloc[j]) for j in range(from_col, len(r)) if pd.notna(r.iloc[j]) and str(r.iloc[j]).strip())
        contact, company = parse_contact_company(rest)
        rows.append({
            "邮箱": email,
            "客户名": contact,
            "公司名": company,
            "状态": "Pending",
            "上次发送时间": "",
            "序列阶段": "1",
            "发件邮箱": "",
        })

    out = Path(args.output)
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["邮箱", "客户名", "公司名", "状态", "上次发送时间", "序列阶段", "发件邮箱"])
        w.writeheader()
        w.writerows(rows)

    print(f"已写入 {len(rows)} 行 -> {out}")
    print("请将此 CSV 导入到 Google Sheet，并将 Sheet ID 填入 .env 的 SHEET_ID。")


if __name__ == "__main__":
    main()
