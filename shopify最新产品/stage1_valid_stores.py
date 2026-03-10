#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
第一步：识别「有效子集」+ 是否 Shopify / WooCommerce 真实有效页面

完全用脚本跑，不依赖 n8n。对每个品牌链接：
  1. 链接是否可访问（首页 2xx）
  2. 是否为 Shopify 真实有效：请求 /products.json，200 且含 products 数组
  3. 否则是否为 WooCommerce 真实有效：请求 /wp-json/wc/store/v1/products，200 且返回产品列表

输出两张表：有效子集（可抓取的 Shopify 或 WooCommerce）+ 无效/未知（失败原因）。

用法：
  python3 stage1_valid_stores.py 品牌表.xlsx
  python3 stage1_valid_stores.py 品牌表.csv -o stage1_有效.xlsx --failed stage1_无效.xlsx
"""

from __future__ import annotations

import argparse
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import requests

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/html, */*",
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


def check_shopify_valid(session: requests.Session, domain: str, timeout: int = 12) -> tuple[bool, str]:
    """True=有效 Shopify（products.json 200 且含 products 数组）。"""
    url = f"https://{domain}/products.json"
    try:
        r = session.get(url, params={"limit": 1}, timeout=timeout, headers=DEFAULT_HEADERS)
        if r.status_code != 200:
            return False, f"products.json HTTP {r.status_code}"
        data = r.json()
        if not isinstance(data, dict):
            return False, "products.json 非对象"
        products = data.get("products")
        if not isinstance(products, list):
            return False, "无 products 数组"
        return True, ""
    except requests.exceptions.Timeout:
        return False, "products.json 超时"
    except requests.exceptions.RequestException as e:
        return False, f"请求失败: {str(e)[:60]}"
    except Exception as e:
        return False, str(e)[:60]


def check_woocommerce_valid(session: requests.Session, domain: str, timeout: int = 12) -> tuple[bool, str]:
    """True=有效 WooCommerce（Store API 200 且返回产品列表）。"""
    url = f"https://{domain}/wp-json/wc/store/v1/products"
    try:
        r = session.get(url, params={"per_page": 1}, timeout=timeout, headers=DEFAULT_HEADERS)
        if r.status_code != 200:
            return False, f"Store API HTTP {r.status_code}"
        data = r.json()
        if not isinstance(data, list):
            return False, "Store API 非列表"
        return True, ""
    except requests.exceptions.Timeout:
        return False, "Store API 超时"
    except requests.exceptions.RequestException as e:
        return False, f"请求失败: {str(e)[:60]}"
    except Exception as e:
        return False, str(e)[:60]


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
    output_valid: str = "stage1_有效店铺.xlsx",
    output_failed: str = "stage1_无效或未知.xlsx",
    output_summary: str = "stage1_筛查汇总.txt",
    timeout: int = 12,
    max_rows: int | None = None,
):
    df = load_table(input_path)
    rows = df.to_dict("records")
    if max_rows:
        rows = rows[:max_rows]

    session = requests.Session()
    session.headers.update(DEFAULT_HEADERS)

    valid_rows = []
    failed_rows = []

    for i, row in enumerate(rows):
        row = {k: v for k, v in row.items()}
        brand, domain = get_brand_and_domain(row)
        if not domain:
            row["平台"] = ""
            row["可抓取"] = "否"
            row["失败原因"] = "无法解析域名/链接"
            failed_rows.append(row)
            continue
        if not brand:
            brand = domain

        # 先试 Shopify
        ok_shopify, err_shopify = check_shopify_valid(session, domain, timeout=timeout)
        if ok_shopify:
            row["品牌名"] = brand
            row["平台"] = "Shopify"
            row["可抓取"] = "是"
            row["失败原因"] = ""
            row["域名"] = domain
            row["url"] = f"https://{domain}/products.json"
            valid_rows.append(row)
            continue

        # 再试 WooCommerce
        ok_woo, err_woo = check_woocommerce_valid(session, domain, timeout=timeout)
        if ok_woo:
            row["品牌名"] = brand
            row["平台"] = "WooCommerce"
            row["可抓取"] = "是"
            row["失败原因"] = ""
            row["域名"] = domain
            row["url"] = f"https://{domain}/wp-json/wc/store/v1/products"
            valid_rows.append(row)
            continue

        # 都未通过
        row["平台"] = ""
        row["可抓取"] = "否"
        row["失败原因"] = f"非Shopify({err_shopify}); 非WooCommerce({err_woo})"
        failed_rows.append(row)

    base_dir = Path(output_valid).parent
    base_dir.mkdir(parents=True, exist_ok=True)

    if valid_rows:
        df_valid = pd.DataFrame(valid_rows)
        df_valid.to_excel(output_valid, index=False, engine="openpyxl")
        print(f"✅ 有效子集（可抓取）已写入: {output_valid} （共 {len(valid_rows)} 条）")
        # 同时写 CSV，方便直接给 smart_scraper 用
        csv_valid = str(Path(output_valid).with_suffix(".csv"))
        df_valid.to_csv(csv_valid, index=False, encoding="utf-8")
        print(f"   （同表 CSV: {csv_valid}，可直接作爬虫输入）")
    else:
        cols = list(df.columns) + ["平台", "可抓取", "失败原因", "域名", "url"]
        pd.DataFrame(columns=cols).to_excel(output_valid, index=False, engine="openpyxl")
        print(f"⚠️ 无有效店铺，已写入空表: {output_valid}")

    if failed_rows:
        pd.DataFrame(failed_rows).to_excel(output_failed, index=False, engine="openpyxl")
        print(f"📋 无效/未知已写入: {output_failed} （共 {len(failed_rows)} 条）")
    else:
        print("📋 无失败记录，不生成失败表")

    summary_lines = [
        "第一步：有效子集 + Shopify/WooCommerce 真实有效 筛查汇总",
        "=" * 50,
        f"输入: {input_path}",
        f"总行数: {len(rows)}",
        f"有效（可抓取）: {len(valid_rows)} → {output_valid}",
        f"无效/未知: {len(failed_rows)} → {output_failed}",
    ]
    summary_text = "\n".join(summary_lines)
    with open(output_summary, "w", encoding="utf-8") as f:
        f.write(summary_text)
    print(f"📄 汇总: {output_summary}")
    print("\n" + summary_text)


def main():
    parser = argparse.ArgumentParser(
        description="第一步：用脚本识别有效子集 + Shopify/WooCommerce 真实有效，出有效/无效两张表"
    )
    parser.add_argument("input", help="品牌表路径（Excel 或 CSV）")
    parser.add_argument("-o", "--output-valid", default="stage1_有效店铺.xlsx", help="有效店铺输出表")
    parser.add_argument("--failed", dest="output_failed", default="stage1_无效或未知.xlsx", help="无效/未知输出表")
    parser.add_argument("--summary", default="stage1_筛查汇总.txt", help="汇总文本")
    parser.add_argument("--timeout", type=int, default=12, help="单次请求超时秒数")
    parser.add_argument("--max-rows", type=int, default=None, help="仅处理前 N 行（测试用）")
    args = parser.parse_args()

    run(
        input_path=args.input,
        output_valid=args.output_valid,
        output_failed=args.output_failed,
        output_summary=args.summary,
        timeout=args.timeout,
        max_rows=args.max_rows,
    )


if __name__ == "__main__":
    main()
