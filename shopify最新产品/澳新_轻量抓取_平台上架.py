#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
澳新品牌轻量产品抓取 - 输出平台上架格式 CSV
不依赖 PIL/cv2，仅抓取 products.json 或 WooCommerce API
输出格式兼容 products_for_minimax（品牌、产品编码、图片URL、产品链接等）
"""

import csv
import json
import re
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import requests

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Accept": "application/json, */*",
}


def slugify(s: str) -> str:
    s = (s or "").strip().lower()
    s = re.sub(r"\s+", "_", s)
    s = re.sub(r"[^a-z0-9_]+", "_", s)
    return re.sub(r"_+", "_", s).strip("_") or "unknown"


def fetch_shopify_products(domain: str, limit: int = 250) -> list:
    """抓取 Shopify products.json"""
    all_products = []
    url = f"https://{domain}/products.json"
    page = 1
    while True:
        try:
            r = requests.get(
                url, params={"limit": 250, "page": page}, headers=DEFAULT_HEADERS, timeout=15
            )
            if r.status_code != 200:
                break
            data = r.json()
            products = data.get("products") or []
            if not products:
                break
            all_products.extend(products)
            if len(products) < 250:
                break
            page += 1
            time.sleep(0.5)
        except Exception as e:
            print(f"  [!] {domain} 错误: {e}")
            break
    return all_products


def fetch_woo_products(domain: str) -> list:
    """抓取 WooCommerce Store API"""
    try:
        url = f"https://{domain}/wp-json/wc/store/v1/products"
        r = requests.get(url, params={"per_page": 100}, headers=DEFAULT_HEADERS, timeout=15)
        if r.status_code != 200:
            return []
        data = r.json()
        if not isinstance(data, list):
            return []
        return data
    except Exception as e:
        print(f"  [!] {domain} WooCommerce 错误: {e}")
        return []


def shopify_to_rows(brand: str, domain: str, products: list) -> list:
    """Shopify 产品转 CSV 行"""
    slug = slugify(brand)
    rows = []
    for i, p in enumerate(products):
        pid = str(p.get("id", ""))
        title = (p.get("title") or "").strip()
        handle = p.get("handle") or ""
        created = (p.get("created_at") or "")[:19]
        product_url = f"https://{domain}/products/{handle}" if handle else ""
        images = p.get("images") or []
        img_url = images[0].get("src", "") if images else ""
        variants = p.get("variants") or []
        price = ""
        if variants:
            price = variants[0].get("price") or ""
        code = f"AU-NZ-{slug.upper()[:6]}-{i+1:03d}"
        rows.append({
            "品牌": brand,
            "品牌(slug)": slug,
            "原始产品ID": pid,
            "图片URL": img_url,
            "创建时间": created,
            "需要MiniMax处理": "是",
            "产品编码": code,
            "产品链接": product_url,
            "产品标题": title,
            "价格": price,
            "域名": domain,
        })
    return rows


def woo_to_rows(brand: str, domain: str, products: list) -> list:
    """WooCommerce 产品转 CSV 行"""
    slug = slugify(brand)
    rows = []
    for i, p in enumerate(products):
        pid = str(p.get("id", ""))
        title = (p.get("name") or "").strip()
        permalink = p.get("permalink") or p.get("link") or ""
        images = p.get("images") or []
        img_url = images[0].get("src", images[0].get("url", "")) if images else ""
        prices = p.get("prices") or {}
        price = str(prices.get("price") or prices.get("regular_price") or "")
        code = f"AU-NZ-{slug.upper()[:6]}-{i+1:03d}"
        rows.append({
            "品牌": brand,
            "品牌(slug)": slug,
            "原始产品ID": pid,
            "图片URL": img_url,
            "创建时间": "",
            "需要MiniMax处理": "是",
            "产品编码": code,
            "产品链接": permalink,
            "产品标题": title,
            "价格": price,
            "域名": domain,
        })
    return rows


def main():
    input_csv = Path(__file__).parent / "澳新_有效店铺.csv"
    output_csv = Path(__file__).parent / "澳新_产品抓取_平台上架.csv"

    if not input_csv.exists():
        print(f"❌ 找不到 {input_csv}")
        return

    df = pd.read_csv(input_csv, encoding="utf-8")
    valid = df[df["可抓取"] == "是"]
    print(f"📋 有效店铺: {len(valid)} 个\n")

    all_rows = []
    for _, row in valid.iterrows():
        brand = row.get("品牌名", "").strip()
        domain = row.get("域名", "").strip()
        platform = row.get("平台", "")
        if not brand or not domain:
            continue
        print(f"  → {brand} ({domain}) [{platform}]...")
        if platform == "Shopify":
            products = fetch_shopify_products(domain)
            rows = shopify_to_rows(brand, domain, products)
        else:
            products = fetch_woo_products(domain)
            rows = woo_to_rows(brand, domain, products)
        all_rows.extend(rows)
        print(f"     抓取 {len(rows)} 个产品")
        time.sleep(0.5)

    if not all_rows:
        print("\n❌ 未抓取到产品")
        return

    out_df = pd.DataFrame(all_rows)
    out_df.to_csv(output_csv, index=False, encoding="utf-8-sig")
    print(f"\n✅ 已保存: {output_csv}")
    print(f"   共 {len(all_rows)} 个产品，来自 {len(valid)} 个品牌")


if __name__ == "__main__":
    main()
