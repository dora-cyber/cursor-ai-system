#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_generate.py — 自动化入口：名单 → 生成 → 审阅 → 发送
==========================================================
完整流程（每步都有人工确认关卡）：

  步骤1  MX 验证名单         → 终端显示预览表 → 你确认（Y 继续 / N 中止）
  步骤2  AI 生成邮件         → 写入数据库 draft
  步骤3  人工审阅内容         → review.py（默认模板审阅：按序列天数看代表模板）
  步骤4  自动发送             → 仅 --auto-send 时执行，否则提示手动 send.py

用法：
  python run_generate.py                          # 默认：名单预览确认 → 生成 → 审阅 → 提示发送
  python run_generate.py --csv 路径/名单.csv      # 指定名单
  python run_generate.py --skip-verify            # 跳过 MX 验证（名单已确认有效时）
  python run_generate.py --route magnetic         # 单路由（默认）
  python run_generate.py --route magnetic,cluster # 多路由：名单平均拆分，每组用不同内容
  python run_generate.py --auto-send              # 审阅后自动触发发送
  python run_generate.py --review-all             # 改为逐封审阅（不推荐）
  python run_generate.py --dry-run                # 演示，不真实发送

多路由说明：
  --route magnetic,cluster 时，名单按顺序均分为 N 组，每组用对应路由的邮件内容，
  适合「品牌商用 magnetic 路由 / 分销商用 cluster 路由」的分类群发。
  若联系人数量不整除，多余的归入最后一组。
