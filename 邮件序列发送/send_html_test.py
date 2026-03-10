#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
发送一封 HTML 设计风格测试邮件，用于验证 Gmail/SMTP 是否正确显示。

用法：
  python send_html_test.py
  python send_html_test.py --to your@email.com
  SMTP_ACCOUNT=foxmail1 python send_html_test.py --to your@email.com
"""

import argparse
import base64
import json
import os
import sys
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

SCRIPT_DIR = Path(__file__).resolve().parent

# 示例 HTML：有设计感的 B2B 开发信
SAMPLE_HTML_BODY = """<div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; color: #333; line-height: 1.6;">
  <p style="margin-bottom: 16px;">Hi there,</p>
  <p style="margin-bottom: 16px;">This is a <strong>HTML design test</strong> from your mail sequence system.</p>
  <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 8px; margin: 20px 0;">
    <strong style="font-size: 18px;">✨ If you see this styled block, HTML is working!</strong>
  </div>
  <ul style="margin: 16px 0; padding-left: 24px;">
    <li>Gmail displays HTML</li>
    <li>Foxmail / QQ mail display HTML</li>
    <li>Outlook displays HTML</li>
  </ul>
  <p style="margin-top: 24px;">Best regards,<br/>Your Mail System</p>
</div>"""


def get_smtp_config():
    account = os.environ.get("SMTP_ACCOUNT", "").strip()
    path = SCRIPT_DIR / "smtp_accounts.json"
    if account and path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            cfg = data.get(account) or data.get(account.lower())
            if cfg and cfg.get("host") and cfg.get("user") and cfg.get("password"):
                return (
                    str(cfg["host"]).strip(),
                    int(cfg.get("port", 587)),
                    str(cfg["user"]).strip(),
                    str(cfg["password"]),
                    str(cfg.get("from") or cfg.get("user")).strip(),
                )
        except Exception:
            pass
    h = os.environ.get("SMTP_HOST", "").strip()
    u = os.environ.get("SMTP_USER", "").strip()
    p = os.environ.get("SMTP_PASSWORD", "") or os.environ.get("SMTP_PASS", "")
    f = os.environ.get("SMTP_FROM", u).strip()
    if h and u and p:
        return (h, int(os.environ.get("SMTP_PORT", "587")), u, p, f)
    return ()


def send_via_smtp(to: str, subject: str, html_body: str):
    from email.mime.text import MIMEText
    from email.mime.multipart import MIMEMultipart
    import smtplib

    cfg = get_smtp_config()
    if not cfg:
        print("请配置 SMTP：smtp_accounts.json 或 .env 的 SMTP_HOST/SMTP_USER/SMTP_PASSWORD")
        sys.exit(1)
    host, port, user, password, from_addr = cfg
    reply_to = os.environ.get("REPLY_TO_EMAIL", "doraliu@unibeautycosmetics.com")

    msg = MIMEMultipart("alternative")
    msg["To"] = to
    msg["From"] = from_addr
    msg["Subject"] = subject
    msg["Reply-To"] = reply_to
    msg.attach(MIMEText("Please view this email in HTML mode.", "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    if port == 465:
        with smtplib.SMTP_SSL(host, port) as s:
            s.login(user, password)
            s.sendmail(from_addr, [to], msg.as_string())
    else:
        with smtplib.SMTP(host, port) as s:
            if port == 587:
                s.starttls()
            s.login(user, password)
            s.sendmail(from_addr, [to], msg.as_string())
    print(f"[SMTP] 已发送 HTML 测试邮件到 {to}")


def send_via_gmail_api(to: str, subject: str, html_body: str):
    from email.mime.text import MIMEText
    from email.mime.multipart import MIMEMultipart

    creds_file = os.environ.get("GOOGLE_CREDENTIALS_JSON", str(SCRIPT_DIR / "credentials.02.json"))
    creds_path = Path(creds_file)
    if not creds_path.is_absolute():
        creds_path = SCRIPT_DIR / creds_file
    if not creds_path.exists():
        print("未找到 Gmail 凭证，请使用 SMTP：SMTP_ACCOUNT=foxmail1 python send_html_test.py --to your@email.com")
        sys.exit(1)
    reply_to = os.environ.get("REPLY_TO_EMAIL", "doraliu@unibeautycosmetics.com")

    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    token_file = SCRIPT_DIR / "token.json"
    scopes = ["https://www.googleapis.com/auth/gmail.send"]
    creds = None
    if token_file.exists():
        creds = Credentials.from_authorized_user_file(str(token_file), scopes)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(creds_path), scopes)
            creds = flow.run_local_server(port=0)
        with open(token_file, "w") as f:
            f.write(creds.to_json())
    service = build("gmail", "v1", credentials=creds)

    msg = MIMEMultipart("alternative")
    msg["To"] = to
    msg["Subject"] = subject
    msg["Reply-To"] = reply_to
    msg.attach(MIMEText("Please view this email in HTML mode.", "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    service.users().messages().send(userId="me", body={"raw": raw}).execute()
    print(f"[Gmail API] 已发送 HTML 测试邮件到 {to}")


def main():
    parser = argparse.ArgumentParser(description="发送一封 HTML 设计风格测试邮件")
    parser.add_argument("--to", "-t", default="", help="收件人邮箱，不填则提示输入")
    parser.add_argument("--smtp", action="store_true", help="强制使用 SMTP（默认：有 Gmail 凭证则用 Gmail API）")
    args = parser.parse_args()

    to = (args.to or "").strip()
    if not to:
        to = input("收件人邮箱（建议填你自己的 Gmail 收）：").strip()
    if not to or "@" not in to:
        print("请输入有效邮箱")
        sys.exit(1)

    subject = "[HTML Test] 邮件系统 HTML 设计测试"
    use_smtp = args.smtp or bool(os.environ.get("SMTP_ACCOUNT", "").strip()) or bool(os.environ.get("SMTP_HOST", "").strip())

    if use_smtp:
        send_via_smtp(to, subject, SAMPLE_HTML_BODY)
    else:
        try:
            send_via_gmail_api(to, subject, SAMPLE_HTML_BODY)
        except Exception as e:
            print(f"Gmail API 失败: {e}")
            print("尝试 SMTP: SMTP_ACCOUNT=foxmail1 python send_html_test.py --to", to)
            if get_smtp_config():
                send_via_smtp(to, subject, SAMPLE_HTML_BODY)
            else:
                sys.exit(1)


if __name__ == "__main__":
    main()
