#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
假睫毛业务序列发信脚本（通用版，不写死文件名）。

- **名单与跟踪表**：运行后提示「请输入名单文件名」「请输入状态跟踪表文件名」，或通过 --leads/--tracker 传入；换名单无需改脚本。列名固定认「邮箱、客户名/联系人、公司名/公司」一一对应。
- 开头称呼：Dear 公司名 客户名（或客户名/公司名为空时的兜底）。
- 使用 Google Workspace 企业邮箱（Gmail API）或 SMTP 多账号发信。
- 发信前：用 Gmail API 搜索收件箱是否已有该客户回信；若有则标记为 Replied，永久剔除队列。
- 两封邮件间隔 ≥ 30 小时；同一收件人仅当 last_sent + 30h < now 且未回复时才发下一封。
- 随机延迟 120–460 秒/封，每日上限可配；状态记录在指定的 tracker CSV（精确到分钟）。
- 邮件回执（MDN）：默认请求读信回执（Disposition-Notification-To），有助于邮箱信誉与参与度；可通过 REQUEST_READ_RECEIPT=0 关闭。

手动移出：在状态跟踪表中删除该行或把 status 改为 Manual_Exit，下次运行即不再发。

依赖：pip install -r requirements.txt
配置：.env 中可选变量；Google 需 credentials.02.json（或设 GOOGLE_CREDENTIALS_JSON）+ 首次运行 OAuth 生成 token.json。
"""

import os
import re
import sys
import time
import random
import base64
import csv
import uuid
import json as _json
from pathlib import Path
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import pandas as pd

try:
    import markdown
except ImportError:
    markdown = None

# 加载 .env
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

# ---------- 配置（可被环境变量覆盖；名单/跟踪表文件名也可运行时通过参数或提示输入）----------
SCRIPT_DIR = Path(__file__).resolve().parent
# 默认文件名（不写死：运行时可用 --leads/--tracker 或交互输入覆盖）
DEFAULT_LEADS_FILE = "leads.csv"
DEFAULT_TRACKER_FILE = "status_tracker.csv"
LEADS_CSV = os.environ.get("LEADS_CSV", str(SCRIPT_DIR / DEFAULT_LEADS_FILE))
TRACKER_CSV = os.environ.get("TRACKER_CSV", str(SCRIPT_DIR / DEFAULT_TRACKER_FILE))
# 模板来源：仅 睫毛邮件/v2 英文版；有国家时由 Claude 实时翻译为目标语言，不在本地保存多语言版本
TEMPLATE_BASE = SCRIPT_DIR / "睫毛邮件"
TEMPLATE_DIR = TEMPLATE_BASE / "v2"
USE_LIVE_TRANSLATION = os.environ.get("USE_LIVE_TRANSLATION", "1").strip().lower() in ("1", "true", "yes")
MAX_EMAILS_PER_DAY = int(os.environ.get("MAX_EMAILS_PER_DAY", "100"))
DELAY_MIN = int(os.environ.get("DELAY_MIN", "120"))
DELAY_MAX = int(os.environ.get("DELAY_MAX", "460"))
SEQUENCE_INTERVAL_HOURS = float(os.environ.get("SEQUENCE_INTERVAL_HOURS", "30"))
SKIP_REPLY_CHECK = os.environ.get("SKIP_REPLY_CHECK", "").lower() in ("1", "true", "yes")
# 序列总封数：发满后标 Completed 不再发。0 表示不限制；睫毛邮件/v2 共 33 封，可设 33
TOTAL_TEMPLATES = int(os.environ.get("TOTAL_TEMPLATES", "33"))
# 落款：模板正文已含完整落款（公司介绍+链接、Website+联系方式、退订）时设为 0，脚本不再追加，避免重复
ADD_FIXED_CLOSING = os.environ.get("ADD_FIXED_CLOSING", "0").strip().lower() in ("1", "true", "yes")
# 可选：个性化介绍 API。模板中写 {{custom_intro}} 时，脚本会请求该 API 获取 2～3 行对客户公司的介绍并替换
CUSTOM_INTRO_API_URL = os.environ.get("CUSTOM_INTRO_API_URL", "").strip()
CUSTOM_INTRO_API_KEY = os.environ.get("CUSTOM_INTRO_API_KEY", "").strip()
# 多账号轮发：6 账号每账号 100/天、共 600。例：SENDER_ACCOUNTS=gmail,enterprise,jamail,qq1,qq2,qq3,qq4
SENDER_ACCOUNTS_RAW = os.environ.get("SENDER_ACCOUNTS", "").strip()
SENDER_ACCOUNTS = [a.strip() for a in SENDER_ACCOUNTS_RAW.split(",") if a.strip()] if SENDER_ACCOUNTS_RAW else []
MAX_EMAILS_PER_ACCOUNT = int(os.environ.get("MAX_EMAILS_PER_ACCOUNT", "100"))
DAILY_COUNT_FILE = SCRIPT_DIR / ".daily_send_count.json"
# 跟进策略：按联系人顺序绑定发件账号，全程同一后缀。前 N 个用 Gmail，接下来 N 个用企业邮箱，再 300 用 QQ 轮询
ACCOUNT_TIER_GMAIL = int(os.environ.get("ACCOUNT_TIER_GMAIL", "100"))       # 前 100 人 → Gmail
ACCOUNT_TIER_ENTERPRISE = int(os.environ.get("ACCOUNT_TIER_ENTERPRISE", "100"))  # 接下来 100 人 → 企业邮箱
ACCOUNT_TIER_QQ_COUNT = int(os.environ.get("ACCOUNT_TIER_QQ_COUNT", "300"))  # 再 300 人 → QQ 轮询
USE_ACCOUNT_BINDING = os.environ.get("USE_ACCOUNT_BINDING", "1").strip().lower() in ("1", "true", "yes")
# 当地发送窗口：根据客户国家在对方当地时间 8:00–19:00 发送；晚上 19:00 之前结束；名单需有「国家」列；SEND_AT_LOCAL_9AM=0 关闭
SEND_AT_LOCAL_9AM = os.environ.get("SEND_AT_LOCAL_9AM", "1").strip().lower() in ("1", "true", "yes")
LOCAL_HOUR_START = int(os.environ.get("LOCAL_HOUR_START", "8"))   # 当地几点起算（默认 8:00）
LOCAL_HOUR_END = int(os.environ.get("LOCAL_HOUR_END", "19"))      # 当地几点前结束（默认 19:00，即晚上 7 点前）
# 已读追踪：配置 TRACKING_BASE_URL 后，每封邮件插入 1×1 像素，客户打开即记录；需同时运行 tracking_server.py 提供 /track、/stats_opened、/export_opened
TRACKING_BASE_URL = os.environ.get("TRACKING_BASE_URL", "").strip().rstrip("/")
TRACKING_STORE = os.environ.get("TRACKING_STORE", str(SCRIPT_DIR / ".tracking_store.json"))
# 邮件回执（MDN）：REQUEST_READ_RECEIPT=1 时在每封邮件中加入读信回执请求，回执发往 READ_RECEIPT_EMAIL（默认与 REPLY_TO_EMAIL 一致），有利于邮箱信誉
# 每客户预生成内容（工厂介绍、环球介绍、对客户公司的理解）：由 generate_per_customer_content.py 用 Claude 批量生成后写入的 JSON 路径
PER_CUSTOMER_CONTENT_JSON = os.environ.get("PER_CUSTOMER_CONTENT_JSON", "").strip()
# 邮件排版布局：default/minimal/card/professional，对应 睫毛邮件/layouts/*.html；不填或找不到则用默认
EMAIL_LAYOUT = os.environ.get("EMAIL_LAYOUT", "").strip().lower() or "default"

# 列名多种写法（与 Lusha / Claude_Code_邮件优化指令 占位符一致）
EMAIL_COLS = ["邮箱", "email", "Email", "EMAIL", "目标客户", "目标邮箱"]
NAME_COLS = ["客户名", "联系人", "name", "Name", "contact_name", "客户名称", "目标名字", "目标姓名"]
COMPANY_COLS = ["公司名", "公司", "company", "Company", "公司名称", "目标公司"]
TITLE_COLS = ["职位", "job_title", "title", "position", "Job Title", "Position"]
COUNTRY_COLS = ["国家", "country", "Country", "国家/地区", "市场"]
FIRST_NAME_COLS = ["first_name", "First name", "名"]
LAST_NAME_COLS = ["last_name", "Last name", "姓"]

# 固定邮件模板头尾（README「固定邮件模板规范」）：每次发送自动套用，模板文件只需写 Subject + 正文主体
FIXED_OPENING = "Dear {{company_name}} {{contact_name}},\n\n"
FIXED_CLOSING = """

