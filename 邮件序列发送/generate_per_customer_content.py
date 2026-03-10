#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
用 Claude 为每个客户（每行名单）批量生成三块个性化内容，供发信时占位符替换。

生成内容：
- factory_intro：工厂介绍（可针对该客户/市场略作侧重）
- global_intro：环球/国际业务介绍
- client_understanding：对该客户公司的理解与针对性开场

用法：
  1. 安装 Claude：pip install anthropic
  2. 设置环境变量 ANTHROPIC_API_KEY（或在 .env 中）
  3. 准备名单 CSV，至少含：邮箱、客户名/联系人、公司名
  4. 运行：
     python generate_per_customer_content.py --leads leads_40.csv
     python generate_per_customer_content.py -l leads_40.csv -o per_customer_content.json

输出：JSON 文件，按 email 为 key，每个客户对应 factory_intro、global_intro、client_understanding。
发信脚本 run_sequence.py 在模板中使用 {{factory_intro}}、{{global_intro}}、{{client_understanding}}，
并设置 PER_CUSTOMER_CONTENT_JSON 指向本脚本生成的 JSON，即可自动替换。
"""

import argparse
import json
import os
import sys
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

SCRIPT_DIR = Path(__file__).resolve().parent
EMAIL_COLS = ["邮箱", "email", "Email", "EMAIL"]
NAME_COLS = ["客户名", "联系人", "name", "Name", "contact_name", "客户名称"]
COMPANY_COLS = ["公司名", "公司", "company", "Company", "公司名称"]
COMPANY_URL_COLS = ["公司网址", "官网", "域名", "url", "link", "网站", "website", "domain"]


def _fetch_company_page(url: str, max_chars: int = 6000) -> str:
    """抓取公司网页文本摘要，供 Claude 生成更精准的 client_understanding。"""
    if not url or not url.strip():
        return ""
    u = url.strip()
    if not u.startswith(("http://", "https://")):
        u = "https://" + u
    try:
        import urllib.request
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (compatible; Bot/1.0)"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
        # 简单去标签、取前 N 字符
        import re
        text = re.sub(r"<[^>]+>", " ", raw)
        text = re.sub(r"\s+", " ", text).strip()
        return (text[:max_chars] + "...") if len(text) > max_chars else text
    except Exception:
        return ""


def load_leads_csv(path: str) -> list:
    """读取名单 CSV，返回 [{"email", "contact_name", "company_name", "company_url"}, ...]。"""
    import pandas as pd
    df = pd.read_csv(path, encoding="utf-8-sig")
    df = df.astype(str).fillna("").replace("nan", "")
    email_col = next((c for c in EMAIL_COLS if c in df.columns), df.columns[0])
    name_col = next((c for c in NAME_COLS if c in df.columns), None)
    company_col = next((c for c in COMPANY_COLS if c in df.columns), None)
    url_col = next((c for c in COMPANY_URL_COLS if c in df.columns), None)
    rows = []
    for _, r in df.iterrows():
        email = (r.get(email_col) or "").strip()
        if not email or "@" not in email:
            continue
        company_url = (r.get(url_col) or "").strip() if url_col else ""
        rows.append({
            "email": email,
            "contact_name": (r.get(name_col) or "").strip() if name_col else "",
            "company_name": (r.get(company_col) or "").strip() if company_col else "",
            "company_url": company_url,
        })
    return rows


def generate_one(lead: dict, client: "Anthropic") -> dict:
    """对单个客户调用 Claude，返回 { factory_intro, global_intro, client_understanding }。"""
    company = lead.get("company_name", "")
    contact = lead.get("contact_name", "")
    email = lead.get("email", "")
    company_url = lead.get("company_url", "").strip()

    # 若有公司网址，抓取页面内容用于更精准的 client_understanding
    page_excerpt = ""
    if company_url:
        page_excerpt = _fetch_company_page(company_url)
    extra = ""
    if page_excerpt:
        extra = f"\n\n**Company website excerpt** (for context when writing client_understanding):\n{page_excerpt[:4000]}"

    prompt = f"""You are writing personalized B2B cold email content for a lash/eyelash extension manufacturer (Unibeauty) reaching out to brands and distributors.

