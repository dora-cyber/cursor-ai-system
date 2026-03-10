#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
【临时脚本】把 My Drive 根目录下已存在的品牌文件夹，
全部移入一个「原始图汇总_YYYYMMDD」总文件夹中，便于与未来「可用图」区分。

使用方式同 upload_to_drive.py（复用 token.json / credentials.json）。
用完后可删除。

用法：
  python3 临时_将根目录品牌文件夹移入总文件夹.py
  python3 临时_将根目录品牌文件夹移入总文件夹.py --dry-run
  python3 临时_将根目录品牌文件夹移入总文件夹.py --batch 原始图汇总_20250202
"""

from __future__ import annotations

import sys
import time
from datetime import datetime
from pathlib import Path

try:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    HAS_DRIVE = True
except ImportError:
    HAS_DRIVE = False

DRIVE_ROOT_ID = "root"
SCOPES = ["https://www.googleapis.com/auth/drive.file"]
BATCH_PREFIX = "原始图汇总"


def find_credentials_json(dir_path: Path) -> Path | None:
    for f in dir_path.iterdir():
        if f.suffix.lower() != ".json":
            continue
        if f.name == "credentials.json":
            return f
        if f.name.startswith("client_secret_") and "apps.googleusercontent.com" in f.name:
            return f
    return None


def get_drive_service(script_dir: Path):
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
    return build("drive", "v3", credentials=creds)


def get_or_create_folder_id(drive, parent_id: str, folder_name: str) -> str | None:
    safe_name = (folder_name or "").replace("\\", "\\\\").replace("'", "\\'")
    q = f"'{parent_id}' in parents and name = '{safe_name}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    try:
        resp = drive.files().list(q=q, fields="files(id)").execute()
        files = resp.get("files", [])
        if files:
            return files[0]["id"]
        meta = {
            "name": folder_name,
            "mimeType": "application/vnd.google-apps.folder",
            "parents": [parent_id],
        }
        folder = drive.files().create(body=meta, fields="id").execute()
        return folder.get("id")
    except Exception:
        return None


def main():
    import argparse
    parser = argparse.ArgumentParser(description="将根目录下品牌文件夹移入「原始图汇总_日期」总文件夹")
    parser.add_argument("--dry-run", action="store_true", help="只预览，不实际移动")
    parser.add_argument("--batch", "-b", default="", help="总文件夹名，默认 原始图汇总_YYYYMMDD")
    args = parser.parse_args()

    if not HAS_DRIVE:
        print("❌ 请安装: pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client")
        sys.exit(1)

    batch_name = (args.batch or f"{BATCH_PREFIX}_{datetime.now():%Y%m%d}").strip()
    script_dir = Path(__file__).resolve().parent
    drive = get_drive_service(script_dir)

    q = f"'{DRIVE_ROOT_ID}' in parents and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    resp = drive.files().list(q=q, fields="files(id, name)").execute()
    folders = resp.get("files", [])

    # 排除总文件夹本身（避免把已有的「原始图汇总_xxx」再当品牌夹）
    brand_folders = [f for f in folders if not (f.get("name") or "").startswith(BATCH_PREFIX)]
    if not brand_folders:
        print("根目录下没有可移动的品牌文件夹（已排除「原始图汇总_*」）。")
        return

    if args.dry_run:
        print(f"【预览】将把以下 {len(brand_folders)} 个文件夹移入 My Drive / {batch_name}/")
        for f in brand_folders:
            print(f"  - {f.get('name')}")
        return

    batch_id = get_or_create_folder_id(drive, DRIVE_ROOT_ID, batch_name)
    if not batch_id:
        print(f"❌ 无法创建总文件夹: {batch_name}")
        sys.exit(1)
    print(f"📁 总文件夹: My Drive / {batch_name}")

    moved = 0
    for f in brand_folders:
        fid, name = f["id"], f.get("name", "")
        try:
            drive.files().update(fileId=fid, addParents=batch_id, removeParents=DRIVE_ROOT_ID).execute()
            print(f"  ✓ 已移入: {name}")
            moved += 1
            time.sleep(0.15)
        except Exception as e:
            print(f"  ✗ 失败 {name}: {e}")
    print(f"\n✅ 已移动 {moved} 个文件夹到 {batch_name}")


if __name__ == "__main__":
    main()
