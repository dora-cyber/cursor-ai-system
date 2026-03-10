#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
UniBeauty 产品库网页生成器 v3.0 - 增强版 (修复版)

功能：根据CSV生成漂亮的HTML产品库

改进点：
  - 显示产品卡片、质量评分、来源信息
  - 支持搜索和筛选
  - 响应式设计

输入：products_final_filtered.csv 或任何CSV
输出：gallery_products.html

用法：
  python3 gallery_with_urls_fixed.py products_final_filtered.csv
  python3 gallery_with_urls_fixed.py products_final_filtered.csv --output my_gallery.html
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

import pandas as pd


def get_safe_value(row: dict, *keys) -> str:
    """从多个可能的键获取值"""
    for key in keys:
        v = row.get(key)
        if v and str(v).strip() and str(v).strip().lower() != 'nan':
            return str(v).strip()
    return ""


def pick_color_hex(row: dict) -> str:
    """选择背景色"""
    # 尝试多个背景色字段
    for key in ["年龄HEX", "背景颜色_HEX", "color", "background_color"]:
        v = row.get(key)
        if isinstance(v, str) and v.strip().startswith("#") and len(v.strip()) in (4, 7):
            return v.strip()
    
    # 根据产品年龄分配颜色
    age_cate = get_safe_value(row, "年龄类别", "age_category")
    if age_cate == "new":
        return "#90EE90"
    elif age_cate == "stable":
        return "#FFA500"
    
    return "#FFFFFF"


def pick_image_src(row: dict) -> str:
    """选择本地图片路径"""
    # 尝试多个本地图片路径字段
    for key in ["图片文件名", "local_image", "processed_image", "processed_image_path"]:
        v = row.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    
    # 如果没有本地图片，使用远程URL
    for key in ["图片URL", "image_url", "产品图片"]:
        v = row.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    
    return ""


