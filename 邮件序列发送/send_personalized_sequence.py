#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
个性化群发发送脚本：读取 send_queue.csv，按 email 分组、sequence_num 排序，按间隔 SMTP 群发。

每人最多 3 封，间隔默认 72 小时；今日发满即停；已回复可手动标 Replied 剔除。

用法：
  python send_personalized_sequence.py -q send_queue.csv
  python send_personalized_sequence.py -q send_queue.csv -t personalized_tracker.csv
  SMTP_ACCOUNT=qq1 SEQUENCE_INTERVAL_HOURS=72 python send_personalized_sequence.py -q send_queue.csv
  python send_personalized_sequence.py -q send_queue.csv --dry-run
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


def body_to_html(body: str) -> str:
    if markdown:
        html_body = markdown.markdown(body, extensions=["extra", "nl2br"])
    else:
        html_body = body.replace("\n", "<br>\n")
    html_body = html_body.replace("<img ", '<img style="max-width: 100%; height: auto; display: block; margin: 12px auto;" ')
    return '<div style="font-family: Arial, sans-serif; max-width: 100%; width: 100%; line-height: 1.6; color: #333;">' + html_body + "</div>"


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


def load_queue(path: str) -> dict:
    """按 email 分组，每 email → [(seq, subject, body, contact, company), ...] 已按 seq 排序。"""
    data = {}
    with open(path, "r", encoding="utf-8-sig") as f:
        r = csv.DictReader(f)
        for row in r:
            email = (row.get("email") or "").strip()
            if not email or "@" not in email:
                continue
            seq = int(row.get("sequence_num", 1))
            subj = (row.get("subject") or "").strip()
            body = (row.get("body") or "").strip()
            contact = (row.get("contact_name") or "").strip()
            company = (row.get("company_name") or "").strip()
            if email not in data:
                data[email] = []
            data[email].append((seq, subj, body, contact, company))
    for email in data:
        data[email].sort(key=lambda x: x[0])
    return data


def load_tracker(path: str) -> dict:
    """email → {last_sent_at, sequence_number, status}"""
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
    rows = []
    for email, v in tracker.items():
        rows.append({
            "email": email,
            "last_sent_at": v.get("last_sent_at", ""),
            "sequence_number": v.get("sequence_number", 0),
            "status": v.get("status", "Active"),
        })
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["email", "last_sent_at", "sequence_number", "status"])
        w.writeheader()
        w.writerows(rows)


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
    parser = argparse.ArgumentParser(description="个性化群发：读 send_queue.csv，按间隔 SMTP 发信")
    parser.add_argument("-q", "--queue", required=True, help="send_queue.csv 路径")
    parser.add_argument("-t", "--tracker", default="personalized_tracker.csv", help="状态跟踪表")
    parser.add_argument("--dry-run", action="store_true", help="仅打印待发，不实际发送")
    args = parser.parse_args()

    queue_path = Path(args.queue)
    if not queue_path.is_absolute():
        queue_path = SCRIPT_DIR / args.queue
    if not queue_path.exists():
        print(f"队列文件不存在: {queue_path}")
        sys.exit(1)

    tracker_path = Path(args.tracker)
    if not tracker_path.is_absolute():
        tracker_path = SCRIPT_DIR / args.tracker

    cfg = get_smtp_config()
    if not cfg:
        print("请配置 SMTP：smtp_accounts.json + SMTP_ACCOUNT，或 .env 的 SMTP_HOST/USER/PASSWORD")
        sys.exit(1)

    queue = load_queue(str(queue_path))
    tracker = load_tracker(str(tracker_path))

    now = datetime.now()
    today_str = now.strftime("%Y-%m-%d")
    interval = timedelta(hours=INTERVAL_HOURS)

    # 初始化 tracker 中缺失的邮箱
    for email in queue:
        if email not in tracker:
            tracker[email] = {"last_sent_at": "", "sequence_number": 0, "status": "Active"}

    sent_today = 0
    to_send = []

    for email, items in queue.items():
        if sent_today >= MAX_PER_DAY:
            break
        t = tracker[email]
        if t.get("status") == "Replied" or t.get("status") == "Completed":
            continue
        next_seq = t.get("sequence_number", 0) + 1
        cand = next((x for x in items if x[0] == next_seq), None)
        if not cand:
            if next_seq > max(x[0] for x in items):
                t["status"] = "Completed"
            continue
        last = parse_time(t.get("last_sent_at", ""))
        if last and (now - last) < interval:
            continue
        to_send.append((email, cand, next_seq))

    if not to_send:
        print("本期无需发送（已发完 / 未到间隔 / 今日已达上限）")
        return

    print(f"本期待发: {len(to_send)} 封 （今日上限 {MAX_PER_DAY}）")
    if args.dry_run:
        for email, (seq, subj, body, _, _), _ in to_send:
            print(f"  → {email} 第{seq}封: {subj[:50]}...")
        return

    for email, (seq, subj, body, contact, company), next_seq in to_send:
        if sent_today >= MAX_PER_DAY:
            break
        try:
            send_smtp(cfg, email, subj, body)
            tracker[email]["last_sent_at"] = now.strftime("%Y-%m-%d %H:%M")
            tracker[email]["sequence_number"] = next_seq
            if next_seq >= 3:
                tracker[email]["status"] = "Completed"
            sent_today += 1
            print(f"  ✓ {email} 第{next_seq}封 已发送")
        except Exception as e:
            print(f"  ✗ {email} 失败: {e}")
        save_tracker(str(tracker_path), tracker)
        if sent_today < len(to_send):
            delay = random.randint(DELAY_MIN, DELAY_MAX)
            print(f"  等待 {delay}s...")
            time.sleep(delay)

    print(f"本轮共发 {sent_today} 封，跟踪表已更新: {tracker_path}")


if __name__ == "__main__":
    main()
