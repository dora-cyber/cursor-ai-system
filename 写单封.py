#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
写单封 — 二选一入口
===================
按 二选一配置.json 选择用 cursor 或 unibeauty 按思路写单封邮件。

cursor：输出 2_写作生成/输出/邮件_xxx.md
unibeauty：可放 思路.txt 到 unibeauty/待处理/思路/ 用 run_drop，或直接 custom_generate

用法：python 写单封.py "你的思路"
      python 写单封.py   # 从 2_写作生成/输入/思路.txt 或 unibeauty/待处理/思路/ 读取
"""
import json
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
CONFIG_PATH = BASE / "二选一配置.json"


def load_config():
    if not CONFIG_PATH.exists():
        return {"单封写思路": "cursor", "unibeauty_v2路径": "/Users/dora/Downloads/unibeauty_v2"}
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    config = load_config()
    choice = config.get("单封写思路", "cursor")
    unibeauty_path = Path(config.get("unibeauty_v2路径", "/Users/dora/Downloads/unibeauty_v2"))

    args = sys.argv[1:]

    if choice == "cursor":
        script = BASE / "2_写作生成" / "custom_generate.py"
        if not script.exists():
            print(f"❌ 找不到: {script}")
            return 1
        cmd = [sys.executable, str(script)] + args
        return subprocess.call(cmd)

    if choice == "unibeauty":
        # unibeauty：若有 待处理/思路/*.txt 用 run_drop；否则用 custom_generate
        drop_dir = unibeauty_path / "待处理" / "思路"
        txts = list(drop_dir.glob("*.txt")) if drop_dir.exists() else []
        if txts and not args:
            script = unibeauty_path / "run_drop.py"
            cmd = [sys.executable, str(script)]
        else:
            script = unibeauty_path / "custom_generate.py"
            cmd = [sys.executable, str(script)] + args
        if not script.exists():
            print(f"❌ 找不到 unibeauty: {script}")
            return 1
        return subprocess.call(cmd, cwd=str(unibeauty_path))

    print(f"❌ 二选一配置.json 中 单封写思路 应为 cursor 或 unibeauty，当前: {choice}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
