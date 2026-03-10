#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从 products_for_minimax.csv 读图片 URL，
按品牌在 Google Drive 根目录（My Drive）建文件夹，
下载图片后以「品牌_产品编码」命名上传，并生成上传日志与映射表。

使用 OAuth 2.0 桌面应用授权（首次运行会打开浏览器登录 Google 账号）。

用法：
  python upload_to_drive.py

同目录需有：
  - products_for_minimax.csv（或通过 --csv 指定）
  - client_secret_*.json 或 credentials.json（Google OAuth 客户端凭证）
"""

from __future__ import annotations

import csv
import io
from datetime import datetime
import mimetypes
import os
import re
import sys
import time
from pathlib import Path

import requests

# Google Drive (OAuth)
try:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaIoBaseUpload
    HAS_DRIVE = True
except ImportError:
    HAS_DRIVE = False

# My Drive 根目录在 API 中的父 ID
DRIVE_ROOT_ID = "root"
# 原始图汇总总文件夹名前缀（与未来「MiniMax 可用图」等区分）
BATCH_FOLDER_PREFIX = "原始图汇总"

SCOPES = ["https://www.googleapis.com/auth/drive.file"]
USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"

# CSV 列名
COL_BRAND = "品牌"
COL_SLUG = "品牌(slug)"
COL_IMAGE_URL = "图片URL"
COL_PRODUCT_CODE = "产品编码"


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


def safe_filename(name: str, max_len: int = 120) -> str:
    s = re.sub(r'[^\w\s\-.]', '_', (name or "").strip())
    s = re.sub(r'\s+', ' ', s).strip()
    return s[:max_len]


def find_credentials_json(dir_path: Path) -> Path | None:
    """同目录下查找 client_secret_*.json 或 credentials.json。"""
    for f in dir_path.iterdir():
        if f.suffix.lower() != ".json":
            continue
        if f.name == "credentials.json":
            return f
        if f.name.startswith("client_secret_") and "apps.googleusercontent.com" in f.name:
            return f
    return None


def get_drive_service(script_dir: Path):
    """OAuth 授权（首次打开浏览器），返回 Drive API 服务。"""
    token_path = script_dir / "token.json"
    cred_path = find_credentials_json(script_dir)
    if not cred_path or not cred_path.exists():
        print("❌ 同目录下未找到 credentials.json 或 client_secret_*.json")
        print("   请把 Google OAuth 客户端凭证 JSON 放到脚本同目录。")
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


def fetch_image_to_memory(url: str, timeout: int = 30) -> tuple[bytes | None, str | None]:
    """从 URL 拉取图片到内存。返回 (bytes, error)。"""
    try:
        r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
        r.raise_for_status()
        return r.content, None
    except Exception as e:
        return None, str(e)


def get_or_create_folder_id(drive_service, parent_id: str, folder_name: str) -> str | None:
    """在 parent_id 下按 folder_name 查找或创建文件夹，返回文件夹 id。"""
    # Drive API 查询里单引号用双单引号转义
    safe_name = (folder_name or "").replace("\\", "\\\\").replace("'", "\\'")
    q = f"'{parent_id}' in parents and name = '{safe_name}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    try:
        resp = drive_service.files().list(q=q, fields="files(id, name)").execute()
        files = resp.get("files", [])
        if files:
            return files[0]["id"]
        meta = {
            "name": folder_name,
            "mimeType": "application/vnd.google-apps.folder",
            "parents": [parent_id],
        }
        folder = drive_service.files().create(body=meta, fields="id").execute()
        return folder.get("id")
    except Exception:
        return None


def upload_file_to_drive(drive_service, parent_folder_id: str, file_name: str, content: bytes, mime_type: str):
    """在指定文件夹下上传文件，返回 (file_id, web_view_link 或 None)。"""
    meta = {"name": file_name, "parents": [parent_folder_id]}
    media = MediaIoBaseUpload(io.BytesIO(content), mimetype=mime_type, resumable=False)
    f = drive_service.files().create(
        body=meta,
        media_body=media,
        fields="id, webViewLink",
    ).execute()
    return f.get("id"), f.get("webViewLink")


def main():
    script_dir = Path(__file__).resolve().parent
    default_csv = script_dir.parent / "products_for_minimax.csv"
    if not default_csv.exists():
        default_csv = script_dir / "products_for_minimax.csv"

    import argparse
    parser = argparse.ArgumentParser(description="从 CSV 读图片 URL，按品牌上传到 Google Drive（My Drive 根目录）")
    parser.add_argument("--csv", "-i", default=str(default_csv), help="输入 CSV 路径")
    parser.add_argument("--delay", type=float, default=0.3, help="每张图间隔秒数")
    parser.add_argument("--dry-run", action="store_true", help="只列将要上传的项，不上传")
    parser.add_argument("--batch", "-b", default="", help="总文件夹名，默认：原始图汇总_YYYYMMDD")
    args = parser.parse_args()

    csv_path = Path(args.csv)
    if not csv_path.exists():
        print(f"❌ 找不到 CSV: {csv_path}")
        sys.exit(1)

    rows = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        for r in reader:
            rows.append(r)

    if not rows:
        print("❌ CSV 无数据行")
        sys.exit(1)

    if COL_IMAGE_URL not in rows[0]:
        print(f"❌ CSV 需包含列: {COL_IMAGE_URL}")
        sys.exit(1)

    batch_name = (args.batch or f"{BATCH_FOLDER_PREFIX}_{datetime.now():%Y%m%d}").strip()
    if args.dry_run:
        print(f"【dry-run】共 {len(rows)} 条，将上传到 My Drive/{batch_name}/<品牌>/")
        for i, r in enumerate(rows[:10]):
            brand = r.get(COL_BRAND, "")
            code = r.get(COL_PRODUCT_CODE, "")
            url = (r.get(COL_IMAGE_URL) or "")[:50]
            print(f"  {i+1}. {brand} / {code} -> {url}...")
        if len(rows) > 10:
            print(f"  ... 等共 {len(rows)} 条")
        return

    if not HAS_DRIVE:
        print("❌ 请安装: pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client requests")
        sys.exit(1)

    drive_service = get_drive_service(script_dir)
    log_path = script_dir / "upload_log.csv"
    map_path = script_dir / "产品编码_处理后图片URL映射.csv"

    log_rows = []
    map_rows = []
    ok = 0
    fail = 0
    folder_cache = {}
    # 总文件夹（原始图汇总_YYYYMMDD），其下再按品牌分子文件夹
    batch_folder_id = get_or_create_folder_id(drive_service, DRIVE_ROOT_ID, batch_name)
    if not batch_folder_id:
        print(f"❌ 无法创建总文件夹: {batch_name}")
        sys.exit(1)
    print(f"📁 总文件夹: My Drive / {batch_name}")

    for i, r in enumerate(rows):
        url = (r.get(COL_IMAGE_URL) or "").strip()
        brand = (r.get(COL_BRAND) or "").strip() or (r.get(COL_SLUG) or "").strip()
        code = (r.get(COL_PRODUCT_CODE) or "").strip()
        if not url:
            log_rows.append({
                "行号": i + 2,
                "品牌": brand,
                "产品编码": code,
                "状态": "跳过",
                "说明": "无图片URL",
                "Drive链接": "",
            })
            fail += 1
            continue

        safe_brand = safe_filename(brand)
        safe_code = safe_filename(code)
        ext = get_extension_from_url(url)
        file_name = f"{safe_code}{ext}"

        content, err = fetch_image_to_memory(url)
        if err or not content:
            log_rows.append({
                "行号": i + 2,
                "品牌": brand,
                "产品编码": code,
                "状态": "失败",
                "说明": err or "下载为空",
                "Drive链接": "",
            })
            fail += 1
            print(f"  [{i+1}/{len(rows)}] 下载失败 {code}: {err}")
            continue

        if brand not in folder_cache:
            folder_id = get_or_create_folder_id(drive_service, batch_folder_id, brand)
            if not folder_id:
                log_rows.append({
                    "行号": i + 2,
                    "品牌": brand,
                    "产品编码": code,
                    "状态": "失败",
                    "说明": "创建/查找品牌文件夹失败",
                    "Drive链接": "",
                })
                fail += 1
                continue
            folder_cache[brand] = folder_id

        mime_type = mimetypes.guess_type(file_name)[0] or "image/png"
        try:
            fid, web_link = upload_file_to_drive(
                drive_service, folder_cache[brand], file_name, content, mime_type
            )
            drive_url = web_link or f"https://drive.google.com/file/d/{fid}/view"
            log_rows.append({
                "行号": i + 2,
                "品牌": brand,
                "产品编码": code,
                "状态": "成功",
                "说明": "",
                "Drive链接": drive_url,
            })
            map_rows.append({
                "产品编码": code,
                "品牌": brand,
                "文件名": file_name,
                "处理后图片URL": drive_url,
            })
            ok += 1
            if (i + 1) % 50 == 0:
                print(f"  已处理 {i+1}/{len(rows)} …")
        except Exception as e:
            log_rows.append({
                "行号": i + 2,
                "品牌": brand,
                "产品编码": code,
                "状态": "失败",
                "说明": str(e),
                "Drive链接": "",
            })
            fail += 1
            print(f"  [{i+1}/{len(rows)}] 上传失败 {code}: {e}")

        time.sleep(args.delay)

    # 写日志与映射表
    if log_rows:
        with open(log_path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["行号", "品牌", "产品编码", "状态", "说明", "Drive链接"])
            w.writeheader()
            w.writerows(log_rows)
        print(f"\n📄 日志已写入: {log_path}")
    if map_rows:
        with open(map_path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["产品编码", "品牌", "文件名", "处理后图片URL"])
            w.writeheader()
            w.writerows(map_rows)
        print(f"📄 映射表已写入: {map_path}")

    print(f"\n✅ 完成: 成功 {ok}，失败 {fail}")


if __name__ == "__main__":
    main()
