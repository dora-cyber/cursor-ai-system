#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Workflow Phase 0：链接真实有效性 + 假睫毛品类筛查 → 筛出「有效且做假睫毛」的品牌

输入：你上传的表格（CSV/Excel），至少包含品牌名 + 域名/官网/链接 之一。
步骤：
  1. 从表格中解析品牌名、域名（支持 域名 / 官网 / url / link 等列名）
  2. 链接真实有效性：请求 products.json → 若 200 且含 "products" → 视为 Shopify 有效站
  3. 信息有效性（是否做假睫毛）：请求 collections.json → 若分类标题/handle 命中假睫毛关键词 → 保留
  4. 仅通过上述两步的品牌写入有效表，供 Phase 1 使用

输出文件：
  - phase0_valid_brands.csv   （有效且做假睫毛的品牌）
  - phase0_failed.csv         （未通过筛查的行 + 失败原因）
  - phase0_summary.txt        （统计：总数 / 通过 / 失败）
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import requests

# 默认请求头，模拟浏览器
DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
}

# 支持的「品牌名」列名（按优先级）
BRAND_NAME_KEYS = ["品牌名", "品牌", "品牌名称", "brand_name", "brand", "名称", "name"]

# 支持的「域名/链接」列名（按优先级）
DOMAIN_URL_KEYS = ["域名", "官网", "url", "link", "网站", "domain", "website"]

# 假睫毛品类关键词（分类标题或 handle 命中任一即视为「做假睫毛」）
LASH_KEYWORDS = [
    "lash", "lashes", "eyelash", "eyelashes", "false lash", "fake lash",
    "mink", "strip lash", "cluster lash", "magnetic lash", "wispy", "volume",
    "假睫毛", "睫毛", "eyelash extension", "lash extension",
]


def normalize_domain(raw: str) -> str | None:
    """从用户输入的「域名」或「完整 URL」中提取纯域名（host，小写，无协议无路径）。"""
    if not raw or not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s:
        return None
    if not s.startswith(("http://", "https://")):
        s = "https://" + s
    try:
        parsed = urlparse(s)
        host = (parsed.netloc or parsed.path or "").strip().lower()
        if not host:
            return None
        # 去掉端口
        if ":" in host:
            host = host.split(":")[0]
        return host
    except Exception:
        return None


def get_brand_and_domain(row: dict) -> tuple[str, str | None]:
    """从一行数据中取出品牌名和域名。返回 (品牌名, 域名)，域名缺失时为 None。"""
    brand = ""
    for k in BRAND_NAME_KEYS:
        if k in row and pd.notna(row[k]):
            brand = str(row[k]).strip()
            break
    if not brand:
        # 兜底：用第一列非空字符串
        for v in row.values():
            if pd.notna(v) and str(v).strip():
                brand = str(v).strip()
                break
    domain = None
    for k in DOMAIN_URL_KEYS:
        if k in row and pd.notna(row[k]):
            domain = normalize_domain(str(row[k]))
            if domain:
                break
    if not domain:
        # 兜底：任意列看起来像域名（含点、无空格）
        for v in row.values():
            if pd.notna(v):
                v = str(v).strip()
                if "." in v and " " not in v and not v.startswith("#"):
                    domain = normalize_domain(v)
                    if domain:
                        break
    return brand, domain


def check_shopify_valid(domain: str, timeout: int = 12) -> dict:
    """
    请求 https://{domain}/products.json，判断是否为可用的 Shopify 店铺。
    返回：{
        "url": str,
        "status_code": int | None,
        "is_accessible": bool,
        "is_shopify": bool,
        "可抓取": bool,
        "error": str  # 空表示无错误
    }
    """
    url = f"https://{domain}/products.json"
    result = {
        "url": url,
        "status_code": None,
        "is_accessible": False,
        "is_shopify": False,
        "可抓取": False,
        "error": "",
    }
    try:
        resp = requests.get(
            url,
            headers=DEFAULT_HEADERS,
            timeout=timeout,
            allow_redirects=True,
        )
        result["status_code"] = resp.status_code
        if resp.status_code != 200:
            result["error"] = f"HTTP {resp.status_code}"
            return result
        result["is_accessible"] = True
        # 检查是否为合法 JSON 且含 "products"
        try:
            data = resp.json()
        except Exception as e:
            result["error"] = f"非 JSON: {e}"
            return result
        if not isinstance(data, dict):
            result["error"] = "响应不是 JSON 对象"
            return result
        if "products" not in data:
            result["error"] = "响应中无 products 键"
            return result
        if not isinstance(data["products"], list):
            result["error"] = "products 不是数组"
            return result
        result["is_shopify"] = True
        result["可抓取"] = True
        return result
    except requests.exceptions.Timeout:
        result["error"] = "请求超时"
        return result
    except requests.exceptions.ConnectionError as e:
        result["error"] = f"连接失败: {e}"
        return result
    except Exception as e:
        result["error"] = str(e)
        return result


