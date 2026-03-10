#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从「品牌上传信息表格」中提取「定时抓取=是」的品牌，生成子表供定时任务使用。

用法：
  python3 extract_scheduled_brands.py 品牌上传信息表格.csv
  python3 extract_scheduled_brands.py 品牌上传信息表格.csv --cycle 每周   # 只提取「抓取周期=每周」的
  python3 extract_scheduled_brands.py 品牌上传信息表格.csv -o 本周待抓品牌.csv

输出：默认 定时待抓品牌.csv，格式与 phase0 输入兼容（品牌名+域名）。
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

BRAND_KEYS = ["品牌名", "品牌", "品牌名称", "brand_name", "brand", "名称", "name"]
DOMAIN_KEYS = ["域名", "官网", "url", "link", "网站", "domain", "website"]
SCHEDULE_COL = "定时抓取"
CYCLE_COL = "抓取周期"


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
            v = str(row[k]).strip()
            if v and "." in v and " " not in v and not v.startswith("#"):
                # 提取纯域名（去协议、路径）
                raw = v if v.startswith(("http://", "https://")) else "https://" + v
                domain = raw.split("//")[-1].split("/")[0].split(":")[0].lower()
                break
    return brand, domain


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
    output_path: str = "定时待抓品牌.csv",
    cycle_filter: str | None = None,
) -> None:
    df = load_table(input_path)
    rows = df.to_dict("records")

    # 确定「定时抓取」列
    schedule_col = None
    for c in df.columns:
        if c.strip() == SCHEDULE_COL or c.lower() in ("定时抓取", "scheduled", "定时"):
            schedule_col = c
            break
    if schedule_col is None:
        schedule_col = SCHEDULE_COL
        if schedule_col not in df.columns:
            df[SCHEDULE_COL] = "否"

    # 确定「抓取周期」列
    cycle_col = None
    for c in df.columns:
        if c.strip() == CYCLE_COL or c.lower() in ("抓取周期", "cycle", "周期"):
            cycle_col = c
            break
    if cycle_col is None:
        cycle_col = CYCLE_COL

    # 筛选：定时抓取=是
    scheduled = []
    for row in rows:
        val = str(row.get(schedule_col, "")).strip().lower()
        if val not in ("是", "yes", "1", "true", "y"):
            continue
        cycle_val = str(row.get(cycle_col, "")).strip() if cycle_col in row else ""
        if cycle_filter and cycle_val != cycle_filter:
            continue
        brand, domain = get_brand_and_domain(row)
        if not brand and not domain:
            continue
        if not brand:
            brand = domain or "未知"
        scheduled.append({
            "品牌名": brand,
            "域名": domain if domain else "",
            "抓取周期": cycle_val,
        })

    out_df = pd.DataFrame(scheduled)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(output_path, index=False, encoding="utf-8")
    print(f"✅ 已提取 {len(scheduled)} 个定时品牌 → {output_path}")
    if not scheduled:
        print("   （无「定时抓取=是」的品牌）")


def main():
    parser = argparse.ArgumentParser(description="从品牌表提取定时抓取品牌")
    parser.add_argument("input", help="品牌上传信息表格路径（CSV/Excel）")
    parser.add_argument("-o", "--output", default="定时待抓品牌.csv", help="输出 CSV 路径")
    parser.add_argument("--cycle", default=None, help="只提取指定抓取周期的品牌，如：每周、每月")
    args = parser.parse_args()
    run(args.input, args.output, args.cycle)


if __name__ == "__main__":
    main()
