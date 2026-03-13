#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
web_app.py - 全能销售系统入口
职责：提供批次上传、模板审阅跳转、一键发送与状态查看页面，复用现有CLI核心逻辑。
"""

import csv
import subprocess
import sys
import re
import unicodedata
from pathlib import Path
from datetime import datetime

from flask import Flask, render_template, request, redirect, url_for, flash, Response

from db import (
    init_db,
    get_conn,
    create_campaign,
    update_campaign_status,
    list_campaigns,
    get_campaign,
    add_campaign_contacts,
    count_campaign_contacts,
    append_campaign_log,
    list_campaign_logs,
    set_campaign_template_images,
    get_campaign_template_images,
)
from run_generate import run_pipeline, parse_routes
from send import run as send_run, _get_all_sender_accounts
from send import send_email, _format_email_body
from config import DAILY_SEND_LIMIT, ANTHROPIC_API_KEY, WEB_APP_SECRET_KEY, MODEL
from content import ANGLES
from custom_generate import run as custom_generate_run


SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
VERIFY_SCRIPT = PROJECT_ROOT / "1_邮箱验证" / "collect_target_customers.py"
UPLOAD_DIR = SCRIPT_DIR / "uploads"
TEMPLATE_IMAGE_DIR = UPLOAD_DIR / "template_images"
INPUT_DIR = SCRIPT_DIR / "输入"
UPLOAD_DIR.mkdir(exist_ok=True)
TEMPLATE_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
SEND_INTERVAL_RANGE_TEXT = "120-360 秒/封（随机）"
MAX_TEMPLATE_IMAGE_BYTES = 5 * 1024 * 1024  # 5MB/图

app = Flask(__name__)
app.secret_key = WEB_APP_SECRET_KEY


def get_workflow_config():
    """后端驱动前端：统一定义流程、导航、动作。"""
    return {
        "steps": [
            {"id": "upload", "title": "上传客户表", "desc": "上传原始CSV并标准化字段"},
            {"id": "verify_generate", "title": "验证+生成", "desc": "MX验证、去重、生成草稿"},
            {"id": "review", "title": "模板审阅", "desc": "网页审阅 route/day 模板并放行"},
            {"id": "send_dry", "title": "Dry Run", "desc": "模拟发送检查"},
            {"id": "send_live", "title": "正式发送", "desc": "批量发送并追踪"},
        ],
        "nav": [
            {"label": "运营首页", "endpoint": "index"},
            {"label": "批量战役", "endpoint": "campaign_new"},
            {"label": "内容中台", "endpoint": "command_console"},
            {"label": "单封沟通", "endpoint": "manual_reply"},
            {"label": "系统复盘", "endpoint": "review_center"},
        ],
    }


def infer_active_step(status: str):
    mapping = {
        "created": "upload",
        "generating": "verify_generate",
        "generated": "review",
        "sending_dry_run": "send_dry",
        "sending": "send_live",
        "sent_dry_run": "send_live",
        "sent": "send_live",
        "completed": "send_live",
        "closed": "send_live",
    }
    return mapping.get(status or "", "upload")


def _instruction_requests_api(instruction: str) -> bool:
    text = (instruction or "").lower()
    triggers = [
        "调用api", "use api", "use-api", "启用api", "api生成", "api 模式",
        "中文", "先用中文", "写成中文", "chinese first",
    ]
    return any(t in text for t in triggers)


def _instruction_requests_chinese_first(instruction: str) -> bool:
    """先生成中文审阅流程：先中文版审阅，通过后再按客户地区生成各语言版"""
    text = (instruction or "").lower()
    return any(t in text for t in ["先中文", "先生成中文", "中文版先", "中文先审阅", "先审阅中文"])


def _parse_sequence_prompts(raw_text: str):
    text = (raw_text or "").replace("\r\n", "\n").strip()
    if not text:
        return []
    # 支持 Day1:/Day2: 分段写法
    tagged = re.findall(r"(?is)(?:^|\n)\s*day\s*(\d+)\s*[:：]\s*(.+?)(?=(?:\n\s*day\s*\d+\s*[:：])|\Z)", text)
    if tagged:
        items = [(int(d), p.strip()) for d, p in tagged if p.strip()]
        items.sort(key=lambda x: x[0])
        return [p for _, p in items]
    # 默认按空行分段：每段视作一封的 prompt
    blocks = [b.strip() for b in text.split("\n\n") if b.strip()]
    if blocks:
        return blocks
    return [text]


def _safe_ascii_slug(text: str) -> str:
    s = unicodedata.normalize("NFKD", str(text or ""))
    s = s.encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-zA-Z0-9_-]+", "_", s).strip("_")
    return s or "x"


def _detect_image_ext(data: bytes) -> str:
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"GIF87a") or data.startswith(b"GIF89a"):
        return ".gif"
    if len(data) >= 12 and data[0:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return ""


def _read_csv_rows(csv_path: Path):
    """
    读取任意来源的 CSV，优先按 UTF-8 解析，失败时尝试常见本地编码，避免直接 500。
    """

    def _read_with_encoding(encoding: str, errors: str = "strict"):
        rows_local = []
        with open(csv_path, "r", encoding=encoding, errors=errors) as f:
            reader = csv.DictReader(f)
            for row in reader:
                rows_local.append(row)
        return rows_local

    # 优先使用 utf-8-sig；若用户从 Excel 导出本地编码则自动降级
    for enc in ("utf-8-sig", "gb18030", "cp1252", "latin1"):
        try:
            return _read_with_encoding(enc)
        except UnicodeDecodeError:
            continue
    # 最后退一步：忽略无法解码字符，优先保证邮箱等 ASCII 字段可读取
    return _read_with_encoding("utf-8-sig", errors="ignore")


def _infer_company_from_email(email_addr: str) -> str:
    """从邮箱域名推断公司名（简化版）"""
    if "@" not in email_addr:
        return ""
    domain = email_addr.split("@", 1)[1].lower().strip()
    for tld in [".com.au", ".co.nz", ".co.uk", ".com", ".net", ".org", ".au", ".nz", ".uk", ".co.th", ".th"]:
        if domain.endswith(tld):
            domain = domain[: -len(tld)]
            break
    main = domain.split(".")[0].replace("_", "-")
    words = [w for w in main.split("-") if w]
    return " ".join(w.capitalize() for w in words)


def _normalize_rows(rows, default_country="", default_route="magnetic"):
    """
    将任意客户CSV标准化为系统字段：
    邮箱 / 联系人 / 品牌 / 公司名 / 国家 / route / language
    """
    email_keys = [
        "邮箱",
        "邮箱地址",
        "邮件地址",
        "联系人邮箱",
        "电子邮箱",
        "email",
        "Email",
        "E-mail",
        "email_address",
        "Email Address",
    ]
    name_keys = ["联系人", "联系人姓名", "姓名", "称呼", "name", "contact_name"]
    company_keys = ["公司名", "公司", "company", "公司名称", "企业名称"]
    brand_keys = ["品牌", "品牌名", "brand"]
    country_keys = ["国家", "country", "Country"]
    route_keys = ["route", "Route", "路由"]
    lang_keys = ["language", "lang", "语言"]

    out = []
    stats = {
        "total": 0,
        "valid": 0,
        "missing_name": 0,
        "inferred_company": 0,
        "missing_country": 0,
        "duplicate_email": 0,
        "country_breakdown": {},
    }
    seen = set()

    def pick(row, keys):
        for k in keys:
            v = str(row.get(k, "")).strip()
            if v:
                return v
        return ""

    for row in rows:
        stats["total"] += 1
        email_addr = pick(row, email_keys).lower()
        if not email_addr or "@" not in email_addr:
            continue
        if email_addr in seen:
            stats["duplicate_email"] += 1
            continue
        seen.add(email_addr)
        contact_name = pick(row, name_keys)
        company = pick(row, company_keys)
        brand = pick(row, brand_keys)
        country = (pick(row, country_keys) or default_country or "").upper()
        route = pick(row, route_keys) or default_route
        language = pick(row, lang_keys)

        if not company and not brand:
            inferred = _infer_company_from_email(email_addr)
            company = inferred
            brand = inferred
            if inferred:
                stats["inferred_company"] += 1
        else:
            brand = brand or company
            company = company or brand

        if not contact_name:
            stats["missing_name"] += 1
        if not country:
            stats["missing_country"] += 1
        stats["country_breakdown"][country or "(空)"] = stats["country_breakdown"].get(country or "(空)", 0) + 1

        out.append(
            {
                "邮箱": email_addr,
                "联系人": contact_name,
                "品牌": brand,
                "公司名": company,
                "国家": country,
                "route": route,
                "language": language,
            }
        )
        stats["valid"] += 1
    return out, stats


def _write_normalized_csv(rows, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["邮箱", "联系人", "品牌", "公司名", "国家", "route", "language"]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _fallback_email_from_instruction(instruction: str, brand_name: str = "") -> str:
    """无 API Key 时的降级草稿：保留结构，便于人工二次编辑。"""
    subject = f"Quick follow-up for {brand_name}" if brand_name else "Quick follow-up on your lash line"
    body = (
        "### Context\n"
        f"If you're evaluating your current lash line, this is a quick structured note based on your request: {instruction}\n\n"
        "### What we can support\n"
        "- Product: magnetic / cluster / strip / self-adhesive options\n"
        "- Technical: material, band, and consistency controls\n"
        "- Supply: lead time, batch stability, and scaling plan\n\n"
        "### Next step\n"
        "Tell me your target market, SKU focus, and current issue - I'll return a concrete recommendation.\n\n"
        "https://unibeautycosmetics.com/"
    )
    return f"Subject: {subject}\n\n{body}"


@app.route("/")
def index():
    init_db()
    conn = get_conn()
    campaigns = list_campaigns(conn, limit=100)
    senders = _get_all_sender_accounts()
    today_row = conn.execute(
        "SELECT COUNT(*) AS c FROM send_log WHERE action='sent' AND date(created_at)=date('now')"
    ).fetchone()
    pending_row = conn.execute(
        "SELECT COUNT(*) AS c FROM emails WHERE status IN ('pending','failed')"
    ).fetchone()
    suppression_row = conn.execute("SELECT COUNT(*) AS c FROM suppression_list").fetchone()
    dashboard = {
        "sender_count": len(senders),
        "daily_limit_per_sender": DAILY_SEND_LIMIT,
        "daily_capacity_total": len(senders) * DAILY_SEND_LIMIT,
        "today_sent": today_row["c"] if today_row else 0,
        "pending_total": pending_row["c"] if pending_row else 0,
        "suppression_total": suppression_row["c"] if suppression_row else 0,
        "send_interval_range": SEND_INTERVAL_RANGE_TEXT,
    }
    return render_template(
        "campaign_list.html",
        campaigns=campaigns,
        dashboard=dashboard,
        wf=get_workflow_config(),
    )


@app.route("/verify", methods=["GET", "POST"])
def verify_page():
    if request.method == "GET":
        return render_template("verify.html", wf=get_workflow_config())
    csv_file = request.files.get("csv_file")
    skip_personal = request.form.get("skip_personal") == "1"
    no_verify = request.form.get("no_verify") == "1"
    if not csv_file or not csv_file.filename:
        flash("请上传待验证 CSV")
        return redirect(url_for("verify_page"))
    save_name = f"verify_{datetime.now().strftime('%Y%m%d-%H%M%S')}_{csv_file.filename}"
    input_path = UPLOAD_DIR / save_name
    csv_file.save(str(input_path))
    cmd = [sys.executable, str(VERIFY_SCRIPT), str(input_path)]
    if skip_personal:
        cmd.append("--skip-personal")
    if no_verify:
        cmd.append("--no-verify")
    db_path = SCRIPT_DIR / "outreach.db"
    if db_path.exists():
        cmd += ["--history-from-db", str(db_path)]
    r = subprocess.run(cmd, cwd=str(PROJECT_ROOT / "1_邮箱验证"), capture_output=True, text=True)
    if r.returncode == 0:
        flash("邮箱验证完成：已生成 1_邮箱验证/输出/目标联系人_占位符.csv")
    else:
        msg = (r.stderr or r.stdout or "").strip().split("\n")[-1]
        flash(f"验证失败：{msg}")
    return redirect(url_for("verify_page"))


@app.route("/campaigns/new", methods=["GET", "POST"])
def campaign_new():
    if request.method == "GET":
        return render_template("campaign_new.html", wf=get_workflow_config())

    csv_file = request.files.get("csv_file")
    name = (request.form.get("name") or "").strip() or f"campaign-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    country = (request.form.get("country") or "").strip().upper()
    route_text = (request.form.get("route") or "magnetic").strip()
    instruction = (request.form.get("instruction") or "").strip()
    sequence_prompts_text = (request.form.get("sequence_prompts") or "").strip()
    sequence_prompts = _parse_sequence_prompts(sequence_prompts_text)
    use_api_requested = _instruction_requests_api(instruction)
    routes = parse_routes(route_text)
    if not routes:
        flash("请至少填写一个 route")
        return redirect(url_for("campaign_new"))
    if not csv_file or not csv_file.filename:
        flash("请上传 CSV 文件")
        return redirect(url_for("campaign_new"))

    save_name = f"{datetime.now().strftime('%Y%m%d-%H%M%S')}_{csv_file.filename}"
    raw_csv_path = UPLOAD_DIR / save_name
    csv_file.save(str(raw_csv_path))
    try:
        rows = _read_csv_rows(raw_csv_path)
    except Exception as e:
        flash(f"CSV 读取失败：{e}。请优先使用 UTF-8（逗号分隔）CSV 后重试。")
        return redirect(url_for("campaign_new"))
    normalized_rows, stats = _normalize_rows(rows, default_country=country, default_route=routes[0])
    if not normalized_rows:
        flash("上传文件中没有可用邮箱列（或邮箱格式无效）")
        return redirect(url_for("campaign_new"))
    normalized_path = UPLOAD_DIR / f"normalized_{save_name}"
    _write_normalized_csv(normalized_rows, normalized_path)

    init_db()
    conn = get_conn()
    campaign_id = create_campaign(
        conn,
        name=name,
        country=country,
        route=route_text,
        csv_path=str(normalized_path),
        instruction=instruction,
        use_api_requested=use_api_requested,
        chinese_first=use_api_requested and _instruction_requests_chinese_first(instruction),
        sequence_prompts=sequence_prompts_text,
    )
    add_campaign_contacts(conn, campaign_id, normalized_rows)
    append_campaign_log(
        conn,
        campaign_id,
        "upload",
        "ok",
        f"valid={stats['valid']}, total={stats['total']}, duplicate={stats['duplicate_email']}",
    )
    flash(
        f"批次创建成功：#{campaign_id}，有效联系人 {stats['valid']}/{stats['total']}；"
        f"公司名自动推断 {stats['inferred_company']} 条；联系人缺失 {stats['missing_name']} 条；"
        f"重复邮箱 {stats['duplicate_email']} 条；国家分布 {stats['country_breakdown']}；"
        f"序列封数={len(sequence_prompts) if sequence_prompts else '默认'}。"
    )
    return redirect(url_for("campaign_detail", campaign_id=campaign_id))


@app.route("/campaigns/<int:campaign_id>")
def campaign_detail(campaign_id):
    init_db()
    conn = get_conn()
    campaign = get_campaign(conn, campaign_id)
    if not campaign:
        flash(f"批次不存在: {campaign_id}")
        return redirect(url_for("index"))
    contact_count = count_campaign_contacts(conn, campaign_id)
    logs = list_campaign_logs(conn, campaign_id, limit=100)
    status_counts = conn.execute(
        """
        SELECT status, COUNT(*) AS c
        FROM emails
        WHERE campaign_id=?
        GROUP BY status
        """,
        (campaign_id,),
    ).fetchall()
    status_map = {r["status"]: r["c"] for r in status_counts}
    language_rows = conn.execute(
        """
        SELECT COALESCE(NULLIF(UPPER(TRIM(language)), ''), 'EN') AS language, COUNT(*) AS c
        FROM campaign_contacts
        WHERE campaign_id=?
        GROUP BY COALESCE(NULLIF(UPPER(TRIM(language)), ''), 'EN')
        ORDER BY c DESC, language ASC
        """,
        (campaign_id,),
    ).fetchall()
    language_map = {r["language"]: r["c"] for r in language_rows}
    active_step = infer_active_step(campaign["status"])
    next_actions = []
    primary_action = {"label": "返回首页", "url": url_for("index"), "method": "get", "dry_run": None}
    if active_step == "upload":
        next_actions.append("执行第1步：MX验证+生成草稿")
        primary_action = {"label": "执行第1步：验证+生成", "url": url_for("campaign_generate", campaign_id=campaign_id), "method": "post", "dry_run": None}
    elif active_step == "verify_generate":
        next_actions.append("等待生成完成，随后进入网页模板审阅")
        primary_action = {"label": "进入模板审阅", "url": url_for("campaign_review", campaign_id=campaign_id), "method": "post", "dry_run": None}
    elif active_step == "review":
        next_actions.append("执行第2步：网页模板审阅并放行")
        primary_action = {"label": "进入模板审阅", "url": url_for("campaign_review", campaign_id=campaign_id), "method": "post", "dry_run": None}
    elif active_step == "send_dry":
        next_actions.append("Dry Run通过后执行正式发送")
        primary_action = {"label": "执行 Dry Run 发送", "url": url_for("campaign_send", campaign_id=campaign_id), "method": "post", "dry_run": "1"}
    else:
        next_actions.append("进入追踪中心或查阅中心查看结果")
        primary_action = {"label": "查看追踪中心", "url": url_for("tracking_page"), "method": "get", "dry_run": None}
    return render_template(
        "campaign_detail.html",
        campaign=campaign,
        contact_count=contact_count,
        logs=logs,
        status_map=status_map,
        language_map=language_map,
        wf=get_workflow_config(),
        active_step=active_step,
        next_actions=next_actions,
        primary_action=primary_action,
        can_close=campaign["status"] != "closed",
    )


@app.route("/campaigns/<int:campaign_id>/generate", methods=["POST"])
def campaign_generate(campaign_id):
    init_db()
    conn = get_conn()
    campaign = get_campaign(conn, campaign_id)
    if not campaign:
        flash("批次不存在")
        return redirect(url_for("index"))
    if campaign["status"] == "closed":
        flash("批次已结束，不能再生成草稿。")
        return redirect(url_for("campaign_detail", campaign_id=campaign_id))

    update_campaign_status(conn, campaign_id, "generating")
    instruction = (campaign["instruction"] or "").strip()
    sequence_prompts = _parse_sequence_prompts(campaign["sequence_prompts"] or "")
    sequence_days = list(range(1, len(sequence_prompts) + 1)) if sequence_prompts else []
    use_api = bool(campaign["use_api_requested"])
    mode_label = "API" if use_api else "direct"
    append_campaign_log(
        conn,
        campaign_id,
        "generate",
        "start",
        f"开始验证+生成 mode={mode_label} seq={'custom' if sequence_days else 'default'}",
    )
    routes = parse_routes(campaign["route"] or "magnetic")
    code, meta = run_pipeline(
        csv_path=campaign["csv_path"],
        routes=routes,
        skip_verify=False,
        skip_personal=False,
        use_api=use_api,
        force=False,
        review_all=False,
        run_review=False,
        auto_send=False,
        dry_run=False,
        interactive_confirm=False,
        instruction=instruction,
        sequence_days=sequence_days,
        sequence_prompts=sequence_prompts,
    )
    if code == 0:
        # 将本次批次联系人映射到新生成草稿，确保按 campaign 发送可生效
        conn.execute(
            """
            UPDATE emails
            SET campaign_id=?
            WHERE campaign_id IS NULL
              AND LOWER(TRIM(contact_email)) IN (
                  SELECT LOWER(TRIM(contact_email))
                  FROM campaign_contacts
                  WHERE campaign_id=?
              )
            """,
            (campaign_id, campaign_id),
        )
        conn.commit()
        update_campaign_status(conn, campaign_id, "generated")
        append_campaign_log(conn, campaign_id, "generate", "ok", f"generated contacts={meta.get('total_rows', 0)}")
        flash(f"生成完成：联系人 {meta.get('total_rows', 0)}")
    else:
        update_campaign_status(conn, campaign_id, "failed_generate")
        append_campaign_log(conn, campaign_id, "generate", "failed", "生成失败，请查看终端日志")
        flash("生成失败，请查看终端日志")
    return redirect(url_for("campaign_detail", campaign_id=campaign_id))


@app.route("/campaigns/<int:campaign_id>/review", methods=["POST"])
def campaign_review(campaign_id):
    init_db()
    conn = get_conn()
    campaign = get_campaign(conn, campaign_id)
    if campaign and campaign["status"] == "closed":
        flash("批次已结束，不能再放行模板。")
        return redirect(url_for("campaign_detail", campaign_id=campaign_id))
    return redirect(url_for("campaign_review_ui", campaign_id=campaign_id))


@app.route("/campaigns/<int:campaign_id>/review-ui")
def campaign_review_ui(campaign_id):
    init_db()
    conn = get_conn()
    campaign = get_campaign(conn, campaign_id)
    if not campaign:
        flash("批次不存在")
        return redirect(url_for("index"))
    reps = conn.execute(
        """
        SELECT
            e.route,
            e.sequence_day,
            COALESCE(NULLIF(UPPER(TRIM(cc.language)), ''), 'EN') AS language,
            MIN(e.id) AS rep_id,
            COUNT(*) AS draft_count
        FROM emails e
        LEFT JOIN campaign_contacts cc
          ON cc.campaign_id=e.campaign_id
         AND LOWER(TRIM(cc.contact_email))=LOWER(TRIM(e.contact_email))
        WHERE e.campaign_id=? AND e.status='draft'
        GROUP BY e.route, e.sequence_day, COALESCE(NULLIF(UPPER(TRIM(cc.language)), ''), 'EN')
        ORDER BY e.route ASC, e.sequence_day ASC, language ASC
        """,
        (campaign_id,),
    ).fetchall()
    review_items = []
    for r in reps:
        rep = conn.execute("SELECT * FROM emails WHERE id=?", (r["rep_id"],)).fetchone()
        if rep:
            image_paths = get_campaign_template_images(
                conn,
                campaign_id,
                r["route"],
                r["sequence_day"],
                r["language"],
            )
            review_items.append(
                {
                    "route": r["route"],
                    "sequence_day": r["sequence_day"],
                    "language": r["language"],
                    "draft_count": r["draft_count"],
                    "rep": rep,
                    "image_paths": image_paths,
                }
            )
    return render_template("campaign_review_ui.html", campaign=campaign, review_items=review_items, wf=get_workflow_config())


@app.route("/campaigns/<int:campaign_id>/review-ui/approve", methods=["POST"])
def campaign_review_ui_approve(campaign_id):
    init_db()
    conn = get_conn()
    route = (request.form.get("route") or "").strip()
    day = int(request.form.get("sequence_day") or "1")
    language = (request.form.get("language") or "").strip().upper() or "EN"
    subject = (request.form.get("subject") or "").strip()
    body = (request.form.get("body") or "").strip()
    uploaded_images = [f for f in request.files.getlist("images") if getattr(f, "filename", "")]
    if len(uploaded_images) > 3:
        flash("图片上传失败：每封模板最多上传 3 张图片。")
        return redirect(url_for("campaign_review_ui", campaign_id=campaign_id))
    if subject and body:
        conn.execute(
            """
            UPDATE emails
            SET subject=?, body=?
            WHERE campaign_id=? AND status='draft' AND route=? AND sequence_day=?
              AND LOWER(TRIM(contact_email)) IN (
                SELECT LOWER(TRIM(contact_email))
                FROM campaign_contacts
                WHERE campaign_id=?
                  AND COALESCE(NULLIF(UPPER(TRIM(language)), ''), 'EN')=?
              )
            """,
            (subject, body, campaign_id, route, day, campaign_id, language),
        )
    conn.execute(
        """
        UPDATE emails
        SET status='pending'
        WHERE campaign_id=? AND status='draft' AND route=? AND sequence_day=?
          AND LOWER(TRIM(contact_email)) IN (
            SELECT LOWER(TRIM(contact_email))
            FROM campaign_contacts
            WHERE campaign_id=?
              AND COALESCE(NULLIF(UPPER(TRIM(language)), ''), 'EN')=?
          )
        """,
        (campaign_id, route, day, campaign_id, language),
    )
    if uploaded_images:
        saved_paths = []
        for f in uploaded_images:
            payload = f.read()
            if not payload:
                continue
            if len(payload) > MAX_TEMPLATE_IMAGE_BYTES:
                flash(f"图片过大：{f.filename} 超过 5MB，已跳过。")
                continue
            suffix = _detect_image_ext(payload)
            if not suffix:
                flash(f"图片格式不支持或文件损坏：{f.filename}，已跳过。")
                continue
            safe_route = _safe_ascii_slug(route)
            safe_lang = _safe_ascii_slug(language)
            fname = (
                f"c{campaign_id}_{safe_route}_d{day}_{safe_lang}_"
                f"{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}{suffix}"
            )
            p = TEMPLATE_IMAGE_DIR / fname
            p.write_bytes(payload)
            saved_paths.append(str(p))
        if saved_paths:
            set_campaign_template_images(conn, campaign_id, route, day, language, saved_paths[:3])
        else:
            flash("未保存图片：请上传有效 jpg/png/gif/webp，且单张不超过 5MB。")
    conn.commit()
    append_campaign_log(conn, campaign_id, "review", "ok", f"route={route} day={day} language={language} 已放行")
    flash(f"已放行 {route} Day{day} [{language}]；图片数={len(uploaded_images) if uploaded_images else 0}")
    return redirect(url_for("campaign_review_ui", campaign_id=campaign_id))


@app.route("/template-library", methods=["GET", "POST"])
def template_library():
    init_db()
    conn = get_conn()
    if request.method == "POST":
        title = (request.form.get("title") or "").strip()
        category = (request.form.get("category") or "custom").strip()
        language = (request.form.get("language") or "EN").strip().upper()
        subject = (request.form.get("subject") or "").strip()
        body = (request.form.get("body") or "").strip()
        source = (request.form.get("source") or "manual").strip()
        if not title or not subject or not body:
            flash("模板保存失败：请填写标题、主题和正文")
            return redirect(url_for("template_library"))
        conn.execute(
            """
            INSERT INTO template_library (title, category, language, subject, body, source)
            VALUES (?,?,?,?,?,?)
            """,
            (title, category, language, subject, body, source),
        )
        conn.commit()
        flash("模板已保存到模板库")
        return redirect(url_for("template_library"))
    templates = conn.execute(
        "SELECT * FROM template_library ORDER BY id DESC LIMIT 200"
    ).fetchall()
    angle_keys = sorted(list(ANGLES.keys()))
    return render_template(
        "template_library.html",
        wf=get_workflow_config(),
        templates=templates,
        angle_keys=angle_keys,
    )


@app.route("/template-library/save-from-email/<int:email_id>", methods=["POST"])
def template_library_save_from_email(email_id):
    init_db()
    conn = get_conn()
    email_row = conn.execute("SELECT * FROM emails WHERE id=?", (email_id,)).fetchone()
    if not email_row:
        flash("保存失败：草稿不存在")
        return redirect(request.referrer or url_for("index"))
    title = f"{email_row['brand_name']}-Day{email_row['sequence_day']}-{email_row['route']}"
    lang_row = conn.execute(
        """
        SELECT COALESCE(NULLIF(UPPER(TRIM(language)), ''), 'EN') AS language
        FROM campaign_contacts
        WHERE campaign_id=?
          AND LOWER(TRIM(contact_email))=LOWER(TRIM(?))
        LIMIT 1
        """,
        (email_row["campaign_id"], email_row["contact_email"]),
    ).fetchone()
    language = (lang_row["language"] if lang_row else "EN")
    conn.execute(
        """
        INSERT INTO template_library (title, category, language, subject, body, source, campaign_id)
        VALUES (?,?,?,?,?,?,?)
        """,
        (
            title,
            email_row["route"] or "campaign",
            language,
            email_row["subject"] or "",
            email_row["body"] or "",
            "campaign_draft",
            email_row["campaign_id"],
        ),
    )
    conn.commit()
    flash(f"已保存到模板库：{title}")
    return redirect(request.referrer or url_for("index"))


@app.route("/manual-reply", methods=["GET", "POST"])
def manual_reply():
    init_db()
    conn = get_conn()
    templates = conn.execute(
        "SELECT id,title,category,language,subject,body FROM template_library ORDER BY id DESC LIMIT 300"
    ).fetchall()
    angle_keys = sorted(list(ANGLES.keys()))
    if request.method == "GET":
        selected_id = int(request.args.get("template_id") or "0")
        selected = None
        if selected_id:
            selected = conn.execute("SELECT * FROM template_library WHERE id=?", (selected_id,)).fetchone()
        return render_template(
            "manual_reply.html",
            wf=get_workflow_config(),
            templates=templates,
            selected_template=selected,
            angle_keys=angle_keys,
        )
    to_email = (request.form.get("to_email") or "").strip().lower()
    contact_name = (request.form.get("contact_name") or "").strip()
    company_name = (request.form.get("company_name") or "").strip()
    template_id = int(request.form.get("template_id") or "0")
    subject = (request.form.get("subject") or "").strip()
    body = (request.form.get("body") or "").strip()
    dry_run = (request.form.get("dry_run") == "1")
    if template_id and (not subject or not body):
        t = conn.execute("SELECT * FROM template_library WHERE id=?", (template_id,)).fetchone()
        if t:
            subject = subject or (t["subject"] or "")
            body = body or (t["body"] or "")
    if not to_email or "@" not in to_email or not subject or not body:
        flash("发送失败：请填写收件人、主题、正文")
        return redirect(url_for("manual_reply", template_id=template_id or None))
    final_body = _format_email_body(body, contact_name, company_name)
    ok, fail_type = send_email(
        to_email,
        subject,
        final_body,
        dry_run=dry_run,
        contact_name=contact_name or company_name,
        company_name=company_name,
        sequence_day=1,
    )
    status = "sent" if ok else "failed"
    note = "dry_run" if dry_run and ok else (fail_type or "")
    conn.execute(
        "INSERT INTO manual_send_log (to_email, template_id, subject, status, note) VALUES (?,?,?,?,?)",
        (to_email, template_id if template_id else None, subject, status, note),
    )
    conn.commit()
    flash("手动回邮已发送" if ok else f"手动回邮失败：{fail_type or 'unknown'}")
    return redirect(url_for("manual_reply", template_id=template_id or None))


@app.route("/command-console", methods=["GET", "POST"])
def command_console():
    """
    内容直调指令台：运营输入自然语言需求，直接调用 content.py 黑盒生成完整邮件草稿。
    """
    init_db()
    conn = get_conn()
    default_idea = ""
    thought_path = INPUT_DIR / "思路.txt"
    if thought_path.exists():
        default_idea = thought_path.read_text(encoding="utf-8").strip()

    if request.method == "GET":
        return render_template(
            "command_console.html",
            wf=get_workflow_config(),
            default_idea=default_idea,
            generated_email="",
            subject_text="",
        )

    instruction = (request.form.get("instruction") or "").strip() or default_idea
    brand_name = (request.form.get("brand_name") or "").strip()
    market = (request.form.get("market") or "AU").strip().upper()
    save_to_library = request.form.get("save_to_library") == "1"
    go_manual_reply = request.form.get("go_manual_reply") == "1"
    template_title = (request.form.get("template_title") or "").strip()
    language = (request.form.get("language") or "EN").strip().upper()
    if not instruction:
        flash("请先输入指令，或在 输入/思路.txt 写入思路")
        return redirect(url_for("command_console"))

    if ANTHROPIC_API_KEY:
        try:
            generated = custom_generate_run(
                instruction,
                output_path=None,
                brand_name=brand_name or None,
                market="NZ" if market == "NZ" else "AU",
                route=None,
                angle_hint=None,
            )
        except Exception as e:
            flash(f"生成失败：{e}")
            return render_template(
                "command_console.html",
                wf=get_workflow_config(),
                default_idea=instruction,
                generated_email="",
                subject_text="",
            )
    else:
        generated = _fallback_email_from_instruction(instruction, brand_name)
        flash("未检测到 ANTHROPIC_API_KEY，已生成结构化降级草稿（可人工编辑后发送）")

    subject_text = ""
    body_text = generated
    lines = generated.splitlines()
    if lines and lines[0].lower().startswith("subject:"):
        subject_text = lines[0].split(":", 1)[1].strip()
        body_text = "\n".join(lines[2:] if len(lines) > 2 else lines[1:]).strip()

    if save_to_library and subject_text and body_text:
        title = template_title or f"指令台模板-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        cur = conn.execute(
            """
            INSERT INTO template_library (title, category, language, subject, body, source)
            VALUES (?,?,?,?,?,?)
            """,
            (title, "command_console", language, subject_text, body_text, "command_console"),
        )
        conn.commit()
        flash(f"已保存到模板库：{title}")
        if go_manual_reply:
            template_id = cur.lastrowid
            return redirect(url_for("manual_reply", template_id=template_id))

    return render_template(
        "command_console.html",
        wf=get_workflow_config(),
        default_idea=instruction,
        generated_email=generated,
        subject_text=subject_text,
    )


@app.route("/campaigns/<int:campaign_id>/send", methods=["POST"])
def campaign_send(campaign_id):
    init_db()
    conn = get_conn()
    campaign = get_campaign(conn, campaign_id)
    if not campaign:
        flash("批次不存在")
        return redirect(url_for("index"))
    if campaign["status"] == "closed":
        flash("批次已结束，不能再发送。")
        return redirect(url_for("campaign_detail", campaign_id=campaign_id))
    dry_run = (request.form.get("dry_run") == "1")
    update_campaign_status(conn, campaign_id, "sending_dry_run" if dry_run else "sending")
    append_campaign_log(conn, campaign_id, "send", "start", f"dry_run={dry_run}")
    send_run(check_only=False, dry_run=dry_run, campaign_id=campaign_id)
    if dry_run:
        update_campaign_status(conn, campaign_id, "sent_dry_run")
        append_campaign_log(conn, campaign_id, "send", "ok", "dry_run=True")
        flash("Dry Run 已执行，请确认后再正式发送。")
        return redirect(url_for("campaign_detail", campaign_id=campaign_id))

    remaining = conn.execute(
        "SELECT COUNT(*) AS c FROM emails WHERE campaign_id=? AND status IN ('draft','pending','failed')",
        (campaign_id,),
    ).fetchone()
    remain_count = remaining["c"] if remaining else 0
    if remain_count == 0:
        update_campaign_status(conn, campaign_id, "completed")
        append_campaign_log(conn, campaign_id, "send", "ok", "campaign_completed")
        country_label = (campaign["country"] or "该地区").strip() or "该地区"
        flash(f"✅ 已完成：{country_label} 客户清单已完成全部群发任务。")
    else:
        update_campaign_status(conn, campaign_id, "sent")
        append_campaign_log(conn, campaign_id, "send", "ok", f"remaining={remain_count}")
        flash(f"发送任务已执行，当前剩余待处理 {remain_count} 封（待下一轮继续）。")
    return redirect(url_for("campaign_detail", campaign_id=campaign_id))


@app.route("/campaigns/<int:campaign_id>/close", methods=["POST"])
def campaign_close(campaign_id):
    init_db()
    conn = get_conn()
    campaign = get_campaign(conn, campaign_id)
    if not campaign:
        flash("批次不存在")
        return redirect(url_for("index"))
    if campaign["status"] == "closed":
        flash("该批次已结束。")
        return redirect(url_for("campaign_detail", campaign_id=campaign_id))
    update_campaign_status(conn, campaign_id, "closed")
    append_campaign_log(conn, campaign_id, "close", "ok", "手动结束批次")
    flash("批次已结束：后续生成/审阅/发送入口已锁定。")
    return redirect(url_for("campaign_detail", campaign_id=campaign_id))


@app.route("/campaigns/<int:campaign_id>/delete", methods=["POST"])
def campaign_delete(campaign_id):
    init_db()
    conn = get_conn()
    campaign = get_campaign(conn, campaign_id)
    if not campaign:
        flash("批次不存在")
        return redirect(url_for("index"))
    if campaign["status"] in ("generating", "sending", "sending_dry_run"):
        flash("该批次正在运行中，暂不允许删除。")
        return redirect(url_for("campaign_detail", campaign_id=campaign_id))
    conn.execute("DELETE FROM emails WHERE campaign_id=?", (campaign_id,))
    conn.execute("DELETE FROM campaign_contacts WHERE campaign_id=?", (campaign_id,))
    conn.execute("DELETE FROM campaign_logs WHERE campaign_id=?", (campaign_id,))
    conn.execute("DELETE FROM template_library WHERE campaign_id=?", (campaign_id,))
    conn.execute("DELETE FROM campaign_template_images WHERE campaign_id=?", (campaign_id,))
    conn.execute("DELETE FROM campaigns WHERE id=?", (campaign_id,))
    conn.commit()
    flash(f"已删除批次 #{campaign_id}（含联系人/草稿/日志）")
    return redirect(url_for("index"))


@app.route("/campaigns/bulk-delete", methods=["POST"])
def campaign_bulk_delete():
    init_db()
    conn = get_conn()
    raw_ids = request.form.getlist("campaign_ids")
    ids = []
    for x in raw_ids:
        x = (x or "").strip()
        if x.isdigit():
            ids.append(int(x))
    ids = sorted(set(ids))
    if not ids:
        flash("请先勾选要删除的批次。")
        return redirect(url_for("index"))

    rows = conn.execute(
        f"SELECT id,status FROM campaigns WHERE id IN ({','.join('?' for _ in ids)})",
        ids,
    ).fetchall()
    status_map = {r["id"]: r["status"] for r in rows}
    blocked = [cid for cid in ids if status_map.get(cid) in ("generating", "sending", "sending_dry_run")]
    deletable = [cid for cid in ids if cid in status_map and cid not in blocked]
    deleted = 0
    for cid in deletable:
        conn.execute("DELETE FROM emails WHERE campaign_id=?", (cid,))
        conn.execute("DELETE FROM campaign_contacts WHERE campaign_id=?", (cid,))
        conn.execute("DELETE FROM campaign_logs WHERE campaign_id=?", (cid,))
        conn.execute("DELETE FROM template_library WHERE campaign_id=?", (cid,))
        conn.execute("DELETE FROM campaign_template_images WHERE campaign_id=?", (cid,))
        conn.execute("DELETE FROM campaigns WHERE id=?", (cid,))
        deleted += 1
    conn.commit()
    msg = f"批量删除完成：成功 {deleted} 个"
    if blocked:
        msg += f"，跳过运行中批次 {blocked}"
    flash(msg)
    return redirect(url_for("index"))


@app.route("/campaigns/cleanup-closed", methods=["POST"])
def campaign_cleanup_closed():
    init_db()
    conn = get_conn()
    closed_rows = conn.execute("SELECT id FROM campaigns WHERE status='closed'").fetchall()
    closed_ids = [r["id"] for r in closed_rows]
    if not closed_ids:
        flash("没有可删除的已结束批次")
        return redirect(url_for("index"))
    for cid in closed_ids:
        conn.execute("DELETE FROM emails WHERE campaign_id=?", (cid,))
        conn.execute("DELETE FROM campaign_contacts WHERE campaign_id=?", (cid,))
        conn.execute("DELETE FROM campaign_logs WHERE campaign_id=?", (cid,))
        conn.execute("DELETE FROM template_library WHERE campaign_id=?", (cid,))
        conn.execute("DELETE FROM campaign_template_images WHERE campaign_id=?", (cid,))
        conn.execute("DELETE FROM campaigns WHERE id=?", (cid,))
    conn.commit()
    flash(f"已删除 {len(closed_ids)} 个已结束批次")
    return redirect(url_for("index"))


@app.route("/reports/weekly.csv")
def report_weekly_csv():
    init_db()
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT
          date(created_at) AS day,
          SUM(CASE WHEN action='sent' THEN 1 ELSE 0 END) AS sent_count,
          SUM(CASE WHEN action='failed' THEN 1 ELSE 0 END) AS failed_count,
          SUM(CASE WHEN action='bounced' THEN 1 ELSE 0 END) AS bounced_count
        FROM send_log
        WHERE date(created_at) >= date('now','-6 day')
        GROUP BY date(created_at)
        ORDER BY day ASC
        """
    ).fetchall()
    output = ["day,sent_count,failed_count,bounced_count"]
    for r in rows:
        output.append(f"{r['day']},{r['sent_count'] or 0},{r['failed_count'] or 0},{r['bounced_count'] or 0}")
    csv_text = "\n".join(output) + "\n"
    return Response(
        csv_text,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=weekly_report.csv"},
    )


