"""
generate.py — 批量生成所有品牌 Day1/4/8 邮件，写入数据库
===========================================================
默认模式（直接模式）：从 ANGLES 蓄水池拼装邮件，不调用 API，适合日常批量发件。
--use-api 模式：调用 Claude API 逐封生成，质量更高，有 API 费用，按需使用。

用法：
  python generate.py                          生成 brands.py 里所有品牌（跳过已存在）
  python generate.py --use-api               使用 Claude API 生成
  python generate.py --brand 名称             只生成指定品牌
  python generate.py --force                  强制覆盖已存在的记录
  python generate.py --from-json 路径         从 JSON 文件加载品牌列表
  python generate.py --from-csv 路径          直接从 目标联系人_占位符.csv 加载（1_邮箱验证输出）
  python generate.py --from-csv              不指定路径则自动找 1_邮箱验证/输出/目标联系人_占位符.csv
"""

import csv
import json
import re
import sys
import argparse
from pathlib import Path
from datetime import date, timedelta

from config import ANTHROPIC_API_KEY, MODEL, SEQUENCE_DAYS, get_day_offset
from brands import BRANDS
from content import SYSTEM_PROMPT, ANGLES, ROUTING_DAY, ROUTING, COUNTRY_DEFAULT_ROUTE, COUNTRY_DEFAULT_LANGUAGE
from db import init_db, email_exists, save_email


DEFAULT_CSV = Path(__file__).resolve().parent.parent / "1_邮箱验证" / "输出" / "目标联系人_占位符.csv"

WEBSITE_LINE = (
    "If you would like to gain a comprehensive understanding of our company's strengths"
    "—such as product process design, exclusive patents, channel policies, latest product "
    "recommendations, corporate background, and factory certifications—we recommend visiting "
    "our official website: https://unibeautycosmetics.com/"
)


def _pick_route(country: str, csv_route: str, default_route: str) -> str:
    """路由优先级：CSV 指定 > 命令参数（非 auto）> 国家默认 > magnetic"""
    if csv_route:
        return csv_route.strip()
    if default_route and default_route.lower() != "auto":
        return default_route
    c = (country or "AU").strip().upper()
    return COUNTRY_DEFAULT_ROUTE.get(c, "magnetic")


def _pick_language(country: str, csv_lang: str) -> str:
    """语言优先级：CSV 指定 > 国家默认 > EN"""
    if csv_lang:
        return csv_lang.strip().upper()
    c = (country or "AU").strip().upper()
    return COUNTRY_DEFAULT_LANGUAGE.get(c, "EN")


