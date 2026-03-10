#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
为主表每一行生成「产品编码」，供 MiniMax 之后流程使用（上传、表格更新、双向跳转）。

【暗号编码规则】
格式：{品牌}-{年份字母}-{月份字母}-{日期+3}-{批次字母}-{序号}
例：AM-G-B-04-A-001 = Amor Lashes | 2026年 | 02月 | 01日 | 第1批 | 第1张

年份映射（2020=A为基准，26字母循环）：
  2020=A, 2021=B, 2022=C, 2023=D, 2024=E, 2025=F, 2026=G, 2027=H, 2028=I, 2029=J
  2030=K, 2031=L, 2032=M, 2033=N, 2034=O, 2035=P, 2036=Q, 2037=R, 2038=S, 2039=T
  2040=U, 2041=V, 2042=W, 2043=X, 2044=Y, 2045=Z, 2046=A(重新循环)...

月份映射（固定对照）：
  A=01月, B=02月, C=03月, D=04月, E=05月, F=06月
  G=07月, H=08月, I=09月, J=10月, K=11月, L=12月

日期映射（数字+3偏移）：
  01→04, 02→05, 03→06, ... 31→34

批次（按时间线自动判断，用字母 A/B/C/D...）：
  第1次抓取=A, 第2次=B, 第3次=C, ...

