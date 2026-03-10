#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从 products_for_minimax.csv（或 for_minimax_input.csv）读 图片URL，
在内存中拉取图片后直接上传到 Google Drive，按品牌建子文件夹，不写入本机磁盘。

用法：
  # 只上传「需要MiniMax处理=是」的图（用 for_minimax_input.csv）
  python3 upload_images_to_drive.py --credentials drive_credentials.json --folder-id <你的文件夹ID> for_minimax_input.csv

  # 上传主表里全部图
  python3 upload_images_to_drive.py --credentials drive_credentials.json --folder-id <你的文件夹ID> products_for_minimax.csv

依赖：pip install requests google-auth google-api-python-client
凭证配置：见同目录下 Google_Drive凭证配置说明.md
"""

from __future__ import annotations

import argparse
import csv
import io
import mimetypes
import os
import re
import sys
import time
from pathlib import Path

import requests

# 可选：只有要上传到 Drive 时才需要
try:
    from google.oauth2.service_account import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaIoBaseUpload
    HAS_DRIVE = True
except ImportError:
    HAS_DRIVE = False

USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
SCOPES = ["https://www.googleapis.com/auth/drive"]


def get_extension_from_url(url: str) -> str:
    u = (url or "").split("?")[0].lower()
    if ".png" in u:
        return ".png"
    if ".jpg" in u or ".jpeg" in u:
        return ".jpg"
    if ".webp" in u:
        return ".webp"
    if ".gif" in u:
        return ".gif"
    return ".png"


def safe_filename(name: str) -> str:
    return re.sub(r'[^\w\-.]', '_', (name or "").strip())[:120]


def fetch_image_to_memory(url: str, timeout: int = 30) -> tuple[bytes | None, str | None]:
    """从 URL 拉取图片到内存，不写本地。返回 (bytes, error)。"""
    try:
        r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
        r.raise_for_status()
        return r.content, None
    except Exception as e:
        return None, str(e)


def upload_to_drive(
    drive_service,
    parent_folder_id: str,
    folder_name: str,
    file_name: str,
    content: bytes,
    mime_type: str,
) -> str | None:
    """在 parent 下按 folder_name 建子文件夹（若不存在），再上传 file_name。返回新文件 id 或 None。"""
    # 查是否已有该子文件夹
    q = f"'{parent_folder_id}' in parents and name = '{folder_name}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    resp = drive_service.files().list(q=q, fields="files(id)").execute()
    files = resp.get("files", [])
    if files:
        folder_id = files[0]["id"]
    else:
        meta = {"name": folder_name, "mimeType": "application/vnd.google-apps.folder", "parents": [parent_folder_id]}
        folder = drive_service.files().create(body=meta, fields="id").execute()
        folder_id = folder["id"]

    # 上传文件
    meta = {"name": file_name, "parents": [folder_id]}
    media = MediaIoBaseUpload(io.BytesIO(content), mimetype=mime_type, resumable=False)
    f = drive_service.files().create(body=meta, media_body=media, fields="id").execute()
    return f.get("id")


def main():
    parser = argparse.ArgumentParser(description="从 CSV 读图片 URL，上传到 Google Drive（按品牌分文件夹），不落盘")
    parser.add_argument("csv_file", help="products_for_minimax.csv 或 for_minimax_input.csv")
    parser.add_argument("--credentials", "-c", default="drive_credentials.json", help="服务账号 JSON 路径")
    parser.add_argument("--folder-id", "-f", required=True, help="Drive 里目标文件夹 ID（你已共享给服务账号）")
    parser.add_argument("--delay", type=float, default=0.3, help="每张图上传间隔秒数，避免限流")
    parser.add_argument("--dry-run", action="store_true", help="只打印会上传哪些，不上传")
    args = parser.parse_args()

    csv_path = Path(args.csv_file)
    if not csv_path.exists():
        print(f"❌ 找不到: {csv_path}")
        sys.exit(1)

    rows = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append(r)

    url_col = "图片URL"
    slug_col = "品牌(slug)"
    code_col = "产品编码"
    if url_col not in rows[0]:
        print(f"❌ CSV 需包含列: {url_col}")
        sys.exit(1)

    if args.dry_run:
        print(f"【dry-run】共 {len(rows)} 条，将按品牌上传到 Drive 文件夹 {args.folder_id}")
        for i, r in enumerate(rows[:5]):
            print(f"  {i+1}. {r.get(slug_col,'')} / {r.get(code_col,'')} -> {r.get(url_col,'')[:60]}...")
        if len(rows) > 5:
            print(f"  ... 等共 {len(rows)} 条")
        return

    if not HAS_DRIVE:
        print("❌ 请安装: pip install google-auth google-api-python-client")
        sys.exit(1)

    cred_path = Path(args.credentials)
    if not cred_path.is_absolute():
        cred_path = Path(__file__).resolve().parent / cred_path
    if not cred_path.exists():
        print(f"❌ 凭证文件不存在: {cred_path}")
        print("   请按 Google_Drive凭证配置说明.md 创建并下载 JSON，放到脚本目录或指定 --credentials")
        sys.exit(1)

    creds = Credentials.from_service_account_file(str(cred_path), scopes=SCOPES)
    drive_service = build("drive", "v3", credentials=creds)

    ok = 0
    fail = 0
    for i, r in enumerate(rows):
        url = (r.get(url_col) or "").strip()
        if not url:
            fail += 1
            continue
        slug = safe_filename(r.get(slug_col) or "unknown")
        code = safe_filename(r.get(code_col) or str(i + 1))
        ext = get_extension_from_url(url)
        file_name = f"{code}{ext}"

        content, err = fetch_image_to_memory(url)
        if err or not content:
            print(f"  [{i+1}/{len(rows)}] 拉取失败 {code}: {err}")
            fail += 1
            continue

        mime_type = mimetypes.guess_type(file_name)[0] or "image/png"
        fid = upload_to_drive(drive_service, args.folder_id, slug, file_name, content, mime_type)
        if fid:
            ok += 1
            if (i + 1) % 50 == 0:
                print(f"  已上传 {i+1}/{len(rows)} …")
        else:
            fail += 1
        time.sleep(args.delay)

    print(f"\n✅ 上传完成: 成功 {ok}，失败 {fail}")


if __name__ == "__main__":
    main()