If you would like to gain a comprehensive understanding of our company's strengths—such as product process design, exclusive patents, channel policies, latest product recommendations, corporate background, and factory certifications—we recommend visiting our official website. You will find systematic and complete information there for your reference: **https://unibeautycosmetics.com/**

---

Warm regards,

Dora | Product Development Manager
Unibeauty Supply Chain
Empowering global lash brands through innovation and craftsmanship. ✨

📞 WhatsApp: +86 176 6968 8977
📧 Email: doraliu@unibeautycosmetics.com / liudora677@gmail.com
🌐 Website: https://unibeautycosmetics.com/

---
**Unsubscribe:** If you no longer wish to receive these emails, please reply with "Unsubscribe" or click here to opt out: [Unsubscribe from this list](mailto:doraliu@unibeautycosmetics.com?subject=Unsubscribe%20from%20Unibeauty%20emails).
"""


def first_match(row_or_cols, candidates, default=""):
    if isinstance(row_or_cols, dict):
        for c in candidates:
            if c in row_or_cols and pd.notna(row_or_cols.get(c)) and str(row_or_cols.get(c)).strip():
                return str(row_or_cols.get(c)).strip()
        return default
    # else list of column names
    for c in candidates:
        if c in row_or_cols:
            return c
    return None


def load_leads(path: str) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Leads 文件不存在: {path}")
    df = pd.read_csv(path, encoding="utf-8-sig")
    df = df.astype(str).replace("nan", "").fillna("")
    return df


def extract_lead_columns(df: pd.DataFrame):
    cols = list(df.columns)
    email_col = first_match(cols, EMAIL_COLS)
    name_col = first_match(cols, NAME_COLS)
    company_col = first_match(cols, COMPANY_COLS)
    title_col = first_match(cols, TITLE_COLS)
    country_col = first_match(cols, COUNTRY_COLS)
    if not email_col:
        raise ValueError("Leads CSV 中未找到邮箱列，请使用列名之一: " + ", ".join(EMAIL_COLS))
    return email_col, name_col, company_col, title_col, country_col


def _derive_first_last(contact_name: str) -> tuple:
    """从 contact_name 推断 first_name, last_name（用于占位符 {{first_name}}/{{last_name}}，与 Lusha 一致）。"""
    s = (contact_name or "").strip()
    if not s or s.lower() == "there":
        return "there", ""
    parts = s.split(None, 1)
    return parts[0], (parts[1] if len(parts) > 1 else "")


def build_lead_rows(df: pd.DataFrame, email_col: str, name_col: str, company_col: str, title_col: str = None, country_col: str = None):
    rows = []
    for idx, r in df.iterrows():
        email = (r.get(email_col) or "").strip()
        if not email or "@" not in email:
            continue
        name = first_match(r, NAME_COLS, "there") or "there"
        company = first_match(r, COMPANY_COLS, "your company") or "your company"
        job_title = (r.get(title_col) or "").strip() if title_col else ""
        country = (r.get(country_col) or "").strip() if country_col else ""
        first = first_match(r, FIRST_NAME_COLS, "")
        last = first_match(r, LAST_NAME_COLS, "")
        if not first and not last:
            first, last = _derive_first_last(name)
        elif not first:
            first = name or "there"
        rows.append({
            "email": email,
            "contact_name": name,
            "company_name": company,
            "job_title": job_title,
            "country": country,
            "first_name": first,
            "last_name": last,
            "lead_index": len(rows),  # 在名单中的顺序，用于绑定发件账号（前100→Gmail，接下来100→企业，再300→QQ）
        })
    return rows


def _get_v2_template_files(template_dir: Path = None) -> list:
    """指定目录下 *_v2.md 或 *_v2.html 按编号排序；同一编号时 .html 优先（支持 Cursor 写 HTML 设计风格信件）。"""
    td = template_dir or TEMPLATE_DIR
    if not td.exists():
        return []
    def _num(f):
        try:
            return int(re.search(r"^(\d+)", f.name).group(1))
        except Exception:
            return 999
    by_num = {}
    for f in td.glob("*_v2.md"):
        by_num[_num(f)] = f
    for f in td.glob("*_v2.html"):
        by_num[_num(f)] = f  # .html 覆盖同号 .md
    return [by_num[k] for k in sorted(by_num.keys())]


def load_template(sequence_number: int, country: str = "") -> tuple:
    """从 睫毛邮件/v2 加载英文模板；返回 (subject, body)。语言转换由调用方在发信前根据 country 实时翻译。"""
    files = _get_v2_template_files(TEMPLATE_DIR)
    if not files:
        raise FileNotFoundError(f"未找到模板文件：{TEMPLATE_DIR} 下无 *_v2.md 或 *_v2.html")
    idx = min(sequence_number - 1, len(files) - 1)
    f = files[idx]
    lines = f.read_text(encoding="utf-8").strip().split("\n")
    subject = ""
    start = 0
    if lines and "subject:" in lines[0].lower():
        subject = re.sub(r"^\*?\*?Subject:\*?\*?\s*", "", lines[0], flags=re.I).strip()
        start = 1
    if start < len(lines) and lines[start].strip() == "---":
        start += 1
    body = "\n".join(lines[start:]).strip() if start < len(lines) else ""
    return subject, body


def fill_template(
    subject: str,
    body: str,
    contact_name: str,
    company_name: str,
    first_name: str = "",
    last_name: str = "",
    job_title: str = "",
) -> tuple:
    """替换 Lusha/指令 常用占位符：{{first_name}}、{{last_name}}、{{company_name}}、{{contact_name}}、{{job_title}}/{{职位}}。空值时兜底：contact_name→there，company_name→your company。"""
    contact_name = (contact_name or "").strip() or "there"
    company_name = (company_name or "").strip() or "your company"
    job_title = (job_title or "").strip()
    first = (first_name or "").strip() or (contact_name.split(None, 1)[0] if contact_name and contact_name != "there" else "there")
    last = (last_name or "").strip() or (contact_name.split(None, 1)[1] if contact_name and contact_name != "there" and len(contact_name.split(None, 1)) > 1 else "")
    sub = subject.replace("{{first_name}}", first).replace("{{last_name}}", last).replace("{{company_name}}", company_name).replace("{{contact_name}}", contact_name).replace("{{job_title}}", job_title).replace("{{职位}}", job_title)
    b = body.replace("{{first_name}}", first).replace("{{last_name}}", last).replace("{{company_name}}", company_name).replace("{{contact_name}}", contact_name).replace("{{job_title}}", job_title).replace("{{职位}}", job_title)
    return sub, b


_per_customer_content_cache = None


def _get_per_customer_content(lead: dict) -> dict:
    """从 PER_CUSTOMER_CONTENT_JSON 中读取该客户预生成的 factory_intro / global_intro / client_understanding。"""
    global _per_customer_content_cache
    path = PER_CUSTOMER_CONTENT_JSON
    if not path:
        return {}
    p = Path(path)
    if not p.is_absolute():
        p = SCRIPT_DIR / path
    if not p.exists():
        return {}
    try:
        if _per_customer_content_cache is None:
            _per_customer_content_cache = _json.loads(p.read_text(encoding="utf-8"))
        data = _per_customer_content_cache.get(lead.get("email", "").strip()) or {}
        return {
            "factory_intro": (data.get("factory_intro") or "").strip(),
            "global_intro": (data.get("global_intro") or "").strip(),
            "client_understanding": (data.get("client_understanding") or "").strip(),
        }
    except Exception:
        return {}


def fetch_custom_intro(lead: dict) -> str:
    """若配置了 CUSTOM_INTRO_API_URL，请求 API 获取对该客户公司的 2～3 行介绍，用于替换模板中的 {{custom_intro}}。"""
    if not CUSTOM_INTRO_API_URL:
        return ""
    import urllib.request
    import json as _json
    try:
        payload = _json.dumps({
            "company_name": lead.get("company_name", ""),
            "contact_name": lead.get("contact_name", ""),
            "email": lead.get("email", ""),
        }).encode("utf-8")
        req = urllib.request.Request(
            CUSTOM_INTRO_API_URL,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        if CUSTOM_INTRO_API_KEY:
            req.add_header("Authorization", f"Bearer {CUSTOM_INTRO_API_KEY}")
            req.add_header("X-API-Key", CUSTOM_INTRO_API_KEY)
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = _json.loads(resp.read().decode("utf-8"))
            return (data.get("intro") or data.get("text") or "").strip() or ""
    except Exception:
        return ""


def ensure_tracker(tracker_path: str, leads: list) -> pd.DataFrame:
    """若 tracker 不存在则从 leads 初始化；否则读取并合并 leads 中新增的邮箱。"""
    path = Path(tracker_path)
    if path.exists():
        df = pd.read_csv(path, encoding="utf-8-sig")
        df = df.astype(str).replace("nan", "").fillna("")
        email_col = "email" if "email" in df.columns else df.columns[0]
        existing = set(df[email_col].astype(str).str.strip())
        if "sender_account" not in df.columns:
            df["sender_account"] = ""
        for lead in leads:
            if lead["email"] not in existing:
                new_row = {col: "" for col in df.columns}
                new_row[email_col] = lead["email"]
                if "last_sent_at" in df.columns:
                    new_row["last_sent_at"] = ""
                if "sequence_number" in df.columns:
                    new_row["sequence_number"] = "0"
                if "status" in df.columns:
                    new_row["status"] = "Active"
                if "sender_account" in df.columns:
                    new_row["sender_account"] = ""
                df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
        return df
    rows = []
    for lead in leads:
        rows.append({
            "email": lead["email"],
            "last_sent_at": "",
            "sequence_number": "0",
            "status": "Active",
            "sender_account": "",
        })
    df = pd.DataFrame(rows)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return df


def tracker_columns(df: pd.DataFrame) -> tuple:
    email_col = "email" if "email" in df.columns else df.columns[0]
    sent_col = "last_sent_at" if "last_sent_at" in df.columns else None
    seq_col = "sequence_number" if "sequence_number" in df.columns else None
    status_col = "status" if "status" in df.columns else None
    sender_col = "sender_account" if "sender_account" in df.columns else None
    return email_col, sent_col, seq_col, status_col, sender_col


def get_gmail_service(account_name: str = "gmail"):
    """获取 Gmail API 服务。account_name: gmail（个人）或 enterprise（企业邮箱）。"""
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    if account_name == "enterprise":
        creds_file = os.environ.get("GOOGLE_CREDENTIALS_ENTERPRISE", str(SCRIPT_DIR / "credentials_enterprise.json"))
        creds_path = Path(creds_file)
        if not creds_path.is_absolute():
            creds_path = SCRIPT_DIR / creds_file
        token_file = SCRIPT_DIR / "token_enterprise.json"
    else:
        creds_file = os.environ.get("GOOGLE_CREDENTIALS_JSON", str(SCRIPT_DIR / "credentials.02.json"))
        creds_path = Path(creds_file)
        if not creds_path.is_absolute():
            creds_path = SCRIPT_DIR / creds_file
        token_file = SCRIPT_DIR / "token.json"
    if not creds_path.exists():
        return None
    scopes = [
        "https://www.googleapis.com/auth/gmail.send",
        "https://www.googleapis.com/auth/gmail.readonly",
    ]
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
    return build("gmail", "v1", credentials=creds)


def has_reply_from(service, from_email: str) -> bool:
    """收件箱中是否已有来自 from_email 的邮件（视为对方回复）。"""
    try:
        q = f"from:{from_email} in:inbox"
        resp = service.users().messages().list(userId="me", q=q, maxResults=1).execute()
        msgs = resp.get("messages") or []
        return len(msgs) > 0
    except Exception:
        return False


def _load_layout_wrapper(layout_name: str) -> str:
    """加载排版布局 HTML，含 {{content}} 占位符；不存在则返回空（表示不套用布局）。"""
    if not layout_name:
        return ""
    path = TEMPLATE_BASE / "layouts" / f"{layout_name}.html"
    if not path.exists():
        return ""
    try:
        return path.read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def _looks_like_html(s: str) -> bool:
    """正文是否已是 HTML（用于支持 Cursor 写 HTML 模板、发信时走 HTML 源码）。"""
    t = (s or "").strip()
    if not t:
        return False
    return (t.startswith("<") or "<!doctype" in t[:50].lower() or
            "<html" in t[:80].lower() or "<div" in t[:80].lower() or
            "<table" in t[:80].lower() or "<section" in t[:80].lower())


def body_to_html(body: str) -> str:
    """将正文转为 HTML。若已是 HTML（以 < 开头或含 html/div/table 等标签），直接透传；否则 Markdown→HTML。"""
    if _looks_like_html(body):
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
    # 控制图片宽度，避免占半边或溢出
    html_body = html_body.replace("<img ", '<img style="max-width: 100%; height: auto; display: block; margin: 12px auto;" ')
    # 自选排版：若配置 EMAIL_LAYOUT 且对应布局存在，套用布局（{{content}} 替换为正文）
    wrapper = _load_layout_wrapper(EMAIL_LAYOUT)
    if wrapper and "{{content}}" in wrapper:
        html_body = wrapper.replace("{{content}}", html_body)
    return html_body


# 客户回复统一回到此邮箱（发件可多账号，收件统一）
REPLY_TO_EMAIL = os.environ.get("REPLY_TO_EMAIL", "doraliu@unibeautycosmetics.com")
# 邮件回执（MDN）：请求读信回执，有助于邮箱信誉与参与度信号；收件方客户端可选择是否发送
REQUEST_READ_RECEIPT = os.environ.get("REQUEST_READ_RECEIPT", "1").strip().lower() in ("1", "true", "yes")
READ_RECEIPT_EMAIL = (os.environ.get("READ_RECEIPT_EMAIL", "").strip() or REPLY_TO_EMAIL)

# 可选：使用 SMTP 发信。优先从「多账户配置」读取；未配置时用 .env 的 SMTP_HOST/SMTP_USER/SMTP_PASSWORD
def _load_smtp_config():
    account = os.environ.get("SMTP_ACCOUNT", "").strip()
    if account:
        import json
        path = SCRIPT_DIR / "smtp_accounts.json"
        if path.exists():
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
    f = os.environ.get("SMTP_FROM", "").strip() or u
    if h and u and p:
        return h, int(os.environ.get("SMTP_PORT", "587")), u, p, f
    return None

_smtp_cfg = _load_smtp_config()
SMTP_HOST = _smtp_cfg[0] if _smtp_cfg else ""
SMTP_PORT = _smtp_cfg[1] if _smtp_cfg else 587
SMTP_USER = _smtp_cfg[2] if _smtp_cfg else ""
SMTP_PASSWORD = _smtp_cfg[3] if _smtp_cfg else ""
SMTP_FROM = _smtp_cfg[4] if _smtp_cfg else ""
USE_SMTP = bool(SMTP_HOST and SMTP_USER and SMTP_PASSWORD)


def _make_message(to: str, subject: str, body: str, tracking_id: str = ""):
    msg = MIMEMultipart("alternative")
    msg["To"] = to
    msg["Subject"] = subject
    msg["Reply-To"] = REPLY_TO_EMAIL
    if REQUEST_READ_RECEIPT and READ_RECEIPT_EMAIL:
        msg["Disposition-Notification-To"] = READ_RECEIPT_EMAIL  # RFC 3798 读信回执
        msg["X-Confirm-Reading-To"] = READ_RECEIPT_EMAIL         # 部分旧客户端
    msg.attach(MIMEText(body, "plain", "utf-8"))
    html = body_to_html(body)
    if TRACKING_BASE_URL and tracking_id:
        html += f'<img src="{TRACKING_BASE_URL}/track/{tracking_id}" width="1" height="1" alt="" style="display:block;border:0;" />'
    msg.attach(MIMEText(html, "html", "utf-8"))
    return msg


def _register_tracking(tracking_id: str, email: str, contact_name: str, company_name: str, sequence_number: int, sent_at: str):
    """将本次发信的 tracking_id 与联系人信息写入 .tracking_store.json，供 tracking_server 统计打开次数。"""
    path = Path(TRACKING_STORE)
    data = {"ids": {}, "opens": {}}
    if path.exists():
        try:
            data = _json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    data.setdefault("ids", {})[tracking_id] = {
        "email": email,
        "contact_name": contact_name or "",
        "company_name": company_name or "",
        "sequence_number": sequence_number,
        "sent_at": sent_at,
    }
    data.setdefault("opens", {})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def send_email(service, to: str, subject: str, body: str, tracking_id: str = ""):
    """通过 Gmail API 发信。"""
    msg = _make_message(to, subject, body, tracking_id)
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    service.users().messages().send(userId="me", body={"raw": raw}).execute()


def send_email_smtp(to: str, subject: str, body: str, tracking_id: str = ""):
    """通过 SMTP 发信（.env 或 smtp_accounts 当前单账户）。"""
    send_email_smtp_with_config((SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM), to, subject, body, tracking_id)


def send_email_smtp_with_config(cfg: tuple, to: str, subject: str, body: str, tracking_id: str = ""):
    """用指定 (host, port, user, password, from) 通过 SMTP 发信，用于多账号轮发。"""
    import smtplib
    host, port, user, password, from_addr = cfg
    msg = _make_message(to, subject, body, tracking_id)
    msg["From"] = from_addr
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


def get_smtp_config_for_account(account_name: str) -> tuple:
    """从 smtp_accounts.json 读取指定账户的 (host, port, user, password, from)，不存在返回空元组。"""
    import json
    path = SCRIPT_DIR / "smtp_accounts.json"
    if not path.exists():
        return ()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        cfg = data.get(account_name) or data.get(account_name.lower())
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
    return ()


def get_daily_counts() -> dict:
    """今日各账号已发数量。键为账户名，值为今日已发数；跨日自动清空。"""
    today = datetime.now().strftime("%Y-%m-%d")
    path = DAILY_COUNT_FILE
    if path.exists():
        try:
            import json as _json
            data = _json.loads(path.read_text(encoding="utf-8"))
            if data.get("date") == today:
                return data.get("accounts", {})
        except Exception:
            pass
    return {}


def inc_daily_count(account_name: str):
    """将指定账户今日已发数 +1 并写回文件。"""
    import json as _json
    today = datetime.now().strftime("%Y-%m-%d")
    counts = get_daily_counts()
    counts[account_name] = counts.get(account_name, 0) + 1
    DAILY_COUNT_FILE.write_text(_json.dumps({"date": today, "accounts": counts}, ensure_ascii=False, indent=2), encoding="utf-8")


def get_account_for_lead_index(lead_index: int) -> str:
    """按跟进策略：前 100 → Gmail，接下来 100 → 企业邮箱，再 300 → QQ 轮询。需 SENDER_ACCOUNTS 为 gmail,enterprise,qq1,qq2,qq3,qq4 顺序。"""
    if not SENDER_ACCOUNTS:
        return ""
    n = len(SENDER_ACCOUNTS)
    if lead_index < ACCOUNT_TIER_GMAIL:
        return SENDER_ACCOUNTS[0] if n > 0 else ""
    if lead_index < ACCOUNT_TIER_GMAIL + ACCOUNT_TIER_ENTERPRISE:
        return SENDER_ACCOUNTS[1] if n > 1 else SENDER_ACCOUNTS[0]
    # 再 300 人（及以后）从第 3 个账号起轮询
    qq_accounts = SENDER_ACCOUNTS[2:] if n > 2 else SENDER_ACCOUNTS
    if not qq_accounts:
        return SENDER_ACCOUNTS[-1] if SENDER_ACCOUNTS else ""
    rest_index = lead_index - ACCOUNT_TIER_GMAIL - ACCOUNT_TIER_ENTERPRISE
    return qq_accounts[rest_index % len(qq_accounts)]


def pick_sender_account(accounts: list, max_per_account: int, max_total: int, gmail_services: dict) -> str:
    """从账户列表中选一个今日未满的账户。gmail_services: {gmail/enterprise: service} 表示使用 Gmail API 的账户。"""
    counts = get_daily_counts()
    total = sum(counts.get(a, 0) for a in accounts)
    if total >= max_total:
        return ""
    for name in accounts:
        key = name.strip().lower()
        if key in ("gmail", "enterprise") and key in gmail_services:
            if counts.get(key, 0) >= max_per_account:
                continue
            return key
        cfg = get_smtp_config_for_account(name)
        if not cfg:
            continue
        if counts.get(name, 0) >= max_per_account:
            continue
        return name
    return ""


# 国家/地区名 → 时区（用于当地 9:00 发信）；支持英文、中文、缩写
COUNTRY_TO_TZ = {
    "us": "America/New_York", "usa": "America/New_York", "美国": "America/New_York", "united states": "America/New_York",
    "uk": "Europe/London", "英国": "Europe/London", "united kingdom": "Europe/London", "gb": "Europe/London",
    "germany": "Europe/Berlin", "德国": "Europe/Berlin", "de": "Europe/Berlin",
    "france": "Europe/Paris", "法国": "Europe/Paris", "fr": "Europe/Paris",
    "thailand": "Asia/Bangkok", "泰国": "Asia/Bangkok", "th": "Asia/Bangkok",
    "australia": "Australia/Sydney", "澳大利亚": "Australia/Sydney", "au": "Australia/Sydney",
    "japan": "Asia/Tokyo", "日本": "Asia/Tokyo", "jp": "Asia/Tokyo",
    "china": "Asia/Shanghai", "中国": "Asia/Shanghai", "cn": "Asia/Shanghai",
    "india": "Asia/Kolkata", "印度": "Asia/Kolkata", "in": "Asia/Kolkata",
    "korea": "Asia/Seoul", "韩国": "Asia/Seoul", "kr": "Asia/Seoul", "south korea": "Asia/Seoul",
    "italy": "Europe/Rome", "意大利": "Europe/Rome", "it": "Europe/Rome",
    "spain": "Europe/Madrid", "西班牙": "Europe/Madrid", "es": "Europe/Madrid",
    "netherlands": "Europe/Amsterdam", "荷兰": "Europe/Amsterdam", "nl": "Europe/Amsterdam",
    "canada": "America/Toronto", "加拿大": "America/Toronto", "ca": "America/Toronto",
    "brazil": "America/Sao_Paulo", "巴西": "America/Sao_Paulo", "br": "America/Sao_Paulo",
    "indonesia": "Asia/Jakarta", "印度尼西亚": "Asia/Jakarta", "id": "Asia/Jakarta",
    "malaysia": "Asia/Kuala_Lumpur", "马来西亚": "Asia/Kuala_Lumpur", "my": "Asia/Kuala_Lumpur",
    "singapore": "Asia/Singapore", "新加坡": "Asia/Singapore", "sg": "Asia/Singapore",
    "vietnam": "Asia/Ho_Chi_Minh", "越南": "Asia/Ho_Chi_Minh", "vn": "Asia/Ho_Chi_Minh",
    "turkey": "Europe/Istanbul", "土耳其": "Europe/Istanbul", "tr": "Europe/Istanbul",
    "uae": "Asia/Dubai", "阿联酋": "Asia/Dubai", "united arab emirates": "Asia/Dubai",
    "mexico": "America/Mexico_City", "墨西哥": "America/Mexico_City", "mx": "America/Mexico_City",
    "poland": "Europe/Warsaw", "波兰": "Europe/Warsaw", "pl": "Europe/Warsaw",
    "russia": "Europe/Moscow", "俄罗斯": "Europe/Moscow", "ru": "Europe/Moscow",
}


# 国家 → 语言子文件夹后缀（v2_th=泰语、v2_ja=日语、v2_zh=中文等）；用于按客户国家选择 睫毛邮件 下的语言版本
COUNTRY_TO_LANG = {
    "thailand": "th", "泰国": "th", "th": "th",
    "japan": "ja", "日本": "ja", "jp": "ja",
    "china": "zh", "中国": "zh", "cn": "zh",
    "germany": "de", "德国": "de", "de": "de",
    "france": "fr", "法国": "fr", "fr": "fr",
    "korea": "ko", "韩国": "ko", "kr": "ko", "south korea": "ko",
    "us": "en", "usa": "en", "英国": "en", "uk": "en", "australia": "en", "canada": "en",
}


def _get_lang_for_country(country: str) -> str:
    """根据国家返回语言码；无映射返回空（用默认 v2）。"""
    if not country or not str(country).strip():
        return ""
    return COUNTRY_TO_LANG.get(str(country).strip().lower()) or ""


def _translate_email_to_language(subject: str, body: str, lang: str, lang_name: str) -> tuple:
    """用 Claude 将英文 subject+body 翻译为目标语言；保留占位符 {{xxx}}、链接、格式。"""
    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    base_url = os.environ.get("ANTHROPIC_API_BASE", "").strip().rstrip("/")
    if not api_key:
        return subject, body
    try:
        from anthropic import Anthropic
        kwargs = {"api_key": api_key}
        if base_url:
            kwargs["base_url"] = base_url
        client = Anthropic(**kwargs)
        prompt = f"""Translate this B2B cold email to {lang_name}. Keep exact (do not translate):
