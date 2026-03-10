#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
重新授权 Gmail API — token 过期或撤销时运行
运行后会在浏览器打开授权页，完成授权后 token.json 会更新
"""
import os
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
CREDENTIALS = SCRIPT_DIR / "credentials.02.json"
TOKEN = SCRIPT_DIR / "token.json"

if not CREDENTIALS.exists():
    print(f"❌ 找不到 {CREDENTIALS}")
    exit(1)

# 删除旧 token，强制重新授权
if TOKEN.exists():
    TOKEN.unlink()
    print("已删除旧 token.json，将重新授权")

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request

SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.readonly",
]

flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS), SCOPES)
creds = flow.run_local_server(port=0)
with open(TOKEN, "w") as f:
    f.write(creds.to_json())
print(f"✅ 授权成功，已保存: {TOKEN}")
print("   3_邮件群发 和 邮件序列发送 均可使用")
