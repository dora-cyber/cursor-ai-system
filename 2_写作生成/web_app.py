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
import threading
import shutil
import unicodedata
from pathlib import Path
from datetime import datetime, timedelta

from flask import Flask, render_template, request, redirect, url_for, flash, Response, send_file, jsonify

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
    list_campaign_template_image_rows,
    upsert_campaign_template_image,
    update_campaign_template_image_meta,
    delete_campaign_template_image,
    reset_campaign_send_progress,
    update_campaign_send_progress,
    request_campaign_send_stop,
    clear_campaign_send_stop,
    finish_campaign_send_progress,
)
from run_generate import run_pipeline, parse_routes
from send import run as send_run, _get_all_sender_accounts
from send import _format_email_body, build_email_html, IMAGE_INSERT_POSITIONS
from translator import (
    LANGUAGE_LABELS,
    normalize_language_code,
    translate_markdown_email,
    detect_source_language,
    language_label,
)
from config import (
    DAILY_SEND_LIMIT,
    WEB_APP_SECRET_KEY,
    SEND_INTERVAL_MIN_SECONDS,
    SEND_INTERVAL_MAX_SECONDS,
)
from content import ANGLES


SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
VERIFY_SCRIPT = PROJECT_ROOT / "1_邮箱验证" / "collect_target_customers.py"
UPLOAD_DIR = SCRIPT_DIR / "uploads"
TEMPLATE_IMAGE_DIR = UPLOAD_DIR / "template_images"
UPLOAD_DIR.mkdir(exist_ok=True)
TEMPLATE_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
SEND_INTERVAL_RANGE_TEXT = f"{SEND_INTERVAL_MIN_SECONDS}-{SEND_INTERVAL_MAX_SECONDS} 秒/封（随机）"
MAX_TEMPLATE_IMAGE_BYTES = 5 * 1024 * 1024  # 5MB/图
REVIEW_IMAGE_EMPTY_SLOTS = 1

app = Flask(__name__)
app.secret_key = WEB_APP_SECRET_KEY
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
SEND_WORKERS = {}
SEND_WORKERS_LOCK = threading.Lock()


def get_workflow_config():
    """后端驱动前端：统一定义流程、导航、动作。"""
    return {
        "steps": [
            {"id": "upload", "title": "上传客户表", "desc": "上传原始CSV并标准化字段"},
            {"id": "verify_generate", "title": "验证+生成", "desc": "MX验证、去重、生成草稿"},
            {"id": "review", "title": "模板审阅", "desc": "网页审阅 route/day 模板并放行"},
            {"id": "send_live", "title": "正式发送", "desc": "按已确认模板批量发送并追踪"},
        ],
        "nav": [
            {"label": "运营首页", "endpoint": "index"},
            {"label": "新建发件批次", "endpoint": "campaign_new"},
        ],
    }


@app.after_request
def disable_cache(response):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


def infer_active_step(status: str):
    mapping = {
        "created": "upload",
        "generating": "verify_generate",
        "generated": "review",
        "sending_dry_run": "send_live",
        "sending": "send_live",
        "send_paused": "send_live",
        "sent_dry_run": "send_live",
        "sent": "send_live",
        "completed": "send_live",
        "closed": "send_live",
    }
    return mapping.get(status or "", "upload")


def _get_live_send_worker(campaign_id: int):
    with SEND_WORKERS_LOCK:
        worker = SEND_WORKERS.get(campaign_id)
        if worker and not worker.is_alive():
            SEND_WORKERS.pop(campaign_id, None)
            return None
        return worker


def _set_live_send_worker(campaign_id: int, worker):
    with SEND_WORKERS_LOCK:
        SEND_WORKERS[campaign_id] = worker


def _clear_live_send_worker(campaign_id: int):
    with SEND_WORKERS_LOCK:
        SEND_WORKERS.pop(campaign_id, None)


def _build_review_anchor(route: str, sequence_day: int, language: str) -> str:
    return f"review-{_safe_ascii_slug(route)}-{int(sequence_day)}-{_safe_ascii_slug(language)}"


def _build_campaign_progress(campaign, status_map, contact_count: int):
    draft_count = int(status_map.get("draft", 0) or 0)
    pending_count = int(status_map.get("pending", 0) or 0)
    sent_count = int(status_map.get("sent", 0) or 0)
    failed_count = int(status_map.get("failed", 0) or 0)
    campaign_status = (campaign["status"] or "").strip()

    can_generate = (
        campaign_status not in ("closed", "generating", "sending", "sending_dry_run")
        and contact_count > 0
    )
    can_release_send = (
        campaign_status not in ("closed", "generating", "sending", "sending_dry_run")
        and draft_count == 0
        and pending_count > 0
    )

    if campaign_status == "generating":
        active_step = "verify_generate"
        next_message = "系统正在执行验证与草稿生成，完成后进入模板审阅。"
    elif campaign_status in ("sending", "sending_dry_run"):
        active_step = "send_live"
        next_message = "发送任务进行中，请留在最终确认区查看当前状态。"
    elif campaign_status == "send_paused":
        active_step = "send_live"
        next_message = "发送已暂停。确认无误后可继续正式放行。"
    elif draft_count > 0:
        active_step = "review"
        next_message = "先完成模板审阅；全部放行后，第 4 步才会出现正式放行按钮。"
    elif pending_count > 0 or sent_count > 0 or failed_count > 0:
        active_step = "send_live"
        next_message = "模板已进入待发送队列，可以在最终确认区正式放行批量发送。"
    elif campaign_status == "created":
        active_step = "upload"
        next_message = "先执行验证与生成，把 CSV 转成可审阅的邮件草稿。"
    else:
        active_step = infer_active_step(campaign_status)
        next_message = "按当前步骤继续推进。"

    order = ["upload", "verify_generate", "review", "send_live"]
    active_index = order.index(active_step) if active_step in order else 0
    steps = []
    for idx, step_id in enumerate(order):
        if idx < active_index:
            state = "done"
        elif idx == active_index:
            state = "current"
        else:
            state = "todo"
        steps.append({"id": step_id, "state": state})

    return {
        "active_step": active_step,
        "next_message": next_message,
        "steps": steps,
        "can_generate": can_generate,
        "can_release_send": can_release_send,
    }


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


def _normalize_image_position(value: str) -> str:
    key = (value or "").strip()
    return key if key in IMAGE_INSERT_POSITIONS else "before_signature"


def _sanitize_image_width(value, default=100) -> int:
    try:
        width = int(value)
    except Exception:
        width = default
    return max(20, min(100, width))


def _sanitize_image_height(value, default=220) -> int:
    try:
        height = int(value)
    except Exception:
        height = default
    return max(80, min(1200, height))


def _safe_unlink(path_str: str):
    if not path_str:
        return
    try:
        p = Path(path_str)
        if p.exists() and p.is_file():
            p.unlink()
    except Exception:
        pass


def _build_review_image_slot(slot: int, row=None):
    return {
        "slot": slot,
        "id": row["id"] if row else None,
        "filename": Path(row["image_path"]).name if row else "",
        "image_path": row["image_path"] if row else "",
        "insert_position": _normalize_image_position(row["insert_position"] if row else "before_signature"),
        "display_width": _sanitize_image_width(row["display_width"] if row else 100),
        "display_height": _sanitize_image_height(row["display_height"] if row else 220),
        "preview_url": url_for("campaign_template_image_preview", image_id=row["id"]) if row else "",
    }