@app.route("/tracking")
def tracking_page():
    links = {
        "report": "http://66.42.63.99:8765/report",
        "opened": "http://66.42.63.99:8765/export_opened",
        "clicks": "http://66.42.63.99:8765/export_clicks",
    }
    return render_template("tracking.html", links=links, wf=get_workflow_config())


@app.route("/review-center")
def review_center():
    init_db()
    conn = get_conn()
    recent_campaigns = conn.execute(
        "SELECT id,name,country,route,status,created_at,updated_at FROM campaigns ORDER BY id DESC LIMIT 30"
    ).fetchall()
    recent_sends = conn.execute(
        """
        SELECT date(created_at) AS day,
               SUM(CASE WHEN action='sent' THEN 1 ELSE 0 END) AS sent_count,
               SUM(CASE WHEN action='failed' THEN 1 ELSE 0 END) AS failed_count,
               SUM(CASE WHEN action='bounced' THEN 1 ELSE 0 END) AS bounced_count
        FROM send_log
        WHERE date(created_at) >= date('now','-13 day')
        GROUP BY date(created_at)
        ORDER BY day DESC
        LIMIT 14
        """
    ).fetchall()
    suppression = conn.execute(
        "SELECT email,reason,source,created_at FROM suppression_list ORDER BY created_at DESC LIMIT 100"
    ).fetchall()
    return render_template(
        "review_center.html",
        wf=get_workflow_config(),
        recent_campaigns=recent_campaigns,
        recent_sends=recent_sends,
        suppression=suppression,
    )


@app.route("/healthz")
def healthz():
    return {"ok": True}


if __name__ == "__main__":
    init_db()
    # 开启 threaded 避免单个长任务（如验证/生成）阻塞整个UI
    app.run(host="0.0.0.0", port=8800, debug=False, threaded=True)
