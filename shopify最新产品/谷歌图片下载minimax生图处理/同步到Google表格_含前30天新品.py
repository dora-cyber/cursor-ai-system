#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
1. 读取 products_for_minimax.csv，按「创建时间」动态计算并增加列「前30天新品」（是/否）
2. 可选：合并 产品编码_处理后图片URL映射.csv 中的 Drive 链接
3. 用本目录的 credentials.json / token.json 在 Google Sheets 中新建表格并写入上述数据

用法：
  python3 同步到Google表格_含前30天新品.py
  python3 同步到Google表格_含前30天新品.py --csv 某表.csv --title "我的产品表"
  python3 同步到Google表格_含前30天新品.py --no-sheets   # 只生成本地 CSV，不同步到 Sheets
"""

from __future__ import annotations

import csv
import sys
from datetime import datetime, timezone, timedelta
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
# 需要 Sheets 权限；若 token 之前只有 drive.file，首次运行会要求重新授权
SCOPES = [
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/spreadsheets",
]
COL_CREATED = "创建时间"
NEW_COL = "前30天新品"
DAYS_NEW = 30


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
            creds.refresh(Request())
        else:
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


def is_new_last_30_days(created_str: str) -> str:
    dt = parse_created(created_str)
    if dt is None:
        return ""
    now = datetime.now(timezone.utc)
    if (now - dt).days <= DAYS_NEW and dt <= now:
        return "是"
    return "否"


def load_mapping_drive_urls(script_dir: Path) -> dict[str, str]:
    """产品编码 -> 处理后图片URL (Drive)"""
    path = script_dir / "产品编码_处理后图片URL映射.csv"
    if not path.exists():
        return {}
    out = {}
    with open(path, "r", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            code = (row.get("产品编码") or "").strip()
            url = (row.get("处理后图片URL") or "").strip()
            if code:
                out[code] = url
    return out


def main():
    import argparse
    parser = argparse.ArgumentParser(description="为产品表增加「前30天新品」并同步到 Google 表格")
    parser.add_argument("--csv", "-i", default="", help="主表 CSV 路径，默认上一级目录的 products_for_minimax.csv")
    parser.add_argument("--title", "-t", default="产品表_前30天新品标记", help="Google 表格标题")
    parser.add_argument("--no-sheets", action="store_true", help="只生成本地 CSV，不同步到 Sheets")
    parser.add_argument("--merge-drive", action="store_true", default=True, help="合并 Drive 链接到表中（默认合并）")
    parser.add_argument("--no-merge-drive", action="store_false", dest="merge_drive", help="不合并 Drive 链接")
    args = parser.parse_args()

    default_csv = SCRIPT_DIR.parent / "products_for_minimax.csv"
    csv_path = Path(args.csv) if args.csv else default_csv
    if not csv_path.exists():
        print(f"❌ 找不到 CSV: {csv_path}")
        sys.exit(1)

    # 读取主表
    rows = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        for r in reader:
            rows.append(r)

    if not rows:
        print("❌ CSV 无数据行")
        sys.exit(1)

    # 插入「前30天新品」列（紧接在「创建时间」后）
    if COL_CREATED in fieldnames:
        idx = fieldnames.index(COL_CREATED) + 1
        if NEW_COL not in fieldnames:
            fieldnames.insert(idx, NEW_COL)
    else:
        fieldnames = fieldnames + [NEW_COL]

    drive_urls = load_mapping_drive_urls(SCRIPT_DIR) if args.merge_drive else {}
    if args.merge_drive and drive_urls:
        if "处理后图片URL" not in fieldnames:
            fieldnames.append("处理后图片URL")

    for r in rows:
        r[NEW_COL] = is_new_last_30_days(r.get(COL_CREATED, ""))
        if args.merge_drive and drive_urls:
            code = (r.get("产品编码") or "").strip()
            r["处理后图片URL"] = drive_urls.get(code, r.get("处理后图片URL", ""))

    # 写回本地 CSV（带新列）
    out_csv = SCRIPT_DIR / "products_for_minimax_前30天新品标记.csv"
    with open(out_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"✅ 已生成本地表: {out_csv}")

    if args.no_sheets:
        return

    if not HAS_GOOGLE:
        print("❌ 请安装: pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client")
        sys.exit(1)

    creds = get_credentials(SCRIPT_DIR)
    service = build("sheets", "v4", credentials=creds)

    # 新建表格
    body = {"properties": {"title": args.title}}
    res = service.spreadsheets().create(body=body).execute()
    sheet_id = res["spreadsheetId"]
    sheet_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/edit"

    # 写入数据：首行表头 + 数据行（按 fieldnames 顺序）
    values = [fieldnames]
    for r in rows:
        values.append([r.get(f, "") for f in fieldnames])

    end_row = len(values)

    def col_letter(n: int) -> str:
        s = ""
        while n > 0:
            n, r = divmod(n - 1, 26)
            s = chr(65 + r) + s
        return s or "A"

    range_name = f"Sheet1!A1:{col_letter(len(fieldnames))}{end_row}"

    service.spreadsheets().values().update(
        spreadsheetId=sheet_id,
        range=range_name,
        valueInputOption="USER_ENTERED",
        body={"values": values},
    ).execute()

    print(f"✅ 已同步到 Google 表格: {sheet_url}")


if __name__ == "__main__":
    main()