def _build_review_image_slots(image_rows):
    slots = []
    used_slots = set()
    ordered_rows = sorted(
        image_rows,
        key=lambda row: (int(row["sort_order"] or 0), int(row["id"] or 0)),
    )
    max_slot = 0
    for row in ordered_rows:
        slot = max(1, int(row["sort_order"] or 0))
        while slot in used_slots:
            slot += 1
        used_slots.add(slot)
        max_slot = max(max_slot, slot)
        slots.append(_build_review_image_slot(slot, row=row))

    next_slot = max_slot + 1 if max_slot else 1
    for _ in range(REVIEW_IMAGE_EMPTY_SLOTS):
        while next_slot in used_slots:
            next_slot += 1
        slots.append(_build_review_image_slot(next_slot))
        used_slots.add(next_slot)
        next_slot += 1
    return slots


def _extract_review_form_slots(form_data):
    slots = set()
    for key in form_data.keys():
        match = re.match(r"^image_(\d+)_(?:id|position|width|height)$", str(key))
        if match:
            slots.add(int(match.group(1)))
    return sorted(slot for slot in slots if slot > 0)


def _delete_campaign_image_files(conn, campaign_id: int):
    rows = conn.execute(
        "SELECT image_path FROM campaign_template_images WHERE campaign_id=?",
        (campaign_id,),
    ).fetchall()
    for row in rows:
        _safe_unlink(row["image_path"])


def _localize_article_for_language(article: dict, target_language: str, cache: dict):
    lang = normalize_language_code(target_language)
    if not str(article.get("source", "")).startswith("template#"):
        return {
            "subject": article.get("subject", ""),
            "body": article.get("body", ""),
            "language": lang,
        }
    cache_key = (
        article.get("source", ""),
        article.get("subject", ""),
        article.get("body", ""),
        lang,
    )
    if cache_key in cache:
        return cache[cache_key]
    subject, body = translate_markdown_email(
        article.get("subject", ""),
        article.get("body", ""),
        lang,
    )
    localized = {
        "subject": subject,
        "body": body,
        "language": lang,
    }
    cache[cache_key] = localized
    return localized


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


def _read_csv_preview(csv_path: Path, limit: int = 3):
    if not csv_path.exists() or not csv_path.is_file():
        return {"headers": [], "rows": []}

    def _read_preview_with_encoding(encoding: str, errors: str = "strict"):
        with open(csv_path, "r", encoding=encoding, errors=errors) as f:
            reader = csv.DictReader(f)
            headers = list(reader.fieldnames or [])
            rows = []
            for row in reader:
                rows.append(row)
                if len(rows) >= limit:
                    break
        return {"headers": headers, "rows": rows}

    for enc in ("utf-8-sig", "gb18030", "cp1252", "latin1"):
        try:
            return _read_preview_with_encoding(enc)
        except UnicodeDecodeError:
            continue
    return _read_preview_with_encoding("utf-8-sig", errors="ignore")


def _get_review_language_options(conn, campaign_id: int):
    rows = conn.execute(
        """
        SELECT DISTINCT COALESCE(NULLIF(UPPER(TRIM(language)), ''), 'EN') AS language
        FROM campaign_contacts
        WHERE campaign_id=?
        ORDER BY language ASC
        """,
        (campaign_id,),
    ).fetchall()
    codes = []
    seen = set()
    for row in rows:
        code = normalize_language_code(row["language"])
        if code not in seen:
            seen.add(code)
            codes.append(code)
    for code in sorted({normalize_language_code(k) for k in LANGUAGE_LABELS.keys()}):
        if code not in seen:
            codes.append(code)
    return [(code, f"{code} · {language_label(code)}") for code in codes]


def _clone_language_images(conn, campaign_id: int, route: str, day: int, source_language: str, target_language: str):
    source_rows = list_campaign_template_image_rows(conn, campaign_id, route, day, source_language)
    if not source_rows:
        return 0
    cloned = 0
    safe_route = _safe_ascii_slug(route)
    safe_target_lang = _safe_ascii_slug(target_language)
    for row in source_rows:
        src_path = Path(row["image_path"])
        if not src_path.exists() or not src_path.is_file():
            continue
        dst_name = (
            f"c{campaign_id}_{safe_route}_d{day}_{safe_target_lang}_s{int(row['sort_order'])}_"
            f"{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}{src_path.suffix}"
        )
        dst_path = TEMPLATE_IMAGE_DIR / dst_name
        shutil.copy2(src_path, dst_path)
        old_path = upsert_campaign_template_image(
            conn,
            campaign_id,
            route,
            day,
            target_language,
            int(row["sort_order"]),
            str(dst_path),
            insert_position=_normalize_image_position(row["insert_position"]),
            display_width=_sanitize_image_width(row["display_width"], default=100),
            display_height=_sanitize_image_height(row["display_height"], default=220),
        )
        if old_path and old_path != str(dst_path):
            _safe_unlink(old_path)
        cloned += 1
    return cloned


def _run_campaign_send_worker(campaign_id: int, dry_run: bool):
    worker_conn = None
    progress_conn = None
    try:
        init_db()
        worker_conn = get_conn()
        progress_conn = get_conn()
        campaign = get_campaign(worker_conn, campaign_id)
        if not campaign:
            return

        def _should_stop():
            row = progress_conn.execute(
                "SELECT send_stop_requested FROM campaigns WHERE id=?",
                (campaign_id,),
            ).fetchone()
            return bool(row and row["send_stop_requested"])

        def _progress_callback(_event, payload):
            update_campaign_send_progress(
                progress_conn,
                campaign_id,
                total=payload.get("total"),
                processed=payload.get("processed"),
                success=payload.get("success"),
                failed=payload.get("failed"),
                current_email=payload.get("current_email"),
                last_error=payload.get("last_error"),
            )

        summary = send_run(
            check_only=False,
            dry_run=dry_run,
            campaign_id=campaign_id,
            progress_callback=_progress_callback,
            should_stop=_should_stop,
        )
        after_counts = worker_conn.execute(
            """
            SELECT status, COUNT(*) AS c
            FROM emails
            WHERE campaign_id=?
            GROUP BY status
            """,
            (campaign_id,),
        ).fetchall()
        after_status_map = {r["status"]: r["c"] for r in after_counts}
        remaining = worker_conn.execute(
            "SELECT COUNT(*) AS c FROM emails WHERE campaign_id=? AND status IN ('draft','pending','failed')",
            (campaign_id,),
        ).fetchone()
        remain_count = remaining["c"] if remaining else 0
        paused = bool(summary.get("paused"))

        if dry_run:
            update_campaign_status(worker_conn, campaign_id, "sent_dry_run")
            append_campaign_log(worker_conn, campaign_id, "send", "ok", "dry_run=True")
        elif paused:
            update_campaign_status(worker_conn, campaign_id, "send_paused")
            append_campaign_log(
                worker_conn,
                campaign_id,
                "send",
                "paused",
                (
                    f"processed={summary.get('processed', 0)} "
                    f"success={summary.get('success', 0)} failed={summary.get('failed', 0)} "
                    f"remaining={remain_count}"
                ),
            )
        elif remain_count == 0:
            update_campaign_status(worker_conn, campaign_id, "completed")
            append_campaign_log(
                worker_conn,
                campaign_id,
                "send",
                "ok",
                (
                    f"campaign_completed sent={after_status_map.get('sent', 0)} "
                    f"failed={after_status_map.get('failed', 0)}"
                ),
            )
        else:
            update_campaign_status(worker_conn, campaign_id, "sent")
            append_campaign_log(
                worker_conn,
                campaign_id,
                "send",
                "ok",
                (
                    f"remaining={remain_count} sent={after_status_map.get('sent', 0)} "
                    f"failed={after_status_map.get('failed', 0)}"
                ),
            )

        finish_campaign_send_progress(
            progress_conn,
            campaign_id,
            last_error=summary.get("last_error", ""),
        )
    except Exception as exc:
        init_db()
        err_conn = get_conn()
        update_campaign_status(err_conn, campaign_id, "send_paused")
        finish_campaign_send_progress(err_conn, campaign_id, last_error=str(exc))
        append_campaign_log(err_conn, campaign_id, "send", "failed", str(exc))
        err_conn.close()
    finally:
        if worker_conn:
            worker_conn.close()
        if progress_conn:
            progress_conn.close()
        _clear_live_send_worker(campaign_id)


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