def check_has_lash_category(domain: str, timeout: int = 10) -> tuple[bool, str]:
    """
    请求 https://{domain}/collections.json，检查是否有假睫毛相关分类。
    返回 (是否命中假睫毛品类, 失败原因或空字符串)。
    """
    url = f"https://{domain}/collections.json"
    try:
        resp = requests.get(
            url,
            headers=DEFAULT_HEADERS,
            timeout=timeout,
            allow_redirects=True,
        )
        if resp.status_code != 200:
            return False, f"collections HTTP {resp.status_code}"
        try:
            data = resp.json()
        except Exception as e:
            return False, f"collections 非 JSON: {e}"
        if not isinstance(data, dict) or "collections" not in data:
            return False, "collections 中无 collections 键"
        colls = data.get("collections") or []
        if not isinstance(colls, list):
            return False, "collections 不是数组"
        # 收集所有可匹配文本：title + handle
        texts = []
        for c in colls:
            if isinstance(c, dict):
                if c.get("title"):
                    texts.append(str(c["title"]).lower())
                if c.get("handle"):
                    texts.append(str(c["handle"]).lower())
        combined = " ".join(texts)
        for kw in LASH_KEYWORDS:
            if kw.lower() in combined:
                return True, ""
        return False, "未发现假睫毛相关分类"
    except requests.exceptions.Timeout:
        return False, "collections 请求超时"
    except requests.exceptions.ConnectionError as e:
        return False, f"collections 连接失败: {e}"
    except Exception as e:
        return False, str(e)


def load_input_table(path: str) -> pd.DataFrame:
    """支持 CSV 或 Excel。"""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"文件不存在: {path}")
    suf = p.suffix.lower()
    if suf == ".csv":
        return pd.read_csv(path, encoding="utf-8", on_bad_lines="skip")
    if suf in (".xlsx", ".xls"):
        return pd.read_excel(path)
    # 默认按 CSV 试
    return pd.read_csv(path, encoding="utf-8", on_bad_lines="skip")