"""

import csv
import sys
import argparse
import subprocess
import json
from pathlib import Path
from typing import List, Dict, Tuple, Optional

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
VERIFY_SCRIPT = PROJECT_ROOT / "1_邮箱验证" / "collect_target_customers.py"
VERIFIED_CSV  = PROJECT_ROOT / "1_邮箱验证" / "输出" / "目标联系人_占位符.csv"


# ── 终端工具 ────────────────────────────────────────────────────────────────────

def _col(s, w):
    """截断/补空到指定宽度（中文字符按2计）"""
    result, count = "", 0
    for ch in str(s):
        cw = 2 if ord(ch) > 127 else 1
        if count + cw > w:
            result += "…"
            break
        result += ch
        count += cw
    return result + " " * (w - _display_width(result))


def _display_width(s):
    return sum(2 if ord(c) > 127 else 1 for c in str(s))


def preview_csv(csv_path: Path) -> list:
    """读取验证后的 CSV，在终端打印预览表，返回行列表"""
    rows = []
    with open(csv_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    if not rows:
        return rows

    # 表头
    header = f"  {'#':<4} {'邮箱':<38} {'联系人':<14} {'品牌/公司名':<22} {'国家'}"
    sep    = "  " + "─" * (len(header) - 2)
    print(sep)
    print(header)
    print(sep)
    warnings = []
    for i, r in enumerate(rows, 1):
        contact = r.get("联系人", "").strip()
        brand   = r.get("品牌", "").strip() or r.get("公司名", "").strip()
        email   = r.get("邮箱", "")
        country = r.get("国家", "AU")
        flag = ""
        if not contact:
            flag = " ⚠联系人空"
            warnings.append(f"  #{i} {email}：联系人为空，将用「{brand} Team」称呼")
        if not brand or brand in ("your company", ""):
            flag += " ⚠品牌名空"
            warnings.append(f"  #{i} {email}：品牌/公司名为空，将用「Dear Lash Brand,」")
        print(f"  {i:<4} {_col(email,38)} {_col(contact or '(空)',14)} {_col(brand or '(空)',22)} {country}{flag}")
    print(sep)
    print(f"  共 {len(rows)} 位联系人")
    if warnings:
        print("\n  ⚠ 以下条目缺少信息，发送时将使用兜底称呼（建议补充后重跑验证）：")
        for w in warnings:
            print(w)
    return rows


def confirm(prompt: str) -> bool:
    """终端二次确认，返回 True=确认，False=取消"""
    try:
        ans = input(f"\n{prompt} [Y/n] ").strip().lower()
        return ans in ("", "y", "yes")
    except (EOFError, KeyboardInterrupt):
        print()
        return False


# ── 核心流程 ─────────────────────────────────────────────────────────────────────

def run_step(label: str, cmd: list, cwd: Path = None) -> bool:
    print(f"\n{'━'*54}\n  {label}\n{'━'*54}")
    result = subprocess.run(cmd, cwd=str(cwd or SCRIPT_DIR))
    if result.returncode != 0:
        print(f"\n❌ 步骤失败（退出码 {result.returncode}），已中止。")
        return False
    return True


def parse_routes(route_text: str) -> List[str]:
    """解析 route 参数"""
    return [r.strip() for r in (route_text or "").split(",") if r.strip()]


def write_group_csv(rows: list, out_path: Path):
    """将部分行写出为临时 CSV 供 generate.py 使用"""
    if not rows:
        return
    fieldnames = list(rows[0].keys())
    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def build_verify_cmd(csv_path: Optional[str], skip_verify: bool, skip_personal: bool) -> List[str]:
    """构建验证命令（供 CLI 和 HTTP 复用）"""
    verify_cmd = [sys.executable, str(VERIFY_SCRIPT)]
    if csv_path:
        verify_cmd.append(csv_path)
    if skip_verify:
        verify_cmd.append("--no-verify")
    if skip_personal:
        verify_cmd.append("--skip-personal")
    db_path = SCRIPT_DIR / "outreach.db"
    if db_path.exists():
        verify_cmd += ["--history-from-db", str(db_path)]
    return verify_cmd


def build_generate_cmd(
    csv_path: Path,
    route: str,
    force: bool,
    use_api: bool,
    instruction: str = "",
    sequence_days: Optional[List[int]] = None,
    prompt_file: str = "",
) -> List[str]:
    """构建生成命令（供 CLI 和 HTTP 复用）"""
    gen_cmd = [sys.executable, str(SCRIPT_DIR / "generate.py"), "--from-csv", str(csv_path), "--route", route]
    if instruction:
        gen_cmd += ["--instruction", instruction]
    if sequence_days:
        gen_cmd += ["--sequence-days", ",".join(str(d) for d in sequence_days)]
    if prompt_file:
        gen_cmd += ["--prompt-file", prompt_file]
    if force:
        gen_cmd.append("--force")
    if use_api:
        gen_cmd.append("--use-api")
    if output_language_override:
        gen_cmd += ["--output-language-override", output_language_override]
    return gen_cmd


def run_review_step(review_all: bool = False) -> int:
    """执行审阅步骤，返回子进程退出码"""
    review_cmd = [sys.executable, str(SCRIPT_DIR / "review.py")]
    if review_all:
        review_cmd.append("--all")
    return subprocess.run(review_cmd, cwd=str(SCRIPT_DIR)).returncode


def run_send_step(auto_send: bool = False, dry_run: bool = False) -> int:
    """执行发送步骤，返回子进程退出码"""
    if not auto_send and not dry_run:
        return 0
    cmd = [sys.executable, str(SCRIPT_DIR / "send.py")]
    if dry_run:
        cmd.append("--dry-run")
    return subprocess.run(cmd, cwd=str(SCRIPT_DIR)).returncode


def run_pipeline(
    csv_path: Optional[str],
    routes: List[str],
    skip_verify: bool = False,
    skip_personal: bool = False,
    use_api: bool = False,
    force: bool = False,
    review_all: bool = False,
    run_review: bool = True,
    auto_send: bool = False,
    dry_run: bool = False,
    interactive_confirm: bool = True,
    instruction: str = "",
    sequence_days: Optional[List[int]] = None,
    sequence_prompts: Optional[List[str]] = None,
) -> Tuple[int, Dict]:
    """
    可复用自动化流程（CLI + HTTP）。
    返回 (exit_code, meta)。
    """
    meta: Dict = {"verified_csv": str(VERIFIED_CSV), "routes": routes, "total_rows": 0}
    sequence_days = [int(x) for x in (sequence_days or []) if str(x).isdigit()]
    sequence_prompts = [p.strip() for p in (sequence_prompts or []) if p and str(p).strip()]
    prompt_file = ""
    tmp_asset_dir = None
    if sequence_prompts:
        tmp_asset_dir = SCRIPT_DIR / ".tmp_pipeline_assets"
        tmp_asset_dir.mkdir(exist_ok=True)
        prompt_path = tmp_asset_dir / "sequence_prompts.json"
        prompt_path.write_text(json.dumps({"prompts": sequence_prompts}, ensure_ascii=False), encoding="utf-8")
        prompt_file = str(prompt_path)
    verify_cmd = build_verify_cmd(csv_path, skip_verify, skip_personal)
    if not run_step("步骤 1/3  MX 验证名单", verify_cmd, cwd=PROJECT_ROOT / "1_邮箱验证"):
        return 1, meta
    if not VERIFIED_CSV.exists():
        print(f"\n❌ 验证输出文件不存在: {VERIFIED_CSV}")
        return 1, meta

    print(f"\n{'━'*54}\n  名单预览（请确认收件人是否正确）\n{'━'*54}")
    all_rows = preview_csv(VERIFIED_CSV)
    if not all_rows:
        print("❌ 验证后名单为空，请检查输入文件")
        return 1, meta
    meta["total_rows"] = len(all_rows)

    if interactive_confirm and not confirm(f"以上 {len(all_rows)} 位收件人，确认生成邮件？"):
        print("  已取消。如需修改名单，请编辑输入 CSV 后重新运行。")
        return 0, meta

    print(f"\n{'━'*54}\n  步骤 2/3  AI 生成邮件\n{'━'*54}")
    if len(routes) == 1:
        if subprocess.run(
            build_generate_cmd(VERIFIED_CSV, routes[0], force, use_api, instruction, sequence_days, prompt_file),
            cwd=str(SCRIPT_DIR),
        ).returncode != 0:
            print("❌ 生成失败，已中止。")
            return 1, meta
    else:
        n = len(routes)
        size = len(all_rows) // n
        groups = []
        for i, route in enumerate(routes):
            start = i * size
            end = start + size if i < n - 1 else len(all_rows)
            groups.append((route, all_rows[start:end]))
        print(f"  多路由模式：{len(all_rows)} 人均分为 {n} 组")
        for route, grp in groups:
            print(f"    [{route}] {len(grp)} 人")
        if interactive_confirm and not confirm("确认以上分组？"):
            print("  已取消。")
            return 0, meta
        tmp_dir = SCRIPT_DIR / ".tmp_groups"
        tmp_dir.mkdir(exist_ok=True)
        try:
            for route, grp in groups:
                tmp_csv = tmp_dir / f"group_{route}.csv"
                write_group_csv(grp, tmp_csv)
                print(f"\n  生成路由 [{route}]，共 {len(grp)} 人...")
                if subprocess.run(
                    build_generate_cmd(tmp_csv, route, force, use_api, instruction, sequence_days, prompt_file, output_override),
                    cwd=str(SCRIPT_DIR),
                ).returncode != 0:
                    print(f"❌ 路由 [{route}] 生成失败，已中止。")
                    return 1, meta
        finally:
            for f in tmp_dir.glob("*.csv"):
                f.unlink(missing_ok=True)
            tmp_dir.rmdir()
    if tmp_asset_dir and tmp_asset_dir.exists():
        for f in tmp_asset_dir.glob("*"):
            f.unlink(missing_ok=True)
        tmp_asset_dir.rmdir()

    if run_review:
        print(f"\n{'━'*54}\n  步骤 3/3  人工审阅邮件内容\n{'━'*54}")
        if run_review_step(review_all=review_all) != 0:
            print("⚠ 审阅异常退出，请手动运行 python review.py")
    if run_send_step(auto_send=auto_send, dry_run=dry_run) != 0:
        return 1, meta
    return 0, meta


def main():
    parser = argparse.ArgumentParser(description="自动化入口：名单 → 生成 → 审阅 → 发送")
    parser.add_argument("--csv", default=None,
                        help="输入名单 CSV（默认自动查找 1_邮箱验证/输入/ 下的文件）")
    parser.add_argument("--skip-verify", action="store_true",
                        help="跳过 MX 验证（名单已确认有效时使用）")
    parser.add_argument("--skip-personal", action="store_true",
                        help="名单验证时只用公司邮箱，跳过 gmail 等个人邮箱")
    parser.add_argument("--route", default="magnetic",
                        help="路由，逗号分隔表示多组（如 magnetic,cluster）。"
                             "多路由时名单均分，每组用对应内容。")
    parser.add_argument("--use-api", action="store_true",
                        help="调用 Claude API 生成邮件（默认：直接从 ANGLES 蓄水池拼装，不调 API）")
    parser.add_argument("--force", action="store_true",
                        help="强制重新生成（覆盖数据库中已有草稿）")
    parser.add_argument("--auto-send", action="store_true",
                        help="审阅完成后自动触发 send.py")
    parser.add_argument("--review-all", action="store_true",
                        help="逐封审阅所有联系人草稿（默认仅审阅每个路由代表模板）")
    parser.add_argument("--dry-run", action="store_true",
                        help="演示模式：send.py --dry-run，不真实发送")
    parser.add_argument("--instruction", default="",
                        help="本次批次写作指令（策略/禁用词/目标）。仅在本次流程生效。")
    parser.add_argument("--sequence-days", default="",
                        help="序列天列表，逗号分隔（例如 1,2,3,4,5）")
    parser.add_argument("--prompt-file", default="",
                        help="每封 prompt 的 JSON 文件路径，格式: {\"prompts\":[...]}。有该参数时按 prompt 数量确定序列封数。")
    args = parser.parse_args()

    routes = parse_routes(args.route)

    print(f"\n{'━'*54}")
    print("  Unibeauty 邮件自动化流程")
    print(f"{'━'*54}")
    print(f"  路由: {' / '.join(routes)}")
    print(f"  生成模式: {'Claude API' if args.use_api else '直接模式（蓄水池）'}")
    print(f"  MX验证: {'跳过' if args.skip_verify else '开启'}")
    print(f"  发送: {'dry-run' if args.dry_run else ('审阅后自动' if args.auto_send else '手动 send.py')}")

    seq_days = []
    if args.sequence_days:
        for p in args.sequence_days.split(","):
            p = p.strip()
            if p.isdigit():
                seq_days.append(int(p))
    seq_prompts = []
    if args.prompt_file and Path(args.prompt_file).exists():
        try:
            data = json.loads(Path(args.prompt_file).read_text(encoding="utf-8"))
            seq_prompts = [str(x).strip() for x in data.get("prompts", []) if str(x).strip()]
        except Exception:
            seq_prompts = []

    code, _meta = run_pipeline(
        csv_path=args.csv,
        routes=routes,
        skip_verify=args.skip_verify,
        skip_personal=args.skip_personal,
        use_api=args.use_api,
        force=args.force,
        review_all=args.review_all,
        run_review=True,
        auto_send=args.auto_send,
        dry_run=args.dry_run,
        interactive_confirm=True,
        instruction=args.instruction,
        sequence_days=seq_days,
        sequence_prompts=seq_prompts,
    )
    if code != 0:
        return code

    if not args.dry_run and not args.auto_send:
        print(f"\n{'━'*54}")
        print("  审阅完成。放行的邮件已标记为 pending。")
        print("  确认无误后运行：\n")
        print("    python send.py           # 正式发送")
        print("    python send.py --dry-run # 预览（不真实发送）")
        print("    python send.py --check   # 仅检测回复")
        print(f"{'━'*54}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
