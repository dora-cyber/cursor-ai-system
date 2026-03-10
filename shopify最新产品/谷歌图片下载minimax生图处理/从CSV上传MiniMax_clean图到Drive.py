#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从多个品牌 CSV 读取 MiniMax clean 图 URL，直接拉取到内存并上传到 Google Drive。
不保存到本地。目标：My Drive / MiniMax可用图_日期 / 品牌名 / 文件名

用法:
  python3 从CSV上传MiniMax_clean图到Drive.py
  python3 从CSV上传MiniMax_clean图到Drive.py --csv /path/xx.csv /path/yy.csv
"""

import csv
import io
import mimetypes
import re
import urllib.request
from pathlib import Path

# CSV 路径 -> 品牌文件夹名（在 Drive 中显示）
DEFAULT_CSVS = {
    "/Users/dora/Downloads/unicorncosmetics_urls.csv": "Unicorn Cosmetics",
    "/Users/dora/Downloads/prettyinthecity_urls.csv": "Pretty In The City",
    "/Users/dora/Downloads/lillylashes_urls (2).csv": "Lilly Lashes",
    "/Users/dora/Downloads/flutterhabit_urls (1).csv": "Flutter Habit",
}


def fetch_url_to_memory(url: str) -> bytes | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read()
    except Exception:
        return None


def get_mime(filename: str) -> str:
    return mimetypes.guess_type(filename)[0] or "image/jpeg"


def main():
    import argparse
    from datetime import datetime

    parser = argparse.ArgumentParser(description="从 CSV 读取 URL，直接上传到 Google Drive")
    parser.add_argument("--csv", nargs="+", default=[], help="CSV 文件路径，可多个。不指定则用默认 4 个")
    parser.add_argument("--batch", default="", help="Drive 总文件夹名，默认 MiniMax可用图_YYYYMMDD")
    args = parser.parse_args()

    if args.csv:
        csv_map = {}
        for p in args.csv:
            name = Path(p).stem
            brand = re.sub(r"\s*\(\d+\)\s*", " ", name).replace("_urls", "").replace("_", " ").strip()
            brand = brand.title()
            csv_map[p] = brand
    else:
        csv_map = DEFAULT_CSVS

    script_dir = Path(__file__).resolve().parent
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaIoBaseUpload
    except ImportError:
        print("❌ 需安装: pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client")
        return

    def find_creds(d):
        for f in d.iterdir():
            if f.suffix.lower() != ".json" or f.name == "token.json":
                continue
            if f.name == "credentials.json" or (f.name.startswith("client_secret_") and "googleusercontent" in f.name):
                return f
        return None

    def get_drive():
        token_p = script_dir / "token.json"
        cred_p = find_creds(script_dir)
        if not cred_p or not cred_p.exists():
            raise FileNotFoundError("未找到 credentials.json")
        creds = None
        if token_p.exists():
            creds = Credentials.from_authorized_user_file(str(token_p), ["https://www.googleapis.com/auth/drive.file"])
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(str(cred_p), ["https://www.googleapis.com/auth/drive.file"])
                creds = flow.run_local_server(port=0)
            with open(token_p, "w") as f:
                f.write(creds.to_json())
        return build("drive", "v3", credentials=creds)

    def get_or_create_folder(drive, parent, name):
        safe = (name or "").replace("\\", "\\\\").replace("'", "\\'")
        q = f"'{parent}' in parents and name = '{safe}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
        r = drive.files().list(q=q, fields="files(id)").execute()
        fs = r.get("files", [])
        if fs:
            return fs[0]["id"]
        m = {"name": name, "mimeType": "application/vnd.google-apps.folder", "parents": [parent]}
        return drive.files().create(body=m, fields="id").execute().get("id")

    drive = get_drive()
    batch_name = args.batch or f"MiniMax可用图_{datetime.now():%Y%m%d}"
    batch_id = get_or_create_folder(drive, "root", batch_name)
    print(f"📁 目标: My Drive / {batch_name}")
    print("从 CSV 拉取 URL → 直接上传 Drive，不保存到本地\n")

    total_ok, total_fail = 0, 0
    folder_cache = {}

    for csv_path, brand in csv_map.items():
        p = Path(csv_path)
        if not p.exists():
            print(f"⚠ 跳过（文件不存在）: {csv_path}")
            continue
        rows = []
        with open(p, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for r in reader:
                fn = (r.get("original_filename") or "").strip()
                url = (r.get("url") or "").strip()
                if fn and url:
                    rows.append((fn, url))
        if not rows:
            print(f"⚠ 无数据: {csv_path}")
            continue
        if brand not in folder_cache:
            folder_cache[brand] = get_or_create_folder(drive, batch_id, brand)
        brand_id = folder_cache[brand]
        print(f"  {brand} ({len(rows)} 张)...")
        ok, fail = 0, 0
        for fn, url in rows:
            content = fetch_url_to_memory(url)
            if not content:
                fail += 1
                continue
            try:
                meta = {"name": fn, "parents": [brand_id]}
                mime = get_mime(fn)
                media = MediaIoBaseUpload(io.BytesIO(content), mimetype=mime, resumable=False)
                drive.files().create(body=meta, media_body=media).execute()
                ok += 1
            except Exception:
                fail += 1
        total_ok += ok
        total_fail += fail
        print(f"    ✓ {ok}   ✗ {fail}")

    print(f"\n✅ 完成: 成功 {total_ok}, 失败 {total_fail}")
    print(f"📁 位置: My Drive / {batch_name} / <品牌>/")


if __name__ == "__main__":
    main()