def run_phase0(
    input_path: str,
    output_valid: str = "phase0_valid_brands.csv",
    output_failed: str = "phase0_failed.csv",
    output_summary: str = "phase0_summary.txt",
    timeout: int = 12,
    max_rows: int | None = None,
    skip_lash_check: bool = False,
) -> None:
    """
    执行 Phase 0 筛查逻辑，写出有效品牌表、失败表、汇总。
    """
    df = load_input_table(input_path)
    # 统一成「行字典」列表，便于兼容各种列名
    rows = df.to_dict("records")
    if max_rows:
        rows = rows[:max_rows]

    valid_rows = []
    failed_rows = []

    for i, row in enumerate(rows):
        brand, domain = get_brand_and_domain(row)
        if not domain:
            failed_rows.append({
                **{k: v for k, v in row.items()},
                "筛查结果": "无有效域名",
                "error": "无法从行中解析出域名/链接",
            })
            continue
        if not brand:
            brand = domain  # 用域名当品牌名

        check = check_shopify_valid(domain, timeout=timeout)
        if not check["可抓取"]:
            failed_rows.append({
                **{k: v for k, v in row.items()},
                "筛查结果": "未通过",
                "error": check["error"] or "未知",
                "status_code": check["status_code"],
            })
            continue

        # 信息有效性：是否做假睫毛（可跳过）
        if not skip_lash_check:
            has_lash, lash_reason = check_has_lash_category(domain, timeout=min(timeout, 10))
            if not has_lash:
                failed_rows.append({
                    **{k: v for k, v in row.items()},
                    "筛查结果": "非假睫毛品类",
                    "error": lash_reason or "未发现假睫毛相关分类",
                    "status_code": check["status_code"],
                })
                continue

        valid_rows.append({
            "品牌名": brand,
            "域名": domain,
            "url": check["url"],
            "status_code": check["status_code"],
            "is_accessible": check["is_accessible"],
            "可抓取": check["可抓取"],
            "error": check["error"] or "",
        })

    # 写出有效品牌表（与 url_check_results.csv 格式一致，供 Phase 1 使用）
    out_cols = ["品牌名", "域名", "url", "status_code", "is_accessible", "可抓取", "error"]
    Path(output_valid).parent.mkdir(parents=True, exist_ok=True)
    if valid_rows:
        pd.DataFrame(valid_rows).to_csv(output_valid, index=False, encoding="utf-8")
        print(f"✅ 有效品牌已写入: {output_valid} （共 {len(valid_rows)} 条）")
    else:
        pd.DataFrame(columns=out_cols).to_csv(output_valid, index=False, encoding="utf-8")
        print(f"⚠️ 无有效品牌，已写入空表: {output_valid}")

    # 写出失败表（保留原始列 + 筛查结果、error）
    if failed_rows:
        pd.DataFrame(failed_rows).to_csv(output_failed, index=False, encoding="utf-8")
        print(f"📋 未通过筛查已写入: {output_failed} （共 {len(failed_rows)} 条）")
    else:
        print("📋 无失败记录，不生成 phase0_failed.csv")

    # 汇总
    total = len(rows)
    lash_note = "（已含「是否做假睫毛」筛查）" if not skip_lash_check else "（已跳过假睫毛筛查）"
    summary_lines = [
        "Phase 0 链接真实有效性 + 假睫毛品类筛查 - 汇总",
        "=" * 50,
        f"输入文件: {input_path}",
        f"总行数:   {total}",
        f"通过:     {len(valid_rows)} （有效且做假睫毛品牌，可进入 Phase 1）{lash_note}",
        f"未通过:   {len(failed_rows)}",
        "",
        f"有效品牌表: {output_valid}",
        f"失败记录表: {output_failed}",
    ]
    summary_text = "\n".join(summary_lines)
    with open(output_summary, "w", encoding="utf-8") as f:
        f.write(summary_text)
    print(f"📄 汇总已写入: {output_summary}")
    print("\n" + summary_text)


def main():
    parser = argparse.ArgumentParser(
        description="Workflow Phase 0：链接真实有效性筛查，筛出有效品牌（供 Phase 1 使用）"
    )
    parser.add_argument(
        "input",
        help="输入表格路径（CSV 或 Excel）。表中需有品牌名 + 域名/官网/url 等列。",
    )
    parser.add_argument(
        "-o", "--output-valid",
        default="phase0_valid_brands.csv",
        help="有效品牌输出 CSV（默认: phase0_valid_brands.csv）",
    )
    parser.add_argument(
        "--output-failed",
        default="phase0_failed.csv",
        help="未通过筛查输出 CSV（默认: phase0_failed.csv）",
    )
    parser.add_argument(
        "--output-summary",
        default="phase0_summary.txt",
        help="汇总文本（默认: phase0_summary.txt）",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=12,
        help="单次请求超时秒数（默认: 12）",
    )
    parser.add_argument(
        "--max-rows",
        type=int,
        default=None,
        help="仅处理前 N 行（测试用）",
    )
    parser.add_argument(
        "--skip-lash-check",
        action="store_true",
        help="跳过「是否做假睫毛」筛查，只保留 Shopify 有效站",
    )
    args = parser.parse_args()

    run_phase0(
        input_path=args.input,
        output_valid=args.output_valid,
        output_failed=args.output_failed,
        output_summary=args.output_summary,
        timeout=args.timeout,
        max_rows=args.max_rows,
        skip_lash_check=args.skip_lash_check,
    )


if __name__ == "__main__":
    main()