def load_from_csv(csv_path: Path, default_route: str = "magnetic") -> list:
    """读取 目标联系人_占位符.csv，转换为 generate 可用的 brand 列表"""
    if not csv_path.exists():
        print(f"❌ 找不到 CSV 文件: {csv_path}")
        print(f"   请先运行 1_邮箱验证/collect_target_customers.py 生成该文件")
        sys.exit(1)
    targets = []
    with open(csv_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            email = row.get("邮箱", "").strip()
            if not email or "@" not in email:
                continue
            country = (row.get("国家", "AU").strip() or "AU").upper()
            csv_route = (row.get("route", "").strip() or row.get("Route", "").strip())
            csv_lang = (
                row.get("语言", "").strip()
                or row.get("language", "").strip()
                or row.get("lang", "").strip()
            )
            final_route = _pick_route(country, csv_route, default_route)
            final_lang = _pick_language(country, csv_lang)
            brand_name = row.get("品牌", "").strip() or row.get("公司名", "").strip() or email.split("@")[1]
            targets.append({
                "brand_name": brand_name,
                "country": country,
                "route": final_route,
                "language": final_lang,
                "contacts": [email],
                "contact_name": row.get("联系人", "").strip(),
                "company_name": row.get("公司名", "").strip() or brand_name,
                "note": f"联系人: {row.get('联系人','').strip()} | {brand_name}",
            })
    print(f"   从 CSV 加载 {len(targets)} 条联系人: {csv_path.name}")
    return targets


# ── 直接模式（蓄水池拼装，默认）─────────────────────────────────────────────────

def _extract_cta(angle_text: str) -> str:
    """从 ANGLE 文本末尾提取 CTA ref（兼容 CTA 内部含单引号的情况）"""
    # 先尝试匹配双引号包裹
    m = re.search(r'CTA ref:\s*"(.+?)"', angle_text, re.DOTALL)
    if m:
        return m.group(1).strip()
    # 再尝试单引号包裹（贪婪匹配最后一个单引号前的内容）
    m = re.search(r"CTA ref:\s*'(.+)'", angle_text, re.DOTALL)
    if m:
        return m.group(1).strip()
    return "Tell me about your current setup — I'll show you how we approach it."


def _strip_cta(angle_text: str) -> str:
    """去掉 CTA ref 部分，返回主体内容"""
    return re.sub(r"\s*CTA ref:.*", "", angle_text, flags=re.DOTALL).strip()


def _instruction_lines(instruction: str) -> list:
    return [x.strip() for x in (instruction or "").replace("\r\n", "\n").split("\n") if x.strip()]


def _append_contact_channel_cta(cta: str) -> str:
    suffix = " If possible, share your WhatsApp or another direct contact channel so I can recommend products faster."
    base = (cta or "").strip()
    if not base:
        return "Tell me your current product focus and key issue — I'll share a precise recommendation." + suffix
    if "whatsapp" in base.lower() or "direct contact" in base.lower():
        return base
    return base.rstrip(".") + "." + suffix


def _load_sequence_prompts(prompt_file: str) -> list[str]:
    if not prompt_file:
        return []
    path = Path(prompt_file)
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return [str(x).strip() for x in data.get("prompts", []) if str(x).strip()]
    except Exception:
        return []


def _parse_sequence_days(raw: str) -> list[int]:
    out = []
    for p in (raw or "").split(","):
        p = p.strip()
        if p.isdigit():
            out.append(int(p))
    out = sorted(set([d for d in out if d >= 1]))
    return out


def build_direct_email(brand: dict, day: int, angle_key: str, instruction: str = "") -> tuple:
    """
    直接模式：从 ANGLES 蓄水池拼装邮件，不调用 API。
    适合批量日常发件；需要更高定制度时用 --use-api。
    """
    angle_text = ANGLES[angle_key]
    market = "New Zealand" if brand.get("country") == "NZ" else "Australia"

    cta  = _append_contact_channel_cta(_extract_cta(angle_text))
    core = _strip_cta(angle_text)

    # 按句号分割成句子列表
    sentences = [s.strip().rstrip(".") for s in re.split(r"\.\s+", core) if s.strip()]

    # Subject：第一句即核心主张
    subject = sentences[0] if sentences else angle_key.replace("_", " ").title()

    # 区分：Unibeauty/我方解法句 vs 问题/市场描述句
    solution_kw = ("unibeauty", "we ", "our ", "we've", "we run", "we hold", "we manage", "we were")
    solution_parts = [s for s in sentences[1:] if any(kw in s.lower() for kw in solution_kw)]
    # Subject 句如果是 Unibeauty 相关，整个邮件改为正向介绍结构
    if any(kw in subject.lower() for kw in solution_kw):
        solution_parts = sentences[1:]
        problem_parts  = []
    else:
        problem_parts = [s for s in sentences[1:] if s not in solution_parts]

    def to_bullets(items):
        return "\n".join(f"- {item}." for item in items if item)

    # Opening 按序列天数区分语气
    openings = {
        1: f"If you're building a lash line in the {market} market, you've probably run into this.",
        4: f"Following up on my last note — one more specific data point for {market} lash brands.",
        8: f"Last message from me — one concrete detail worth knowing if you're operating in the {market} market.",
    }
    opening = openings.get(day, f"If you're sourcing lashes for the {market} market, this is worth a look.")

    blocks = [opening, ""]
    if problem_parts:
        blocks += ["### Problem", to_bullets(problem_parts), ""]
    if solution_parts:
        blocks += ["### What we do differently", to_bullets(solution_parts), ""]
    blocks += ["### What we need from you", cta, "", WEBSITE_LINE]

    body = "\n".join(blocks).strip()
    return subject, body


# ── API 模式（按需调用 Claude，--use-api 触发）──────────────────────────────────

def _day_label(day: int, seq_days: list[int]) -> str:
    try:
        idx = seq_days.index(day) + 1
    except ValueError:
        idx = day
    return f"follow-up touch {idx}/{len(seq_days)} (Day {day})"


def build_prompt(brand: dict, day: int, angle_key: str, instruction: str = "") -> str:
    angle_desc = ANGLES[angle_key]
    market = "New Zealand" if brand.get("country") == "NZ" else "Australia"
    brand_line = f"Brand: {brand['brand_name']}\n"
    note_line = f"Note about this brand: {brand.get('note', f'A {market} lash brand')}\n"
    lang = (brand.get("language") or "EN").upper()
    instruction_block = f"\nCampaign brief (high priority):\n{instruction.strip()}\n" if instruction.strip() else ""
    wants_chinese = any(kw in (instruction or "") for kw in ["中文", "先用中文", "写成中文"])
    if wants_chinese:
        lang = "ZH"
    return f"""Write a B2B cold email for Unibeauty (lash supplier) to this brand:

{brand_line}Market: {market}
Route type: {brand.get('route', 'magnetic')}
{note_line}
Content angle (from our content pool — use as source material, NOT copy-paste):
{angle_desc}

Sequence position: {_day_label(day, SEQUENCE_DAYS)}
Output language: {lang}
{instruction_block}
QUALITY RULES — follow these strictly:
1) Use the content angle as SOURCE MATERIAL: extract the core insight, mechanism, data points,
   then rewrite into a coherent narrative. Do NOT just list the angle sentences as bullet points.
2) Structure: Opening hook (1-2 sentences situational) → Deep analysis section with ### headers
   (2-3 paragraphs, each with concrete mechanism/data) → CTA section → Website line.
3) Every paragraph must contain at least one specific: number, mechanism name, failure mode,
   or market fact. No vague adjectives.
4) If output language is ZH: write the entire email in fluent professional Chinese.
   Use the ANGLES data as raw material but express naturally in Chinese,
   matching the style of: 技术对等对话，不是推销。每个主张必须有具体参数/失效模式/机制支撑。
5) In the final CTA, ask the client to share WhatsApp or another direct contact channel
   for faster product recommendation.

Use placeholders {{{{name}}}} and {{{{company}}}} where you address the recipient.
Follow all voice and structure rules from the system prompt exactly.
Return ONLY the email, starting with: Subject:"""


def generate_email_api(client, brand, day, angle_key, instruction: str = ""):
    """调用 Claude API 生成邮件（--use-api 模式）"""
    msg = client.messages.create(
        model=MODEL,
        max_tokens=900,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": build_prompt(brand, day, angle_key, instruction)}]
    )
    text = msg.content[0].text.strip()
    lines = text.split("\n")
    subject_idx = next((i for i, l in enumerate(lines) if l.strip().lower().startswith("subject:")), 0)
    subject = lines[subject_idx].replace("Subject:", "").replace("subject:", "").strip()
    body_lines = lines[subject_idx + 1:]
    while body_lines and not body_lines[0].strip():
        body_lines = body_lines[1:]
    body = "\n".join(body_lines).strip()
    return subject, body


# ── 主流程 ───────────────────────────────────────────────────────────────────────

def run(
    filter_brand=None,
    force=False,
    from_json=None,
    from_csv=None,
    csv_route="magnetic",
    use_api=False,
    instruction="",
    sequence_days=None,
    sequence_prompts=None,
):

    # API 模式才需要检查密钥
    client = None
    if use_api:
        if not ANTHROPIC_API_KEY:
            print("❌ --use-api 需要 ANTHROPIC_API_KEY（在 2_写作生成/.env 中填写）")
            sys.exit(1)
        import anthropic
        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    conn = init_db()

    if from_csv is not None:
        csv_path = Path(from_csv) if from_csv else DEFAULT_CSV
        targets = load_from_csv(csv_path, default_route=csv_route)
    elif from_json:
        path = Path(from_json)
        if not path.exists():
            print(f"❌ 找不到文件: {path}")
            sys.exit(1)
        with open(path, "r", encoding="utf-8") as f:
            targets = json.load(f)
        print(f"   从 {path} 加载 {len(targets)} 条联系人")
    else:
        targets = BRANDS

    targets = [b for b in targets if not filter_brand or b.get("brand_name") == filter_brand]
    if output_language_override:
        for b in targets:
            b["language"] = output_language_override.strip().upper()
        print(f"   [输出语言覆盖] 全部使用 {output_language_override} 生成（先生成中文版供审阅）")
    today   = date.today()
    sequence_prompts = [p for p in (sequence_prompts or []) if p]
    if sequence_prompts:
        active_days = list(range(1, len(sequence_prompts) + 1))
    else:
        active_days = sequence_days if sequence_days else SEQUENCE_DAYS
    total   = len(targets) * len(active_days)
    done = skipped = 0

    mode_label = "API 生成" if use_api else "直接模式（蓄水池）"
    print(f"\n{'━'*52}")
    print(f"  Unibeauty 邮件生成系统  [{mode_label}]")
    print(f"  品牌: {len(targets)}  |  计划生成: {total} 封")
    print(f"{'━'*52}\n")

    for brand in targets:
        route = brand.get("route", "magnetic")
        if route not in ROUTING_DAY:
            print(f"⚠  {brand['brand_name']}: 路由 '{route}' 不存在，用 magnetic")
            route = "magnetic"
        if (brand.get("language") or "EN").upper() != "EN" and not use_api:
            print(f"⚠  {brand['brand_name']}: 当前直接模式仅稳定支持英文，语言={brand.get('language')} 将按英文生成。")

        mapping = ROUTING_DAY.get(route, {})
        route_angles = ROUTING.get(route, ROUTING.get("magnetic", []))
        print(f"▶  {brand['brand_name']} ({brand.get('country','AU')}) [{route}] [{(brand.get('language') or 'EN').upper()}]")

        for i, day in enumerate(active_days, 1):
            angle_key = mapping.get(f"day{day}")
            if not angle_key and route_angles:
                angle_key = route_angles[(i - 1) % len(route_angles)]
            if not angle_key or angle_key not in ANGLES:
                print(f"   Day{day} — 角度 {angle_key} 不存在，跳过")
                continue

            scheduled = (today + timedelta(days=get_day_offset(day))).isoformat()
            contacts      = brand.get("contacts", [])
            first_contact = contacts[0] if contacts else ""

            if not force and email_exists(conn, brand["brand_name"], day, first_contact if first_contact else None):
                print(f"   Day{day} — 已存在，跳过（用 --force 覆盖）")
                skipped += 1
                continue

            print(f"   Day{day} ({angle_key})... ", end="", flush=True)

            day_instruction = sequence_prompts[i - 1] if i - 1 < len(sequence_prompts) else instruction
            if use_api:
                subject, body = generate_email_api(client, brand, day, angle_key, instruction=day_instruction)
            else:
                subject, body = build_direct_email(brand, day, angle_key, instruction=day_instruction)

            contact_name = brand.get("contact_name", "")
            company_name = brand.get("company_name", brand["brand_name"])
            for email_addr in (contacts if contacts else [""]):
                save_email(conn, brand["brand_name"], email_addr,
                           day, scheduled, subject, body, angle_key, route,
                           contact_name=contact_name, company_name=company_name)

            print(f"✓  {subject[:58]}...")
            done += 1

        print()

    conn_r = conn.execute("SELECT COUNT(*) FROM emails WHERE status='draft'").fetchone()
    print(f"{'━'*52}")
    print(f"本次生成: {done} 封  |  已跳过: {skipped} 封")
    print(f"数据库草稿总数: {conn_r[0]} 封")
    print(f"\n下一步：python review.py  逐封审阅确认")
    print(f"{'━'*52}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--use-api",   action="store_true",
                        help="调用 Claude API 生成（默认：直接从 ANGLES 蓄水池拼装，不调 API）")
    parser.add_argument("--from-json", help="从 JSON 文件加载品牌（prepare_contacts --brands-out 输出）")
    parser.add_argument("--from-csv",  nargs="?", const="",
                        help="直接从 目标联系人_占位符.csv 加载（不填路径则自动找 1_邮箱验证/输出/目标联系人_占位符.csv）")
    parser.add_argument("--route",     default="magnetic",
                        help="--from-csv 时使用的路由（默认 magnetic）")
    parser.add_argument("--brand",     help="只生成指定品牌")
    parser.add_argument("--force",     action="store_true", help="覆盖已存在的邮件")
    parser.add_argument("--output-language-override", default="", help="覆盖输出语言，如 ZH 先生成中文审阅")
    parser.add_argument("--instruction", default="",
                        help="本次批次写作指令（策略/禁用词/目标）")
    parser.add_argument("--sequence-days", default="",
                        help="序列天列表，逗号分隔（例如 1,2,3,4,5）")
    parser.add_argument("--prompt-file", default="",
                        help="每封 prompt 的 JSON 文件路径，格式: {\"prompts\":[...]}。有该参数时按 prompt 数量生成。")
    args = parser.parse_args()
    custom_days = _parse_sequence_days(args.sequence_days)
    seq_prompts = _load_sequence_prompts(args.prompt_file)
    run(filter_brand=args.brand, force=args.force,
        from_json=args.from_json,
        from_csv=args.from_csv,
        csv_route=args.route,
        use_api=args.use_api,
        instruction=args.instruction,
        sequence_days=custom_days,
        sequence_prompts=seq_prompts)
