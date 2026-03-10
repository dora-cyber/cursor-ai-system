#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
个性化群发：为每个客户生成 3 封完全定制的开发信（subject + body），输出 send_queue.csv。

每人 3 封逻辑：
  1. 了解公司 + 介绍我们
  2. 介绍产品
  3. 促成订单

用法：
  python generate_personalized_emails.py -l 40客户开发信_名单模板.csv
  python generate_personalized_emails.py -l leads.csv -o send_queue.csv --limit 5

输出：send_queue.csv（email, contact_name, company_name, sequence_num, subject, body）
供 send_personalized_sequence.py 读取并 SMTP 群发。
"""

import argparse
import csv
import json
import os
import re
import sys
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

SCRIPT_DIR = Path(__file__).resolve().parent
EMAIL_COLS = ["邮箱", "email", "Email", "EMAIL"]
NAME_COLS = ["客户名", "联系人", "name", "Name", "contact_name"]
COMPANY_COLS = ["公司名", "公司", "company", "Company", "公司名称"]
COMPANY_URL_COLS = ["公司网址", "官网", "域名", "url", "link", "网站", "website", "domain"]


def _fetch_company_page(url: str, max_chars: int = 5000) -> str:
    """抓取公司网页文本摘要，供 Claude 生成更精准的个性化内容。"""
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
        text = re.sub(r"<[^>]+>", " ", raw)
        text = re.sub(r"\s+", " ", text).strip()
        return (text[:max_chars] + "...") if len(text) > max_chars else text
    except Exception:
        return ""


def load_leads(path: str) -> list:
    """读取名单 CSV。"""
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
        rows.append({
            "email": email,
            "contact_name": (r.get(name_col) or "").strip() if name_col else "",
            "company_name": (r.get(company_col) or "").strip() if company_col else "",
            "company_url": (r.get(url_col) or "").strip() if url_col else "",
        })
    return rows


def generate_three_emails(lead: dict, client: "Anthropic") -> list:
    """为单个客户生成 3 封完整邮件，返回 [(seq, subject, body), ...]。"""
    company = lead.get("company_name", "") or "your company"
    contact = lead.get("contact_name", "") or "there"
    email = lead.get("email", "")
    company_url = lead.get("company_url", "").strip()

    page_excerpt = _fetch_company_page(company_url) if company_url else ""
    extra = f"\n\n**Company website excerpt** (use for personalization):\n{page_excerpt[:3500]}" if page_excerpt else ""

    prompt = f"""You are writing a 3-email B2B cold outreach sequence for Unibeauty (lash/eyelash manufacturer in China) to this lead:

- Company: {company}
- Contact: {contact}
- Email: {email}
- Company URL: {company_url or "(not provided)"}
{extra}

