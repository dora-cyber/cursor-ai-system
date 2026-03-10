#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
使用 Lusha API 对三份假睫毛客户 Excel 进行邮箱补全：
- 导入：假睫毛客户精筛表、全球未收录假睫毛大客户、现有假睫毛客户公司画像汇总
- 筛选：没有邮箱 或 没有目标品牌的品牌方 的记录
- 调用 Lusha GET /v2/person 按 姓名+公司 查询邮箱并写回

使用前：pip install pandas openpyxl requests
运行：python lusha_enrich_emails.py
或：LUSHA_API_KEY=你的key python lusha_enrich_emails.py
"""

import os
import sys
import time
import requests
import pandas as pd
from pathlib import Path
from urllib.parse import quote

# 三份 Excel 的默认路径（可被环境变量覆盖）
DEFAULT_BASE = Path(
    os.environ.get(
        "LUSHA_EXCEL_BASE",
        "/Users/dora/Library/Application Support/Claude/local-agent-mode-sessions"
        "/aace4a35-a5bb-4b99-b5ab-d144fa9c7849/15afe177-418a-4939-9283-451d6f3aff0e"
        "/local_ce66712d-d872-4f0f-bfd3-d6a24a717e23/outputs",
    )
)
FILES = [
    "假睫毛客户精筛表.xlsx",
    "全球未收录假睫毛大客户.xlsx",
    "现有假睫毛客户公司画像汇总.xlsx",
]

# Lusha API
LUSHA_API_KEY = os.environ.get("LUSHA_API_KEY", "bc940134-367e-461d-8546-e869f0e4e6cc")
LUSHA_PERSON_URL = "https://api.lusha.com/v2/person"

# 可能表示「邮箱」的列名（任一个匹配即视为有邮箱）
EMAIL_COLUMNS = ["邮箱", "email", "Email", "EMAIL", "联系邮箱", "品牌方邮箱", "联系人邮箱"]
# 可能表示「公司」的列名
COMPANY_COLUMNS = ["公司", "公司名称", "company", "Company", "COMPANY", "企业名称", "客户公司"]
# 可能表示「姓名」的列名（全名或 姓+名）
NAME_COLUMNS = ["姓名", "联系人", "联系人姓名", "name", "Name", "fullName", "品牌方", "决策人", "负责人"]
FIRST_NAME_COLUMNS = ["名", "firstName", "First Name"]
LAST_NAME_COLUMNS = ["姓", "lastName", "Last Name"]
# 目标品牌 / 品牌方相关（没有则需查询）
BRAND_OWNER_COLUMNS = ["品牌方", "品牌方邮箱", "目标品牌联系人", "目标品牌", "品牌负责人"]


def normalize_col(s):
    if pd.isna(s):
        return ""
    return str(s).strip()


def find_column(row_series, candidates, df_columns):
    """在表头中找第一个匹配的列名，返回列名或 None。"""
    for col in df_columns:
        if normalize_col(col) in candidates:
            return col
    return None


def get_email_col(df):
    return find_column(None, EMAIL_COLUMNS, df.columns.tolist())


def get_company_col(df):
    return find_column(None, COMPANY_COLUMNS, df.columns.tolist())


def get_name_cols(df):
    """返回 (full_name_col, first_name_col, last_name_col)，可能为 None。"""
    cols = df.columns.tolist()
    full = find_column(None, NAME_COLUMNS, cols)
    first = find_column(None, FIRST_NAME_COLUMNS, cols)
    last = find_column(None, LAST_NAME_COLUMNS, cols)
    return full, first, last


def get_brand_owner_col(df):
    return find_column(None, BRAND_OWNER_COLUMNS, df.columns.tolist())


def has_email(row, email_col):
    if not email_col:
        return False
    v = row.get(email_col)
    return bool(normalize_col(v))


def has_brand_owner(row, brand_col, email_col_for_brand):
    """若有「品牌方」相关列且该列为空，或品牌方邮箱为空，则视为没有品牌方。"""
    if brand_col and normalize_col(row.get(brand_col, "")):
        return True
    if email_col_for_brand and normalize_col(row.get(email_col_for_brand, "")):
        return True
    return False


def need_enrich(row, email_col, brand_col, brand_email_col):
    no_email = not has_email(row, email_col)
    no_brand = not has_brand_owner(row, brand_col, brand_email_col)
    return no_email or no_brand


def parse_full_name(full_name):
    """按空格/逗号或中文拆成 first/last，满足 Lusha 需 firstName+lastName。"""
    s = normalize_col(full_name)
    if not s:
        return None, None
    parts = s.replace("，", " ").replace(",", " ").split()
    if len(parts) >= 2:
        return parts[0], " ".join(parts[1:])
    # 中文单名：姓+名 或 仅一名
    if len(s) >= 2:
        return s[0], s[1:]
    return s, s  # 单字时 first=last 以满足 API 必填


def lusha_search_person(api_key, first_name, last_name, company_name=None, company_domain=None):
    """GET /v2/person。返回 (email_primary, all_emails, raw_contact) 或 (None, [], None)。"""
    params = {}
    if first_name:
        params["firstName"] = first_name
    if last_name:
        params["lastName"] = last_name
    if company_name:
        params["companyName"] = company_name
    if company_domain:
        params["companyDomain"] = company_domain

    if not (params.get("firstName") and params.get("lastName") and (params.get("companyName") or params.get("companyDomain"))):
        return None, [], None, ""

    headers = {"api_key": api_key, "Content-Type": "application/json"}
    try:
        r = requests.get(LUSHA_PERSON_URL, params=params, headers=headers, timeout=30)
    except Exception as e:
        print(f"  [Lusha 请求异常] {e}", file=sys.stderr)
        return None, [], None, ""

    if r.status_code != 200:
        print(f"  [Lusha HTTP {r.status_code}] {r.text[:200]}", file=sys.stderr)
        return None, [], None, ""

    data = r.json()
    contact = data.get("contact") or {}
    err = contact.get("error")
    if err:
        print(f"  [Lusha 无数据] {err.get('message', err)}", file=sys.stderr)
        return None, [], None, ""

    cdata = contact.get("data") or {}
    emails = cdata.get("emailAddresses") or cdata.get("emails") or []
    if isinstance(emails, list) and emails and isinstance(emails[0], dict):
        addrs = [e.get("email") or e.get("address") for e in emails if e.get("email") or e.get("address")]
    elif isinstance(emails, list):
        addrs = [e for e in emails if isinstance(e, str)]
    else:
        addrs = []
    primary = addrs[0] if addrs else None
    # 公司名：优先用 Lusha 返回的，否则用请求时的 company_name
    lusha_company = (cdata.get("company") or {}).get("name") or cdata.get("companyName") or ""
    return primary, addrs, cdata, lusha_company


def load_sheet(path, sheet=0):
    xl = pd.ExcelFile(path, engine="openpyxl")
    if isinstance(sheet, int):
        return xl.parse(xl.sheet_names[sheet])
    return xl.parse(sheet)


def run():
    base = Path(DEFAULT_BASE)
    all_dfs = []
    all_need_enrich = []  # (file_idx, df_idx, row_series, email_col, company_col, full_col, first_col, last_col, brand_col, brand_email_col)

    for file_idx, filename in enumerate(FILES):
        path = base / filename
        if not path.exists():
            print(f"跳过（文件不存在）: {path}", file=sys.stderr)
            continue
        try:
            df = load_sheet(path)
        except Exception as e:
            print(f"读取失败 {path}: {e}", file=sys.stderr)
            continue

        df = df.astype(str).replace("nan", "")
        email_col = get_email_col(df)
        company_col = get_company_col(df)
        full_col, first_col, last_col = get_name_cols(df)
        brand_col = get_brand_owner_col(df)
        brand_email_col = get_email_col(df)  # 若表里品牌方邮箱单独一列，可再映射

        print(f"\n文件: {filename}")
        print(f"  列: 邮箱={email_col}, 公司={company_col}, 姓名={full_col or first_col or last_col}, 品牌方={brand_col}")

        for i, row in df.iterrows():
            if not need_enrich(row, email_col, brand_col, brand_email_col):
                continue
            company_name = normalize_col(row.get(company_col, "")) if company_col else ""
            full_name = normalize_col(row.get(full_col, "")) if full_col else ""
            first_name = normalize_col(row.get(first_col, "")) if first_col else None
            last_name = normalize_col(row.get(last_col, "")) if last_col else None
            if not first_name and full_name:
                first_name, last_name = parse_full_name(full_name)
            if not (first_name and (company_name or last_name)):
                continue
            if not last_name:
                last_name = company_name or ""
            all_need_enrich.append(
                (file_idx, filename, i, row, df, email_col, company_col, full_col, first_col, last_col, brand_col)
            )

        df["_source_file"] = filename
        # 确保有 Lusha 抓取结果列，用于存放 API 返回的公司和邮箱
        if "Lusha公司" not in df.columns:
            df.insert(len(df.columns), "Lusha公司", "")
        if "Lusha邮箱" not in df.columns:
            df.insert(len(df.columns), "Lusha邮箱", "")
        all_dfs.append((filename, df))

    if not all_need_enrich:
        print("\n没有需要补全邮箱的记录。")
        return

    print(f"\n共 {len(all_need_enrich)} 条需要向 Lusha 查询邮箱。")

    # 逐条请求并写回邮箱
    for file_idx, filename, row_idx, row, df, email_col, company_col, full_col, first_col, last_col, brand_col in all_need_enrich:
        first_name = (normalize_col(row.get(first_col, "")) if first_col else "") or (parse_full_name(row.get(full_col, ""))[0] if full_col else "")
        last_name = (normalize_col(row.get(last_col, "")) if last_col else "") or (parse_full_name(row.get(full_col, ""))[1] if full_col else "")
        company_name = normalize_col(row.get(company_col, "")) if company_col else ""
        if not first_name:
            first_name = last_name or "?"
            last_name = company_name or ""

        primary, all_emails, cdata, lusha_company = lusha_search_person(
            LUSHA_API_KEY, first_name, last_name, company_name=company_name or None
        )
        # 把 Lusha 抓到的公司和邮箱写入表格（Lusha公司、Lusha邮箱 两列）
        if row_idx in df.index:
            company_to_save = lusha_company if lusha_company else company_name
            df.loc[row_idx, "Lusha公司"] = company_to_save
            df.loc[row_idx, "Lusha邮箱"] = primary if primary else ""
            if primary and email_col:
                df.loc[row_idx, email_col] = primary
            if primary or company_to_save:
                print(f"  写入表格: 公司={company_to_save} | 邮箱={primary or '(未查到)'}")
        time.sleep(0.5)

    # 写回每个文件到同目录下的 _enriched 版本
    out_base = base / "lusha_enriched"
    out_base.mkdir(parents=True, exist_ok=True)
    for filename, df in all_dfs:
        out_path = out_base / filename.replace(".xlsx", "_enriched.xlsx")
        df.drop(columns=["_source_file"], axis=1, inplace=True, errors="ignore")
        df.to_excel(out_path, index=False, engine="openpyxl")
        print(f"已写入: {out_path}")

    print("\n完成。")


if __name__ == "__main__":
    run()
