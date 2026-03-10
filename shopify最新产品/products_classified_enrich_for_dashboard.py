#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
在不破坏原始流程的前提下，为 dashboard 补充所需字段。

用途：
  - 从现有的 products_classified.csv 读取数据
  - 补充 / 生成：
      • 产品图片列:  `产品图片`  ←  从 `图片URL` 复制
      • 产品链接列:  `产品链接`  ←  尝试用品牌域名 + handle 拼出产品详情页 URL
  - 输出为一个新的 CSV（默认：products_classified_for_dashboard.csv）

这样：
  - 原始的 products_classified.csv 不会被修改
  - 你可以用新的 CSV 去生成 HTML，而不影响原有 smart_scraper_v6_smart_images.py 的使用
"""

import sys
from pathlib import Path

import pandas as pd


def build_product_url(row: pd.Series, brand_domain_map: dict) -> str:
    """根据品牌 + handle + 域名，尽量构造产品详情页 URL。"""
    brand = str(row.get("品牌", "")).strip()
    handle = str(row.get("Handle", "")).strip()
    if not brand or not handle:
        return ""

    domain = brand_domain_map.get(brand)
    if not domain:
        return ""

    domain = str(domain).strip()
    if not domain:
        return ""

    # 补全协议
    if not domain.startswith("http"):
        domain = f"https://{domain}"

    domain = domain.rstrip("/")
    return f"{domain}/products/{handle}"


def main() -> None:
    if len(sys.argv) < 2:
        print("用法: python3 products_classified_enrich_for_dashboard.py products_classified.csv [输出文件名]")
        sys.exit(1)

    input_path = Path(sys.argv[1])
    if not input_path.exists():
        print(f"❌ 找不到输入文件: {input_path}")
        sys.exit(1)

    output_path = Path(sys.argv[2]) if len(sys.argv) >= 3 else Path("products_classified_for_dashboard.csv")

    print(f"📖 读取产品文件: {input_path}")
    df = pd.read_csv(input_path).fillna("")
    print(f"   ✓ 共 {len(df)} 行")

    # 1) 补充 `产品图片` 列（advanced_filter_dashboard_v3 使用的是这个列名）
    if "产品图片" not in df.columns:
        if "图片URL" in df.columns:
            df["产品图片"] = df["图片URL"].astype(str)
            print("   ✓ 已从 `图片URL` 生成 `产品图片` 列")
        else:
            df["产品图片"] = ""
            print("   ⚠️ 未找到 `图片URL` 列，`产品图片` 将为空")

    # 2) 补充 `产品链接` 列（尽量构造；失败时留空）
    #    从 url_check_results.csv 里拿品牌 → 域名映射
    brand_domain_map: dict[str, str] = {}
    url_check_path = input_path.parent / "url_check_results.csv"
    if url_check_path.exists():
        try:
            url_df = pd.read_csv(url_check_path).fillna("")
            if {"品牌名", "域名"}.issubset(url_df.columns):
                # 同一个品牌可能有多条，取第一条域名即可
                for _, r in url_df.iterrows():
                    b = str(r.get("品牌名", "")).strip()
                    d = str(r.get("域名", "")).strip()
                    if b and d and b not in brand_domain_map:
                        brand_domain_map[b] = d
                print(f"   ✓ 从 url_check_results.csv 读取到 {len(brand_domain_map)} 个品牌域名映射")
        except Exception as e:
            print(f"   ⚠️ 读取 url_check_results.csv 失败: {e}")

    if "产品链接" not in df.columns:
        df["产品链接"] = ""

    if brand_domain_map:
        df["产品链接"] = df.apply(lambda r: r["产品链接"] or build_product_url(r, brand_domain_map), axis=1)
        print("   ✓ 已尝试为每个产品构造 `产品链接`")
    else:
        print("   ⚠️ 未能构造品牌域名映射，`产品链接` 将保持原样/为空")

    # 3) 写出新文件
    df.to_csv(output_path, index=False, encoding="utf-8")
    print(f"\n✅ 已生成增强版 CSV: {output_path}")
    print("   接下来可用命令生成 HTML 面板：")
    print(f"   python3 advanced_filter_dashboard_v3.py {output_path.name}")


if __name__ == "__main__":
    main()

