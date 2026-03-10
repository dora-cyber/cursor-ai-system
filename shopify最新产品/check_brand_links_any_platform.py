#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
品牌库链接可访问性筛查（不区分平台：Shopify / WooCommerce / 其他均可）

只做一件事：判断每个品牌给的链接能不能打开（是否可访问）。
不检查 products.json、不筛假睫毛品类，所以 Shopify、WooCommerce、普通官网都适用。

输入：Excel/CSV，含「品牌」+「域名」等列（如 最终品牌库_360个品牌_全球完整版.xlsx）
输出：
  - 品牌库_有效链接.xlsx   （能打开的，保留原表所有列 + 状态码、备注）
  - 品牌库_无效或找不到的链接.xlsx   （打不开/超时/404 等，保留原列 + 失败原因）
  - 品牌库_链接筛查汇总.txt
"""

from __future__ import annotations

import argparse
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import requests

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

BRAND_KEYS = ["品牌名", "品牌", "品牌名称", "brand_name", "brand", "名称", "name"]
DOMAIN_KEYS = ["域名", "官网", "url", "link", "网站", "domain", "website"]


def normalize_domain(raw: str) -> str | None:
    if not raw or not isinstance(raw, str):
        return None
    s = str(raw).strip()
    if not s:
        return None
    if not s.startswith(("http://", "https://")):
        s = "https://" + s
    try:
        parsed = urlparse(s)
        host = (parsed.netloc or parsed.path or "").strip().lower()
        if not host:
            return None
        if ":" in host:
            host = host.split(":")[0]
        return host
    except Exception:
        return None


def get_brand_and_domain(row: dict) -> tuple[str, str | None]:
    brand = ""
    for k in BRAND_KEYS:
        if k in row and pd.notna(row[k]):
            brand = str(row[k]).strip()
            break
    if not brand:
        for v in row.values():
            if pd.notna(v) and str(v).strip():
                brand = str(v).strip()
                break
    domain = None
    for k in DOMAIN_KEYS:
        if k in row and pd.notna(row[k]):
            domain = normalize_domain(str(row[k]))
            if domain:
                break
    if not domain:
        for v in row.values():
            if pd.notna(v):
                v = str(v).strip()
                if "." in v and " " not in v and not v.startswith("#"):
                    domain = normalize_domain(v)
                    if domain:
                        break
    return brand, domain


def check_url_accessible(domain: str, timeout: int = 12) -> dict:
    """
    只检查站点是否可访问：请求 https://{domain}/ ，2xx 视为可访问。
    不区分 Shopify / WooCommerce / 其他。
    """
    url = f"https://{domain}/"
    result = {
        "url": url,
        "status_code": None,
        "可访问": False,
        "失败原因": "",
    }
    try:
        resp = requests.get(
            url,
            headers=DEFAULT_HEADERS,
            timeout=timeout,
            allow_redirects=True,
        )
        result["status_code"] = resp.status_code
        if 200 <= resp.status_code < 400:
            result["可访问"] = True
        else:
            result["失败原因"] = f"HTTP {resp.status_code}"
        return result
    except requests.exceptions.Timeout:
        result["失败原因"] = "请求超时"
        return result
    except requests.exceptions.ConnectionError as e:
        result["失败原因"] = f"连接失败: {str(e)[:80]}"
        return result
    except Exception as e:
        result["失败原因"] = str(e)[:80]
        return result


def load_table(path: str) -> pd.DataFrame:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"文件不存在: {path}")
    suf = p.suffix.lower()
    if suf == ".csv":
        return pd.read_csv(path, encoding="utf-8", on_bad_lines="skip")
    if suf in (".xlsx", ".xls"):
        return pd.read_excel(path)
    return pd.read_csv(path, encoding="utf-8", on_bad_lines="skip")


def run(
    input_path: str,
    output_valid: str = "品牌库_有效链接.xlsx",
    output_failed: str = "品牌库_无效或找不到的链接.xlsx",
    output_summary: str = "品牌库_链接筛查汇总.txt",
    timeout: int = 12,
    max_rows: int | None = None,
):
    df = load_table(input_path)
    rows = df.to_dict("records")
    if max_rows:
        rows = rows[:max_rows]

    valid_rows = []
    failed_rows = []

    for i, row in enumerate(rows):
        row = {k: v for k, v in row.items()}
        brand, domain = get_brand_and_domain(row)
        if not domain:
            row["筛查结果"] = "无有效域名"
            row["失败原因"] = "无法解析出域名/链接"
            failed_rows.append(row)
            continue
        if not brand:
            brand = domain

        check = check_url_accessible(domain, timeout=timeout)
        if check["可访问"]:
            row["链接"] = check["url"]
            row["状态码"] = check["status_code"]
            row["可访问"] = "是"
            row["失败原因"] = ""
            valid_rows.append(row)
        else:
            row["筛查结果"] = "链接不可访问"
            row["失败原因"] = check["失败原因"]
            row["状态码"] = check["status_code"]
            failed_rows.append(row)

    base_dir = Path(output_valid).parent
    base_dir.mkdir(parents=True, exist_ok=True)

    if valid_rows:
        pd.DataFrame(valid_rows).to_excel(output_valid, index=False, engine="openpyxl")
        print(f"✅ 能找到的链接已写入: {output_valid} （共 {len(valid_rows)} 条）")
    else:
        extra = ["链接", "状态码", "可访问", "失败原因"]
        cols = list(df.columns) + extra if len(df.columns) else extra
        pd.DataFrame(columns=cols).to_excel(output_valid, index=False, engine="openpyxl")
        print(f"⚠️ 无有效链接，已写入空表: {output_valid}")

    if failed_rows:
        pd.DataFrame(failed_rows).to_excel(output_failed, index=False, engine="openpyxl")
        print(f"📋 找不到/无效的链接已写入: {output_failed} （共 {len(failed_rows)} 条）")
    else:
        print("📋 无无效链接，不生成失败表")

    summary_lines = [
        "品牌库链接可访问性筛查 - 汇总（不区分 Shopify / WooCommerce）",
        "=" * 50,
        f"输入文件: {input_path}",
        f"总行数:   {len(rows)}",
        f"能找到:   {len(valid_rows)} → {output_valid}",
        f"找不到:   {len(failed_rows)} → {output_failed}",
    ]
    summary_text = "\n".join(summary_lines)
    with open(output_summary, "w", encoding="utf-8") as f:
        f.write(summary_text)
    print(f"📄 汇总: {output_summary}")
    print("\n" + summary_text)


def main():
    parser = argparse.ArgumentParser(
        description="品牌库链接可访问性筛查（不区分平台），输出「能找到」与「找不到」两张表"
    )
    parser.add_argument("input", help="输入表格路径（Excel 或 CSV）")
    parser.add_argument("-o", "--output-valid", default="品牌库_有效链接.xlsx", help="有效链接输出表")
    parser.add_argument("--output-failed", default="品牌库_无效或找不到的链接.xlsx", help="无效链接输出表")
    parser.add_argument("--output-summary", default="品牌库_链接筛查汇总.txt", help="汇总文本")
    parser.add_argument("--timeout", type=int, default=12, help="单次请求超时秒数")
    parser.add_argument("--max-rows", type=int, default=None, help="仅处理前 N 行（测试用）")
    args = parser.parse_args()

    run(
        input_path=args.input,
        output_valid=args.output_valid,
        output_failed=args.output_failed,
        output_summary=args.output_summary,
        timeout=args.timeout,
        max_rows=args.max_rows,
    )


if __name__ == "__main__":
    main()
