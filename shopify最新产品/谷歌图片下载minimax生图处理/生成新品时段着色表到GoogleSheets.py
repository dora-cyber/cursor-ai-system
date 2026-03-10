#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
读取 CSV（如 products_classified_for_dashboard.csv 或 products_dashboard_result.csv），
按「创建时间」动态计算新品时段：
  - 前30天：黄色背景
  - 30-90天：绿色背景
  - 90+天：白色（默认）
在 Google Sheets 中新建表格，写入数据并应用上述条件格式。
用本目录 credentials.json / token.json 授权。

用法：
  python3 生成新品时段着色表到GoogleSheets.py
  python3 生成新品时段着色表到GoogleSheets.py --csv products_dashboard_result.csv --title "产品Dashboard"
"""

from __future__ import annotations

import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    HAS_GOOGLE = True
except ImportError:
    HAS_GOOGLE = False

SCRIPT_DIR = Path(__file__).resolve().parent
SCOPES = [
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/spreadsheets",
]
COL_CREATED = "创建时间"
COL_SEGMENT = "新品时段"


def find_credentials_json(dir_path: Path) -> Path | None:
    for f in dir_path.iterdir():
        if f.suffix.lower() != ".json" or f.name == "token.json":
            continue
        if f.name == "credentials.json":
            return f
        if f.name.startswith("client_secret_") and "apps.googleusercontent.com" in f.name:
            return f
    return None


def get_credentials(script_dir: Path):
    token_path = script_dir / "token.json"
    cred_path = find_credentials_json(script_dir)
    if not cred_path or not cred_path.exists():
        print("❌ 未找到 credentials.json 或 client_secret_*.json")
        sys.exit(1)
    creds = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                creds = None
        if not creds or not creds.valid:
            flow = InstalledAppFlow.from_client_secrets_file(str(cred_path), SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_path, "w") as f:
            f.write(creds.to_json())
    return creds


def parse_created(s: str) -> datetime | None:
    if not (s or "").strip():
        return None
    s = s.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        else:
            dt = dt.astimezone(timezone.utc)
        return dt
    except Exception:
        return None


def get_segment(created_str: str) -> str:
    """前30天 | 30-90天 | 90+天"""
    dt = parse_created(created_str)
    if dt is None:
        return "90+天"
    now = datetime.now(timezone.utc)
    days = (now - dt).days
    if days <= 30 and dt <= now:
        return "前30天"
    if days <= 90:
        return "30-90天"
    return "90+天"


def col_letter(n: int) -> str:
    s = ""
    while n > 0:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s or "A"


def main():
    import argparse
    parser = argparse.ArgumentParser(description="CSV → Google Sheets，按新品时段黄/绿/白着色")
    parser.add_argument("--csv", "-i", default="", help="CSV 路径")
    parser.add_argument("--title", "-t", default="产品表_新品时段着色", help="表格标题")
    args = parser.parse_args()

    for p in [
        Path(args.csv) if args.csv else None,
        SCRIPT_DIR.parent / "products_dashboard_result (1).csv",
        SCRIPT_DIR.parent / "products_dashboard_result.csv",
        SCRIPT_DIR.parent / "products_classified_for_dashboard.csv",
        SCRIPT_DIR.parent / "products_for_minimax.csv",
    ]:
        if p and p.exists():
            csv_path = p
            break
    else:
        print("❌ 未找到 CSV，请指定 --csv 路径")
        sys.exit(1)

    rows = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        for r in reader:
            rows.append(r)

    if not rows:
        print("❌ CSV 无数据")
        sys.exit(1)

    if COL_CREATED not in fieldnames:
        print(f"❌ CSV 需含列「{COL_CREATED}」")
        sys.exit(1)

    if COL_SEGMENT not in fieldnames:
        idx = fieldnames.index(COL_CREATED) + 1
        fieldnames.insert(idx, COL_SEGMENT)
    for r in rows:
        r[COL_SEGMENT] = get_segment(r.get(COL_CREATED, ""))

    if not HAS_GOOGLE:
        print("❌ 需安装: pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client")
        sys.exit(1)

    creds = get_credentials(SCRIPT_DIR)
    service = build("sheets", "v4", credentials=creds)

    body = {"properties": {"title": args.title}}
    res = service.spreadsheets().create(body=body).execute()
    sheet_id = res["spreadsheetId"]
    sheet_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/edit"

    values = [fieldnames]
    for r in rows:
        values.append([r.get(f, "") for f in fieldnames])

    end_row = len(values)
    num_cols = len(fieldnames)
    seg_idx = fieldnames.index(COL_SEGMENT)
    seg_col = col_letter(seg_idx + 1)

    range_name = f"Sheet1!A1:{col_letter(num_cols)}{end_row}"
    service.spreadsheets().values().update(
        spreadsheetId=sheet_id,
        range=range_name,
        valueInputOption="USER_ENTERED",
        body={"values": values},
    ).execute()

    requests = []
    data_range = {"sheetId": 0, "startRowIndex": 1, "endRowIndex": end_row, "startColumnIndex": 0, "endColumnIndex": num_cols}

    def add_rule(formula: str, r: float, g: float, b: float):
        requests.append({
            "addConditionalFormatRule": {
                "rule": {
                    "ranges": [data_range],
                    "booleanRule": {
                        "condition": {"type": "CUSTOM_FORMULA", "values": [{"userEnteredValue": formula}]},
                        "format": {"backgroundColor": {"red": r, "green": g, "blue": b}},
                    },
                },
                "index": 0,
            }
        })

    add_rule(f'=${seg_col}2="前30天"', 1, 1, 0)
    add_rule(f'=${seg_col}2="30-90天"', 0, 1, 0)

    service.spreadsheets().batchUpdate(
        spreadsheetId=sheet_id,
        body={"requests": requests},
    ).execute()

    print(f"✅ 已生成: {sheet_url}")
    print("  前30天=黄色 | 30-90天=绿色 | 90+天=白色")


if __name__ == "__main__":
    main()
