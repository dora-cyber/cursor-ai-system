#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
2_写作生成 — Day1/4/8 序列模板生成
=====================================
按磁吸路由的三个角度，生成 邮件_Day1.md、邮件_Day4.md、邮件_Day8.md。
供 合并待发 --mails 做序列发送，正文支持 {name}、{company} 占位符。

用法：
  python generate_sequence.py
      # 生成到 输出/邮件_Day1.md、邮件_Day4.md、邮件_Day8.md

  python generate_sequence.py --route cluster
      # 使用 cluster 路由的前三个角度
"""
import argparse
import sys
from pathlib import Path

import anthropic

from config import ANTHROPIC_API_KEY, MODEL
from content import SYSTEM_PROMPT, ANGLES, ROUTING

SCRIPT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = SCRIPT_DIR / "输出"

DAY_LABELS = {1: "first cold email", 4: "follow-up (4 days after first, no reply yet)", 8: "final follow-up (8 days after first, still no reply)"}


def _angle_text(val):
    if isinstance(val, tuple):
        return val[0] if val else ""
    return str(val) if val else ""


def build_prompt(day: int, angle_key: str, market: str = "AU") -> str:
    market_desc = "New Zealand" if market == "NZ" else "Australia"
    angle_desc = _angle_text(ANGLES.get(angle_key, ""))
    seq_desc = DAY_LABELS.get(day, f"Day {day}")
    return f"""Write a B2B cold email for Unibeauty (lash supplier) to the {market_desc} market.

Market: {market_desc}

Content angle — focus ONLY on this:
{angle_desc}

Sequence position: {seq_desc}

Use placeholders {{name}} and {{company}} in the body where you would naturally address the recipient (e.g. "If you're considering magnetic lashes at {{company}}, {{name}}..."). Follow voice and structure rules exactly.
Return ONLY the email, first line: Subject:"""


def main():
    parser = argparse.ArgumentParser(description="生成 Day1/4/8 序列邮件模板")
    parser.add_argument("--route", default="magnetic", choices=list(ROUTING.keys()), help="使用的路由")
    parser.add_argument("--market", default="AU", choices=["AU", "NZ"])
    args = parser.parse_args()

    if not ANTHROPIC_API_KEY:
        print("❌ 请设置 ANTHROPIC_API_KEY（.env 或 export）")
        return 1

    # 取该路由前三个角度作为 Day1/4/8
    route_angles = ROUTING.get(args.route, ROUTING["magnetic"])
    if len(route_angles) < 3:
        print(f"⚠ 路由 {args.route} 角度不足 3 个，使用 magnetic")
        route_angles = ROUTING["magnetic"]
    mapping = {"day1": route_angles[0], "day4": route_angles[1], "day8": route_angles[2]}

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    print(f"📂 输出: {OUTPUT_DIR}")
    for day_name, angle_key in mapping.items():
        day_num = int(day_name.replace("day", ""))
        prompt = build_prompt(day_num, angle_key, args.market)
        try:
            msg = client.messages.create(
                model=MODEL,
                max_tokens=900,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": prompt}],
            )
        except Exception as e:
            print(f"❌ {day_name} API 失败: {e}")
            return 1
        text = msg.content[0].text.strip()
        lines = text.split("\n")
        subject = lines[0].replace("Subject:", "").strip() if lines else ""
        body = "\n".join(lines[2:] if len(lines) > 2 else lines[1:]).strip()
        out_path = OUTPUT_DIR / f"邮件_{day_name.capitalize()}.md"
        out_path.write_text(f"Subject: {subject}\n\n{body}", encoding="utf-8")
        print(f"  ✅ {day_name} ({angle_key}) → {out_path.name}")

    print(f"\n✅ 已生成 3 封序列模板")
    print("   下一步: python 合并待发.py --mails \"邮件_Day1.md,邮件_Day4.md,邮件_Day8.md\" --day-offsets 0,4,8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