品牌缩写：来自 product_code_config.json 的 brand_codes（如 Amor→AM）。
每个图片必须有唯一编码。
"""

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

CONFIG_PATH = Path(__file__).resolve().parent / "product_code_config.json"


def load_config():
    if not CONFIG_PATH.exists():
        return {"scrape_dates": [], "version_for_date": {}, "brand_codes": {}}
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_config(cfg):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def get_batch_letter_for_date(scrape_date: str, cfg: dict) -> tuple[str, dict]:
    """根据抓取日期返回批次字母 A/B/C/D…（按时间线顺序）；必要时更新并保存 config。"""
    dates = cfg.get("scrape_dates", [])
    dates = sorted(set(dates + [scrape_date]))  # 按时间线排序：20251201, 20260208, 20260214...

    # 按时间顺序重新分配 A, B, C, D...（第1次=A, 第2次=B, ...）
    batch_for_date = {}
    for i, d in enumerate(dates):
        batch_for_date[d] = chr(ord('A') + i)  # 0→A, 1→B, 2→C, ...

    cfg["scrape_dates"] = dates
    cfg["batch_for_date"] = batch_for_date
    save_config(cfg)
    return batch_for_date[scrape_date], cfg


def encode_date_secret(scrape_date: str) -> tuple[str, str, str]:
    """
    将抓取日期 YYYYMMDD 转为暗号：年份字母、月份字母、日期+3。
    例：20260201 → ('G', 'B', '04')
    """
    year = int(scrape_date[:4])
    month = int(scrape_date[4:6])
    day = int(scrape_date[6:8])

    # 年份映射：2020=A 为基准，26字母循环
    year_offset = (year - 2020) % 26
    year_letter = chr(ord('A') + year_offset)

    # 月份映射：01=A, 02=B, ... 12=L
    month_letter = chr(ord('A') + month - 1)

    # 日期映射：+3 偏移
    day_encoded = f"{day + 3:02d}"

    return year_letter, month_letter, day_encoded


def brand_slug_to_code(slug: str, brand_codes: dict) -> str:
    """品牌(slug) → 2~3 位缩写；优先用 brand_codes 映射，否则取每段首字母。"""
    s = (slug or "").strip().lower()
    if not s:
        return "XX"
    code = brand_codes.get(s)
    if code:
        return str(code).strip().upper()
    parts = re.split(r"[\s_]+", s)
    letters = [p[0] for p in parts if p][:3]
    return ("".join(letters)).upper() if letters else "XX"


def parse_created_date(created: str):
    if not created or not isinstance(created, str):
        return None, None
    m = re.match(r"(\d{4})-(\d{2})", created.strip())
    if m:
        return m.group(1), m.group(2)
    return None, None


def main() -> None:
    if len(sys.argv) < 2:
        print("用法: python3 assign_product_codes.py <主表.csv> [输出.csv] [抓取日期YYYYMMDD]")
        print("      抓取日期可选；若提供，编码格式为 品牌-V1/V2/V3-序号（按时间线自动判断）。")
        print("      品牌缩写见 product_code_config.json，可自行编辑（如 Amor→AM）。")
        print("示例: python3 assign_product_codes.py main.csv main.csv 20260208")
        sys.exit(1)

    input_path = Path(sys.argv[1])
    output_path = input_path
    scrape_date = None
    if len(sys.argv) >= 3:
        arg2 = str(sys.argv[2]).strip()
        if re.match(r"^\d{8}$", arg2):
            scrape_date = arg2
        else:
            output_path = Path(sys.argv[2])
            if len(sys.argv) >= 4:
                raw = str(sys.argv[3]).strip()
                if re.match(r"^\d{8}$", raw):
                    scrape_date = raw
                else:
                    print(f"⚠ 抓取日期格式应为 YYYYMMDD（如 20260208），已忽略: {raw}")

    if not input_path.exists():
        print(f"❌ 找不到: {input_path}")
        sys.exit(1)

    df = pd.read_csv(input_path).fillna("")
    if "品牌(slug)" not in df.columns:
        print("❌ 主表需包含列: 品牌(slug)")
        sys.exit(1)
    need_created = not scrape_date
    if need_created and "创建时间" not in df.columns:
        print("❌ 未提供抓取日期时，主表需包含列: 创建时间")
        sys.exit(1)

    cfg = load_config()
    brand_codes = cfg.get("brand_codes", {})
    batch_letter = None
    year_letter = None
    month_letter = None
    day_encoded = None

    if scrape_date:
        batch_letter, cfg = get_batch_letter_for_date(scrape_date, cfg)
        year_letter, month_letter, day_encoded = encode_date_secret(scrape_date)
        print(f"   抓取日期 {scrape_date} → 暗号: {year_letter}-{month_letter}-{day_encoded}-{batch_letter}")
        print(f"   解读: {scrape_date[:4]}年={year_letter}, {scrape_date[4:6]}月={month_letter}, {scrape_date[6:8]}日→{day_encoded}, 批次={batch_letter}")

    key_to_seq = defaultdict(lambda: 0)

    def make_code(row):
        slug = str(row.get("品牌(slug)", "")).strip()
        brand_code = brand_slug_to_code(slug, brand_codes)
        if scrape_date and batch_letter:
            # 暗号格式：品牌-年份字母-月份字母-日期+3-批次字母-序号
            key = (brand_code, year_letter, month_letter, day_encoded, batch_letter)
            key_to_seq[key] += 1
            seq = key_to_seq[key]
            return f"{brand_code}-{year_letter}-{month_letter}-{day_encoded}-{batch_letter}-{seq:03d}"
        else:
            created = str(row.get("创建时间", "")).strip()
            y, m = parse_created_date(created)
            if not y or not m:
                y, m = "9999", "99"
            key = (brand_code, y, m)
            key_to_seq[key] += 1
            seq = key_to_seq[key]
            return f"{brand_code}-{y}-{m}-{seq:03d}"

    df["产品编码"] = df.apply(make_code, axis=1)

    if "处理后图片URL" not in df.columns and "处理后PNG_URL" in df.columns:
        pass
    elif "处理后图片URL" not in df.columns:
        df["处理后图片URL"] = ""

    df.to_csv(output_path, index=False, encoding="utf-8")
    print(f"✅ 已写出: {output_path}")
    if scrape_date:
        print(f"   产品编码示例: {df['产品编码'].iloc[0]}")
        print(f"   格式: 品牌-年份字母-月份字母-日期+3-批次字母-序号")
    else:
        print(f"   产品编码示例: {df['产品编码'].iloc[0]} …（格式: 品牌-年-月-序号）")
    print(f"   品牌缩写见 product_code_config.json，可自行编辑。")


if __name__ == "__main__":
    main()