- Placeholders: {{{{first_name}}}}, {{{{last_name}}}}, {{{{company_name}}}}, {{{{contact_name}}}}, {{{{job_title}}}}, {{{{factory_intro}}}}, {{{{global_intro}}}}, {{{{client_understanding}}}}
- URLs and mailto links unchanged
- Markdown: **bold**, [text](url), bullet lists
- Structure and tone: professional, direct

Subject: {subject}

Body:
{body}

Output valid JSON only: {{"subject": "...", "body": "..."}}"""
        resp = client.messages.create(
            model=os.environ.get("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022"),
            max_tokens=4096,
            messages=[{"role": "user", "content": prompt}],
        )
        text = (resp.content[0].text if resp.content else "").strip()
        if "```" in text:
            for part in text.split("```"):
                if part.strip().startswith("json") or part.strip().startswith("{"):
                    text = part.replace("json", "", 1).strip()
                    break
        data = _json.loads(text)
        return (data.get("subject") or subject, data.get("body") or body)
    except Exception as e:
        print(f"   [翻译失败，使用英文] {e}")
        return subject, body


LANG_NAMES = {"th": "Thai", "ja": "Japanese", "zh": "Simplified Chinese", "ko": "Korean", "de": "German", "fr": "French"}


def _get_tz_for_country(country: str):
    """根据国家名返回 IANA 时区，无映射则返回 None（表示不按当地 9 点过滤）。"""
    if not country or not str(country).strip():
        return None
    key = str(country).strip().lower()
    return COUNTRY_TO_TZ.get(key)


def is_in_local_9am_window(lead: dict) -> bool:
    """该联系人所在时区当前是否在 LOCAL_HOUR_START–LOCAL_HOUR_END 窗口内（默认 8:00–19:00，晚上 7 点前结束）。无国家或无法映射时返回 True（不跳过）。"""
    if not SEND_AT_LOCAL_9AM:
        return True
    country = (lead.get("country") or "").strip()
    tz_name = _get_tz_for_country(country)
    if not tz_name:
        return True  # 无国家/未知国家 → 不按时间过滤，照常发
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(tz_name)
        local_now = datetime.now(tz)
        h = local_now.hour
        return LOCAL_HOUR_START <= h < LOCAL_HOUR_END
    except Exception:
        return True


def parse_tracker_time(s: str):
    if not s or not str(s).strip():
        return None
    s = str(s).strip()
    # 支持 2026-02-28 14:30 或 2026-02-28 14:30:00 或 ISO 带 T
    normalized = s.replace("T", " ")[:19]
    try:
        return datetime.strptime(normalized[:16], "%Y-%m-%d %H:%M")
    except Exception:
        pass
    try:
        return datetime.strptime(normalized[:19], "%Y-%m-%d %H:%M:%S")
    except Exception:
        pass
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def _resolve_path(path_str: str, kind: str) -> str:
    """将用户输入的文件名解析为绝对路径；若非绝对路径则相对于脚本所在目录。"""
    if not (path_str and path_str.strip()):
        return str(SCRIPT_DIR / (DEFAULT_LEADS_FILE if kind == "leads" else DEFAULT_TRACKER_FILE))
    path_str = path_str.strip()
    p = Path(path_str)
    if not p.is_absolute():
        p = SCRIPT_DIR / path_str
    return str(p.resolve())


def _get_leads_and_tracker_paths():
    """通过 argparse 或交互输入获取名单文件与状态跟踪表文件路径（不写死文件名）。"""
    import argparse
    parser = argparse.ArgumentParser(description="序列发信：按名单与间隔发邮件，支持多账号与已读追踪。")
    parser.add_argument("--leads", "-l", type=str, default=None, help="客户名单 CSV 文件名（如 leads_0301.csv）；不写则运行时会提示输入")
    parser.add_argument("--tracker", "-t", type=str, default=None, help="状态跟踪表 CSV 文件名（如 status_tracker.csv）；不写则运行时会提示输入")
    parser.add_argument("--no-prompt", action="store_true", help="不交互提示，直接使用默认或环境变量中的文件名")
    args = parser.parse_args()

    if args.no_prompt:
        leads_path = args.leads and _resolve_path(args.leads, "leads") or LEADS_CSV
        tracker_path = args.tracker and _resolve_path(args.tracker, "tracker") or TRACKER_CSV
        return leads_path, tracker_path

    if args.leads is not None:
        leads_path = _resolve_path(args.leads, "leads")
    else:
        try:
            prompt_leads = input(f"请输入名单文件名 (直接回车使用 {DEFAULT_LEADS_FILE}): ").strip() or DEFAULT_LEADS_FILE
        except EOFError:
            prompt_leads = DEFAULT_LEADS_FILE
        leads_path = _resolve_path(prompt_leads, "leads")

    if args.tracker is not None:
        tracker_path = _resolve_path(args.tracker, "tracker")
    else:
        try:
            prompt_tracker = input(f"请输入状态跟踪表文件名 (直接回车使用 {DEFAULT_TRACKER_FILE}): ").strip() or DEFAULT_TRACKER_FILE
        except EOFError:
            prompt_tracker = DEFAULT_TRACKER_FILE
        tracker_path = _resolve_path(prompt_tracker, "tracker")

    return leads_path, tracker_path


def main():
    leads_csv_path, tracker_csv_path = _get_leads_and_tracker_paths()
    print("1. 读取 leads...")
    df = load_leads(leads_csv_path)
    email_col, name_col, company_col, title_col, country_col = extract_lead_columns(df)
    leads = build_lead_rows(df, email_col, name_col, company_col, title_col, country_col)
    lead_by_email = {r["email"]: r for r in leads}
    print(f"   共 {len(leads)} 条有效 leads。")

    print("2. 加载/初始化状态跟踪表 ...")
    tracker_df = ensure_tracker(tracker_csv_path, leads)
    email_col_t, sent_col, seq_col, status_col, sender_col = tracker_columns(tracker_df)
    if not sent_col:
        tracker_df["last_sent_at"] = ""
        sent_col = "last_sent_at"
    if not seq_col:
        tracker_df["sequence_number"] = "0"
        seq_col = "sequence_number"
    if not status_col:
        tracker_df["status"] = "Active"
        status_col = "status"
    if sender_col is None:
        tracker_df["sender_account"] = ""
        sender_col = "sender_account"
        tracker_df.to_csv(tracker_csv_path, index=False, encoding="utf-8-sig")

    # 多账号轮发 或 单账号
    use_rotation = len(SENDER_ACCOUNTS) > 0
    gmail_services = {}
    if use_rotation:
        print("3. 多账号轮发（SENDER_ACCOUNTS 已配置）")
        # 构建 Gmail API 账户服务：gmail、enterprise 若在列表中且凭证存在则连接
        gmail_services = {}
        for acc in ("gmail", "enterprise"):
            if any(a.strip().lower() == acc for a in SENDER_ACCOUNTS):
                svc = get_gmail_service(acc)
                if svc:
                    gmail_services[acc] = svc
                else:
                    print(f"   [警告] {acc} 在账户列表中但凭证不存在或连接失败。")
        service = gmail_services.get("gmail") or gmail_services.get("enterprise") or None  # 回复检测用第一个可用的
    elif USE_SMTP:
        print("3. 使用 SMTP 发信（SMTP_HOST/SMTP_USER 已配置）")
        service = None
    else:
        print("3. 连接 Gmail API...")
        service = get_gmail_service()

    now = datetime.now()
    interval = timedelta(hours=SEQUENCE_INTERVAL_HOURS)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    if use_rotation:
        daily_counts = get_daily_counts()
        sent_today = sum(daily_counts.get(a, 0) for a in SENDER_ACCOUNTS)
        remaining_today = max(0, MAX_EMAILS_PER_DAY - sent_today)
        print(f"   今日已发 {sent_today} 封（各账号: {daily_counts}），剩余可发 {remaining_today} 封。")
    else:
        sent_today = 0
        for _, r in tracker_df.iterrows():
            t = parse_tracker_time(r.get(sent_col) or "")
            if t and t >= today_start:
                sent_today += 1
        remaining_today = max(0, MAX_EMAILS_PER_DAY - sent_today)
        print(f"   今日已发 {sent_today} 封，剩余可发 {remaining_today} 封。")

    # 决定本轮要发的是第几封（sequence_number 0 → 发第 1 封；1 → 发第 2 封）
    to_send = []
    for i, row in tracker_df.iterrows():
        if len(to_send) >= remaining_today:
            break
        em = row.get(email_col_t, "").strip()
        if not em or em not in lead_by_email:
            continue
        status = (row.get(status_col) or "Active").strip()
        if status in ("Replied", "Manual_Exit", "Completed"):
            continue
        last_sent = parse_tracker_time(row.get(sent_col) or "")
        seq = int(row.get(seq_col) or "0")
        if last_sent and (now - last_sent) < interval:
            continue
        to_send.append((i, em, seq, row))

    print(f"   本轮符合发送条件的有 {len(to_send)} 人（间隔≥{SEQUENCE_INTERVAL_HOURS}h，今日剩余 {remaining_today} 封）。")

    for idx, (row_idx, email, seq_num, row) in enumerate(to_send):
        if sent_today >= MAX_EMAILS_PER_DAY:
            print("   今日已达发信上限，停止。")
            break
        lead = lead_by_email[email]
        # 多账号轮发：按「谁跟进的客户就用谁的发件后缀」绑定；首次发信时按名单顺序分配，之后全程用同一账号
        if use_rotation:
            bound = (row.get(sender_col) or "").strip()
            if USE_ACCOUNT_BINDING and bound:
                account = bound
            elif USE_ACCOUNT_BINDING:
                account = get_account_for_lead_index(lead.get("lead_index", 0))
                tracker_df.loc[row_idx, sender_col] = account
                tracker_df.to_csv(tracker_csv_path, index=False, encoding="utf-8-sig")
            else:
                account = pick_sender_account(
                    SENDER_ACCOUNTS, MAX_EMAILS_PER_ACCOUNT, MAX_EMAILS_PER_DAY,
                    gmail_services,
                )
                if not account:
                    print("   各账号今日已达上限或总上限，停止。")
                    break
            if not account:
                print("   无法分配发件账号，跳过。")
                continue
            # 绑定模式下：若该账号今日已满则跳过本联系人（不换账号）
            counts = get_daily_counts()
            total_today = sum(counts.get(a, 0) for a in SENDER_ACCOUNTS)
            if total_today >= MAX_EMAILS_PER_DAY:
                print("   今日总发件已达上限，停止。")
                break
            cap = MAX_EMAILS_PER_ACCOUNT
            if counts.get(account, 0) >= cap:
                print(f"   [跳过-{account}今日已满] {email}")
                continue
        # 当地发送窗口：若名单有国家列且 SEND_AT_LOCAL_9AM=1，检查对方当地时间是否在 8:00–19:00；否则跳过，下次运行再发
        if SEND_AT_LOCAL_9AM and not is_in_local_9am_window(lead):
            print(f"   [跳过-非当地上班时间] {email} ({lead.get('country') or '无国家'})")
            continue
        # 发信前：检查是否已回复（多账号时若有 Gmail 则用其查收件箱；单账号 SMTP 不查；测试时可设 SKIP_REPLY_CHECK=1 跳过）
        if (not use_rotation and not USE_SMTP) or (use_rotation and service is not None):
            if not SKIP_REPLY_CHECK and has_reply_from(service, email):
                print(f"   [跳过-已回复] {email}")
                tracker_df.loc[row_idx, status_col] = "Replied"
                tracker_df.to_csv(tracker_csv_path, index=False, encoding="utf-8-sig")
                continue

        next_seq = seq_num + 1
        # 序列发满：若配置了 TOTAL_TEMPLATES 且已超过，标 Completed 并不再发
        if TOTAL_TEMPLATES > 0 and next_seq > TOTAL_TEMPLATES:
            tracker_df.loc[row_idx, status_col] = "Completed"
            tracker_df.to_csv(tracker_csv_path, index=False, encoding="utf-8-sig")
            continue
        subject, body = load_template(next_seq)
        # 按国家实时翻译：仅保留 v2 英文，发信时根据客户国家用 Claude 生成对应语言，不本地存多语言
        if USE_LIVE_TRANSLATION:
            lang = _get_lang_for_country(lead.get("country", ""))
            if lang and lang != "en":
                lang_name = LANG_NAMES.get(lang, lang)
                subject, body = _translate_email_to_language(subject, body, lang, lang_name)
        # 每客户预生成内容：若配置了 PER_CUSTOMER_CONTENT_JSON 且模板含占位符，则从 JSON 替换
        if PER_CUSTOMER_CONTENT_JSON and ("{{factory_intro}}" in body or "{{global_intro}}" in body or "{{client_understanding}}" in body):
            content = _get_per_customer_content(lead)
            body = body.replace("{{factory_intro}}", content.get("factory_intro", ""))
            body = body.replace("{{global_intro}}", content.get("global_intro", ""))
            body = body.replace("{{client_understanding}}", content.get("client_understanding", ""))
        # 若模板含 {{custom_intro}} 且已配置个性化介绍 API，则请求并替换
        if "{{custom_intro}}" in body and CUSTOM_INTRO_API_URL:
            body = body.replace("{{custom_intro}}", fetch_custom_intro(lead))
        # 称呼：优先 first_name（与 Lusha 一致）；否则客户名为空→公司名；公司名为空→客户名；都有→公司名+客户名
        fn = (lead.get("first_name") or "").strip()
        cn = (lead.get("contact_name") or "").strip()
        co = (lead.get("company_name") or "").strip()
        if fn and fn.lower() != "there":
            opening = "Dear {{first_name}},\n\n"
        elif not cn or cn.lower() == "there":
            opening = "Dear {{company_name}},\n\n"
        elif not co or co.lower() == "your company":
            opening = "Dear {{contact_name}},\n\n"
        else:
            opening = FIXED_OPENING
        body = opening + body.strip() + (FIXED_CLOSING if ADD_FIXED_CLOSING else "")
        subject, body = fill_template(
            subject, body,
            lead["contact_name"], lead["company_name"],
            lead.get("first_name", ""), lead.get("last_name", ""),
            lead.get("job_title", ""),
        )
        now_iso = datetime.now().strftime("%Y-%m-%d %H:%M")
        tracking_id = ""
        if TRACKING_BASE_URL:
            tracking_id = uuid.uuid4().hex
            _register_tracking(tracking_id, email, lead.get("contact_name", ""), lead.get("company_name", ""), next_seq, now_iso)
        try:
            if use_rotation:
                if account in gmail_services:
                    send_email(gmail_services[account], email, subject, body, tracking_id)
                else:
                    send_email_smtp_with_config(get_smtp_config_for_account(account), email, subject, body, tracking_id)
                inc_daily_count(account)
            elif USE_SMTP:
                send_email_smtp(email, subject, body, tracking_id)
            else:
                send_email(service, email, subject, body, tracking_id)
        except Exception as e:
            print(f"   [发信失败] {email}: {e}")
            continue

        tracker_df.loc[row_idx, sent_col] = now_iso
        tracker_df.loc[row_idx, seq_col] = str(next_seq)
        tracker_df.to_csv(tracker_csv_path, index=False, encoding="utf-8-sig")
        sent_today += 1
        print(f"   [已发 #{sent_today}] {email} 第 {next_seq} 封 @ {now_iso}")

        if idx < len(to_send) - 1:
            delay = random.randint(DELAY_MIN, DELAY_MAX)
            print(f"   等待 {delay} 秒...")
            time.sleep(delay)

    print("4. 完成。状态已写入 status_tracker.csv。")


if __name__ == "__main__":
    main()
