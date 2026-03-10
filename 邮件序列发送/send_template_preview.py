#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
发送指定模板的渲染预览到指定邮箱，用于查看发信效果。

用法：
  python send_template_preview.py 睫毛邮件/01_Industrial_Scale_and_Manufacturing_Strength.md --to liudora677@gmail.com
  python send_template_preview.py 睫毛邮件/v2/02_复购不走样_v2.md -t your@email.com
"""

import argparse
import base64
import json
import os
import re
import sys
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

try:
    import markdown
except ImportError:
    markdown = None

SCRIPT_DIR = Path(__file__).resolve().parent


def read_template(path: Path) -> tuple:
    """读取模板，返回 (subject, body)。"""
    text = path.read_text(encoding="utf-8").strip()
    lines = text.split("\n")
    subject = ""
    start = 0
    if lines and "subject:" in lines[0].lower():
        subject = re.sub(r"^\*?\*?Subject:\*?\*?\s*", "", lines[0], flags=re.I).strip()
        start = 1
    elif lines and lines[0].startswith("#"):
        # 01_xxx.md 格式：第一行 # 中文标题，第二行 ## 英文标题
        if len(lines) > 1 and lines[1].startswith("##"):
            subject = lines[1].replace("##", "").strip()
            start = 2
        else:
            subject = lines[0].replace("#", "").strip()
            start = 1
    if start < len(lines) and lines[start].strip() == "---":
        start += 1
    body = "\n".join(lines[start:]).strip() if start < len(lines) else text
    return subject or "Template Preview", body


def body_to_html(body: str) -> str:
    """Markdown → HTML，与 run_sequence 一致；本次不套用 layout。"""
    if body.strip().startswith("<") or "<div" in body[:80].lower() or "<table" in body[:80].lower():
        html_body = body
    elif markdown:
        html_body = markdown.markdown(body, extensions=["extra", "nl2br"])
        html_body = (
            '<div style="font-family: Arial, sans-serif; max-width: 100%; width: 100%; line-height: 1.6; color: #333; margin: 0; padding: 0 8px; box-sizing: border-box;">'
            + html_body + "</div>"
        )
    else:
        html_body = body.replace("\n", "<br>\n")
        html_body = (
            '<div style="font-family: Arial, sans-serif; max-width: 100%; width: 100%; line-height: 1.6; color: #333; margin: 0; padding: 0 8px; box-sizing: border-box;">'
            + html_body + "</div>"
        )
    html_body = html_body.replace("<img ", '<img style="max-width: 100%; height: auto; display: block; margin: 12px auto;" ')
    return html_body


def get_smtp_config():
    account = os.environ.get("SMTP_ACCOUNT", "").strip()
    path = SCRIPT_DIR / "smtp_accounts.json"
    if account and path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            cfg = data.get(account) or data.get(account.lower())
            if cfg and cfg.get("host") and cfg.get("user") and cfg.get("password"):
                return (str(cfg["host"]).strip(), int(cfg.get("port", 587)),
                        str(cfg["user"]).strip(), str(cfg["password"]),
                        str(cfg.get("from") or cfg.get("user")).strip())
        except Exception:
            pass
    h = os.environ.get("SMTP_HOST", "").strip()
    u = os.environ.get("SMTP_USER", "").strip()
    p = os.environ.get("SMTP_PASSWORD", "") or os.environ.get("SMTP_PASS", "")
    f = os.environ.get("SMTP_FROM", u).strip()
    if h and u and p:
        return (h, int(os.environ.get("SMTP_PORT", "587")), u, p, f)
    return ()


def send_smtp(to: str, subject: str, html_body: str, plain_body: str):
    from email.mime.text import MIMEText
    from email.mime.multipart import MIMEMultipart
    import smtplib
    cfg = get_smtp_config()
    if not cfg:
        raise SystemExit("请配置 SMTP：smtp_accounts.json 或 .env")
    host, port, user, password, from_addr = cfg
    reply_to = os.environ.get("REPLY_TO_EMAIL", "doraliu@unibeautycosmetics.com")
    msg = MIMEMultipart("alternative")
    msg["To"] = to
    msg["From"] = from_addr
    msg["Subject"] = subject
    msg["Reply-To"] = reply_to
    msg.attach(MIMEText(plain_body, "plain", "utf-8"))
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


def send_gmail(to: str, subject: str, html_body: str, plain_body: str):
    from email.mime.text import MIMEText
    from email.mime.multipart import MIMEMultipart
    creds_file = os.environ.get("GOOGLE_CREDENTIALS_JSON", str(SCRIPT_DIR / "credentials.02.json"))
    creds_path = Path(creds_file)
    if not creds_path.is_absolute():
        creds_path = SCRIPT_DIR / creds_file
    if not creds_path.exists():
        raise SystemExit("未找到 Gmail 凭证")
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
    reply_to = os.environ.get("REPLY_TO_EMAIL", "doraliu@unibeautycosmetics.com")
    msg = MIMEMultipart("alternative")
    msg["To"] = to
    msg["Subject"] = subject
    msg["Reply-To"] = reply_to
    msg.attach(MIMEText(plain_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    service.users().messages().send(userId="me", body={"raw": raw}).execute()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("template", help="模板文件路径，如 睫毛邮件/01_Industrial_Scale_and_Manufacturing_Strength.md")
    parser.add_argument("--to", "-t", required=True, help="收件人邮箱")
    parser.add_argument("--smtp", action="store_true", help="强制用 SMTP")
    args = parser.parse_args()
    path = Path(args.template)
    if not path.is_absolute():
        path = SCRIPT_DIR / args.template
    if not path.exists():
        sys.exit(f"文件不存在: {path}")
    subject, body = read_template(path)
    plain_body = body
    html_body = body_to_html(body)
    to = args.to.strip()
    use_smtp = args.smtp or bool(os.environ.get("SMTP_ACCOUNT", "")) or bool(os.environ.get("SMTP_HOST", ""))
    try:
        if use_smtp:
            send_smtp(to, f"[Preview] {subject}", html_body, plain_body)
            print(f"[SMTP] 已发送预览到 {to}")
        else:
            send_gmail(to, f"[Preview] {subject}", html_body, plain_body)
            print(f"[Gmail] 已发送预览到 {to}")
    except Exception as e:
        print(f"发送失败: {e}")
        if not use_smtp and get_smtp_config():
            send_smtp(to, f"[Preview] {subject}", html_body, plain_body)
            print(f"[SMTP] 已发送预览到 {to}")
        else:
            sys.exit(1)


if __name__ == "__main__":
    main()
