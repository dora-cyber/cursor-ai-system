#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
2_写作生成 — 思路 + 内容蓄水池 → 完整邮件
用法：python custom_generate.py "你的思路" 或 在 输入/思路.txt 写入后直接运行
"""
import sys
from pathlib import Path
import anthropic
from config import ANTHROPIC_API_KEY, MODEL
from content import SYSTEM_PROMPT, ANGLES, ROUTING

SCRIPT_DIR = Path(__file__).resolve().parent
INPUT_DIR = SCRIPT_DIR / "输入"
OUTPUT_DIR = SCRIPT_DIR / "输出"


def _angle_text(val):
    """ANGLES 值为 str 或 tuple(str) 时，取出可用的文本用于 prompt"""
    if isinstance(val, tuple):
        return val[0] if val else ""
    return str(val) if val else ""


def build_prompt(思路, brand_name=None, market="AU", route=None, angle_hint=None):
    market_desc = "New Zealand" if market == "NZ" else "Australia"
    angles_block = ""
    if angle_hint and angle_hint in ANGLES:
        t = _angle_text(ANGLES[angle_hint])
        angles_block = f"\n参考角度：{t[:400]}...\n" if len(t) > 400 else f"\n参考角度：{t}\n"
    elif route and route in ROUTING:
        # ROUTING 现为列表，取第一个角度
        angles_list = ROUTING[route]
        if angles_list:
            a = angles_list[0]
            if a in ANGLES:
                t = _angle_text(ANGLES[a])
                angles_block = f"\n{a}: {t[:400]}...\n" if len(t) > 400 else f"\n{a}: {t}\n"
    brand_line = f"Brand: {brand_name}\n" if brand_name else ""
    return f"""Write a B2B cold email for Unibeauty (lash supplier) to {market_desc}.

{brand_line}Market: {market_desc}

【你的写作思路】
{思路}
{angles_block}

Follow voice and structure rules. Return ONLY the email, first line: Subject:"""


def run(思路, output_path=None, brand_name=None, market="AU", route=None, angle_hint=None):
    if not ANTHROPIC_API_KEY:
        raise RuntimeError("请设置 ANTHROPIC_API_KEY（.env 或 export）")
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    prompt = build_prompt(思路, brand_name, market, route, angle_hint)
    try:
        msg = client.messages.create(model=MODEL, max_tokens=900, system=SYSTEM_PROMPT,
                                     messages=[{"role": "user", "content": prompt}])
    except Exception as e:
        raise RuntimeError(f"API 调用失败: {e}（请检查网络、余额、Key 是否有效）") from e
    text = msg.content[0].text.strip()
    lines = text.split("\n")
    subject = lines[0].replace("Subject:", "").strip() if lines else ""
    body = "\n".join(lines[2:] if len(lines) > 2 else lines[1:]).strip()
    out = f"Subject: {subject}\n\n{body}"
    if output_path:
        Path(output_path).write_text(out, encoding="utf-8")
    return out


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("思路", nargs="?", default="")
    parser.add_argument("-o", "--output", default=None)
    parser.add_argument("--brand", default=None)
    parser.add_argument("--market", default="AU", choices=["AU", "NZ"])
    parser.add_argument("--route", choices=list(ROUTING.keys()), default=None)
    parser.add_argument("--angle", choices=list(ANGLES.keys()), default=None)
    args = parser.parse_args()

    思路 = args.思路.strip()
    if not 思路:
        for p in [INPUT_DIR / "思路.txt", SCRIPT_DIR / "思路.txt"]:
            if p.exists():
                思路 = p.read_text(encoding="utf-8").strip()
                print(f"📂 从 {p.name} 读取")
                break
        if not 思路:
            print("请在 输入/思路.txt 写入思路，或：")
            print('  python custom_generate.py "我想强调软磁吸专利优势"')
            return 1

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = args.output or str(OUTPUT_DIR / "邮件_输出.md")
    try:
        print("⏳ 生成中...")
        run(思路, output_path=out_path, brand_name=args.brand, market=args.market, route=args.route, angle_hint=args.angle)
        print(f"✅ 已保存: {out_path}")
    except RuntimeError as e:
        print(f"❌ {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
