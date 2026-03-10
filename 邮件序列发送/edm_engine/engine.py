#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
东南亚假睫毛全自动 EDM 引擎。

- 数据源：Google Sheets（唯一真相源，无本地邮件存储）
- 大脑：Gemini 实时生成个性化开场白，内存渲染，不发信内容落盘
- 通道：Gmail API，多发件人轮询（影子域名）
- 逻辑：36h 序列、发前回信检测并标 Replied、单号每日 100 封、间隔 120–300 秒
"""

import os
import re
import time
import random
import base64
from pathlib import Path
from string import Template
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

SCRIPT_DIR = Path(__file__).resolve().parent
SHEET_ID = os.environ.get("SHEET_ID", "")
SHEET_NAME = os.environ.get("SHEET_NAME", "Sheet1")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
SENDER_EMAILS = [e.strip() for e in os.environ.get("SENDER_EMAILS", "doraliu@unibeautycosmetics.com").split(",") if e.strip()]
MAX_PER_ACCOUNT_PER_DAY = int(os.environ.get("MAX_EMAILS_PER_ACCOUNT_PER_DAY", "100"))
# 每次运行最多发几封（例如 7 = 每次只发 5–7 封）；不设或 0 表示不限制，按每日上限发
MAX_EMAILS_PER_RUN = int(os.environ.get("MAX_EMAILS_PER_RUN", "0")) or None
DELAY_MIN = int(os.environ.get("DELAY_MIN", "120"))
DELAY_MAX = int(os.environ.get("DELAY_MAX", "300"))
SEQUENCE_INTERVAL_HOURS = float(os.environ.get("SEQUENCE_INTERVAL_HOURS", "36"))
# 凭证与密钥仅从环境变量或 .env 读取，禁止在代码中硬编码密钥或 token
CREDENTIALS_FILE = os.environ.get("GOOGLE_CREDENTIALS_JSON") or (str(SCRIPT_DIR / "credentials.json") if (SCRIPT_DIR / "credentials.json").exists() else "")
TOKEN_FILE = Path(os.environ.get("TOKEN_PATH") or str(SCRIPT_DIR / "token.json"))

# Sheet 列名（可兼容中英文）
COL_EMAIL = "邮箱"
COL_CONTACT = "客户名"
COL_COMPANY = "公司名"
COL_STATUS = "状态"
COL_LAST_SENT = "上次发送时间"
COL_SEQUENCE = "序列阶段"
COL_SENDER = "发件邮箱"

SCOPE_GMAIL_SEND = "https://www.googleapis.com/auth/gmail.send"
SCOPE_GMAIL_READ = "https://www.googleapis.com/auth/gmail.readonly"
SCOPE_SHEETS = "https://www.googleapis.com/auth/spreadsheets"


def get_credentials():
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request

    scopes = [SCOPE_GMAIL_SEND, SCOPE_GMAIL_READ, SCOPE_SHEETS]
    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), scopes)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, scopes)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())
    return creds


def get_gmail_service(creds):
    from googleapiclient.discovery import build
    return build("gmail", "v1", credentials=creds)


def get_sheets_service(creds):
    from googleapiclient.discovery import build
    return build("sheets", "v4", credentials=creds)


def sheet_read_all(sheets_service):
    """读取整个工作表，返回 list[dict]，键为第一行列名。"""
    if not SHEET_ID:
        raise ValueError("请设置环境变量 SHEET_ID（Google Sheet 的 ID）")
    result = sheets_service.spreadsheets().values().get(
        spreadsheetId=SHEET_ID,
        range=f"'{SHEET_NAME}'!A:Z",
    ).execute()
    rows = result.get("values") or []
    if not rows:
        return [], []
    headers = [str(h).strip() for h in rows[0]]
    # 列索引：邮箱、客户名、公司名、状态、上次发送时间、序列阶段、发件邮箱
    def find_col(*keywords):
        for i, h in enumerate(headers):
            if any(k in (h or "") for k in keywords):
                return i
        return None
    idx_email = find_col("邮箱", "email", "Email") if headers else 0
    idx_contact = find_col("客户名", "联系人", "name", "Name", "contact") if headers else 1
    idx_company = find_col("公司名", "公司", "company", "Company") if headers else 2
    idx_status = find_col("状态", "status", "Status") if headers else 3
    idx_last_sent = find_col("上次发送", "last_sent", "Last", "Sent") if headers else 4
    idx_sequence = find_col("序列", "stage", "sequence") if headers else 5
    idx_sender = find_col("发件", "sender", "Sender") if headers else 6
    if idx_email is None:
        idx_email = 0
    if idx_contact is None:
        idx_contact = 1
    if idx_company is None:
        idx_company = 2
    if idx_status is None:
        idx_status = 3
    if idx_last_sent is None:
        idx_last_sent = 4
    if idx_sequence is None:
        idx_sequence = 5
    if idx_sender is None:
        idx_sender = 6

    data = []
    for row_idx, r in enumerate(rows[1:], start=2):
        row = [""] * (max(idx_email, idx_contact, idx_company, idx_status, idx_last_sent, idx_sequence, idx_sender) + 1)
        for j, v in enumerate(r):
            if j < len(row):
                row[j] = str(v).strip() if v else ""
        data.append({
            "email": (row[idx_email] or "").strip(),
            "contact_name": (row[idx_contact] or "there").strip() or "there",
            "company_name": (row[idx_company] or "your company").strip() or "your company",
            "status": (row[idx_status] or "Pending").strip() or "Pending",
            "last_sent_at": (row[idx_last_sent] or "").strip(),
            "sequence_stage": (row[idx_sequence] or "1").strip() or "1",
            "sender_used": (row[idx_sender] or "").strip(),
            "_row_index": row_idx,
        })
    return data, headers


def sheet_update_cell(sheets_service, row_index: int, col_letter: str, value: str):
    """更新指定行的一列。col_letter 如 A, B, C..."""
    sheets_service.spreadsheets().values().update(
        spreadsheetId=SHEET_ID,
        range=f"'{SHEET_NAME}'!{col_letter}{row_index}",
        body={"values": [[value]]},
        valueInputOption="USER_ENTERED",
    ).execute()


def parse_time(s: str):
    if not s or not str(s).strip():
        return None
    s = str(s).strip().replace("T", " ")[:19]
    try:
        return datetime.strptime(s[:16], "%Y-%m-%d %H:%M")
    except Exception:
        pass
    try:
        return datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S")
    except Exception:
        return None


# 默认每份发送前清单条数（可被环境变量覆盖）
CHECKLIST_BATCH_SIZE = int(os.environ.get("CHECKLIST_BATCH_SIZE", "7"))


def get_gemini_opening(company_name: str, contact_name: str) -> str:
    """Gemini 根据公司名称生成一句寒暄，联想该公司近期可能发生的事（扩张、新品、市场等），仅内存不写盘。"""
    if not GEMINI_API_KEY:
        return ""
    try:
        import google.generativeai as genai
        genai.configure(api_key=GEMINI_API_KEY)
        model = genai.GenerativeModel("gemini-1.5-flash")
        prompt = (
            f"Company: {company_name}. Contact: {contact_name}. "
            "Write exactly ONE short, natural sentence in English as a warm, professional small-talk opening for a B2B cold email. "
            "Base it on something this company might have been doing recently (e.g. expansion, new product launch, market entry, store openings, awards, partnership). "
            "If you don't know the company, invent a plausible, flattering line that fits a beauty/lash brand or retailer. "
            "Do not greet (no Hi/Hello). No quotes. Output only that one sentence, nothing else."
        )
        r = model.generate_content(prompt)
        if r and r.text:
            return r.text.strip()[:300]
    except Exception:
        pass
    return ""


def load_template(stage: int) -> tuple:
    """阶段 1=Day1 首联, 2=Day2.5 价值, 3=Day4 提醒。返回 (subject, body)。"""
    names = ["template_a.txt", "template_b.txt", "template_c.txt"]
    idx = max(0, min(stage - 1, 2))
    path = SCRIPT_DIR / names[idx]
    if not path.exists():
        path = SCRIPT_DIR / "template_a.txt"
    if not path.exists():
        return "High-End Lash Supply Chain", "Hi {{contact_name}} at {{company_name}},\n\n{{gemini_opening}}\n\n[Body: Unibeauty supply chain message.]"
    raw = path.read_text(encoding="utf-8")
    subject, body = "", raw
    if raw.strip().lower().startswith("subject:"):
        first, _, rest = raw.strip().partition("\n")
        subject = first[8:].strip()
        body = rest.lstrip()
    return subject, body


def render_in_memory(subject: str, body: str, contact_name: str, company_name: str, gemini_opening: str) -> tuple:
    """使用 string.Template 在内存中替换占位符，发送后丢弃字符串，不写入任何文件。"""
    # 将 {{var}} 转为 ${var} 以便使用标准库 Template（单次替换，无二次转义）
    def to_dollar(s: str) -> str:
        return (s or "").replace("{{contact_name}}", "${contact_name}").replace("{{company_name}}", "${company_name}").replace("{{gemini_opening}}", "${gemini_opening}")
    sub = Template(to_dollar(subject)).safe_substitute(contact_name=contact_name, company_name=company_name, gemini_opening=gemini_opening)
    b = Template(to_dollar(body)).safe_substitute(contact_name=contact_name, company_name=company_name, gemini_opening=gemini_opening)
    return sub, b


def generate_send_checklist(batch_size: int = None) -> dict:
    """
    生成一份「发送前清单」：从 Sheet 选出符合 36h 冷却的 5–7 条，用 Gemini 写寒暄并在内存中渲染好邮件，不发送、不落盘。
    返回 list 每项为 {to, contact_name, company_name, subject, body, gemini_opening, sequence_stage}。
    """
    batch_size = batch_size or CHECKLIST_BATCH_SIZE
    batch_size = max(1, min(15, batch_size))  # 建议 5–7，上限 15
    result = {"checklist": [], "errors": []}
    if not SHEET_ID:
        result["errors"].append("SHEET_ID 未设置")
        return result
    if not CREDENTIALS_FILE:
        result["errors"].append("GOOGLE_CREDENTIALS_JSON 未设置")
        return result

    creds = get_credentials()
    sheets = get_sheets_service(creds)
    leads, _ = sheet_read_all(sheets)
    now = datetime.now()
    interval = timedelta(hours=SEQUENCE_INTERVAL_HOURS)

    candidates = []
    for row in leads:
        if row["status"] == "Replied":
            continue
        if not row["email"] or "@" not in row["email"]:
            continue
        last = parse_time(row["last_sent_at"])
        if last and (now - last) < interval:
            continue
        candidates.append(row)

    for row in candidates[:batch_size]:
        contact_name = row["contact_name"] or "there"
        company_name = row["company_name"] or "your company"
        stage = int(row["sequence_stage"] or "1") if str(row["sequence_stage"] or "1").isdigit() else 1
        gemini_opening = get_gemini_opening(company_name, contact_name)
        subject, body = load_template(stage)
        if gemini_opening and "{{gemini_opening}}" not in body:
            body = body.replace("Hi {{contact_name}} at {{company_name}},", f"Hi {{contact_name}} at {{company_name}},\n\n{gemini_opening}")
        sub, b = render_in_memory(subject, body, contact_name, company_name, gemini_opening)
        result["checklist"].append({
            "to": row["email"],
            "contact_name": contact_name,
            "company_name": company_name,
            "subject": sub,
            "body": b,
            "gemini_opening": gemini_opening,
            "sequence_stage": stage,
        })

    return result


def has_reply_from(gmail_service, from_email: str) -> bool:
    try:
        q = f"from:{from_email} in:inbox"
        resp = gmail_service.users().messages().list(userId="me", q=q, maxResults=1).execute()
        return len(resp.get("messages") or []) > 0
    except Exception:
        return False


def send_email(gmail_service, to: str, subject: str, body: str, from_email: str):
    msg = MIMEMultipart()
    msg["to"] = to
    msg["from"] = from_email
    msg["subject"] = subject
    msg.attach(MIMEText(body, "plain", "utf-8"))
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    gmail_service.users().messages().send(userId="me", body={"raw": raw}).execute()


def run_engine() -> dict:
    """执行一轮发信逻辑，返回统计。不落盘邮件内容，不生成任何本地客户/邮件文件。"""
    result = {"sent": 0, "skipped_replied": 0, "skipped_interval": 0, "skipped_quota": 0, "errors": []}
    if not SHEET_ID:
        result["errors"].append("SHEET_ID 未设置（请配置 .env 或环境变量）")
        return result
    if not CREDENTIALS_FILE:
        result["errors"].append("GOOGLE_CREDENTIALS_JSON 未设置（请配置 .env 或环境变量）")
        return result

    creds = get_credentials()
    gmail = get_gmail_service(creds)
    sheets = get_sheets_service(creds)

    leads, headers = sheet_read_all(sheets)
    # 表头列索引（用于写回）
    def col_letter(i):
        if i is None or i < 0:
            return "D"
        if i < 26:
            return chr(65 + i)
        return "A" + chr(65 + i - 26)
    def find_col(hdrs, kw):
        for i, h in enumerate(hdrs or []):
            if any(k in (h or "") for k in kw):
                return i
        return None
    col_status = find_col(headers, ["状态", "status"])
    col_last_sent = find_col(headers, ["上次发送", "last_sent", "Last", "Sent"])
    col_sequence = find_col(headers, ["序列", "stage", "sequence"])
    col_sender = find_col(headers, ["发件", "sender"])
    if col_status is None:
        col_status = 3
    if col_last_sent is None:
        col_last_sent = 4
    if col_sequence is None:
        col_sequence = 5
    if col_sender is None:
        col_sender = 6

    now = datetime.now()
    interval = timedelta(hours=SEQUENCE_INTERVAL_HOURS)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    # 今日每发件人已发数量（从 Sheet 统计）
    sent_today_by_sender = {s: 0 for s in SENDER_EMAILS}
    for row in leads:
        t = parse_time(row["last_sent_at"])
        if t and t >= today_start and row["sender_used"] in sent_today_by_sender:
            sent_today_by_sender[row["sender_used"]] = sent_today_by_sender.get(row["sender_used"], 0) + 1

    to_send = []
    for row in leads:
        if row["status"] == "Replied":
            continue
        if not row["email"] or "@" not in row["email"]:
            continue
        last = parse_time(row["last_sent_at"])
        if last and (now - last) < interval:
            result["skipped_interval"] += 1
            continue
        stage = int(row["sequence_stage"] or "1") if str(row["sequence_stage"] or "1").isdigit() else 1
        sender = row["sender_used"] or SENDER_EMAILS[0]
        if sent_today_by_sender.get(sender, 0) >= MAX_PER_ACCOUNT_PER_DAY:
            result["skipped_quota"] += 1
            continue
        to_send.append(row)

    # 按发件人均衡：优先选今日发送数还未满的；再按「每次运行上限」截断
    cap = sum(MAX_PER_ACCOUNT_PER_DAY - sent_today_by_sender.get(s, 0) for s in SENDER_EMAILS)
    to_send = to_send[:cap]
    if MAX_EMAILS_PER_RUN:
        to_send = to_send[:MAX_EMAILS_PER_RUN]

    sender_index = 0
    for row in to_send:
        email = row["email"]
        if has_reply_from(gmail, email):
            result["skipped_replied"] += 1
            # 写回 Sheet：状态 = Replied
            try:
                sheet_update_cell(sheets, row["_row_index"], col_letter(col_status), "Replied")
            except Exception:
                pass
            continue

        contact_name = row["contact_name"] or "there"
        company_name = row["company_name"] or "your company"
        stage = int(row["sequence_stage"] or "1") if str(row["sequence_stage"] or "1").isdigit() else 1
        # 本轮发送的是当前 stage 的模板；发完后序列阶段+1（下一轮发下一封）
        subject, body = load_template(stage)
        next_stage = min(3, stage + 1) if stage < 3 else 3
        gemini_opening = get_gemini_opening(company_name, contact_name)
        if gemini_opening and "{{gemini_opening}}" in body:
            pass
        elif gemini_opening and "{{gemini_opening}}" not in body:
            body = body.replace("Hi {{contact_name}} at {{company_name}},", f"Hi {{contact_name}} at {{company_name}},\n\n{gemini_opening}")
        sub, b = render_in_memory(subject, body, contact_name, company_name, gemini_opening)

        # 选一个今日未满额的发件人（轮询）
        from_addr = None
        for _ in range(len(SENDER_EMAILS)):
            cand = SENDER_EMAILS[sender_index % len(SENDER_EMAILS)]
            sender_index += 1
            if sent_today_by_sender.get(cand, 0) < MAX_PER_ACCOUNT_PER_DAY:
                from_addr = cand
                break
        if from_addr is None:
            result["skipped_quota"] += 1
            continue

        try:
            send_email(gmail, email, sub, b, from_addr)
        except Exception as e:
            result["errors"].append(f"{email}: {e}")
            continue

        result["sent"] += 1
        sent_today_by_sender[from_addr] = sent_today_by_sender.get(from_addr, 0) + 1

        now_str = now.strftime("%Y-%m-%d %H:%M")
        try:
            sheet_update_cell(sheets, row["_row_index"], col_letter(col_last_sent), now_str)
            sheet_update_cell(sheets, row["_row_index"], col_letter(col_sequence), str(next_stage))
            sheet_update_cell(sheets, row["_row_index"], col_letter(col_sender), from_addr)
        except Exception as ex:
            result["errors"].append(f"Sheet update {email}: {ex}")

        if result["sent"] < len(to_send):
            time.sleep(random.randint(DELAY_MIN, DELAY_MAX))

    return result


if __name__ == "__main__":
    import sys
    if "--checklist" in sys.argv or "-c" in sys.argv:
        try:
            n = 7
            for i, a in enumerate(sys.argv):
                if a in ("--checklist", "-c") and i + 1 < len(sys.argv) and sys.argv[i + 1].isdigit():
                    n = int(sys.argv[i + 1])
                    break
            out = generate_send_checklist(batch_size=n)
            print("发送前清单（共 %d 条，仅预览不发送）" % len(out["checklist"]))
            for i, item in enumerate(out["checklist"], 1):
                print("-" * 40)
                print("[%d] To: %s | %s @ %s" % (i, item["to"], item["contact_name"], item["company_name"]))
                print("寒暄: %s" % (item["gemini_opening"] or "(无)"))
                print("Subject: %s" % item["subject"])
                print("Body (前 200 字): %s..." % (item["body"][:200] if len(item["body"]) > 200 else item["body"]))
            if out["errors"]:
                print("Errors:", out["errors"])
        except Exception as e:
            print("Error:", e)
            sys.exit(1)
    else:
        r = run_engine()
        print("Sent:", r["sent"])
        print("Skipped (replied):", r["skipped_replied"])
        print("Skipped (interval):", r["skipped_interval"])
        print("Skipped (quota):", r["skipped_quota"])
        if r["errors"]:
            print("Errors:", r["errors"])
