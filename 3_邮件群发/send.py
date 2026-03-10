"""
3_邮件群发 — 发送
python send.py | python send.py --dry-run | python send.py --check

发信优先级：
1. GMAIL_APP_PASSWORD（.env）→ Gmail SMTP
2. 邮件序列发送 的 Gmail API OAuth → credentials.02.json + token.json
3. 邮件序列发送 的 smtp_accounts.json → Foxmail/QQ 等 SMTP
"""
import sys
import argparse
import json
import uuid
import base64
from pathlib import Path
import time
import random
import smtplib
import imaplib
import email as email_lib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import date, datetime

from config import (
    GMAIL_ADDRESS, GMAIL_APP_PASSWORD, DB_PATH, TRACKING_BASE_URL, TRACKING_STORE,
    GMAIL_API_CREDENTIALS, GMAIL_API_TOKEN,
    SMTP_ACCOUNTS_JSON, SMTP_ACCOUNT, DAILY_SEND_LIMIT,
)
from db import init_db, get_conn, get_pending_emails, mark_sent, mark_replied, mark_bounced, get_today_sent_count

_gmail_service = None

# 固定落款（每封邮件统一使用，含 Website、Unsubscribe）
FIXED_SIGNATURE = """
---

Warm regards,

Dora | Product Development Manager
Unibeauty Supply Chain
Empowering global lash brands through innovation and craftsmanship. ✨

📞 WhatsApp: +86 176 6968 8977
📧 Email: doraliu@unibeautycosmetics.com / liudora677@gmail.com
🌐 Website: https://unibeautycosmetics.com/

---
Unsubscribe: If you no longer wish to receive these emails, please reply with "Unsubscribe" or send to doraliu@unibeautycosmetics.com with subject "Unsubscribe from Unibeauty emails".
"""


def _replace_placeholders(text, contact_name=None, company_name=None):
    """替换正文占位符，供直接导入 CSV 时使用（合并待发已替换的可重复替换无影响）"""
    name_val = (contact_name or "").strip() or "there"
    company_val = (company_name or "").strip() or "your company"
    return text.replace("{name}", name_val).replace("{company}", company_val)


def _format_email_body(body, contact_name=None, company_name=None):
    """格式化为：Dear 开头 + 正文内容 + 固定落款；正文中的 {name}/{company} 在此替换"""
    body = (body or "").strip()
    # 正文：去掉模板中已有的落款（--- 之后到末尾）
    if "\n---\n" in body and "Warm regards" in body:
        content = body.split("\n---\n")[0].strip()
    else:
        content = body
    # 占位符替换（直接导入 CSV 时可能含 {name}{company}）
    content = _replace_placeholders(content, contact_name, company_name)
    # 称呼：Dear {company_name} {contact_name}，缺哪个就不填；都没有则 Dear there,
    cname = (company_name or "").strip()
    pname = (contact_name or "").strip()
    if cname and pname:
        greeting = f"Dear  {cname} {pname},\n\n"
    elif cname:
        greeting = f"Dear  {cname},\n\n"
    elif pname:
        greeting = f"Dear  {pname},\n\n"
    else:
        greeting = "Dear there,\n\n"
    return greeting + content + FIXED_SIGNATURE


def _get_smtp_account(key=None):
    """复用 邮件序列发送 的 smtp_accounts.json，key 指定用哪个账号"""
    if not SMTP_ACCOUNTS_JSON or not Path(SMTP_ACCOUNTS_JSON).exists():
        return None
    try:
        with open(SMTP_ACCOUNTS_JSON, "r", encoding="utf-8") as f:
            accounts = json.load(f)
        if not accounts:
            return None
        k = key or SMTP_ACCOUNT or next(iter(accounts))
        return accounts.get(k) if k in accounts else None
    except Exception:
        return None


