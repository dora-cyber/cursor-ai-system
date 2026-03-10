#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
发送测试邮件 — 验证追踪（打开像素 + 链接点击）
向指定邮箱发送一封带追踪的测试邮件，用于确认 report 表格与导出功能。

用法：
  cd 3_邮件群发
  python send_test_email.py your@email.com

说明：
- 追踪需要 .env 中设置 TRACKING_BASE_URL（如 https://your-domain.com 或内网穿透地址）
- 打开邮件 → 记录到「打开统计」；点击正文链接 → 记录到「链接点击统计」
- 查看：http://localhost:8765/report 或 python export_opened.py
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from send import send_email, _format_email_body
from config import TRACKING_BASE_URL

TEST_SUBJECT = "【追踪测试】UniBeauty 邮件打开与链接点击验证"
TEST_BODY = """这是一封追踪测试邮件。

正文中含有可点击链接：https://unibeautycosmetics.com/

请执行以下操作以验证：
1. 打开此邮件（会触发打开像素统计）
2. 点击上方链接（会触发链接点击统计）

验证后可在 report 页查看，或运行 python export_opened.py 导出 CSV。
"""


def main():
    p = argparse.ArgumentParser(description="发送带追踪的测试邮件")
    p.add_argument("email", help="收件人邮箱")
    args = p.parse_args()

    email = args.email.strip().lower()
    if "@" not in email:
        print("❌ 无效邮箱地址")
        return 1

    if not TRACKING_BASE_URL:
        print("⚠ 未设置 TRACKING_BASE_URL，追踪不会生效（打开/点击无法记录）")
        print("  在 .env 中设置后，需将 tracking_server 部署到公网可访问地址")

    body = _format_email_body(TEST_BODY, "Test", "Test Company")
    ok = send_email(email, TEST_SUBJECT, body, dry_run=False, contact_name="Test", company_name="Test Company", sequence_day=1)

    if ok:
        print(f"✅ 测试邮件已发送至 {email}")
        print("   请打开邮件、点击链接 → 访问 report 或 export_opened.py 查看统计")
    else:
        print("❌ 发送失败")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
