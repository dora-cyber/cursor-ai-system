#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
澳新产品抓取 - 生成客户化 HTML 筛选面板
输入：澳新_产品抓取_平台上架.csv
输出：澳新_产品筛选面板.html
"""

import json
from pathlib import Path

import pandas as pd

INPUT_CSV = Path(__file__).parent / "澳新_产品抓取_平台上架.csv"
OUTPUT_HTML = Path(__file__).parent / "澳新_产品筛选面板.html"


def main():
    df = pd.read_csv(INPUT_CSV, encoding="utf-8-sig").fillna("")
    total = len(df)

    products = []
    for idx, row in df.iterrows():
        products.append({
            "idx": idx,
            "brand": str(row.get("品牌", "")).strip(),
            "title": str(row.get("产品标题", "")).strip(),
            "price": str(row.get("价格", "")).strip(),
            "img_url": str(row.get("图片URL", "")).strip(),
            "product_url": str(row.get("产品链接", "")).strip(),
            "code": str(row.get("产品编码", "")).strip(),
            "domain": str(row.get("域名", "")).strip(),
            "created": str(row.get("创建时间", "")).strip()[:10] if row.get("创建时间") else "",
        })

    brands = sorted(set(p["brand"] for p in products if p["brand"]))
    brands_json = json.dumps(brands, ensure_ascii=False)
    products_json = json.dumps(products, ensure_ascii=False)

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>澳新品牌产品 - 筛选面板</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans SC", sans-serif; background: #0f0f14; color: #e8e8ed; min-height: 100vh; }}
        .header {{ padding: 20px; background: #1a1a24; border-bottom: 1px solid #2a2a3a; display: flex; align-items: center; gap: 20px; flex-wrap: wrap; }}
        .header h1 {{ font-size: 1.3rem; color: #ff6b9d; }}
        .filter {{ display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }}
        .filter select {{ padding: 8px 12px; background: #252532; border: 1px solid #2a2a3a; color: #e8e8ed; border-radius: 6px; min-width: 160px; }}
        .filter input {{ padding: 8px 12px; background: #252532; border: 1px solid #2a2a3a; color: #e8e8ed; border-radius: 6px; width: 200px; }}
        .filter span {{ color: #9898a8; font-size: 0.9rem; }}
        .btn {{ padding: 8px 16px; background: #ff6b9d; color: #fff; border: none; border-radius: 6px; cursor: pointer; font-weight: 500; }}
        .btn:hover {{ background: #ff8fb3; }}
        .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 16px; padding: 20px; }}
        .card {{ background: #1a1a24; border-radius: 12px; overflow: hidden; border: 1px solid #2a2a3a; transition: all 0.2s; }}
        .card:hover {{ border-color: #ff6b9d; box-shadow: 0 4px 20px rgba(255,107,157,0.2); }}
        .card.hidden {{ display: none; }}
        .card-img {{ width: 100%; aspect-ratio: 1; object-fit: cover; background: #252532; }}
        .card-body {{ padding: 12px; }}
        .card-brand {{ font-size: 0.75rem; color: #ff6b9d; margin-bottom: 4px; }}
        .card-title {{ font-size: 0.9rem; margin-bottom: 8px; line-height: 1.3; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }}
        .card-price {{ font-size: 1rem; color: #4ade80; font-weight: 600; }}
        .card-link {{ display: inline-block; margin-top: 8px; font-size: 0.8rem; color: #6b9dff; text-decoration: none; }}
        .card-link:hover {{ text-decoration: underline; }}
        .stats {{ color: #9898a8; font-size: 0.85rem; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>🎀 澳新品牌产品 - 客户化筛选面板</h1>
        <div class="filter">
            <span>品牌:</span>
            <select id="brandFilter">
                <option value="">全部品牌</option>
            </select>
            <span>搜索:</span>
            <input type="text" id="searchInput" placeholder="产品标题或编码...">
            <span class="stats" id="stats">共 {total} 个产品</span>
            <button class="btn" onclick="exportCSV()">导出 CSV</button>
        </div>
    </div>
    <div class="grid" id="productGrid"></div>

    <script>
        const products = {products_json};
        const brands = {brands_json};
        const brandSelect = document.getElementById('brandFilter');
        const searchInput = document.getElementById('searchInput');
        const grid = document.getElementById('productGrid');
        const statsEl = document.getElementById('stats');

        brands.forEach(b => {{
            const opt = document.createElement('option');
            opt.value = b;
            opt.textContent = b;
            brandSelect.appendChild(opt);
        }});

        let selectedRows = new Set(products.map((p, i) => i));
        let csvData = products.map(p => ({{
            brand: p.brand,
            title: p.title,
            price: p.price,
            code: p.code,
            product_url: p.product_url,
            img_url: p.img_url,
        }}));

        function render() {{
            const brandVal = brandSelect.value;
            const searchVal = searchInput.value.toLowerCase();
            let visible = 0;
            grid.innerHTML = '';
            products.forEach((p, i) => {{
                if (brandVal && p.brand !== brandVal) return;
                if (searchVal && !(p.title || '').toLowerCase().includes(searchVal) && !(p.code || '').toLowerCase().includes(searchVal)) return;
                visible++;
                const card = document.createElement('div');
                card.className = 'card';
                card.dataset.idx = i;
                card.innerHTML = `
                    <img class="card-img" src="${{p.img_url || 'data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%22200%22 height=%22200%22><rect fill=%22%23252532%22 width=%22200%22 height=%22200%22/><text x=%2250%25%22 y=%2250%25%22 fill=%22%239898a8%22 font-size=%2214%22 text-anchor=%22middle%22 dy=%22.3em%22>无图</text></svg>'}}" loading="lazy" onerror="this.src='data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%22200%22 height=%22200%22><rect fill=%22%23252532%22 width=%22200%22 height=%22200%22/><text x=%2250%25%22 y=%2250%25%22 fill=%22%239898a8%22 font-size=%2214%22 text-anchor=%22middle%22 dy=%22.3em%22>加载失败</text></svg>'">
                    <div class="card-body">
                        <div class="card-brand">${{p.brand}}</div>
                        <div class="card-title">${{p.title}}</div>
                        <div class="card-price">${{p.price ? '$' + p.price : ''}}</div>
                        ${{p.product_url ? '<a class="card-link" href="'+p.product_url+'" target="_blank">查看产品 →</a>' : ''}}
                    </div>
                `;
                grid.appendChild(card);
            }});
            statsEl.textContent = `共 ${{visible}} 个产品（共 ${{products.length}} 个）`;
        }}

        brandSelect.addEventListener('change', render);
        searchInput.addEventListener('input', render);

        function exportCSV() {{
            const brandVal = brandSelect.value;
            const searchVal = searchInput.value.toLowerCase();
            const filtered = products.filter(p => {{
                if (brandVal && p.brand !== brandVal) return false;
                if (searchVal && !(p.title || '').toLowerCase().includes(searchVal) && !(p.code || '').toLowerCase().includes(searchVal)) return false;
                return true;
            }});
            const cols = ['品牌','产品标题','价格','产品编码','产品链接','图片URL'];
            const lines = [cols.join(',')];
            filtered.forEach(p => {{
                const row = [p.brand, '"'+String(p.title).replace(/"/g,'""')+'"', p.price, p.code, p.product_url, p.img_url];
                lines.push(row.join(','));
            }});
            const blob = new Blob(['\\ufeff' + lines.join('\\n')], {{type: 'text/csv;charset=utf-8'}});
            const a = document.createElement('a');
            a.href = URL.createObjectURL(blob);
            a.download = '澳新_产品筛选结果.csv';
            a.click();
        }}

        render();
    </script>
</body>
</html>"""

    OUTPUT_HTML.write_text(html, encoding="utf-8")
    print(f"✅ 已生成: {OUTPUT_HTML}")


if __name__ == "__main__":
    main()