def _get_all_sender_accounts():
    """返回 [(from_addr, account_key, smtp_dict_or_none)]，用于轮换发信"""
    senders = []
    if GMAIL_APP_PASSWORD:
        senders.append((GMAIL_ADDRESS, "gmail_smtp", None))
    if SMTP_ACCOUNTS_JSON and Path(SMTP_ACCOUNTS_JSON).exists():
        try:
            with open(SMTP_ACCOUNTS_JSON, "r", encoding="utf-8") as f:
                accs = json.load(f)
            for k, v in accs.items():
                addr = v.get("from") or v.get("user")
                if addr:
                    senders.append((addr, k, v))
        except Exception:
            pass
    if not senders and GMAIL_API_CREDENTIALS and Path(GMAIL_API_CREDENTIALS).exists() and GMAIL_API_TOKEN and Path(GMAIL_API_TOKEN).exists():
        senders.append((GMAIL_ADDRESS, "gmail_api", None))
    return senders


def _get_gmail_service():
    """复用 邮件序列发送 的 Gmail API OAuth 授权"""
    global _gmail_service
    if _gmail_service is not None:
        return _gmail_service
    if not GMAIL_API_CREDENTIALS or not Path(GMAIL_API_CREDENTIALS).exists():
        return None
    if not GMAIL_API_TOKEN or not Path(GMAIL_API_TOKEN).exists():
        return None
    try:
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request

        scopes = ["https://www.googleapis.com/auth/gmail.send", "https://www.googleapis.com/auth/gmail.readonly"]
        creds = Credentials.from_authorized_user_file(GMAIL_API_TOKEN, scopes)
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(GMAIL_API_CREDENTIALS, scopes)
                creds = flow.run_local_server(port=0)
            with open(GMAIL_API_TOKEN, "w") as f:
                f.write(creds.to_json())
        from googleapiclient.discovery import build
        _gmail_service = build("gmail", "v1", credentials=creds)
        return _gmail_service
    except Exception as e:
        print(f"   ⚠ Gmail API 初始化失败: {e}")
        return None


def _markdown_to_html(text):
    """将 Markdown 转为 HTML，保留排版：标题、加粗、列表、换行、落款"""
    if not text:
        return ""
    import re
    lines = text.split("\n")
    out = []
    in_ol = in_ul = False
    in_signature = False  # --- 之后的落款区块

    def close_lists():
        nonlocal in_ol, in_ul
        if in_ol:
            out.append("</ol>")
            in_ol = False
        if in_ul:
            out.append("</ul>")
            in_ul = False

    for line in lines:
        if line.strip() == "---":
            close_lists()
            if in_signature:
                out.append("</div>")
                in_signature = False
            out.append("<hr style='border:none;border-top:1px solid #eee;margin:1em 0;'>")
            in_signature = True
            out.append("<div style='margin-top:1em;font-size:0.95em;'>")  # 落款区块开始
            continue
        # ### 三级标题
        m = re.match(r'^###\s+(.+)$', line)
        if m:
            close_lists()
            out.append(f"<h3>{m.group(1)}</h3>")
            continue
        m = re.match(r'^##\s+(.+)$', line)
        if m:
            close_lists()
            out.append(f"<h2>{m.group(1)}</h2>")
            continue
        m = re.match(r'^#\s+(.+)$', line)
        if m:
            close_lists()
            out.append(f"<h1>{m.group(1)}</h1>")
            continue
        # 有序列表 1. 2. 3.
        m = re.match(r'^\d+\.\s+(.+)$', line)
        if m:
            if not in_ol:
                if in_ul:
                    out.append("</ul>")
                    in_ul = False
                out.append("<ol>")
                in_ol = True
            cont = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', m.group(1))
            cont = re.sub(r'\[([^\]]+)\]\((mailto:[^\)]+)\)', r'<a href="\2">\1</a>', cont)
            cont = re.sub(r'\[([^\]]+)\]\((https?://[^\)]+)\)', r'<a href="\2">\1</a>', cont)
            cont = re.sub(r'(https?://[^\s<>\)]+)', r'<a href="\1">\1</a>', cont)
            out.append(f"<li>{cont}</li>")
            continue
        # 无序列表 - item
        m = re.match(r'^-\s+(.+)$', line)
        if m:
            if not in_ul:
                if in_ol:
                    out.append("</ol>")
                    in_ol = False
                out.append("<ul>")
                in_ul = True
            cont = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', m.group(1))
            cont = re.sub(r'\[([^\]]+)\]\((mailto:[^\)]+)\)', r'<a href="\2">\1</a>', cont)
            cont = re.sub(r'\[([^\]]+)\]\((https?://[^\)]+)\)', r'<a href="\2">\1</a>', cont)
            cont = re.sub(r'(https?://[^\s<>\)]+)', r'<a href="\1">\1</a>', cont)
            out.append(f"<li>{cont}</li>")
            continue
        # 普通行
        close_lists()
        s = line.strip()
        if not s:
            out.append("<br>")
        else:
            # **粗体** 在行内转换
            s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
            # 链接：Markdown [text](url) 与裸 URL
            s = re.sub(r'\[([^\]]+)\]\((mailto:[^\)]+)\)', r'<a href="\2">\1</a>', s)
            s = re.sub(r'\[([^\]]+)\]\((https?://[^\)]+)\)', r'<a href="\2">\1</a>', s)
            s = re.sub(r'(https?://[^\s<>\)]+)', r'<a href="\1">\1</a>', s)
            out.append(f"<p style='margin:0.4em 0;'>{s}</p>")
    close_lists()
    if in_signature:
        out.append("</div>")
    html = "\n".join(out)
    return f'<div style="font-family:sans-serif;line-height:1.6;width:100%;">{html}</div>'


