#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
只做一件事：打开浏览器让你完成 Google Drive 授权，并保存 token.json。
授权成功后，再运行 谷歌图片下载minimax生图处理/upload_to_drive.py 即可。
"""
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials

SCOPES = ["https://www.googleapis.com/auth/drive.file"]

# 凭证和 token 放在「谷歌图片下载minimax生图处理」目录（与 upload_to_drive.py 一致）
SCRIPT_DIR = Path(__file__).resolve().parent
DRIVE_DIR = SCRIPT_DIR / "谷歌图片下载minimax生图处理"
TOKEN_PATH = DRIVE_DIR / "token.json"


def find_credentials():
    """在 谷歌图片下载minimax生图处理 目录找 credentials.json 或 client_secret_*.json"""
    if not DRIVE_DIR.exists():
        return None
    for f in DRIVE_DIR.iterdir():
        if f.suffix.lower() != ".json" or f.name == "token.json":
            continue
        if f.name == "credentials.json":
            return f
        if f.name.startswith("client_secret_") and "apps.googleusercontent.com" in f.name:
            return f
    return None


def main():
    cred_path = find_credentials()
    if not cred_path or not cred_path.exists():
        print("❌ 未找到凭证文件。请把 credentials.json 或 client_secret_*.json 放到：")
        print(f"   {DRIVE_DIR}")
        return

    print("即将打开浏览器，请用 Google 账号登录并点击「允许」。")
    print("若提示「Google 尚未验证此应用」：点「高级」→「转到 xxx (不安全)」→ 勾选权限 → 继续。")
    print()

    flow = InstalledAppFlow.from_client_secrets_file(str(cred_path), SCOPES)
    creds = flow.run_local_server(port=0)

    DRIVE_DIR.mkdir(parents=True, exist_ok=True)
    with open(TOKEN_PATH, "w") as token:
        token.write(creds.to_json())

    print("✅ 授权成功！token 已保存到：", TOKEN_PATH)
    print("   现在可以运行正式的上传脚本：")
    print("   cd 谷歌图片下载minimax生图处理 && python upload_to_drive.py")


if __name__ == "__main__":
    main()