For this lead:
- Company: {company}
- Contact: {contact}
- Email: {email}
- Company URL: {company_url or "(not provided)"}
{extra}

Generate exactly 3 short paragraphs in English, in the following order. Each paragraph should be 2-4 sentences, professional and specific.

1) **factory_intro**: Introduce our factory/company (Unibeauty) in a way that is relevant to this client's likely business (e.g. if they look like a distributor, stress capacity and compliance; if like a brand, stress customization and quality). Mention scale, certifications, and what we do.

2) **global_intro**: Briefly describe our global presence and export experience—regions we serve, compliance (FDA, CE, etc.), and how we support international partners.

3) **client_understanding**: One short paragraph showing we understand something about their company. Use the company name and, if website excerpt was provided, reference specific details (product focus, market, positioning) to show genuine research. Acknowledge their market or role and why partnering with us could fit. Be concise and avoid flattery.

Output your reply as valid JSON only, with exactly these three keys (no markdown, no extra text):
{{"factory_intro": "...", "global_intro": "...", "client_understanding": "..."}}
"""

    try:
        resp = client.messages.create(
            model=os.environ.get("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022"),
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        text = (resp.content[0].text if resp.content else "").strip()
        # 允许被 markdown 代码块包裹
        if "```" in text:
            for part in text.split("```"):
                part = part.strip()
                if part.startswith("json") or part.startswith("{"):
                    text = part.replace("json", "", 1).strip()
                    break
        data = json.loads(text)
        return {
            "factory_intro": (data.get("factory_intro") or "").strip(),
            "global_intro": (data.get("global_intro") or "").strip(),
            "client_understanding": (data.get("client_understanding") or "").strip(),
        }
    except Exception as e:
        print(f"   [Claude 调用失败] {email}: {e}")
        return {"factory_intro": "", "global_intro": "", "client_understanding": ""}


def main():
    parser = argparse.ArgumentParser(description="用 Claude 为名单中每个客户生成工厂介绍、环球介绍、对客户公司的理解。")
    parser.add_argument("--leads", "-l", required=True, help="客户名单 CSV 路径（需含邮箱、客户名、公司名列）")
    parser.add_argument("--output", "-o", default=None, help="输出 JSON 路径，默认与 --leads 同目录下的 per_customer_content.json")
    parser.add_argument("--limit", "-n", type=int, default=0, help="仅处理前 N 条（0=全部）")
    args = parser.parse_args()

    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        print("请设置环境变量 ANTHROPIC_API_KEY，或在 .env 中配置。")
        sys.exit(1)

    try:
        from anthropic import Anthropic
    except ImportError:
        print("请先安装: pip install anthropic")
        sys.exit(1)

    leads_path = Path(args.leads)
    if not leads_path.is_absolute():
        leads_path = SCRIPT_DIR / args.leads
    if not leads_path.exists():
        print(f"文件不存在: {leads_path}")
        sys.exit(1)

    leads = load_leads_csv(str(leads_path))
    if args.limit > 0:
        leads = leads[: args.limit]
    print(f"共 {len(leads)} 条客户，开始调用 Claude 生成...")

    out_path = args.output
    if not out_path:
        out_path = leads_path.parent / "per_customer_content.json"
    else:
        out_path = Path(out_path)
    if not out_path.is_absolute():
        out_path = SCRIPT_DIR / out_path

    base_url = os.environ.get("ANTHROPIC_API_BASE", "").strip().rstrip("/")
    kwargs = {"api_key": api_key}
    if base_url:
        kwargs["base_url"] = base_url
    client = Anthropic(**kwargs)
    result = {}
    for i, lead in enumerate(leads, 1):
        print(f"  [{i}/{len(leads)}] {lead['email']} ({lead.get('company_name') or '—'})")
        result[lead["email"]] = generate_one(lead, client)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"已写入: {out_path}")
    print("发信时在 run_sequence 的 .env 中设置 PER_CUSTOMER_CONTENT_JSON 指向该文件，模板中使用 {{factory_intro}}、{{global_intro}}、{{client_understanding}} 即可。")


if __name__ == "__main__":
    main()