def _register_tracking(tid, email_addr, contact_name, company_name, sequence_day):
    path = Path(TRACKING_STORE)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"ids": {}, "opens": {}, "clicks": {}, "link_clicks": {}}
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            data.setdefault("ids", {})
            data.setdefault("opens", {})
            data.setdefault("clicks", {})
            data.setdefault("link_clicks", {})
        except Exception:
            pass
    data["ids"][tid] = {"email": email_addr, "contact_name": contact_name or "", "company_name": company_name or "", "sequence_number": sequence_day, "sent_at": datetime.now().strftime("%Y-%m-%d %H:%M")}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return f"{TRACKING_BASE_URL.rstrip('/')}/track/{tid}"


def _register_click(cid, email_addr, contact_name, company_name, sequence_day, dest_url):
    """注册链接点击追踪，返回追踪 URL"""
    path = Path(TRACKING_STORE)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"ids": {}, "opens": {}, "clicks": {}, "link_clicks": {}}
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            data.setdefault("clicks", {})
            data.setdefault("link_clicks", {})
        except Exception:
            pass
    data["clicks"][cid] = {
        "email": email_addr,
        "contact_name": contact_name or "",
        "company_name": company_name or "",
        "dest_url": dest_url,
        "sequence_number": sequence_day,
        "sent_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return f"{TRACKING_BASE_URL.rstrip('/')}/click/{cid}"


def _wrap_links_with_tracking(html, to_addr, contact_name, company_name, sequence_day):
    """将 HTML 中的 https? 链接替换为追踪链接（mailto 不替换）"""
    if not TRACKING_BASE_URL:
        return html
    import re
    base_host = ""
    try:
        from urllib.parse import urlparse
        base_host = urlparse(TRACKING_BASE_URL).netloc.lower()
    except Exception:
        pass

    def replace_href(m):
        url = m.group(1)
        if url.startswith("mailto:"):
            return m.group(0)
        if "unsubscribe" in url.lower():
            return m.group(0)  # 退订链接不追踪
        if base_host and base_host in url.lower():
            return m.group(0)  # 不追踪我们自己的链接
        cid = str(uuid.uuid4())
        _register_click(cid, to_addr, contact_name, company_name, sequence_day, url)
        return f'href="{TRACKING_BASE_URL.rstrip("/")}/click/{cid}"'
    return re.sub(r'href="(https?://[^"]+)"', replace_href, html)


def send_email(to_addr, subject, body, dry_run=False, contact_name=None, company_name=None, sequence_day=1,
               smtp_account_override=None):
    """
    smtp_account_override: 指定用哪个 SMTP 账号（dict），用于多账号轮换。None 则按默认优先级选。
    """
    subject = subject or ""
    body = body or ""
    if dry_run:
        print(f"   [DRY RUN] → {to_addr}  {(subject or '')[:50]}...")
        return True
    if not to_addr or "@" not in to_addr:
        print(f"   ❌ 无效收件人: {to_addr}")
        return False
    msg = MIMEMultipart("alternative")
    from_addr = GMAIL_ADDRESS  # 默认
    msg["To"] = to_addr
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain", "utf-8"))
    html = _markdown_to_html(body)
    if TRACKING_BASE_URL:
        # 链接追踪：将正文中的 https? 链接替换为追踪 URL
        html = _wrap_links_with_tracking(html, to_addr, contact_name, company_name, sequence_day)
        # 打开追踪：像素
        tid = str(uuid.uuid4())
        url = _register_tracking(tid, to_addr, contact_name, company_name, sequence_day)
        html += f'\n<img src="{url}" width="1" height="1" alt="" />'
    msg.attach(MIMEText(html, "html", "utf-8"))
    try:
        # 指定 SMTP 账号时优先使用
        if smtp_account_override:
            from_addr = smtp_account_override.get("from") or smtp_account_override.get("user")
            msg["From"] = from_addr
            host = smtp_account_override.get("host", "smtp.qq.com")
            port = int(smtp_account_override.get("port", 587))
            user = smtp_account_override.get("user")
            password = smtp_account_override.get("password")
            if user and password:
                with smtplib.SMTP(host, port) as s:
                    s.starttls()
                    s.login(user, password)
                    s.sendmail(from_addr, to_addr, msg.as_string())
                return True
        if GMAIL_APP_PASSWORD:
            from_addr = GMAIL_ADDRESS
            msg["From"] = GMAIL_ADDRESS
            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
                s.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
                s.sendmail(GMAIL_ADDRESS, to_addr, msg.as_string())
            return True
        smtp_acc = _get_smtp_account()
        if smtp_acc:
            from_addr = smtp_acc.get("from") or smtp_acc.get("user")
            msg["From"] = from_addr
            host = smtp_acc.get("host", "smtp.qq.com")
            port = int(smtp_acc.get("port", 587))
            user = smtp_acc.get("user")
            password = smtp_acc.get("password")
            if user and password:
                with smtplib.SMTP(host, port) as s:
                    s.starttls()
                    s.login(user, password)
                    s.sendmail(from_addr, to_addr, msg.as_string())
                return True
        svc = _get_gmail_service()
        if svc:
            from_addr = GMAIL_ADDRESS
            msg["From"] = GMAIL_ADDRESS
            raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
            svc.users().messages().send(userId="me", body={"raw": raw}).execute()
            return True
        print("   ❌ 无可用的发信方式：GMAIL_APP_PASSWORD / Gmail API / smtp_accounts.json")
        return False
    except Exception as e:
        print(f"   ❌ 发送失败: {e}")
        return False


def check_replies(conn):
    if not GMAIL_APP_PASSWORD:
        return
    sent_brands = conn.execute("SELECT DISTINCT brand_name FROM emails WHERE status='sent'").fetchall()
    if not sent_brands:
        return
    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
        mail.select("inbox")
        replied = set()
        _, msg_ids = mail.search(None, "UNSEEN")
        ids = (msg_ids[0] or b"").decode().split() if msg_ids else []
        for mid in ids:
            _, raw = mail.fetch(mid, "(RFC822)")
            m = email_lib.message_from_bytes(raw[0][1])
            from_addr = m.get("From", "").lower()
            for br in sent_brands:
                ems = conn.execute("SELECT contact_email FROM emails WHERE brand_name=?", (br["brand_name"],)).fetchall()
                for e in ems:
                    if e["contact_email"].split("@")[-1].lower() in from_addr:
                        replied.add(br["brand_name"])
                        break
        mail.logout()
        for b in replied:
            mark_replied(conn, b)
            print(f"   📩 回复: {b}")
    except Exception as e:
        print(f"   ⚠ 回复检测失败: {e}")


def run(check_only=False, dry_run=False):
    has_gmail_smtp = bool(GMAIL_APP_PASSWORD)
    has_api = bool(GMAIL_API_CREDENTIALS and Path(GMAIL_API_CREDENTIALS).exists() and
                   GMAIL_API_TOKEN and Path(GMAIL_API_TOKEN).exists())
    has_smtp_accounts = bool(_get_smtp_account())
    if not has_gmail_smtp and not has_api and not has_smtp_accounts and not dry_run:
        print("❌ 请配置发信方式之一：")
        print("   方式一：3_邮件群发/.env 设置 GMAIL_APP_PASSWORD")
        print("   方式二：邮件序列发送 的 Gmail API（credentials.02.json + token.json）")
        print("   方式三：邮件序列发送 的 smtp_accounts.json（Foxmail/QQ 等）")
        sys.exit(1)
    init_db()
    conn = get_conn()
    today = date.today().isoformat()
    print(f"\n{'━'*50}\n  3_邮件群发  —  {today}")
    if dry_run:
        print("  模式: DRY RUN")
    print(f"{'━'*50}\n")
    print("📩 检测回复...")
    check_replies(conn)
    if check_only:
        return
    pending = get_pending_emails(conn, today)
    if not pending:
        print("  今天无待发邮件\n")
        return
    senders = _get_all_sender_accounts()
    if not senders:
        print("❌ 无可用发件账号")
        return
    print(f"  待发: {len(pending)} 封")
    print(f"  每发件邮箱上限: {DAILY_SEND_LIMIT} 封/天")
    print(f"  限速: 每封间隔 120–360 秒（随机）")
    print(f"  优先级: 已进入序列的联系人先发\n")
    ok, fail = 0, 0
    pending_list = list(pending)
    for i, row in enumerate(pending_list):
        r = dict(row)
        to_addr = r["contact_email"]
        subj = r.get("subject") or ""
        body_raw = r.get("body") or ""
        if not subj or not body_raw:
            print(f"  ⚠ 跳过（主题或正文为空）: {to_addr}")
            continue
        # 选一个未达上限的发件账号（轮换）
        from_addr, smtp_override = None, None
        for fa, _key, sd in senders:
            cnt = get_today_sent_count(conn, fa, today)
            if cnt < DAILY_SEND_LIMIT:
                from_addr, smtp_override = fa, sd
                break
        if from_addr is None and not dry_run:
            print(f"\n  ⚠ 今日各发件邮箱已达 {DAILY_SEND_LIMIT} 封上限，剩余 {len(pending_list)-i} 封明日再发")
            break
        if from_addr is None and dry_run:
            from_addr = senders[0][0]  # dry_run 时仅用于显示
        body = _format_email_body(body_raw, r.get("contact_name"), r.get("company_name"))
        print(f"  → {r['brand_name']}  {to_addr}" + (f"  [{from_addr}]" if from_addr else ""))
        if send_email(to_addr, subj, body, dry_run,
                      r.get("contact_name") or r["brand_name"],
                      r.get("company_name") or r["brand_name"],
                      r["sequence_day"], smtp_account_override=smtp_override):
            if not dry_run:
                mark_sent(conn, r["id"], from_addr or GMAIL_ADDRESS)
            print("     ✅ 已发送")
            ok += 1
        else:
            if not dry_run:
                mark_bounced(conn, r["id"])
            fail += 1
        # 限速：非 dry_run 且非最后一封时，随机等待 120–360 秒
        if not dry_run and i < len(pending_list) - 1:
            secs = random.randint(120, 360)
            print(f"     ⏳ 等待 {secs} 秒...")
            time.sleep(secs)
    print(f"\n  完成: 成功 {ok} | 失败 {fail}\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    run(check_only=args.check, dry_run=args.dry_run)
