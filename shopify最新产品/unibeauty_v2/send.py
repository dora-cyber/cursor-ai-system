"""
send.py — 定时发送 + 回复检测
=============================
用法：
  python send.py              发送今天该发的所有 pending 邮件
  python send.py --check      只检查回复，不发新邮件
  python send.py --dry-run    预览模式，打印但不实际发送

Gmail 配置步骤（一次性）：
  1. 登录 Google账号 → 安全 → 两步验证（需要开启）
  2. 搜索"应用专用密码" → 生成 → 复制16位密码
  3. 设置环境变量：
     export GMAIL_APP_PASSWORD=你的16位密码
"""

import sys
import argparse
import smtplib
import imaplib
import email as email_lib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import date

from config import GMAIL_ADDRESS, GMAIL_APP_PASSWORD, DB_PATH
from db import get_conn, get_pending_emails, mark_sent, mark_replied


# ══════════════════════════════════════════════
# Gmail 发送
# ══════════════════════════════════════════════

def send_email(to_addr, subject, body, dry_run=False):
    if dry_run:
        print(f"   [DRY RUN] → {to_addr}")
        print(f"   Subject: {subject[:60]}")
        return True

    msg = MIMEMultipart("alternative")
    msg["From"]    = GMAIL_ADDRESS
    msg["To"]      = to_addr
    msg["Subject"] = subject

    # 纯文本版本
    msg.attach(MIMEText(body, "plain", "utf-8"))

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
            server.sendmail(GMAIL_ADDRESS, to_addr, msg.as_string())
        return True
    except Exception as e:
        print(f"   ❌  发送失败: {e}")
        return False


# ══════════════════════════════════════════════
# IMAP 回复检测
# ══════════════════════════════════════════════

def check_replies(conn):
    """
    检查收件箱，找到已发品牌的回复邮件。
    如果发现某品牌回复了，标记该品牌所有后续邮件为 skipped。
    """
    if not GMAIL_APP_PASSWORD:
        print("⚠  未设置 GMAIL_APP_PASSWORD，跳过回复检测")
        return

    # 获取所有已发送的品牌名
    sent_brands = conn.execute("""
        SELECT DISTINCT brand_name FROM emails WHERE status='sent'
    """).fetchall()

    if not sent_brands:
        return

    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
        mail.select("inbox")

        replied_brands = set()

        # 搜索未读邮件
        _, msg_ids = mail.search(None, "UNSEEN")
        for msg_id in msg_ids[0].split():
            _, msg_data = mail.fetch(msg_id, "(RFC822)")
            raw = msg_data[0][1]
            msg = email_lib.message_from_bytes(raw)

            from_addr = msg.get("From", "").lower()
            subject   = msg.get("Subject", "").lower()

            # 检查是否是已发送品牌的回复
            for brand_row in sent_brands:
                brand_name = brand_row["brand_name"]
                # 简单判断：发件人域名匹配品牌联系人域名
                brand_emails = conn.execute(
                    "SELECT DISTINCT contact_email FROM emails WHERE brand_name=?",
                    (brand_name,)
                ).fetchall()
                for e in brand_emails:
                    domain = e["contact_email"].split("@")[-1].lower()
                    if domain in from_addr:
                        replied_brands.add(brand_name)
                        break

        mail.logout()

        for brand_name in replied_brands:
            mark_replied(conn, brand_name)
            print(f"   📩  检测到回复：{brand_name} → 后续邮件已停止")

    except Exception as e:
        print(f"   ⚠  回复检测失败: {e}")


# ══════════════════════════════════════════════
# 发送入口
# ══════════════════════════════════════════════

def run(check_only=False, dry_run=False):
    if not GMAIL_APP_PASSWORD and not dry_run:
        print("❌  请设置 GMAIL_APP_PASSWORD")
        print("    export GMAIL_APP_PASSWORD=你的16位应用专用密码")
        sys.exit(1)

    conn = get_conn()
    today = date.today().isoformat()

    print(f"\n{'━'*52}")
    print(f"  Unibeauty 发送系统  —  {today}")
    if dry_run:
        print(f"  模式: DRY RUN（不实际发送）")
    print(f"{'━'*52}\n")

    # 先检测回复
    print("📩  检测回复中...")
    check_replies(conn)
    print()

    if check_only:
        print("  已完成回复检测（check-only 模式）\n")
        return

    # 获取今天该发的邮件
    pending = get_pending_emails(conn, today)

    if not pending:
        print("  今天没有待发送的邮件。\n")
        return

    print(f"  今日待发: {len(pending)} 封\n")

    sent_count = failed_count = 0

    for row in pending:
        print(f"  → {row['brand_name']}  Day{row['sequence_day']}  {row['contact_email']}")
        success = send_email(row["contact_email"], row["subject"], row["body"], dry_run)
        if success:
            if not dry_run:
                mark_sent(conn, row["id"])
            print(f"     ✅  已发送")
            sent_count += 1
        else:
            failed_count += 1

    print(f"\n{'━'*52}")
    print(f"  发送完成：成功 {sent_count} 封  |  失败 {failed_count} 封")
    print(f"{'━'*52}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check",   action="store_true", help="只检测回复，不发邮件")
    parser.add_argument("--dry-run", action="store_true", help="预览模式，不实际发送")
    args = parser.parse_args()
    run(check_only=args.check, dry_run=args.dry_run)
