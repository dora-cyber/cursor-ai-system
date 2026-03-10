#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成序列 — 二选一入口
======================
按 二选一配置.json 选择用 cursor 或 unibeauty 生成 Day1/4/8 序列。

cursor：所有人同一套模板，输出 2_写作生成/输出/邮件_Day1.md 等
unibeauty：每品牌不同角度，输出到 unibeauty db，需再运行 export_to_csv --to-cursor

用法：python 生成序列.py [--route magnetic] [--market AU]
"""
import json
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
CONFIG_PATH = BASE / "二选一配置.json"


def load_config():
    if not CONFIG_PATH.exists():
        return {"序列生成": "cursor", "unibeauty_v2路径": "/Users/dora/Downloads/unibeauty_v2"}
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    config = load_config()
    choice = config.get("序列生成", "cursor")
    unibeauty_path = Path(config.get("unibeauty_v2路径", "/Users/dora/Downloads/unibeauty_v2"))

    # 解析额外参数（--route, --market 等）
    extra = [a for a in sys.argv[1:] if a.startswith("--")]

    if choice == "cursor":
        script = BASE / "2_写作生成" / "generate_sequence.py"
        if not script.exists():
            print(f"❌ 找不到: {script}")
            return 1
        cmd = [sys.executable, str(script)] + extra
        return subprocess.call(cmd)

    if choice == "unibeauty":
        gen = unibeauty_path / "generate.py"
        if not gen.exists():
            print(f"❌ 找不到 unibeauty: {gen}")
            print("   请检查 二选一配置.json 中的 unibeauty_v2路径")
            return 1
        # unibeauty 需要 --from-json，用户需先 prepare_contacts --brands-out
        brands = BASE / "邮箱验证系统" / "输出" / "brands_edm.json"
        if not brands.exists():
            brands = unibeauty_path / "brands_edm.json"
        if not brands.exists():
            print("❌ 请先运行: 邮箱验证系统 prepare_contacts_for_edm --brands-out 输出/brands_edm.json")
            return 1
        cmd = [sys.executable, str(gen), "--from-json", str(brands)] + extra
        ret = subprocess.call(cmd, cwd=str(unibeauty_path))
        if ret == 0:
            print("\n✅ unibeauty 生成完成。下一步: cd unibeauty_v2 && python export_to_csv.py --to-cursor")
        return ret

    print(f"❌ 二选一配置.json 中 序列生成 应为 cursor 或 unibeauty，当前: {choice}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
