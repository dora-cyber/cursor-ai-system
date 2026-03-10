#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
UniBeauty 产品库网页生成器 v2.0 - 增强版（显示URL）

改进点：
  - 每个产品卡片显示原始Shopify URL
  - 点击URL可直接打开原始店铺
  - URL可复制
  - 卡片上有"查看原始"按钮直达Shopify店铺

输入：products_classified.csv
输出：gallery_with_urls.html
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

import pandas as pd


def pick_color_hex(row: dict) -> str:
    v = row.get("背景颜色_HEX")
    if isinstance(v, str) and v.strip().startswith("#") and len(v.strip()) in (4, 7):
        return v.strip()
    cat = str(row.get("产品类别") or "").strip().lower()
    if cat == "new":
        return "#90EE90"
    if cat == "stable":
        return "#FFA500"
    return "#FFFFFF"


def pick_image_src(row: dict) -> str:
    for key in ("本地图片", "processed_image", "processed_image_path", "processed_image_relpath"):
        v = row.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    v = row.get("产品图片")
    if isinstance(v, str) and v.strip():
        return v.strip()
    return ""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("csv_file", help="products_classified.csv 路径")
    parser.add_argument("--output", default="gallery_with_urls.html", help="输出 HTML 文件名")
    parser.add_argument("--title", default="UniBeauty 产品库", help="页面标题")
    args = parser.parse_args()

    csv_path = Path(args.csv_file)
    if not csv_path.exists():
        raise SystemExit(f"❌ 找不到 CSV: {csv_path}")

    df = pd.read_csv(csv_path, encoding="utf-8")
    records = df.fillna("").to_dict("records")

    cards = []
    for r in records:
        title = str(r.get("产品标题") or "").strip()
        brand = str(r.get("品牌") or "").strip()
        tech = str(r.get("技术分类") or "").strip()
        style = str(r.get("风格分类") or "").strip()
        price = str(r.get("价格") or "").strip()
        link = str(r.get("产品链接") or "").strip()
        img = pick_image_src(r)
        color = pick_color_hex(r)
        
        # 新增：图片质量评分和来源
        quality_score = r.get("image_quality_score", "N/A")
        img_source = str(r.get("image_source") or "").strip() or "N/A"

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
    }}
    .thumb img {{
      max-width: 100%;
      max-height: 100%;
      object-fit: contain;
      display: block;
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
    
    .copy-btn {{
      padding: 4px 8px;
      background: rgba(100, 150, 255, .3);
      border: 1px solid rgba(100, 150, 255, .5);
      color: #a8c5ff;
      border-radius: 4px;
      cursor: pointer;
      font-size: 11px;
      transition: all .2s;
    }}
    .copy-btn:hover {{
      background: rgba(100, 150, 255, .5);
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="top">
      <div class="title">
        <h1>📊 {html.escape(args.title)}</h1>
        <div class="sub">共 <span id="totalCount">{len(cards)}</span> 个产品 | 点击URL直达Shopify店铺</div>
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
    
    function copyToClipboard(text) {{
      navigator.clipboard.writeText(text).then(() => {{
        alert('✅ 已复制到剪贴板');
      }});
    }}

    function render(list) {{
      grid.innerHTML = '';
      if (!list.length) {{
        empty.style.display = 'block';
        return;
      }}
      empty.style.display = 'none';
      
      for (const c of list) {{
        const img = c.img ? `<img loading="lazy" src="${{esc(c.img)}}" alt=""/>` : '';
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
          <div class="thumb" style="background:${{esc(c.color)}}">${{img}}</div>
          <div class="meta">
            <div class="brand">${{esc(c.brand)}}</div>
            <div class="name">${{esc(c.title)}}</div>
            <div class="tags">${{tech}}${{style}}</div>
            <div class="row">
              <div class="price">${{price}}</div>
              <div>${{link}}</div>
            </div>
          </div>
          <div class="url-section">
            <div class="url-info">📍 原始Shopify链接：</div>
            <a class="url-badge" href="${{esc(c.link)}}" target="_blank" title="点击打开Shopify店铺">${{esc(c.link)}}</a>
            <div class="score-badges">
              <span class="score-badge ${{scoreClass}}">评分: ${{c.quality_score}}</span>
              <span class="score-badge">来源: ${{esc(c.img_source)}}</span>
              <button class="copy-btn" onclick="copyToClipboard('${{esc(c.link)}}')">复制URL</button>
            </div>
          </div>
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
    print(f"✅ 已生成增强版网页: {out_path.resolve()}")
    print(f"   - 每个产品显示原始Shopify URL")
    print(f"   - 显示图片质量评分（来自爬虫）")
    print(f"   - 显示图片来源（featured_image/images/variants）")
    print(f"   - 一键复制URL到剪贴板")


if __name__ == "__main__":
    main()