def _parse_uploaded_article(raw_text: str):
    """
    解析上传文章（md/txt）：
    - 第一行必须含 Subject:（支持 **Subject:**）
    - 其余为正文
    返回 (subject, body)，失败返回 ("", "")
    """
    text = (raw_text or "").replace("\r\n", "\n").strip()
    if not text:
        return "", ""
    lines = text.splitlines()
    subject = ""
    body_start = 0
    for i, line in enumerate(lines):
        stripped = line.strip()
        m = re.match(r"^\*{0,2}[Ss]ubject\*{0,2}\s*[:：]\s*(.+)$", stripped)
        if m:
            subject = m.group(1).strip().strip("*").strip()
            body_start = i + 1
            break
    while body_start < len(lines) and not lines[body_start].strip():
        body_start += 1
    body = "\n".join(lines[body_start:]).strip()
    if not subject or not body:
        return "", ""
    return subject, body


def _build_schedule_hours(count: int, raw: str):
    """
    解析小时级发送序列配置。
    支持：
    - 留空：默认 [0, 24, 48, ...]
    - 1 个数字：视为固定间隔（例如 6 -> [0, 6, 12, ...]）
    - N 个数字：视为“每封相对现在的小时偏移”（N=篇数）
    - N-1 个数字：视为“封与封之间间隔小时”，自动累加（首封默认 0）
    """
    if count <= 0:
        return []
    text = (raw or "").strip()
    if not text:
        return [float(i * 24) for i in range(count)]
    parts = [p.strip() for p in re.split(r"[,\n，]+", text) if p.strip()]
    try:
        vals = [float(x) for x in parts]
    except Exception:
        raise ValueError("小时配置必须是数字，支持逗号分隔（如 0,6,30）")
    if any(v < 0 for v in vals):
        raise ValueError("小时配置不能为负数")
    if len(vals) == 1:
        gap = vals[0]
        return [float(i * gap) for i in range(count)]
    if len(vals) == count:
        return vals
    if len(vals) == count - 1:
        out = [0.0]
        cur = 0.0
        for g in vals:
            cur += g
            out.append(cur)
        return out
    raise ValueError(f"小时配置数量不匹配：当前上传 {count} 篇，可填写 1 / {count-1} / {count} 个数字")


