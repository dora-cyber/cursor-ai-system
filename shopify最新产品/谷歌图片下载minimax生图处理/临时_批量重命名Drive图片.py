#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
【临时脚本】批量重命名 Google Drive 中已上传的图片：
将旧格式「品牌_产品编码.ext」改为新格式「产品编码.ext」。

使用方式与 upload_to_drive.py 相同（复用 token.json 和 credentials.json）。
用完后可删除此脚本。

用法：
  python3 临时_批量重命名Drive图片.py
  python3 临时_批量重命名Drive图片.py --dry-run   # 只预览，不实际重命名
"""

from __future__ import annotations

import sys
import time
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
BATCH_FOLDER_PREFIX = "原始图汇总"  # 总文件夹名前缀，其下为品牌子文件夹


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


def main():
    import argparse
    parser = argparse.ArgumentParser(description="批量重命名 Drive 中的图片：移除文件名前的「品牌_」前缀")
    parser.add_argument("--dry-run", action="store_true", help="只预览，不实际重命名")
    args = parser.parse_args()

    if not HAS_DRIVE:
        print("❌ 请安装: pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client")
        sys.exit(1)

    script_dir = Path(__file__).resolve().parent
    drive = get_drive_service(script_dir)

    # 列出根目录下所有文件夹（非垃圾箱）
    q = f"'{DRIVE_ROOT_ID}' in parents and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    folders_resp = drive.files().list(q=q, fields="files(id, name)").execute()
    root_folders = folders_resp.get("files", [])

    renamed = 0
    skipped = 0
    failed = 0

    # 若根目录有「原始图汇总_xxx」，则处理其下的品牌子文件夹；否则直接处理根目录下的文件夹为品牌
    to_process = []  # [(folder_id, folder_name), ...]
    for folder in root_folders:
        fid, fname = folder["id"], folder.get("name", "") or ""
        if not fname:
            continue
        if fname.startswith(BATCH_FOLDER_PREFIX):
            q_sub = f"'{fid}' in parents and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
            sub_resp = drive.files().list(q=q_sub, fields="files(id, name)").execute()
            for sub in sub_resp.get("files", []):
                to_process.append((sub["id"], sub.get("name", "") or ""))
        else:
            to_process.append((fid, fname))

    for folder_id, folder_name in to_process:
        if not folder_name:
            continue
        prefix = f"{folder_name}_"
        q2 = f"'{folder_id}' in parents and mimeType != 'application/vnd.google-apps.folder' and trashed = false"
        files_resp = drive.files().list(q=q2, fields="files(id, name)").execute()
        files = files_resp.get("files", [])

        for f in files:
            old_name = f.get("name", "")
            if not old_name.startswith(prefix):
                skipped += 1
                continue
            new_name = old_name[len(prefix):]
            if not new_name or new_name == old_name:
                skipped += 1
                continue

            if args.dry_run:
                print(f"  [预览] {folder_name}/{old_name}  →  {new_name}")
                renamed += 1
            else:
                try:
                    drive.files().update(fileId=f["id"], body={"name": new_name}).execute()
                    print(f"  ✓ {folder_name}/{old_name}  →  {new_name}")
                    renamed += 1
                    time.sleep(0.1)
                except Exception as e:
                    print(f"  ✗ 失败 {old_name}: {e}")
                    failed += 1

    if args.dry_run:
        print(f"\n【预览】将重命名 {renamed} 个文件，跳过 {skipped} 个。")
        print("去掉 --dry-run 后实际执行。")
    else:
        print(f"\n✅ 完成: 重命名 {renamed}，跳过 {skipped}，失败 {failed}")


if __name__ == "__main__":
    main()
