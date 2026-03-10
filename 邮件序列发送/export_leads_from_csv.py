#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从「全部客户」等 CSV 导出发件名单：映射列为 邮箱、客户名、公司名（+ 可选职位、公司网址），
输出 run_sequence / generate_* 可用的标准发件名单 CSV。

支持假睫毛客户汇总的列名：邮箱、称呼/全名→客户名、识别品牌/公司名称→公司名、职位、公司网址、国家等保留到输出（可选）。

用法：
  python export_leads_from_csv.py 全部客户.csv -o leads_本批.csv
  python export_leads_from_csv.py /path/to/全部客户\ -\ Sheet1.csv -o leads_130品牌.csv
  python export_leads_from_csv.py input.csv -o out.csv --email-col 邮箱 --name-col 称呼 --company-col 识别品牌

输出：标准发件名单 CSV（邮箱、客户名、公司名；可选 职位、公司网址、国家），可直接给 run_sequence 使用。
"""

import argparse
import csv
from pathlib import Path


# 列名多种写法（与 run_sequence / 假睫毛客户汇总 一致）
EMAIL_KEYS = ["邮箱", "email", "Email", "EMAIL", "目标客户", "目标邮箱", "联系邮箱"]
NAME_KEYS = ["客户名", "联系人", "称呼", "全名", "name", "Name", "contact_name", "客户名称", "目标名字", "目标姓名"]
COMPANY_KEYS = ["公司名", "公司", "公司名称", "识别品牌", "company", "Company", "公司名称", "目标公司"]
TITLE_KEYS = ["职位", "job_title", "title", "position", "Job Title", "Position"]
URL_KEYS = ["公司网址", "官网", "域名", "url", "website", "domain", "网站"]
COUNTRY_KEYS = ["国家", "country", "Country", "国家/地区"]


def first_match(cols: list, candidates: list):
    for c in candidates:
        if c in cols:
            return c
    return None


def main():
    parser = argparse.ArgumentParser(
        description="从全部客户等 CSV 导出发件名单（邮箱、客户名、公司名），输出 run_sequence 可用 CSV。"
    )
    parser.add_argument("input", type=str, help="原始客户 CSV 路径（如 全部客户 - Sheet1.csv）")
    parser.add_argument("-o", "--output", type=str, default=None, help="输出发件名单 CSV 路径；默认与输入同目录，名为 leads_导出.csv")
    parser.add_argument("--email-col", type=str, default=None, help="指定邮箱列名（不指定则自动识别）")
    parser.add_argument("--name-col", type=str, default=None, help="指定客户名/联系人列名")
    parser.add_argument("--company-col", type=str, default=None, help="指定公司名列名")
    parser.add_argument("--title-col", type=str, default=None, help="指定职位列名（可选）")
    parser.add_argument("--url-col", type=str, default=None, help="指定公司网址列名（可选）")
    parser.add_argument("--country-col", type=str, default=None, help="指定国家列名（可选，会保留到输出）")
    parser.add_argument("--include-extra", action="store_true", help="输出中保留原表其他列（质量分类、来源等）")
    args = parser.parse_args()

    inp = Path(args.input)
    if not inp.exists():
        print(f"文件不存在: {inp}")
        return 1

    # 读 CSV（兼容 UTF-8 BOM）
    with open(inp, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        cols = list(reader.fieldnames) if reader.fieldnames else []

    if not rows:
        print("CSV 无数据行。")
        return 1

    email_col = args.email_col or first_match(cols, EMAIL_KEYS) or (cols[0] if cols else None)
    name_col = args.name_col or first_match(cols, NAME_KEYS)
    company_col = args.company_col or first_match(cols, COMPANY_KEYS)
    title_col = args.title_col or first_match(cols, TITLE_KEYS)
    url_col = args.url_col or first_match(cols, URL_KEYS)
    country_col = args.country_col or first_match(cols, COUNTRY_KEYS)

    if not email_col:
        print("未找到邮箱列，请用 --email-col 指定。支持的列名: " + ", ".join(EMAIL_KEYS))
        return 1

    out_cols = ["邮箱", "客户名", "公司名"]
    if title_col:
        out_cols.append("职位")
    if url_col:
        out_cols.append("公司网址")
    if country_col:
        out_cols.append("国家")
    if args.include_extra:
        extra = [c for c in cols if c not in (email_col, name_col, company_col, title_col, url_col, country_col)]
        out_cols.extend(extra)

    out_rows = []
    for r in rows:
        email = (r.get(email_col) or "").strip()
        if not email or "@" not in email:
            continue
        name = (r.get(name_col) or "").strip() if name_col else ""
        company = (r.get(company_col) or "").strip() if company_col else ""
        if not company and "公司名称" in cols:
            company = (r.get("公司名称") or "").strip()
        if not company and "识别品牌" in cols:
            company = (r.get("识别品牌") or "").strip() or company

        out = {"邮箱": email, "客户名": name or "there", "公司名": company or "your company"}
        if title_col:
            out["职位"] = (r.get(title_col) or "").strip()
        if url_col:
            out["公司网址"] = (r.get(url_col) or "").strip()
        if country_col:
            out["国家"] = (r.get(country_col) or "").strip()
        if args.include_extra:
            for c in extra:
                out[c] = (r.get(c) or "").strip()
        out_rows.append(out)

    out_path = args.output
    if not out_path:
        out_path = inp.parent / "leads_导出.csv"
    else:
        out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=out_cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(out_rows)

    print(f"已导出 {len(out_rows)} 行 -> {out_path}")
    print("可直接作为 run_sequence 的名单文件使用（运行后输入该文件名即可）。")
    return 0


if __name__ == "__main__":
    exit(main())