def _parse_template_ids(raw: str):
    text = (raw or "").strip()
    if not text:
        return []
    parts = [p.strip() for p in re.split(r"[,\n，]+", text) if p.strip()]
    out = []
    for p in parts:
        if not p.isdigit():
            raise ValueError("模板 ID 只能是数字，使用逗号分隔（如 12,15,18）")
        out.append(int(p))
    # 保序去重
    seen = set()
    uniq = []
    for x in out:
        if x not in seen:
            uniq.append(x)
            seen.add(x)
    return uniq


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
        "SELECT COUNT(*) AS c FROM emails WHERE status='pending'"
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
    review_group_rows = conn.execute(
        """
        SELECT
            e.route,
            e.sequence_day,
            COALESCE(NULLIF(UPPER(TRIM(cc.language)), ''), 'EN') AS language,
            COUNT(*) AS email_count,
            MIN(COALESCE(e.scheduled_at, e.scheduled_date, '')) AS first_schedule,
            MIN(e.subject) AS subject,
            (
                SELECT COUNT(*)
                FROM campaign_template_images cti
                WHERE cti.campaign_id=e.campaign_id
                  AND cti.route=e.route
                  AND cti.sequence_day=e.sequence_day
                  AND UPPER(TRIM(cti.language))=COALESCE(NULLIF(UPPER(TRIM(cc.language)), ''), 'EN')
            ) AS image_count
        FROM emails e
        LEFT JOIN campaign_contacts cc
          ON cc.campaign_id=e.campaign_id
         AND LOWER(TRIM(cc.contact_email))=LOWER(TRIM(e.contact_email))
        WHERE e.campaign_id=? AND e.status IN ('draft', 'pending')
        GROUP BY e.route, e.sequence_day, COALESCE(NULLIF(UPPER(TRIM(cc.language)), ''), 'EN')
        ORDER BY e.route ASC, e.sequence_day ASC, language ASC
        """,
        (campaign_id,),
    ).fetchall()
    schedule_preview_rows = conn.execute(
        """
        SELECT
            e.id,
            e.route,
            e.sequence_day,
            e.subject,
            e.brand_name,
            e.company_name,
            e.contact_name,
            e.contact_email,
            COALESCE(NULLIF(UPPER(TRIM(cc.language)), ''), 'EN') AS language,
            COALESCE(e.scheduled_at, e.scheduled_date, '') AS scheduled_value,
            e.status
        FROM emails e
        LEFT JOIN campaign_contacts cc
          ON cc.campaign_id=e.campaign_id
         AND LOWER(TRIM(cc.contact_email))=LOWER(TRIM(e.contact_email))
        WHERE e.campaign_id=? AND e.status IN ('draft', 'pending')
        ORDER BY COALESCE(e.scheduled_at, e.scheduled_date, '') ASC, e.sequence_day ASC, e.id ASC
        """,
        (campaign_id,),
    ).fetchall()
    content_issue_row = conn.execute(
        """
        SELECT
            SUM(CASE WHEN subject IS NULL OR TRIM(subject)='' THEN 1 ELSE 0 END) AS missing_subject_count,
            SUM(CASE WHEN body IS NULL OR TRIM(body)='' THEN 1 ELSE 0 END) AS missing_body_count
        FROM emails
        WHERE campaign_id=? AND status IN ('draft', 'pending', 'failed')
        """,
        (campaign_id,),
    ).fetchone()
    failed_preview_rows = conn.execute(
        """
        SELECT id, contact_email, subject, retry_count
        FROM emails
        WHERE campaign_id=? AND status='failed'
        ORDER BY id DESC
        LIMIT 20
        """,
        (campaign_id,),
    ).fetchall()
    progress = _build_campaign_progress(campaign, status_map, contact_count)
    review_group_cards = []
    for row in review_group_rows:
        review_group_cards.append(
            {
                "route": row["route"],
                "sequence_day": row["sequence_day"],
                "language": row["language"],
                "subject": row["subject"] or "",
                "email_count": row["email_count"],
                "image_count": row["image_count"] or 0,
                "first_schedule": row["first_schedule"] or "-",
                "preview_url": (
                    url_for("campaign_review_ui", campaign_id=campaign_id)
                    + f"#{_build_review_anchor(row['route'], row['sequence_day'], row['language'])}"
                ),
            }
        )
    email_preview_rows = []
    for row in schedule_preview_rows:
        email_preview_rows.append(
            {
                "id": row["id"],
                "contact_name": row["contact_name"] or "",
                "display_name": row["company_name"] or row["brand_name"] or "",
                "contact_email": row["contact_email"],
                "subject": row["subject"] or "",
                "sequence_day": row["sequence_day"],
                "status": row["status"],
                "preview_url": (
                    url_for("campaign_review_ui", campaign_id=campaign_id)
                    + f"#{_build_review_anchor(row['route'], row['sequence_day'], row['language'])}"
                ),
            }
        )

    csv_path = Path(campaign["csv_path"] or "")
    csv_name = csv_path.name if str(csv_path) else "-"
    csv_preview = _read_csv_preview(csv_path, limit=3) if csv_name != "-" else {"headers": [], "rows": []}
    if progress["can_release_send"]:
        final_confirm_status = "已完成模板审查，可正式放行批量发送"
    elif status_map.get("draft", 0):
        final_confirm_status = "仍有模板未审查，需先返回模板审阅"
    elif campaign["status"] in ("sending", "sending_dry_run"):
        final_confirm_status = "发送任务进行中"
    elif campaign["status"] == "send_paused":
        final_confirm_status = "发送已暂停，可继续放行"
    elif campaign["status"] == "closed":
        final_confirm_status = "批次已结束"
    else:
        final_confirm_status = "等待进入可发送状态"
    can_manage_emails = campaign["status"] not in ("closed", "generating", "sending", "sending_dry_run")
    send_total = int(campaign["send_total"] or 0)
    send_processed = int(campaign["send_processed"] or 0)
    send_progress_percent = int((send_processed / send_total) * 100) if send_total > 0 else 0
    return render_template(
        "campaign_detail.html",
        campaign=campaign,
        contact_count=contact_count,
        logs=logs,
        status_map=status_map,
        language_map=language_map,
        wf=get_workflow_config(),
        active_step=progress["active_step"],
        workflow_steps=progress["steps"],
        next_message=progress["next_message"],
        can_generate=progress["can_generate"],
        can_release_send=progress["can_release_send"],
        can_manage_emails=can_manage_emails,
        can_close=campaign["status"] != "closed",
        review_group_rows=review_group_rows,
        review_group_cards=review_group_cards,
        review_group_count=len(review_group_rows),
        email_preview_rows=email_preview_rows,
        content_issues=content_issue_row,
        failed_preview_rows=failed_preview_rows,
        csv_name=csv_name,
        csv_preview_headers=csv_preview["headers"],
        csv_preview_rows=csv_preview["rows"],
        final_confirm_status=final_confirm_status,
        is_sending=campaign["status"] in ("sending", "sending_dry_run"),
        is_send_paused=campaign["status"] == "send_paused",
        can_pause_send=campaign["status"] in ("sending", "sending_dry_run") and not bool(campaign["send_stop_requested"]),
        send_progress_percent=send_progress_percent,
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
            image_rows = list_campaign_template_image_rows(
                conn,
                campaign_id,
                r["route"],
                r["sequence_day"],
                r["language"],
            )
            image_slots = _build_review_image_slots(image_rows)
            preview_body = _format_email_body(
                rep["body"] or "",
                rep["contact_name"],
                rep["company_name"],
            )
            preview_base_html, _, _ = build_email_html(
                preview_body,
                contact_name=rep["contact_name"],
                company_name=rep["company_name"],
                image_items=[],
                include_tracking=False,
                subject=rep["subject"] or "",
                sequence_day=r["sequence_day"],
            )
            review_items.append(
                {
                    "route": r["route"],
                    "sequence_day": r["sequence_day"],
                    "language": r["language"],
                    "anchor_id": _build_review_anchor(r["route"], r["sequence_day"], r["language"]),
                    "draft_count": r["draft_count"],
                    "rep": rep,
                    "image_slots": image_slots,
                    "preview_base_html": preview_base_html,
                }
            )
    pending_count_row = conn.execute(
        "SELECT COUNT(*) AS c FROM emails WHERE campaign_id=? AND status='pending'",
        (campaign_id,),
    ).fetchone()
    draft_count_row = conn.execute(
        "SELECT COUNT(*) AS c FROM emails WHERE campaign_id=? AND status='draft'",
        (campaign_id,),
    ).fetchone()
    return render_template(
        "campaign_review_ui.html",
        campaign=campaign,
        review_items=review_items,
        wf=get_workflow_config(),
        image_position_options=list(IMAGE_INSERT_POSITIONS.items()),
        language_options=_get_review_language_options(conn, campaign_id),
        pending_count=pending_count_row["c"] if pending_count_row else 0,
        draft_count=draft_count_row["c"] if draft_count_row else 0,
        review_group_count=len(review_items),
    )


@app.route("/campaign-template-images/<int:image_id>")
def campaign_template_image_preview(image_id):
    init_db()
    conn = get_conn()
    row = conn.execute(
        "SELECT image_path FROM campaign_template_images WHERE id=?",
        (image_id,),
    ).fetchone()
    if not row:
        flash("图片不存在")
        return redirect(url_for("index"))
    image_path = Path(row["image_path"])
    if not image_path.exists() or not image_path.is_file():
        flash("图片文件不存在")
        return redirect(url_for("index"))
    return send_file(image_path)


@app.route("/campaigns/<int:campaign_id>/review-ui/image/<int:image_id>/delete", methods=["POST"])
def campaign_review_ui_delete_image(campaign_id, image_id):
    init_db()
    conn = get_conn()
    deleted_path = delete_campaign_template_image(conn, image_id)
    if not deleted_path:
        flash("图片不存在或已删除")
        return redirect(url_for("campaign_review_ui", campaign_id=campaign_id))
    _safe_unlink(deleted_path)
    append_campaign_log(conn, campaign_id, "review_image_delete", "ok", f"image_id={image_id}")
    flash("已删除该图片")
    return redirect(url_for("campaign_review_ui", campaign_id=campaign_id))


def _persist_review_form(conn, campaign_id, approve=False):
    route = (request.form.get("route") or "").strip()
    day = int(request.form.get("sequence_day") or "1")
    language = (request.form.get("language") or "").strip().upper() or "EN"
    subject = (request.form.get("subject") or "").strip()
    body = (request.form.get("body") or "").strip()
    if not subject or not body:
        raise ValueError("请先填写完整的 Subject 和 Markdown 正文。")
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
    uploaded_count = 0
    updated_meta_count = 0
    for slot in _extract_review_form_slots(request.form):
        image_id = (request.form.get(f"image_{slot}_id") or "").strip()
        insert_position = _normalize_image_position(request.form.get(f"image_{slot}_position"))
        display_width = _sanitize_image_width(request.form.get(f"image_{slot}_width"), default=100)
        display_height = _sanitize_image_height(request.form.get(f"image_{slot}_height"), default=220)
        image_file = request.files.get(f"image_{slot}_file")

        existing_row = None
        if image_id.isdigit():
            existing_row = conn.execute(
                """
                SELECT id, image_path, insert_position, display_width, display_height
                FROM campaign_template_images
                WHERE id=?
                """,
                (int(image_id),),
            ).fetchone()

        if existing_row and (
            insert_position != _normalize_image_position(existing_row["insert_position"])
            or display_width != _sanitize_image_width(existing_row["display_width"], default=100)
            or display_height != _sanitize_image_height(existing_row["display_height"], default=220)
        ):
            update_campaign_template_image_meta(
                conn,
                int(image_id),
                insert_position,
                display_width,
                display_height,
            )
            updated_meta_count += 1

        if not image_file or not getattr(image_file, "filename", ""):
            continue

        payload = image_file.read()
        if not payload:
            continue
        if len(payload) > MAX_TEMPLATE_IMAGE_BYTES:
            flash(f"图片过大：槽位 {slot} 的文件超过 5MB，已跳过。")
            continue
        suffix = _detect_image_ext(payload)
        if not suffix:
            flash(f"图片格式不支持或文件损坏：槽位 {slot}，已跳过。")
            continue
        safe_route = _safe_ascii_slug(route)
        safe_lang = _safe_ascii_slug(language)
        fname = (
            f"c{campaign_id}_{safe_route}_d{day}_{safe_lang}_s{slot}_"
            f"{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}{suffix}"
        )
        p = TEMPLATE_IMAGE_DIR / fname
        p.write_bytes(payload)
        old_path = upsert_campaign_template_image(
            conn,
            campaign_id,
            route,
            day,
            language,
            slot,
            str(p),
            insert_position=insert_position,
            display_width=display_width,
            display_height=display_height,
        )
        if old_path and old_path != str(p):
            _safe_unlink(old_path)
        uploaded_count += 1

    if approve:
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
    conn.commit()
    return {
        "route": route,
        "day": day,
        "language": language,
        "uploaded_count": uploaded_count,
        "updated_meta_count": updated_meta_count,
    }


def _save_review_image_slot(conn, campaign_id):
    route = (request.form.get("route") or "").strip()
    day = int(request.form.get("sequence_day") or "1")
    language = (request.form.get("language") or "").strip().upper() or "EN"
    slot = int(request.form.get("slot") or "1")
    if slot < 1:
        raise ValueError("图片槽位无效。")

    image_id = (request.form.get("image_id") or "").strip()
    insert_position = _normalize_image_position(request.form.get("insert_position"))
    display_width = _sanitize_image_width(request.form.get("display_width"), default=100)
    display_height = _sanitize_image_height(request.form.get("display_height"), default=220)
    image_file = request.files.get("image_file")

    existing_row = None
    if image_id.isdigit():
        existing_row = conn.execute(
            """
            SELECT id, image_path, insert_position, display_width, display_height
            FROM campaign_template_images
            WHERE id=?
            """,
            (int(image_id),),
        ).fetchone()

    updated_meta = False
    if existing_row and (
        insert_position != _normalize_image_position(existing_row["insert_position"])
        or display_width != _sanitize_image_width(existing_row["display_width"], default=100)
        or display_height != _sanitize_image_height(existing_row["display_height"], default=220)
    ):
        update_campaign_template_image_meta(
            conn,
            int(image_id),
            insert_position,
            display_width,
            display_height,
        )
        updated_meta = True

    uploaded = False
    if image_file and getattr(image_file, "filename", ""):
        payload = image_file.read()
        if not payload:
            raise ValueError("上传失败：图片文件为空。")
        if len(payload) > MAX_TEMPLATE_IMAGE_BYTES:
            raise ValueError("上传失败：图片超过 5MB。")
        suffix = _detect_image_ext(payload)
        if not suffix:
            raise ValueError("上传失败：只支持 jpg/png/gif/webp。")
        safe_route = _safe_ascii_slug(route)
        safe_lang = _safe_ascii_slug(language)
        fname = (
            f"c{campaign_id}_{safe_route}_d{day}_{safe_lang}_s{slot}_"
            f"{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}{suffix}"
        )
        p = TEMPLATE_IMAGE_DIR / fname
        p.write_bytes(payload)
        old_path = upsert_campaign_template_image(
            conn,
            campaign_id,
            route,
            day,
            language,
            slot,
            str(p),
            insert_position=insert_position,
            display_width=display_width,
            display_height=display_height,
        )
        if old_path and old_path != str(p):
            _safe_unlink(old_path)
        uploaded = True

    conn.commit()
    return {
        "route": route,
        "day": day,
        "language": language,
        "slot": slot,
        "uploaded": uploaded,
        "updated_meta": updated_meta,
    }


def _translate_review_group(conn, campaign_id):
    saved = _persist_review_form(conn, campaign_id, approve=False)
    route = saved["route"]
    day = saved["day"]
    source_language = saved["language"]
    target_language = normalize_language_code(request.form.get("target_language") or "")
    subject = (request.form.get("subject") or "").strip()
    body = (request.form.get("body") or "").strip()

    if not subject or not body:
        raise ValueError("请先填写完整的 Subject 和正文，再生成目标语言版本。")
    if not target_language:
        raise ValueError("请先选择目标语言。")
    if target_language == source_language:
        raise ValueError("目标语言与当前语言相同，无需重复生成。")

    target_contacts = conn.execute(
        """
        SELECT contact_email, contact_name, company_name
        FROM campaign_contacts
        WHERE campaign_id=?
          AND COALESCE(NULLIF(UPPER(TRIM(language)), ''), 'EN')=?
        """,
        (campaign_id, target_language),
    ).fetchall()
    if not target_contacts:
        raise ValueError(f"当前批次没有语言为 {target_language} 的联系人，无法生成该语言版本。")

    translated_subject, translated_body = translate_markdown_email(subject, body, target_language)
    source_rep = conn.execute(
        """
        SELECT scheduled_date, scheduled_at
        FROM emails
        WHERE campaign_id=? AND route=? AND sequence_day=?
        ORDER BY id ASC
        LIMIT 1
        """,
        (campaign_id, route, day),
    ).fetchone()
    scheduled_date = source_rep["scheduled_date"] if source_rep else None
    scheduled_at = source_rep["scheduled_at"] if source_rep else None

    updated = 0
    inserted = 0
    for contact in target_contacts:
        existing = conn.execute(
            """
            SELECT id, status
            FROM emails
            WHERE campaign_id=?
              AND LOWER(TRIM(contact_email))=LOWER(TRIM(?))
              AND route=?
              AND sequence_day=?
            LIMIT 1
            """,
            (campaign_id, contact["contact_email"], route, day),
        ).fetchone()
        if existing:
            if existing["status"] != "draft":
                continue
            conn.execute(
                "UPDATE emails SET subject=?, body=? WHERE id=?",
                (translated_subject, translated_body, existing["id"]),
            )
            updated += 1
            continue
        conn.execute(
            """
            INSERT INTO emails
              (campaign_id, brand_name, company_name, contact_name, contact_email, route, sequence_day,
               scheduled_date, scheduled_at, subject, body, status)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,'draft')
            """,
            (
                campaign_id,
                contact["company_name"] or "",
                contact["company_name"] or "",
                contact["contact_name"] or "",
                contact["contact_email"],
                route,
                day,
                scheduled_date,
                scheduled_at,
                translated_subject,
                translated_body,
            ),
        )
        inserted += 1

    cloned_images = _clone_language_images(conn, campaign_id, route, day, source_language, target_language)
    conn.commit()
    return {
        "route": route,
        "day": day,
        "source_language": source_language,
        "target_language": target_language,
        "updated": updated,
        "inserted": inserted,
        "cloned_images": cloned_images,
    }


@app.route("/campaigns/<int:campaign_id>/review-ui/save", methods=["POST"])
def campaign_review_ui_save(campaign_id):
    init_db()
    conn = get_conn()
    try:
        result = _persist_review_form(conn, campaign_id, approve=False)
    except ValueError as e:
        flash(str(e))
        return redirect(url_for("campaign_review_ui", campaign_id=campaign_id))
    append_campaign_log(
        conn,
        campaign_id,
        "review_save",
        "ok",
        f"route={result['route']} day={result['day']} language={result['language']} 已保存草稿",
    )
    flash(
        f"已保存 {result['route']} Day{result['day']} [{result['language']}] 草稿；"
        f"新增/替换图片 {result['uploaded_count']} 张，更新图片参数 {result['updated_meta_count']} 处。"
    )
    return redirect(url_for("campaign_review_ui", campaign_id=campaign_id))


@app.route("/campaigns/<int:campaign_id>/review-ui/image/save", methods=["POST"])
def campaign_review_ui_save_image(campaign_id):
    init_db()
    conn = get_conn()
    try:
        result = _save_review_image_slot(conn, campaign_id)
    except ValueError as e:
        flash(str(e))
        return redirect(url_for("campaign_review_ui", campaign_id=campaign_id))
    append_campaign_log(
        conn,
        campaign_id,
        "review_image_save",
        "ok",
        (
            f"route={result['route']} day={result['day']} language={result['language']} "
            f"slot={result['slot']} uploaded={int(result['uploaded'])} meta={int(result['updated_meta'])}"
        ),
    )
    if result["uploaded"]:
        flash(
            f"图片 {result['slot']} 已上传并保存到 {result['route']} Day{result['day']} [{result['language']}]。"
        )
    elif result["updated_meta"]:
        flash(
            f"图片 {result['slot']} 的位置/宽度已更新。"
        )
    else:
        flash("没有检测到新的图片或参数变化。")
    return redirect(url_for("campaign_review_ui", campaign_id=campaign_id))


@app.route("/campaigns/<int:campaign_id>/review-ui/approve", methods=["POST"])
def campaign_review_ui_approve(campaign_id):
    init_db()
    conn = get_conn()
    try:
        result = _persist_review_form(conn, campaign_id, approve=True)
    except ValueError as e:
        flash(str(e))
        return redirect(url_for("campaign_review_ui", campaign_id=campaign_id))
    append_campaign_log(
        conn,
        campaign_id,
        "review",
        "ok",
        f"route={result['route']} day={result['day']} language={result['language']} 已放行",
    )
    remaining_draft_row = conn.execute(
        "SELECT COUNT(*) AS c FROM emails WHERE campaign_id=? AND status='draft'",
        (campaign_id,),
    ).fetchone()
    remaining_drafts = remaining_draft_row["c"] if remaining_draft_row else 0
    if remaining_drafts == 0:
        flash(
            "当前批次模板已全部放行到待发送队列。下一步请在批次详情页查看发送前检查面板，并确认序列后正式发送。"
        )
        return redirect(url_for("campaign_detail", campaign_id=campaign_id))
    flash(
        f"已放行 {result['route']} Day{result['day']} [{result['language']}] 到待发送队列；"
        f"新增/替换图片 {result['uploaded_count']} 张，更新图片参数 {result['updated_meta_count']} 处。"
    )
    return redirect(url_for("campaign_review_ui", campaign_id=campaign_id))


@app.route("/campaigns/<int:campaign_id>/review-ui/translate", methods=["POST"])
def campaign_review_ui_translate(campaign_id):
    init_db()
    conn = get_conn()
    try:
        result = _translate_review_group(conn, campaign_id)
    except ValueError as e:
        flash(str(e))
        return redirect(url_for("campaign_review_ui", campaign_id=campaign_id))
    except RuntimeError as e:
        flash(f"语言版本生成失败：{e}")
        return redirect(url_for("campaign_review_ui", campaign_id=campaign_id))

    append_campaign_log(
        conn,
        campaign_id,
        "review_translate",
        "ok",
        (
            f"route={result['route']} day={result['day']} "
            f"{result['source_language']}->{result['target_language']} "
            f"updated={result['updated']} inserted={result['inserted']} images={result['cloned_images']}"
        ),
    )
    flash(
        f"已生成 {result['route']} Day{result['day']} [{result['target_language']}] 语言版本；"
        f"更新 {result['updated']} 封，新增 {result['inserted']} 封，复制图片 {result['cloned_images']} 张。"
    )
    return redirect(
        url_for("campaign_review_ui", campaign_id=campaign_id)
        + f"#{_build_review_anchor(result['route'], result['day'], result['target_language'])}"
    )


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


@app.route("/template-library/<int:template_id>/export-md")
def template_library_export_md(template_id):
    init_db()
    conn = get_conn()
    row = conn.execute(
        "SELECT id,title,subject,body FROM template_library WHERE id=?",
        (template_id,),
    ).fetchone()
    if not row:
        flash("导出失败：模板不存在")
        return redirect(url_for("template_library"))
    subject = (row["subject"] or "").strip()
    body = (row["body"] or "").strip()
    if not subject or not body:
        flash("导出失败：模板缺少主题或正文")
        return redirect(url_for("template_library"))
    md_text = f"**Subject:** {subject}\n\n{body}\n"
    fname = f"template_{row['id']}_{_safe_ascii_slug(row['title'] or 'x')}.md"
    return Response(
        md_text,
        mimetype="text/markdown",
        headers={"Content-Disposition": f"attachment; filename={fname}"},
    )


@app.route("/template-library/<int:template_id>/delete", methods=["POST"])
def template_library_delete(template_id):
    init_db()
    conn = get_conn()
    row = conn.execute(
        "SELECT id, title FROM template_library WHERE id=?",
        (template_id,),
    ).fetchone()
    if not row:
        flash("删除失败：模板不存在")
        return redirect(url_for("template_library"))
    conn.execute("DELETE FROM template_library WHERE id=?", (template_id,))
    conn.commit()
    flash(f"已删除模板 #{template_id}：{row['title']}")
    return redirect(url_for("template_library"))


@app.route("/template-library/save-from-email/<int:email_id>", methods=["POST"])
def template_library_save_from_email(email_id):
    init_db()
    conn = get_conn()
    email_row = conn.execute("SELECT * FROM emails WHERE id=?", (email_id,)).fetchone()
    if not email_row:
        flash("保存失败：草稿不存在")
        return redirect(request.referrer or url_for("index"))
    custom_title = (request.form.get("template_title") or "").strip()
    custom_subject = (request.form.get("subject") or "").strip()
    custom_body = (request.form.get("body") or "").strip()
    custom_language = (request.form.get("language") or "").strip().upper()
    custom_category = (request.form.get("category") or "").strip()

    title = custom_title or f"{email_row['brand_name']}-Day{email_row['sequence_day']}-{email_row['route']}"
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
    language = custom_language or (lang_row["language"] if lang_row else "EN")
    subject = custom_subject or (email_row["subject"] or "")
    body = custom_body or (email_row["body"] or "")
    category = custom_category or (email_row["route"] or "campaign")
    if not subject or not body:
        flash("保存失败：当前模板缺少主题或正文")
        return redirect(request.referrer or url_for("index"))
    source_lang = detect_source_language(subject, body)
    if source_lang != "ZH":
        flash("模板库只保存中文母版。当前内容不是中文，请切换到中文原文后再保存。")
        return redirect(request.referrer or url_for("index"))
    conn.execute(
        """
        INSERT INTO template_library (title, category, language, subject, body, source, campaign_id)
        VALUES (?,?,?,?,?,?,?)
        """,
        (
            title,
            category,
            "ZH",
            subject,
            body,
            "campaign_draft",
            email_row["campaign_id"],
        ),
    )
    conn.commit()
    flash(f"已保存到模板库：{title}")
    return redirect(request.referrer or url_for("index"))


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
    if _get_live_send_worker(campaign_id):
        flash("当前批次正在发送中，请勿重复启动。")
        return redirect(url_for("campaign_detail", campaign_id=campaign_id) + "#final-confirmation")
    dry_run = (request.form.get("dry_run") == "1")
    pending_row = conn.execute(
        "SELECT COUNT(*) AS c FROM emails WHERE campaign_id=? AND status='pending'",
        (campaign_id,),
    ).fetchone()
    pending_count = pending_row["c"] if pending_row else 0
    reset_campaign_send_progress(conn, campaign_id, total=pending_count)
    update_campaign_status(conn, campaign_id, "sending_dry_run" if dry_run else "sending")
    append_campaign_log(conn, campaign_id, "send", "start", f"dry_run={dry_run} total={pending_count}")
    if dry_run:
        summary = send_run(check_only=False, dry_run=True, campaign_id=campaign_id)
        update_campaign_send_progress(
            conn,
            campaign_id,
            total=summary.get("total", 0),
            processed=summary.get("processed", 0),
            success=summary.get("success", 0),
            failed=summary.get("failed", 0),
            current_email="",
            last_error=summary.get("last_error", ""),
        )
        update_campaign_status(conn, campaign_id, "sent_dry_run")
        finish_campaign_send_progress(conn, campaign_id, last_error=summary.get("last_error", ""))
        append_campaign_log(conn, campaign_id, "send", "ok", "dry_run=True")
        flash("Dry Run 已执行：未真实发信，只完成发送流程检查。")
        return redirect(url_for("campaign_detail", campaign_id=campaign_id) + "#final-confirmation")

    worker = threading.Thread(
        target=_run_campaign_send_worker,
        args=(campaign_id, False),
        daemon=True,
    )
    _set_live_send_worker(campaign_id, worker)
    worker.start()
    flash("正式发送已启动。你可以留在最终确认区查看进度，或点击暂停停止整个发送任务。")
    return redirect(url_for("campaign_detail", campaign_id=campaign_id) + "#final-confirmation")


@app.route("/campaigns/<int:campaign_id>/pause-send", methods=["POST"])
def campaign_pause_send(campaign_id):
    init_db()
    conn = get_conn()
    campaign = get_campaign(conn, campaign_id)
    if not campaign:
        flash("批次不存在")
        return redirect(url_for("index"))
    if campaign["status"] not in ("sending", "sending_dry_run"):
        flash("当前批次不在发送中，无需暂停。")
        return redirect(url_for("campaign_detail", campaign_id=campaign_id) + "#final-confirmation")
    request_campaign_send_stop(conn, campaign_id)
    append_campaign_log(conn, campaign_id, "send", "pause_requested", "用户请求暂停发送")
    flash("已请求暂停发送。系统会在当前邮件完成后停止整个任务。")
    return redirect(url_for("campaign_detail", campaign_id=campaign_id) + "#final-confirmation")


@app.route("/campaigns/<int:campaign_id>/send-progress")
def campaign_send_progress(campaign_id):
    init_db()
    conn = get_conn()
    campaign = get_campaign(conn, campaign_id)
    if not campaign:
        return jsonify({"error": "campaign_not_found"}), 404
    total = int(campaign["send_total"] or 0)
    processed = int(campaign["send_processed"] or 0)
    percent = int((processed / total) * 100) if total > 0 else 0
    return jsonify(
        {
            "status": campaign["status"],
            "send_total": total,
            "send_processed": processed,
            "send_success": int(campaign["send_success"] or 0),
            "send_failed": int(campaign["send_failed"] or 0),
            "send_current_email": campaign["send_current_email"] or "",
            "send_stop_requested": int(campaign["send_stop_requested"] or 0),
            "send_last_error": campaign["send_last_error"] or "",
            "send_started_at": campaign["send_started_at"] or "",
            "send_finished_at": campaign["send_finished_at"] or "",
            "progress_percent": percent,
        }
    )


@app.route("/campaigns/<int:campaign_id>/emails/delete", methods=["POST"])
def campaign_delete_emails(campaign_id):
    init_db()
    conn = get_conn()
    campaign = get_campaign(conn, campaign_id)
    if not campaign:
        flash("批次不存在")
        return redirect(url_for("index"))
    if campaign["status"] in ("closed", "generating", "sending", "sending_dry_run"):
        flash("当前阶段不可删除邮件，请先停止当前流程后再处理。")
        return redirect(url_for("campaign_detail", campaign_id=campaign_id))

    raw_ids = request.form.getlist("email_ids")
    email_ids = sorted({int(x) for x in raw_ids if str(x).isdigit()})
    if not email_ids:
        flash("请先勾选要删除的邮件。")
        return redirect(url_for("campaign_detail", campaign_id=campaign_id))

    placeholders = ",".join("?" for _ in email_ids)
    rows = conn.execute(
        f"""
        SELECT id
        FROM emails
        WHERE campaign_id=? AND id IN ({placeholders}) AND status IN ('draft', 'pending', 'failed')
        """,
        [campaign_id, *email_ids],
    ).fetchall()
    valid_ids = [r["id"] for r in rows]
    if not valid_ids:
        flash("选中的邮件当前不可删除。")
        return redirect(url_for("campaign_detail", campaign_id=campaign_id))

    valid_placeholders = ",".join("?" for _ in valid_ids)
    conn.execute(
        f"DELETE FROM emails WHERE campaign_id=? AND id IN ({valid_placeholders})",
        [campaign_id, *valid_ids],
    )
    conn.commit()
    append_campaign_log(
        conn,
        campaign_id,
        "delete_emails",
        "ok",
        f"deleted={len(valid_ids)} ids={valid_ids[:20]}",
    )
    flash(f"已删除 {len(valid_ids)} 封问题邮件。")
    return redirect(url_for("campaign_detail", campaign_id=campaign_id) + "#final-confirmation")


@app.route("/campaigns/<int:campaign_id>/upload-article", methods=["POST"])
def campaign_upload_article(campaign_id):
    """
    上传 Cursor 本地生成的 .md 文章，为该批次所有联系人批量创建 draft 草稿。
    .md 格式约定：
      第一行：**Subject:** 邮件主题（或 Subject: 邮件主题）
      其余行：邮件正文（含落款）
    支持：
    - 上传多篇 .md/.txt（按上传数量决定序列封数，文件优先）
    - 粘贴单篇文本（兜底）
    """
    init_db()
    conn = get_conn()
    campaign = get_campaign(conn, campaign_id)
    if not campaign:
        flash("批次不存在")
        return redirect(url_for("index"))
    if campaign["status"] == "closed":
        flash("批次已结束，不能再导入文章。")
        return redirect(url_for("campaign_detail", campaign_id=campaign_id))

    template_ids_raw = (request.form.get("article_template_ids") or "").strip()
    import_mode = (request.form.get("import_mode") or "general").strip()
    template_ids = []
    if template_ids_raw:
        try:
            template_ids = _parse_template_ids(template_ids_raw)
        except ValueError as e:
            flash(f"模板ID配置错误：{e}")
            return redirect(url_for("campaign_detail", campaign_id=campaign_id))
    if import_mode == "template_translate" and not template_ids:
        flash("请先填写模板ID，再点击“中文模板 → 按目标语言生成草稿”。")
        return redirect(url_for("campaign_detail", campaign_id=campaign_id))

    # 获取文章来源优先级：
    # 1) 模板ID列表
    # 2) 多文件上传
    # 3) 单文件兼容
    # 4) 文本框
    articles = []
    if template_ids:
        placeholders = ",".join("?" for _ in template_ids)
        rows = conn.execute(
            f"SELECT id,title,subject,body FROM template_library WHERE id IN ({placeholders})",
            template_ids,
        ).fetchall()
        row_map = {int(r["id"]): r for r in rows}
        missing = [str(tid) for tid in template_ids if tid not in row_map]
        if missing:
            flash(f"模板不存在：ID {', '.join(missing)}")
            return redirect(url_for("campaign_detail", campaign_id=campaign_id))
        for tid in template_ids:
            r = row_map[tid]
            subject = (r["subject"] or "").strip()
            body = (r["body"] or "").strip()
            if not subject or not body:
                flash(f"模板内容不完整：ID {tid}（缺少 subject/body）")
                return redirect(url_for("campaign_detail", campaign_id=campaign_id))
            articles.append({"subject": subject, "body": body, "source": f"template#{tid}"})
    else:
        uploaded_files = [f for f in request.files.getlist("md_files") if getattr(f, "filename", "")]
        if not uploaded_files:
            legacy = request.files.get("md_file")
            if legacy and legacy.filename:
                uploaded_files = [legacy]
        if uploaded_files:
            for f in uploaded_files:
                try:
                    raw_text = f.read().decode("utf-8-sig").replace("\r\n", "\n")
                except Exception as e:
                    flash(f"文件读取失败：{f.filename}，{e}")
                    return redirect(url_for("campaign_detail", campaign_id=campaign_id))
                subject, body = _parse_uploaded_article(raw_text)
                if not subject or not body:
                    flash(f"解析失败：{f.filename} 未找到 Subject 行或正文为空（要求第一行为 **Subject:**）")
                    return redirect(url_for("campaign_detail", campaign_id=campaign_id))
                articles.append({"subject": subject, "body": body, "source": f.filename})
        else:
            raw_text = (request.form.get("article_text") or "").replace("\r\n", "\n").strip()
            if not raw_text:
                flash("请填写模板ID，或粘贴文章内容，或上传 .md 文件")
                return redirect(url_for("campaign_detail", campaign_id=campaign_id))
            subject, body = _parse_uploaded_article(raw_text)
            if not subject or not body:
                flash("解析失败：未找到 Subject 行，或正文为空。请确认格式：第一行为 **Subject:** 主题")
                return redirect(url_for("campaign_detail", campaign_id=campaign_id))
            articles.append({"subject": subject, "body": body, "source": "pasted_text"})

    # 获取该批次联系人
    contacts = conn.execute(
        """
        SELECT contact_email, contact_name, company_name, route, language
        FROM campaign_contacts
        WHERE campaign_id=?
        """,
        (campaign_id,),
    ).fetchall()
    if not contacts:
        flash("批次没有联系人，请先上传客户 CSV。")
        return redirect(url_for("campaign_detail", campaign_id=campaign_id))

    route_val = (request.form.get("article_route") or campaign["route"] or "magnetic").strip()
    start_day = int(request.form.get("article_day") or "1")
    if start_day < 1:
        start_day = 1
    overwrite = request.form.get("overwrite") == "1"
    schedule_text = (request.form.get("article_schedule_hours") or "").strip()
    try:
        schedule_hours = _build_schedule_hours(len(articles), schedule_text)
    except ValueError as e:
        flash(f"发送小时配置错误：{e}")
        return redirect(url_for("campaign_detail", campaign_id=campaign_id))
    base_time = datetime.now()
    translation_cache = {}
    translated_languages = set()

    inserted = 0  # 包含新建 + 覆盖
    skipped = 0
    last_day = start_day
    for idx, article in enumerate(articles):
        day_val = start_day + idx
        last_day = day_val
        subject = article["subject"]
        body = article["body"]
        scheduled_dt = base_time + timedelta(hours=schedule_hours[idx])
        scheduled_at = scheduled_dt.strftime("%Y-%m-%d %H:%M:%S")
        scheduled_date = scheduled_dt.date().isoformat()
        for c in contacts:
            email_addr = c["contact_email"]
            target_language = normalize_language_code(c["language"] or "EN")
            try:
                localized_article = _localize_article_for_language(article, target_language, translation_cache)
            except RuntimeError as e:
                flash(f"模板翻译失败：{e}")
                return redirect(url_for("campaign_detail", campaign_id=campaign_id))
            subject = localized_article["subject"]
            body = localized_article["body"]
            translated_languages.add(localized_article["language"])
            existing = conn.execute(
                "SELECT id FROM emails WHERE campaign_id=? AND LOWER(TRIM(contact_email))=? AND route=? AND sequence_day=?",
                (campaign_id, email_addr.lower().strip(), route_val, day_val),
            ).fetchone()
            if existing:
                if overwrite:
                    conn.execute(
                        "UPDATE emails SET subject=?, body=?, scheduled_date=?, scheduled_at=?, status='draft' WHERE id=?",
                        (subject, body, scheduled_date, scheduled_at, existing["id"]),
                    )
                    inserted += 1
                else:
                    skipped += 1
                continue
            conn.execute(
                """
                INSERT INTO emails
                  (campaign_id, contact_email, contact_name, brand_name, company_name,
                   route, sequence_day, scheduled_date, scheduled_at, subject, body, status)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,'draft')
                """,
                (
                    campaign_id,
                    email_addr,
                    c["contact_name"] or "",
                    c["company_name"] or "",
                    c["company_name"] or "",
                    route_val,
                    day_val,
                    scheduled_date,
                    scheduled_at,
                    subject,
                    body,
                ),
            )
            inserted += 1

    conn.commit()
    update_campaign_status(conn, campaign_id, "generated")
    append_campaign_log(
        conn, campaign_id, "upload_article", "ok",
        (
            f"route={route_val} day_start={start_day} day_end={last_day} files={len(articles)} "
            f"hours={schedule_hours} inserted={inserted} skipped={skipped} languages={sorted(translated_languages)}"
        ),
    )
    flash(
        (
            "中文模板已按目标语言生成草稿："
            if import_mode == "template_translate"
            else "文章导入完成："
        )
        + f"共 {len(articles)} 篇，序列 Day{start_day}~Day{last_day}；"
        + f"发送小时偏移={schedule_hours}；语言版本={sorted(translated_languages)}；"
        + f"新建/覆盖 {inserted} 条草稿，跳过已有 {skipped} 条。"
    )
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
    _delete_campaign_image_files(conn, campaign_id)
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
        _delete_campaign_image_files(conn, cid)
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
        _delete_campaign_image_files(conn, cid)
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
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8800, help="监听端口")
    args = p.parse_args()
    init_db()
    # 开启 threaded 避免单个长任务（如验证/生成）阻塞整个UI
    app.run(host="0.0.0.0", port=args.port, debug=False, threaded=True)