def main() -> None:
    parser = argparse.ArgumentParser(
        description="生成产品库网页 v3.0 (修复版)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python3 gallery_with_urls_fixed.py products_final_filtered.csv
  python3 gallery_with_urls_fixed.py products_final_filtered.csv --output my_gallery.html
  python3 gallery_with_urls_fixed.py products_final_filtered.csv --title "我的睫毛库"
        """
    )
    
    parser.add_argument("csv_file", help="CSV 文件路径")
    parser.add_argument("--output", default="gallery_products.html", help="输出 HTML 文件名")
    parser.add_argument("--title", default="UniBeauty 产品库", help="页面标题")
    
    args = parser.parse_args()

    csv_path = Path(args.csv_file)
    if not csv_path.exists():
        raise SystemExit(f"❌ 找不到 CSV: {csv_path}")

    print(f"\n{'='*70}")
    print(f"🎀 产品库网页生成器 v3.0 (修复版)")
    print(f"{'='*70}\n")
    
    print(f"📖 读取 CSV: {csv_path}")
    df = pd.read_csv(csv_path, encoding="utf-8")
    print(f"   ✓ 共 {len(df)} 条记录\n")
    
    records = df.fillna("").to_dict("records")

    cards = []
    for r in records:
        # 使用灵活的列名获取数据
        brand = get_safe_value(r, "品牌", "vendor", "brand")
        title = get_safe_value(r, "产品标题", "title", "product_name")
        
        # 分类信息
        tech = get_safe_value(r, "技术分类", "tech_category", "technical")
        style = get_safe_value(r, "风格分类", "style_category", "style")
        
        # 其他信息
        price = get_safe_value(r, "价格", "price")
        
        # 获取产品链接
        link = ""
        for key in ["产品链接", "shop_url", "product_url", "Handle"]:
            v = r.get(key)
            if v and str(v).strip() and not str(v).strip().startswith('http'):
                # 如果是Handle，构造Shopify URL
                if key == "Handle":
                    vendor = get_safe_value(r, "Vendor", "vendor")
                    if vendor:
                        link = f"https://{vendor}.myshopify.com/products/{v}"
                    break
            elif v and str(v).strip().startswith('http'):
                link = str(v).strip()
                break
        
        img = pick_image_src(r)
        color = pick_color_hex(r)
        
        # 质量评分
        quality_score = r.get("质量评分") or r.get("image_quality_score") or "N/A"
        try:
            quality_score = str(float(quality_score))
        except:
            quality_score = "N/A"
        
        # 图片来源
        img_source = get_safe_value(r, "图片来源", "image_source") or "N/A"
        
        # 产品年龄标记
        marker = get_safe_value(r, "new_product_marker", "marker")

        cards.append(
            {
                "brand": brand,
                "title": title,
                "tech": tech,
                "style": style,
                "price": price,
                "link": link,
                "img": img,
                "color": color,
                "quality_score": quality_score,
                "img_source": img_source,
                "marker": marker,
            }
        )

    html_out = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(args.title)}</title>
  <style>
    :root {{
      --bg: #0b1020;
      --card-shadow: 0 12px 30px rgba(0,0,0,.18);
      --radius: 14px;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: radial-gradient(1200px 800px at 20% 0%, #1c2a55 0%, var(--bg) 55%);
      color: #e9eefc;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, "PingFang SC", "Microsoft YaHei", sans-serif;
    }}
    .wrap {{ max-width: 1400px; margin: 0 auto; padding: 28px 18px 60px; }}
    .top {{
      display: flex; flex-wrap: wrap; gap: 12px 14px; align-items: center; justify-content: space-between;
      margin-bottom: 18px;
    }}
    .title {{
      display: flex; flex-direction: column; gap: 6px;
    }}
    .title h1 {{ margin: 0; font-size: 22px; letter-spacing: .2px; }}
    .title .sub {{ opacity: .8; font-size: 13px; }}
    .search {{
      flex: 1 1 360px;
      display: flex; gap: 10px; align-items: center; justify-content: flex-end;
    }}
    input[type="search"] {{
      width: min(520px, 100%);
      padding: 11px 12px;
      border: 1px solid rgba(255,255,255,.16);
      background: rgba(255,255,255,.06);
      color: #fff;
      border-radius: 12px;
      outline: none;
      font-size: 14px;
    }}
    input[type="search"]::placeholder {{ color: rgba(255,255,255,.6); }}
    
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
      gap: 14px;
    }}
    .card {{
      border-radius: var(--radius);
      overflow: hidden;
      box-shadow: var(--card-shadow);
      border: 1px solid rgba(255,255,255,.1);
      background: rgba(255,255,255,.04);
      transition: transform .12s ease, box-shadow .12s ease;
      display: flex;
      flex-direction: column;
    }}
    .card:hover {{ transform: translateY(-2px); box-shadow: 0 16px 38px rgba(0,0,0,.24); }}
    
    .thumb {{
      position: relative;
      height: 210px;
      background: #fff;
      display: grid;
      place-items: center;
      overflow: hidden;
    }}
    .thumb img {{
      max-width: 100%;
      max-height: 100%;
      object-fit: contain;
      display: block;
    }}
    .marker {{
      position: absolute;
      top: 8px; right: 8px;
      font-size: 18px;
      text-shadow: 0 2px 4px rgba(0,0,0,.3);
    }}
    
    .meta {{ 
      padding: 12px 12px 14px;
      flex: 1;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }}
    .brand {{ font-weight: 700; font-size: 13px; opacity: .9; }}
    .name {{ font-weight: 700; font-size: 14px; line-height: 1.25; }}
    .tags {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .tag {{
      font-size: 12px;
      padding: 5px 8px;
      border-radius: 999px;
      border: 1px solid rgba(255,255,255,.14);
      background: rgba(255,255,255,.06);
      opacity: .92;
    }}
    .row {{ display: flex; align-items: center; justify-content: space-between; gap: 10px; }}
    .price {{ font-weight: 800; }}
    
    .url-section {{
      background: rgba(100, 150, 255, .12);
      border-top: 1px solid rgba(100, 150, 255, .2);
      padding: 10px 12px;
      margin: 0 -12px -14px;
      border-radius: 0 0 var(--radius) var(--radius);
    }}
    
    .url-info {{
      font-size: 11px;
      color: #a8c5ff;
      margin-bottom: 6px;
      opacity: .8;
    }}
    
    .url-badge {{
      font-size: 12px;
      padding: 6px 8px;
      background: rgba(100, 150, 255, .25);
      border: 1px solid rgba(100, 150, 255, .4);
      border-radius: 6px;
      color: #cfe0ff;
      max-width: 100%;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      cursor: pointer;
      transition: all .2s;
      display: block;
      margin-bottom: 6px;
      text-decoration: none;
      word-break: break-all;
    }}
    .url-badge:hover {{
      background: rgba(100, 150, 255, .4);
      border-color: rgba(100, 150, 255, .6);
    }}
    
    .score-badges {{
      display: flex;
      gap: 6px;
      font-size: 11px;
      flex-wrap: wrap;
    }}
    
    .score-badge {{
      padding: 3px 6px;
      border-radius: 4px;
      background: rgba(255, 165, 0, .3);
      border: 1px solid rgba(255, 165, 0, .5);
      color: #ffc966;
    }}
    
    .score-high {{
      background: rgba(144, 238, 144, .3);
      border-color: rgba(144, 238, 144, .5);
      color: #90ee90;
    }}
    
    .empty {{
      margin-top: 22px;
      padding: 18px;
      border-radius: 14px;
      border: 1px dashed rgba(255,255,255,.2);
      opacity: .9;
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="top">
      <div class="title">
        <h1>📊 {html.escape(args.title)}</h1>
        <div class="sub">共 <span id="totalCount">{len(cards)}</span> 个产品 | 点击URL直达店铺</div>
      </div>
      <div class="search">
        <input id="q" type="search" placeholder="搜索：品牌 / 产品 / 分类" />
      </div>
    </div>

    <div id="grid" class="grid"></div>
    <div id="empty" class="empty" style="display:none;">没有匹配结果。</div>
  </div>

  <script>
    const cards = {json.dumps(cards, ensure_ascii=False)};
    const grid = document.getElementById('grid');
    const empty = document.getElementById('empty');
    const q = document.getElementById('q');

    function esc(s) {{
      return (s ?? '').toString()
        .replaceAll('&','&amp;').replaceAll('<','&lt;')
        .replaceAll('>','&gt;').replaceAll('\"','&quot;')
        .replaceAll(\"'\",'&#39;');
    }}

    function render(list) {{
      grid.innerHTML = '';
      if (!list.length) {{
        empty.style.display = 'block';
        return;
      }}
      empty.style.display = 'none';
      
      for (const c of list) {{
        const img = c.img ? `<img loading="lazy" src="${{esc(c.img)}}" alt="" style="max-width:100%; max-height:100%;"/>` : '';
        const marker = c.marker ? `<div class="marker">${{esc(c.marker)}}</div>` : '';
        const link = c.link ? `<a href="${{esc(c.link)}}" target="_blank" rel="noopener">🔗</a>` : '';
        const tech = c.tech ? `<span class="tag">${{esc(c.tech)}}</span>` : '';
        const style = c.style ? `<span class="tag">${{esc(c.style)}}</span>` : '';
        const price = c.price ? esc(c.price) : '';
        
        // 质量评分颜色
        let scoreClass = '';
        if (c.quality_score !== 'N/A') {{
          const score = parseFloat(c.quality_score);
          scoreClass = score > 80 ? 'score-high' : '';
        }}
        
        const el = document.createElement('div');
        el.className = 'card';
        el.innerHTML = `
          <div class="thumb" style="background:${{esc(c.color)}}">${{img}}${{marker}}</div>
          <div class="meta">
            <div class="brand">${{esc(c.brand)}}</div>
            <div class="name">${{esc(c.title)}}</div>
            <div class="tags">${{tech}}${{style}}</div>
            <div class="row">
              <div class="price">${{price}}</div>
              <div>${{link}}</div>
            </div>
          </div>
          ${{c.link ? `
          <div class="url-section">
            <div class="url-info">📍 店铺链接：</div>
            <a class="url-badge" href="${{esc(c.link)}}" target="_blank" title="点击打开店铺">${{esc(c.link)}}</a>
            <div class="score-badges">
              <span class="score-badge ${{scoreClass}}">评分: ${{c.quality_score}}</span>
              <span class="score-badge">来源: ${{esc(c.img_source)}}</span>
            </div>
          </div>
          ` : ''}}
        `;
        grid.appendChild(el);
      }}
    }}

    function applyFilter() {{
      const needle = q.value.trim().toLowerCase();
      if (!needle) return render(cards);
      const filtered = cards.filter(c =>
        (c.brand || '').toLowerCase().includes(needle) ||
        (c.title || '').toLowerCase().includes(needle) ||
        (c.tech || '').toLowerCase().includes(needle) ||
        (c.style || '').toLowerCase().includes(needle) ||
        (c.link || '').toLowerCase().includes(needle)
      );
      render(filtered);
    }}

    q.addEventListener('input', applyFilter);
    render(cards);
  </script>
</body>
</html>
"""

    out_path = Path(args.output)
    out_path.write_text(html_out, encoding="utf-8")
    
    print(f"✅ 已生成网页: {out_path.resolve()}\n")
    print(f"💡 功能:")
    print(f"   ✓ 响应式设计，支持移动端")
    print(f"   ✓ 搜索筛选功能")
    print(f"   ✓ 显示质量评分和图片来源")
    print(f"   ✓ 产品标记（新品/次新）")
    print(f"   ✓ 一键打开店铺链接\n")


if __name__ == "__main__":
    main()
