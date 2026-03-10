#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分组群发：读取 leads.csv + content_by_group.csv，按组别匹配内容，72 小时间隔 SMTP 发送。

- leads.csv：邮箱、客户名、公司名、组别（1～20）
- content_by_group.csv：组别、seq、subject、body（20 组 × 3 封 = 60 行）
- 同组 6 人收相同 3 封，每人间隔 3 天

用法：
  python send_grouped_sequence.py -l leads.csv -c content_by_group.csv
  python send_grouped_sequence.py -l leads.csv -c content.csv -t grouped_tracker.csv
  python send_grouped_sequence.py -l leads.csv -c content.csv --dry-run
"""

import argparse
import csv
import json
import os
import random
import smtplib
import sys
import time
from pathlib import Path
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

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
REPLY_TO = os.environ.get("REPLY_TO_EMAIL", "doraliu@unibeautycosmetics.com")
INTERVAL_HOURS = float(os.environ.get("SEQUENCE_INTERVAL_HOURS", "72"))
MAX_PER_DAY = int(os.environ.get("MAX_EMAILS_PER_DAY", "50"))
DELAY_MIN = int(os.environ.get("DELAY_MIN", "120"))
DELAY_MAX = int(os.environ.get("DELAY_MAX", "300"))

GROUP_COLS = ["组别", "group", "组"]
SEQ_COLS = ["seq", "sequence_num", "序号"]
SUBJ_COLS = ["subject", "主题", "subject_line"]
BODY_COLS = ["body", "正文", "content"]


def _col(df, names):
    for n in names:
        if n in df.columns:
            return df.columns.get_loc(n)
    return None


def body_to_html(body: str) -> str:
    if markdown:
        html_body = markdown.markdown(body, extensions=["extra", "nl2br"])
    else:
        html_body = body.replace("\n", "<br>\n")
    html_body = html_body.replace("<img ", '<img style="max-width: 100%; height: auto; display: block; margin: 12px auto;" ')
    return '<div style="font-family: Arial, sans-serif; max-width: 100%; line-height: 1.6; color: #333;">' + html_body + "</div>"


def get_smtp_config() -> tuple:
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
    p = os.environ.get("SMTP_PASSWORD", "").strip()
    f = os.environ.get("SMTP_FROM", u).strip()
    if h and u and p:
        return (h, int(os.environ.get("SMTP_PORT", "587")), u, p, f)
    return ()


def send_smtp(cfg: tuple, to: str, subject: str, body: str):
    host, port, user, password, from_addr = cfg
    msg = MIMEMultipart("alternative")
    msg["To"] = to
    msg["Subject"] = subject
    msg["Reply-To"] = REPLY_TO
    msg["From"] = from_addr
    msg.attach(MIMEText(body, "plain", "utf-8"))
    msg.attach(MIMEText(body_to_html(body), "html", "utf-8"))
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


def load_leads(path: str) -> list:
    """返回 [{"email","contact_name","company_name","group_id"}, ...]"""
    rows = []
    with open(path, "r", encoding="utf-8-sig") as f:
        r = csv.DictReader(f)
        cols = r.fieldnames or []
        email_col = next((c for c in ["邮箱", "email", "Email"] if c in cols), cols[0] if cols else "email")
        name_col = next((c for c in ["客户名", "联系人", "contact_name"] if c in cols), None)
        company_col = next((c for c in ["公司名", "公司", "company"] if c in cols), None)
        group_col = next((c for c in GROUP_COLS if c in cols), None)
        if not group_col:
            raise ValueError("leads.csv 必须含「组别」列")
        for row in r:
            email = (row.get(email_col) or "").strip()
            if not email or "@" not in email:
                continue
            group_id = str(row.get(group_col) or "").strip()
            if not group_id:
                continue
            rows.append({
                "email": email,
                "contact_name": (row.get(name_col) or "").strip() if name_col else "",
                "company_name": (row.get(company_col) or "").strip() if company_col else "",
                "group_id": group_id,
            })
    return rows


def load_content(path: str) -> dict:
    """返回 {(group_id, seq): (subject, body)}"""
    out = {}
    with open(path, "r", encoding="utf-8-sig") as f:
        r = csv.DictReader(f)
        cols = r.fieldnames or []
        group_col = next((c for c in GROUP_COLS if c in cols), None)
        seq_col = next((c for c in SEQ_COLS if c in cols), None)
        subj_col = next((c for c in SUBJ_COLS if c in cols), "subject")
        body_col = next((c for c in BODY_COLS if c in cols), "body")
        if not group_col or not seq_col:
            raise ValueError("content_by_group.csv 必须含「组别」和「seq」列")
        for row in r:
            g = str(row.get(group_col) or "").strip()
            s = str(row.get(seq_col) or "1").strip()
            try:
                seq = int(s)
            except ValueError:
                seq = 1
            subj = (row.get(subj_col) or "").strip()
            body = (row.get(body_col) or "").strip()
            out[(g, seq)] = (subj, body)
    return out


def load_tracker(path: str) -> dict:
    out = {}
    if not Path(path).exists():
        return out
    with open(path, "r", encoding="utf-8-sig") as f:
        r = csv.DictReader(f)
        for row in r:
            email = (row.get("email") or "").strip()
            if not email:
                continue
            out[email] = {
                "last_sent_at": (row.get("last_sent_at") or "").strip(),
                "sequence_number": int(row.get("sequence_number", 0)),
                "status": (row.get("status") or "Active").strip(),
            }
    return out


def save_tracker(path: str, tracker: dict):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["email", "last_sent_at", "sequence_number", "status"])
        w.writeheader()
        for email, v in tracker.items():
            w.writerow({"email": email, **v})


def parse_time(s: str):
    if not s or not str(s).strip():
        return None
    s = str(s).strip().replace("T", " ")[:19]
    for fmt, n in (("%Y-%m-%d %H:%M:%S", 19), ("%Y-%m-%d %H:%M", 16)):
        if len(s) >= n:
            try:
                return datetime.strptime(s[:n], fmt)
            except Exception:
                pass
    return None


def main():
    parser = argparse.ArgumentParser(description="分组群发：leads + content_by_group → 按组匹配、72h 间隔发送")
    parser.add_argument("-l", "--leads", required=True, help="leads.csv")
    parser.add_argument("-c", "--content", required=True, help="content_by_group.csv")
    parser.add_argument("-t", "--tracker", default="grouped_tracker.csv", help="状态跟踪表")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    base = Path(args.leads).parent if Path(args.leads).is_absolute() else SCRIPT_DIR
    leads_path = Path(args.leads) if Path(args.leads).is_absolute() else SCRIPT_DIR / args.leads
    content_path = Path(args.content) if Path(args.content).is_absolute() else SCRIPT_DIR / args.content
    tracker_path = Path(args.tracker) if Path(args.tracker).is_absolute() else SCRIPT_DIR / args.tracker

    if not leads_path.exists():
        print(f"leads 不存在: {leads_path}")
        sys.exit(1)
    if not content_path.exists():
        print(f"content 不存在: {content_path}")
        sys.exit(1)

    cfg = get_smtp_config()
    if not cfg:
        print("请配置 SMTP（smtp_accounts.json + SMTP_ACCOUNT）")
        sys.exit(1)

    leads = load_leads(str(leads_path))
    content = load_content(str(content_path))
    tracker = load_tracker(str(tracker_path))

    for lead in leads:
        if lead["email"] not in tracker:
            tracker[lead["email"]] = {"last_sent_at": "", "sequence_number": 0, "status": "Active"}

    now = datetime.now()
    interval = timedelta(hours=INTERVAL_HOURS)
    sent_today = 0
    to_send = []

    for lead in leads:
        if sent_today >= MAX_PER_DAY:
            break
        t = tracker[lead["email"]]
        if t.get("status") in ("Replied", "Completed"):
            continue
        next_seq = t.get("sequence_number", 0) + 1
        key = (lead["group_id"], next_seq)
        if key not in content:
            if next_seq > 3:
                t["status"] = "Completed"
            continue
        subj, body = content[key]
        if not subj and not body:
            continue
        last = parse_time(t.get("last_sent_at", ""))
        if last and (now - last) < interval:
            continue
        to_send.append((lead, next_seq, subj, body))

    if not to_send:
        print("本期无待发（已发完 / 未到间隔 / 今日达上限）")
        return

    print(f"本期待发: {len(to_send)} 封")
    if args.dry_run:
        for lead, seq, subj, _ in to_send:
            print(f"  → {lead['email']} 第{seq}封: {subj[:50]}...")
        return

    for lead, next_seq, subj, body in to_send:
        if sent_today >= MAX_PER_DAY:
            break
        try:
            send_smtp(cfg, lead["email"], subj or "(no subject)", body)
            tracker[lead["email"]]["last_sent_at"] = now.strftime("%Y-%m-%d %H:%M")
            tracker[lead["email"]]["sequence_number"] = next_seq
            if next_seq >= 3:
                tracker[lead["email"]]["status"] = "Completed"
            sent_today += 1
            print(f"  ✓ {lead['email']} 第{next_seq}封 已发送")
        except Exception as e:
            print(f"  ✗ {lead['email']} 失败: {e}")
        save_tracker(str(tracker_path), tracker)
        if sent_today < len(to_send):
            time.sleep(random.randint(DELAY_MIN, DELAY_MAX))

    print(f"本轮共发 {sent_today} 封")
