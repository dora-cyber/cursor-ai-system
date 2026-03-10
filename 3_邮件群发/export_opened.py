#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
导出邮件打开统计 — 无需启动 tracking_server
============================================
直接读取 .tracking_store.json，导出 CSV。

用法：
  cd 3_邮件群发 && python3 export_opened.py
  python3 export_opened.py --clicks          # 导出链接点击统计
  python3 export_opened.py --store /path/to/.tracking_store.json
  python3 export_opened.py -o 打开统计.csv
"""
import argparse
import csv
import json
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_STORE = SCRIPT_DIR / ".tracking_store.json"


def main():
    parser = argparse.ArgumentParser(description="导出邮件打开统计 CSV")
    parser.add_argument("--store", "-s", default=None,
                        help=".tracking_store.json 路径（默认: 本目录；unibeauty_v2 可用 ../Downloads/unibeauty_v2/.tracking_store.json）")
    parser.add_argument("-o", "--output", default=None, help="输出 CSV 路径（默认: 打开统计_export.csv 或 链接点击_export.csv）")
    parser.add_argument("--clicks", action="store_true", help="导出链接点击统计（默认导出打开统计）")
    args = parser.parse_args()

    store_path = Path(args.store) if args.store else DEFAULT_STORE
    if not store_path.is_absolute():
        store_path = (SCRIPT_DIR / store_path).resolve()
    # 若默认不存在，尝试 unibeauty_v2 的 store
    if not store_path.exists() and not args.store:
        for alt in [
            Path.home() / "Downloads" / "unibeauty_v2" / ".tracking_store.json",
            SCRIPT_DIR.parent.parent / "Downloads" / "unibeauty_v2" / ".tracking_store.json",
        ]:
            if alt.exists():
                store_path = alt
                print(f"   使用: {alt}")
                break
    if not store_path.exists():
        print(f"❌ 找不到追踪存储: {store_path}")
        print("\n   可能原因：")
        print("   1) 发送时未设置 TRACKING_BASE_URL（追踪未启用）")
        print("   2) 收件人打开邮件时，像素 URL 无法访问（需公网可访问的 tracking_server）")
        print("   3) 邮件是从 unibeauty_v2 发送的，store 在该目录下")
        print("\n   尝试: python3 export_opened.py --store /Users/dora/Downloads/unibeauty_v2/.tracking_store.json")
        print("\n   正在生成空 CSV 供参考格式...")
        data = {"ids": {}, "opens": {}, "clicks": {}, "link_clicks": {}}
    else:
        try:
            with open(store_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            print(f"❌ 读取失败: {e}")
            return 1
    ids = data.get("ids", {})
    clicks_reg = data.get("clicks", {})
    opens = data.get("opens", {})
    link_clicks = data.get("link_clicks", {})

    email_to_info = {}
    for rec in list(ids.values()) + list(clicks_reg.values()):
        e = rec.get("email", "")
        if e and e not in email_to_info:
            email_to_info[e] = {"contact_name": rec.get("contact_name", ""), "company_name": rec.get("company_name", "")}

    if args.clicks:
        rows = []
        for email, info in link_clicks.items():
            rows.append({
                "email": email,
                "contact_name": email_to_info.get(email, {}).get("contact_name", ""),
                "company_name": email_to_info.get(email, {}).get("company_name", ""),
                "click_count": info.get("count", 0),
                "last_at": info.get("last_at") or "",
            })
        rows.sort(key=lambda r: (-r["click_count"], r["last_at"] or ""))
        default_out, headers = "链接点击_export.csv", ["email", "contact_name", "company_name", "click_count", "last_clicked_at"]
    else:
        rows = []
        for email, info in opens.items():
            rows.append({
                "email": email,
                "contact_name": email_to_info.get(email, {}).get("contact_name", ""),
                "company_name": email_to_info.get(email, {}).get("company_name", ""),
                "open_count": info.get("count", 0),
                "last_at": info.get("last_at") or "",
            })
        rows.sort(key=lambda r: (-r["open_count"], r["last_at"] or ""))
        default_out, headers = "打开统计_export.csv", ["email", "contact_name", "company_name", "open_count", "last_opened_at"]

    out_path = Path(args.output) if args.output else SCRIPT_DIR / default_out
    if not out_path.is_absolute():
        out_path = (SCRIPT_DIR / out_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(headers)
        for r in rows:
            if args.clicks:
                w.writerow([r["email"], r["contact_name"], r["company_name"], r["click_count"], r["last_at"]])
            else:
                w.writerow([r["email"], r["contact_name"], r["company_name"], r["open_count"], r["last_at"]])

    print(f"✅ 已导出: {out_path}")
    if args.clicks:
        print(f"   共 {len(rows)} 条，总点击次数 {sum(r['click_count'] for r in rows)}")
    else:
        print(f"   共 {len(rows)} 条，总打开次数 {sum(r['open_count'] for r in rows)}")
    if not rows:
        print("   （当前无记录。发信时设置 TRACKING_BASE_URL 并部署 tracking_server 后会有数据）")
    elif rows:
        print(f"\n预览（前 5 条）：")
        for r in rows[:5]:
            if args.clicks:
                print(f"   {r['email']} | {r['contact_name']} | 点击 {r['click_count']} 次 | 最后 {r['last_at']}")
            else:
                print(f"   {r['email']} | {r['contact_name']} | 打开 {r['open_count']} 次 | 最后 {r['last_at']}")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
