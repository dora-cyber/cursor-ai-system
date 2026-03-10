#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
定制化邮件写作：读卖点 CSV，按行调用 ChatGPT API 生成邮件正文，输出带「邮件正文」的 CSV。
使用前：pip install openai python-dotenv；在 .env 中设置 OPENAI_API_KEY。
"""

import csv
import os
import sys
from pathlib import Path

try:
    from openai import OpenAI
except ImportError:
    print("请先安装: pip install openai")
    sys.exit(1)

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


# ---------- 配置（可按需修改）----------
INPUT_CSV = "products_for_minimax.csv"   # 或你的「邮件写作输入」CSV
OUTPUT_CSV = "emails_generated.csv"      # 输出：多一列「邮件正文」
OUTPUT_COLUMN = "邮件正文"

# CSV 列名映射（若你的表头不同，改这里）
COL_BRAND = "品牌"
COL_SLUG = "品牌(slug)"
COL_PRODUCT_CODE = "产品编码"
COL_PRODUCT_LINK = "产品链接"
COL_IMAGE_URL = "处理后图片URL"
COL_SELLING_POINTS = "卖点"   # 若没有此列，可用空字符串，脚本会用其它列拼

# 可选：限制行数，试跑时用
MAX_ROWS = None   # 例如 5 表示只处理前 5 行

# 模型
MODEL = "gpt-4o-mini"   # 或 "gpt-4o" 等


def build_prompt(row: dict) -> str:
    """用当前行信息拼出给 API 的 prompt。"""
    brand = row.get(COL_BRAND) or row.get(COL_SLUG) or ""
    code = row.get(COL_PRODUCT_CODE) or ""
    link = row.get(COL_PRODUCT_LINK) or ""
    image_url = row.get(COL_IMAGE_URL) or ""
    selling = row.get(COL_SELLING_POINTS) or ""

    parts = [
        f"Brand: {brand}",
        f"Product code: {code}",
        f"Product link: {link}",
    ]
    if image_url:
        parts.append(f"Image URL: {image_url}")
    if selling.strip():
        parts.append(f"Selling points / notes: {selling}")

    text = "\n".join(parts)
    return (
        "Write a short, professional B2B cold email in English to promote this lash/beauty product. "
        "Use the information below. Keep it concise (2–4 sentences), no subject line.\n\n"
        + text
    )


def main():
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("请在环境变量或 .env 中设置 OPENAI_API_KEY")
        sys.exit(1)

    input_path = Path(INPUT_CSV)
    if not input_path.exists():
        print(f"输入文件不存在: {input_path}")
        sys.exit(1)

    client = OpenAI(api_key=api_key)
    rows = []
    fieldnames = None

    with open(input_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        if OUTPUT_COLUMN not in fieldnames:
            fieldnames.append(OUTPUT_COLUMN)
        for i, row in enumerate(reader):
            if MAX_ROWS is not None and i >= MAX_ROWS:
                break
            prompt = build_prompt(row)
            try:
                resp = client.chat.completions.create(
                    model=MODEL,
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=500,
                )
                body = (resp.choices[0].message.content or "").strip()
            except Exception as e:
                body = f"[API Error: {e}]"
            row[OUTPUT_COLUMN] = body
            rows.append(row)
            print(f"  Row {i + 1}: {len(body)} chars")

    out_path = Path(OUTPUT_CSV)
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    print(f"Done. Wrote {len(rows)} rows to {out_path}")


if __name__ == "__main__":
    main()
