"""
generate.py — 邮件写作引擎
=============================
用法：
  python generate.py              生成所有品牌邮件（跳过已存在的）
  python generate.py --brand 名称  只生成指定品牌
  python generate.py --force       覆盖已存在的邮件重新生成
"""

import sys
import argparse
from datetime import date, timedelta

import anthropic

from config import ANTHROPIC_API_KEY, MODEL, DAY1_OFFSET, DAY4_OFFSET, DAY8_OFFSET
from brands import BRANDS
from content import SYSTEM_PROMPT, ROUTING, ANGLES
from db import init_db, email_exists, save_email


# ══════════════════════════════════════════════
# 生成单封邮件
# ══════════════════════════════════════════════

def build_prompt(brand: dict, day: int, angle_key: str) -> str:
    angle_desc = ANGLES[angle_key]
    market = "New Zealand" if brand["country"] == "NZ" else "Australia"
    seq = {1: "first cold email", 4: "follow-up (4 days after first, no reply yet)",
           8: "final follow-up (8 days after first, still no reply)"}

    return f"""Write a B2B cold email for this brand:

Brand: {brand['brand_name']}
Market: {market}
Route type: {brand['route']}
Note about this brand: {brand.get('note', f'A {market} lash brand')}

Content angle — focus ONLY on this:
{angle_desc}

Sequence position: {seq[day]}

Write for the {market} market. Follow all voice and structure rules exactly.
Return ONLY the email, starting with: Subject:"""


def generate_email(client, brand, day, angle_key):
    msg = client.messages.create(
        model=MODEL,
        max_tokens=900,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": build_prompt(brand, day, angle_key)}]
    )
    text = msg.content[0].text.strip()
    lines = text.split("\n")
    subject = lines[0].replace("Subject:", "").strip()
    body = "\n".join(lines[2:]).strip()
    return subject, body


# ══════════════════════════════════════════════
# 批量生成入口
# ══════════════════════════════════════════════

def run(filter_brand=None, force=False):
    if not ANTHROPIC_API_KEY:
        print("❌  请先设置 ANTHROPIC_API_KEY")
        print("    export ANTHROPIC_API_KEY=sk-ant-xxxxxxxx")
        sys.exit(1)

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    conn = init_db()

    targets = [b for b in BRANDS if not filter_brand or b["brand_name"] == filter_brand]
    offsets = {1: DAY1_OFFSET, 4: DAY4_OFFSET, 8: DAY8_OFFSET}
    today = date.today()

    total = len(targets) * 3
    done = skipped = 0

    print(f"\n{'━'*52}")
    print(f"  Unibeauty 邮件生成系统")
    print(f"  品牌: {len(targets)}  |  计划生成: {total} 封")
    print(f"{'━'*52}\n")

    for brand in targets:
        route = brand["route"]
        if route not in ROUTING:
            print(f"⚠  {brand['brand_name']}: 路由 '{route}' 不存在，跳过")
            continue

        print(f"▶  {brand['brand_name']} ({brand['country']}) [{route}]")

        for day in [1, 4, 8]:
            angle_key = ROUTING[route][f"day{day}"]
            scheduled = (today + timedelta(days=offsets[day])).isoformat()

            if not force and email_exists(conn, brand["brand_name"], day):
                print(f"   Day{day} — 已存在，跳过（用 --force 覆盖）")
                skipped += 1
                continue

            print(f"   Day{day} ({angle_key})... ", end="", flush=True)
            subject, body = generate_email(client, brand, day, angle_key)

            for email_addr in brand.get("contacts", []):
                save_email(conn, brand["brand_name"], email_addr,
                           day, scheduled, subject, body, angle_key, route)

            print(f"✓  {subject[:58]}...")
            done += 1

        print()

    # 汇总
    conn_r = conn.execute("SELECT COUNT(*) FROM emails WHERE status='draft'").fetchone()
    print(f"{'━'*52}")
    print(f"本次生成: {done} 封  |  已跳过: {skipped} 封")
    print(f"数据库草稿总数: {conn_r[0]} 封（等待你审阅后发送）")
    print(f"\n下一步：运行  python review.py  逐封审阅确认")
    print(f"{'━'*52}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--brand", help="只生成指定品牌")
    parser.add_argument("--force", action="store_true", help="覆盖已存在的邮件")
    args = parser.parse_args()
    run(filter_brand=args.brand, force=args.force)
