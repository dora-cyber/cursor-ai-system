#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成「3 个月新品」展示 Dashboard：近 N 天新品，一个链接即可让所有人看见。

- 筛选：创建时间在最近 N 天（默认 90 天）。
- 输出 1：本地 HTML 文件（仅本机可看，除非自己托管）。
- 输出 2：供 Google Sheets 使用的 CSV（上传到 Google 表格 → 分享链接 → 所有人可见，推荐）。

要让「所有人」看见，请用 Google 方案：见脚本同目录下的「新品展示_Dashboard_Google方案.md」。
"""

import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd


def safe_get(row, *keys):
    for k in keys:
        if k in row.index:
            v = row.get(k, "")
            if pd.notna(v) and str(v).strip():
                return str(v).strip()
    return ""


def main() -> None:
    if len(sys.argv) < 2:
        print("用法: python3 build_new_product_showcase.py <主表.csv> [天数=90] [输出.html]")
        print("      若需「所有人可见」的 Dashboard，会同时生成供 Google Sheets 的 CSV，见同目录「新品展示_Dashboard_Google方案.md」。")
        sys.exit(1)

    input_path = Path(sys.argv[1])
    days = int(sys.argv[2]) if len(sys.argv) >= 3 and str(sys.argv[2]).isdigit() else 90
    output_path = Path(sys.argv[3]) if len(sys.argv) >= 4 else Path("showcase_new_products.html")
    sheets_csv_path = output_path.with_suffix(".for_google_sheets.csv")

    if not input_path.exists():
        print(f"❌ 找不到: {input_path}")
        sys.exit(1)

    df = pd.read_csv(input_path).fillna("")
    if "创建时间" not in df.columns:
        print("❌ 主表需包含列: 创建时间")
        sys.exit(1)

    # 解析创建时间，筛出最近 N 天
    cutoff = datetime.now() - timedelta(days=days)
    def parse_dt(s):
        if not s or not isinstance(s, str):
            return None
        s = s.strip()[:10]
        try:
            return datetime.strptime(s, "%Y-%m-%d")
        except Exception:
            return None

    df["_created_dt"] = df["创建时间"].map(parse_dt)
    subset = df[df["_created_dt"].notna() & (df["_created_dt"] >= cutoff)].copy()
    subset = subset.drop(columns=["_created_dt"], errors="ignore")
    df = df.drop(columns=["_created_dt"], errors="ignore")

    n = len(subset)
    print(f"📋 最近 {days} 天新品: {n} 条 → {output_path}")

    # 图片列：优先 处理后图片URL，否则 处理后PNG_URL，否则 图片URL
    img_col = "处理后图片URL" if "处理后图片URL" in subset.columns else "处理后PNG_URL"
    if img_col not in subset.columns:
        img_col = "图片URL"
    link_col = "产品链接" if "产品链接" in subset.columns else ""
    code_col = "产品编码" if "产品编码" in subset.columns else "原始产品ID"
    brand_col = "品牌" if "品牌" in subset.columns else ""

    rows_html = []
    for _, row in subset.iterrows():
        img_url = safe_get(row, "处理后图片URL", "处理后PNG_URL", "图片URL")
        product_url = safe_get(row, "产品链接")
        code = safe_get(row, "产品编码", "原始产品ID")
        brand = safe_get(row, "品牌")
        label = f"{brand} · {code}" if brand and code else (code or brand or "—")
        if not img_url:
            img_html = '<div class="no-img">无图</div>'
        else:
            img_html = f'<a href="{product_url}" target="_blank" rel="noopener"><img src="{img_url}" alt="" loading="lazy" /></a>'
        link_str = f'<a href="{product_url}" target="_blank" rel="noopener">{label}</a>' if product_url else label
        rows_html.append(
            f'<div class="card">'
            f'{img_html}'
            f'<div class="label">{link_str}</div>'
            f'</div>'
        )

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>近 {days} 天新品展示</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 0; padding: 16px; background: #f5f5f5; }}
  h1 {{ margin: 0 0 16px; font-size: 1.25rem; color: #333; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 16px; }}
  .card {{ background: #fff; border-radius: 8px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }}
  .card img {{ width: 100%; aspect-ratio: 1; object-fit: cover; display: block; }}
  .card .no-img {{ width: 100%; aspect-ratio: 1; background: #eee; display: flex; align-items: center; justify-content: center; color: #999; font-size: 12px; }}
  .card .label {{ padding: 8px; font-size: 12px; line-height: 1.3; }}
  .card .label a {{ color: #1967d2; text-decoration: none; }}
  .card .label a:hover {{ text-decoration: underline; }}
</style>
</head>
<body>
<h1>近 {days} 天新品（{n} 件）</h1>
<div class="grid">
{chr(10).join(rows_html)}
</div>
</body>
</html>
"""

    output_path.write_text(html, encoding="utf-8")
    print(f"✅ 已生成: {output_path}")
    print(f"   本地 HTML 仅本机可看；要让所有人看见请用下方 Google Sheets CSV。")

    # 供 Google Sheets 使用的 CSV：上传到 Google 表格后分享链接 = 所有人可见的 Dashboard
    # 图片列：优先用「处理后图片URL」，空则用「图片URL」
    def pick_img_url(r):
        for c in ("处理后图片URL", "处理后PNG_URL", "图片URL"):
            if c in r.index:
                v = str(r.get(c, "")).strip()
                if v:
                    return v
        return ""
    code_col = "产品编码" if "产品编码" in subset.columns else "原始产品ID"
    out_sheets = pd.DataFrame({
        "品牌": subset["品牌"].values,
        "产品编码": subset[code_col].values,
        "图片URL": subset.apply(pick_img_url, axis=1).values,
        "产品链接": subset["产品链接"].values if "产品链接" in subset.columns else [""] * len(subset),
    })
    out_sheets.to_csv(sheets_csv_path, index=False, encoding="utf-8")
    print(f"✅ 已生成（供所有人可见）: {sheets_csv_path}")
    print(f"   → 上传到 Google Sheets，加一列「展示图」公式 =IMAGE(C2)，分享「知道链接的任何人可查看」即可。详见「新品展示_Dashboard_Google方案.md」。")

if __name__ == "__main__":
    main()
