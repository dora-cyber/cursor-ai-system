#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把本地指定目录上传到 Google Drive 的指定资料库文件夹，保留子目录结构。

Drive 根目录下会创建：
  - 历史资料库
  - 假睫毛资料库
     - 产品图册（当传入 --product-catalog 时）

使用本目录 credentials.json / token.json（与 upload_to_drive.py 相同）。

用法：
  # 1）只上传「产品图册」到 假睫毛资料库/产品图册（优先、占空间最大）
  python3 upload_资料库到Drive.py --product-catalog "/path/to/产品图册"

  # 2）上传历史相关文件夹到 历史资料库
  python3 upload_资料库到Drive.py --history "/path/to/历史相关"

  # 3）上传其他假睫毛相关到 假睫毛资料库
  python3 upload_资料库到Drive.py --eyelash "/path/to/某假睫毛文件夹"

  # 可组合、可多次运行
  python3 upload_资料库到Drive.py --product-catalog ~/Desktop/产品图册 --history ~/Documents/历史
"""

from __future__ import annotations

import mimetypes
import os
import re
import sys
import time
from pathlib import Path

try:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    HAS_DRIVE = True
except ImportError:
    HAS_DRIVE = False

SCRIPT_DIR = Path(__file__).resolve().parent
DRIVE_ROOT_ID = "root"
SCOPES = ["https://www.googleapis.com/auth/drive.file"]

# Drive 顶层资料库文件夹名
FOLDER_历史资料库 = "历史资料库"
FOLDER_假睫毛资料库 = "假睫毛资料库"
FOLDER_产品图册 = "产品图册"


def find_credentials_json(dir_path: Path) -> Path | None:
    for f in dir_path.iterdir():
        if f.suffix.lower() != ".json" or f.name == "token.json":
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
            try:
                creds.refresh(Request())
            except Exception:
                creds = None
        if not creds or not creds.valid:
            flow = InstalledAppFlow.from_client_secrets_file(str(cred_path), SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_path, "w") as f:
            f.write(creds.to_json())
    return build("drive", "v3", credentials=creds)


def get_or_create_folder_id(drive, parent_id: str, folder_name: str) -> str | None:
    safe = (folder_name or "").replace("\\", "\\\\").replace("'", "\\'")
    q = f"'{parent_id}' in parents and name = '{safe}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    try:
        r = drive.files().list(q=q, fields="files(id, name)").execute()
        files = r.get("files", [])
        if files:
            return files[0]["id"]
        folder = drive.files().create(
            body={"name": folder_name, "mimeType": "application/vnd.google-apps.folder", "parents": [parent_id]},
            fields="id",
        ).execute()
        return folder.get("id")
    except Exception:
        return None


def get_or_create_path_ids(drive, parent_id: str, path_parts: list[str]) -> str | None:
    """按路径逐级创建/获取文件夹，返回最后一层的 folder id。"""
    cur = parent_id
    for part in path_parts:
        if not part:
            continue
        cur = get_or_create_folder_id(drive, cur, part)
        if not cur:
            return None
    return cur


def safe_drive_name(name: str, max_len: int = 200) -> str:
    s = re.sub(r'[^\w\s\-.\u4e00-\u9fff]', "_", (name or "").strip())
    s = re.sub(r"\s+", " ", s).strip()
    return (s or "unnamed")[:max_len]


def upload_dir_to_drive(
    drive,
    local_root: Path,
    parent_folder_id: str,
    dry_run: bool = False,
    delay: float = 0.2,
    skip_dirs: set[str] | None = None,
) -> tuple[int, int]:
    """递归上传 local_root 下所有文件到 parent_folder_id，保留相对路径为子文件夹。返回 (成功数, 失败数)。"""
    skip_dirs = skip_dirs or {".git", "__pycache__", "node_modules", ".DS_Store"}
    ok, fail = 0, 0
    folder_cache = {}  # (parent_id, name) -> id

    def ensure_folder(parent_id: str, name: str) -> str | None:
        key = (parent_id, name)
        if key not in folder_cache:
            folder_cache[key] = get_or_create_folder_id(drive, parent_id, name)
        return folder_cache[key]

    for root, dirs, files in os.walk(local_root):
        root_path = Path(root)
        rel = root_path.relative_to(local_root)
        current_parent = parent_folder_id
        for part in rel.parts:
            if part in skip_dirs:
                break
            current_parent = ensure_folder(current_parent, safe_drive_name(part))
            if not current_parent:
                break
        else:
            for fname in files:
                if fname.startswith(".") and fname != ".env":
                    continue
                local_path = root_path / fname
                if not local_path.is_file():
                    continue
                name = safe_drive_name(fname)
                mime_type, _ = mimetypes.guess_type(str(local_path))
                mime_type = mime_type or "application/octet-stream"
                if dry_run:
                    print(f"  [dry-run] {rel / fname}")
                    ok += 1
                    continue
                try:
                    media = MediaFileUpload(str(local_path), mimetype=mime_type, resumable=True)
                    drive.files().create(
                        body={"name": name, "parents": [current_parent]},
                        media_body=media,
                        fields="id",
                    ).execute()
                    ok += 1
                    if (ok + fail) % 50 == 0:
                        print(f"  已上传 {ok + fail} 个文件 …")
                except Exception as e:
                    print(f"  失败: {rel / fname} -> {e}")
                    fail += 1
                time.sleep(delay)
    return ok, fail


def main():
    import argparse
    p = argparse.ArgumentParser(description="上传本地资料到 Drive：历史资料库、假睫毛资料库（含产品图册）")
    p.add_argument("--product-catalog", default="", help="产品图册本地路径，上传到 假睫毛资料库/产品图册")
    p.add_argument("--history", default="", help="历史相关文件夹路径，上传到 历史资料库")
    p.add_argument("--eyelash", default="", help="其他假睫毛相关文件夹，上传到 假睫毛资料库")
    p.add_argument("--dry-run", action="store_true", help="只列出将要上传的，不上传")
    p.add_argument("--delay", type=float, default=0.2, help="每文件间隔秒数")
    args = p.parse_args()

    if not HAS_DRIVE:
        print("❌ 请安装: pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client")
        sys.exit(1)

    product_catalog = Path(args.product_catalog).expanduser().resolve() if args.product_catalog else None
    history = Path(args.history).expanduser().resolve() if args.history else None
    eyelash = Path(args.eyelash).expanduser().resolve() if args.eyelash else None

    if not any([product_catalog, history, eyelash]):
        print("请至少指定一个: --product-catalog / --history / --eyelash")
        p.print_help()
        sys.exit(1)

    for path, label in [(product_catalog, "产品图册"), (history, "历史"), (eyelash, "假睫毛")]:
        if path and not path.exists():
            print(f"❌ 路径不存在 [{label}]: {path}")
            sys.exit(1)
        if path and not path.is_dir():
            print(f"❌ 请传入文件夹路径 [{label}]: {path}")
            sys.exit(1)

    drive = get_drive_service(SCRIPT_DIR)

    total_ok, total_fail = 0, 0

    # 1）产品图册 -> 假睫毛资料库/产品图册（优先）
    if product_catalog:
        print("📁 创建/打开: My Drive / 假睫毛资料库 / 产品图册")
        jia_id = get_or_create_folder_id(drive, DRIVE_ROOT_ID, FOLDER_假睫毛资料库)
        if not jia_id:
            print("❌ 无法创建 假睫毛资料库")
            sys.exit(1)
        target_id = get_or_create_folder_id(drive, jia_id, FOLDER_产品图册)
        if not target_id:
            print("❌ 无法创建 产品图册")
            sys.exit(1)
        print(f"⬆️ 上传产品图册: {product_catalog}")
        ok, fail = upload_dir_to_drive(drive, product_catalog, target_id, args.dry_run, args.delay)
        total_ok += ok
        total_fail += fail
        print(f"   产品图册: 成功 {ok}, 失败 {fail}")

    # 2）历史 -> 历史资料库
    if history:
        print("📁 创建/打开: My Drive / 历史资料库")
        hist_id = get_or_create_folder_id(drive, DRIVE_ROOT_ID, FOLDER_历史资料库)
        if not hist_id:
            print("❌ 无法创建 历史资料库")
            sys.exit(1)
        print(f"⬆️ 上传历史: {history}")
        ok, fail = upload_dir_to_drive(drive, history, hist_id, args.dry_run, args.delay)
        total_ok += ok
        total_fail += fail
        print(f"   历史资料库: 成功 {ok}, 失败 {fail}")

    # 3）其他假睫毛 -> 假睫毛资料库（根下，可与产品图册并列）
    if eyelash:
        print("📁 创建/打开: My Drive / 假睫毛资料库")
        jia_id = get_or_create_folder_id(drive, DRIVE_ROOT_ID, FOLDER_假睫毛资料库)
        if not jia_id:
            print("❌ 无法创建 假睫毛资料库")
            sys.exit(1)
        # 用本地文件夹名在 假睫毛资料库 下建一层
        sub_name = safe_drive_name(eyelash.name) or "假睫毛相关"
        sub_id = get_or_create_folder_id(drive, jia_id, sub_name)
        if not sub_id:
            sub_id = jia_id
        print(f"⬆️ 上传假睫毛: {eyelash} -> 假睫毛资料库/{sub_name}")
        ok, fail = upload_dir_to_drive(drive, eyelash, sub_id, args.dry_run, args.delay)
        total_ok += ok
        total_fail += fail
        print(f"   假睫毛资料库: 成功 {ok}, 失败 {fail}")

    print(f"\n✅ 合计: 成功 {total_ok}, 失败 {total_fail}")


if __name__ == "__main__":
    main()