Generate exactly 3 complete emails in English. Each must include: 1) subject line, 2) full body (with Dear greeting, paragraphs, and a closing that mentions our website https://unibeautycosmetics.com/ and an unsubscribe line).

**Email 1**: Show you understand their company (use website excerpt if provided), introduce Unibeauty (scale, certifications, Pingdu cluster), and invite them to visit our site. Professional, 3-5 short paragraphs.

**Email 2**: Introduce our product range (strip lashes, clusters, extensions, packaging/compliance). Link it to what might fit their business. 3-4 paragraphs.

**Email 3**: Soft CTA—ask for channel, target look, volume; offer sampling roadmap. Short, actionable. 2-3 paragraphs.

For each email, greeting should be "Dear {contact}," or "Dear {company}," if contact is empty. End with:
Website: https://unibeautycosmetics.com/
Unsubscribe: Reply with "Unsubscribe" or [opt out link](mailto:doraliu@unibeautycosmetics.com?subject=Unsubscribe).

Output as valid JSON only (no markdown):
{{
  "1": {{"subject": "...", "body": "..."}},
  "2": {{"subject": "...", "body": "..."}},
  "3": {{"subject": "...", "body": "..."}}
}}
"""

    try:
        resp = client.messages.create(
            model=os.environ.get("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022"),
            max_tokens=4096,
            messages=[{"role": "user", "content": prompt}],
        )
        text = (resp.content[0].text if resp.content else "").strip()
        if "```" in text:
            for part in text.split("```"):
                part = part.strip()
                if "{" in part:
                    if part.lower().startswith("json"):
                        part = part[4:].strip()
                    start = part.find("{")
                    depth, i = 0, start
                    for i in range(start, len(part)):
                        if part[i] == "{": depth += 1
                        elif part[i] == "}": depth -= 1
                        if depth == 0:
                            text = part[start : i + 1]
                            break
                    if depth == 0:
                        break
        data = json.loads(text)
        out = []
        for seq in ("1", "2", "3"):
            s = data.get(seq, {})
            subj = (s.get("subject") or "").strip() or f"Email {seq} for {company}"
            body = (s.get("body") or "").strip() or ""
            out.append((int(seq), subj, body))
        return out
    except Exception as e:
        print(f"   [Claude 失败] {email}: {e}")
        return [(1, "", ""), (2, "", ""), (3, "", "")]


def _write_audit_html(path: Path, rows: list):
    """生成审计预览 HTML，按人分组展示每人的 3 封完整内容。"""
    import html as h
    by_person = {}
    for r in rows:
        key = (r["email"], r["contact_name"], r["company_name"])
        if key not in by_person:
            by_person[key] = []
        by_person[key].append(r)

    blocks = []
    for (email, contact, company), items in by_person.items():
        items_sorted = sorted(items, key=lambda x: x["sequence_num"])
        parts = []
        for r in items_sorted:
            seq = r["sequence_num"]
            subj = h.escape(r.get("subject", ""))
            body = h.escape(r.get("body", ""))
            parts.append(
                f'<div class="email"><h4>第 {seq} 封 · Subject: {subj}</h4><pre class="body">{body}</pre></div>'
            )
        blocks.append(
            f'<div class="person"><h3>{h.escape(company or "—")} | {h.escape(contact or "—")} | {h.escape(email)}</h3>'
            + "".join(parts)
            + "</div>"
        )

    html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"/><title>个性化邮件审计预览</title>
<style>
  body {{ font-family: -apple-system, sans-serif; max-width: 900px; margin: 24px auto; padding: 0 16px; }}
  .person {{ margin-bottom: 32px; padding: 16px; border: 1px solid #ddd; border-radius: 8px; background: #fafafa; }}
  .person h3 {{ margin: 0 0 12px; font-size: 14px; color: #333; }}
  .email {{ margin: 16px 0; padding: 12px; background: #fff; border-left: 4px solid #1967d2; }}
  .email h4 {{ margin: 0 0 8px; font-size: 13px; color: #555; }}
  .body {{ margin: 0; white-space: pre-wrap; font-size: 13px; line-height: 1.5; }}
</style></head><body>
<h1>个性化邮件审计预览</h1>
<p>发件前请逐条审阅品牌介绍与邮件内容，确认无误后再运行 send_personalized_sequence.py</p>
{"".join(blocks)}
</body></html>
"""
    path.write_text(html, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="为名单中每个客户生成 3 封完整个性化邮件")
    parser.add_argument("--leads", "-l", required=True, help="客户名单 CSV")
    parser.add_argument("--output", "-o", default="send_queue.csv", help="输出 send_queue.csv")
    parser.add_argument("--limit", "-n", type=int, default=0, help="仅处理前 N 条（0=全部）")
    args = parser.parse_args()

    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        print("请设置 ANTHROPIC_API_KEY")
        sys.exit(1)

    try:
        from anthropic import Anthropic
    except ImportError:
        print("pip install anthropic")
        sys.exit(1)

    path = Path(args.leads)
    if not path.is_absolute():
        path = SCRIPT_DIR / args.leads
    if not path.exists():
        print(f"文件不存在: {path}")
        sys.exit(1)

    leads = load_leads(str(path))
    if args.limit > 0:
        leads = leads[: args.limit]
    print(f"共 {len(leads)} 人，每人 3 封 → {len(leads) * 3} 封待生成")

    out_path = Path(args.output)
    if not out_path.is_absolute():
        out_path = SCRIPT_DIR / args.output

    base_url = os.environ.get("ANTHROPIC_API_BASE", "").strip().rstrip("/")
    kwargs = {"api_key": api_key}
    if base_url:
        kwargs["base_url"] = base_url
    client = Anthropic(**kwargs)
    rows = []
    for i, lead in enumerate(leads, 1):
        print(f"  [{i}/{len(leads)}] {lead['email']} ({lead.get('company_name') or '—'})")
        for seq, subj, body in generate_three_emails(lead, client):
            rows.append({
                "email": lead["email"],
                "contact_name": lead["contact_name"],
                "company_name": lead["company_name"],
                "sequence_num": seq,
                "subject": subj,
                "body": body,
            })

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["email", "contact_name", "company_name", "sequence_num", "subject", "body"])
        w.writeheader()
        w.writerows(rows)
    print(f"✅ 已写入: {out_path} （{len(rows)} 行）")

    # 审计预览：按人分组展示全部内容，发件前必审
    audit_path = out_path.with_name(out_path.stem + "_audit.html")
    _write_audit_html(audit_path, rows)
    print(f"✅ 审计预览: {audit_path} （发件前请打开审阅）")
    print("→ 审阅通过后: python send_personalized_sequence.py -q send_queue.csv")


if __name__ == "__main__":
    main()
