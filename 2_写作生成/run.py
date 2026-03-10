#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
2_写作生成 — 一键运行
在 输入/ 放 思路.txt，运行本脚本 → 输出到 输出/
"""
from pathlib import Path
from datetime import datetime

SCRIPT_DIR = Path(__file__).resolve().parent
INPUT_DIR = SCRIPT_DIR / "输入"
OUTPUT_DIR = SCRIPT_DIR / "输出"


def main():
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    f = INPUT_DIR / "思路.txt"
    if not f.exists():
        print(f"请在 输入/ 创建 思路.txt，写入你的写作思路")
        print(f"  路径: {INPUT_DIR}")
        return 1
    思路 = f.read_text(encoding="utf-8").strip()
    if not 思路:
        print("思路.txt 为空，请写入内容")
        return 1
    from custom_generate import run
    out = OUTPUT_DIR / f"邮件_{datetime.now().strftime('%H%M%S')}.md"
    run(思路, output_path=str(out))
    print(f"✅ 输出: {out}")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
