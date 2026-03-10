#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
已读追踪服务：提供 /track/{id} 像素、/stats_opened 统计、/export_opened 导出、/report 网页表格。

与 run_sequence.py 配合：发信时若配置了 TRACKING_BASE_URL，每封邮件会插入 1×1 像素请求本服务的 /track/{id}，
客户打开邮件即记录打开次数。本服务读写与 run_sequence 相同的 .tracking_store.json。

用法：
  TRACKING_STORE=/path/to/.tracking_store.json python tracking_server.py
  默认端口 8765；可用 PORT=8766 覆盖。
  表格查看：浏览器打开 http://localhost:8765/report
  导出 CSV：GET http://localhost:8765/export_opened 或 curl -o opened.csv "http://localhost:8765/export_opened"
"""
import json
import os
from pathlib import Path
from datetime import datetime

try:
    from flask import Flask, Response, request, jsonify
except ImportError:
    print("请先安装: pip install flask")
    raise

# 与 run_sequence 使用同一存储路径
SCRIPT_DIR = Path(__file__).resolve().parent
TRACKING_STORE = os.environ.get("TRACKING_STORE", str(SCRIPT_DIR / ".tracking_store.json"))
# 1×1 透明 GIF
GIF_1X1 = b"GIF89a\x01\x00\x01\x00\x80\x00\x00\xff\xff\xff\x00\x00\x00!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"

app = Flask(__name__)


def _load_store():
    path = Path(TRACKING_STORE)
    if not path.exists():
        return {"ids": {}, "opens": {}}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        data.setdefault("ids", {})
        data.setdefault("opens", {})
        return data
    except Exception:
        return {"ids": {}, "opens": {}}


def _save_store(data):
    path = Path(TRACKING_STORE)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


@app.route("/track/<tid>")
def track(tid):
    """像素请求：记录一次打开并返回 1×1 透明图。"""
    data = _load_store()
    ids = data.get("ids", {})
    opens = data.get("opens", {})
    if tid in ids:
        email = ids[tid]["email"]
        opens.setdefault(email, {"count": 0, "last_at": None})
        opens[email]["count"] += 1
        opens[email]["last_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        _save_store(data)
    return Response(GIF_1X1, mimetype="image/gif", headers={"Cache-Control": "no-store"})


def _build_rows():
    """从 store 生成 (email, contact_name, company_name, open_count, last_at) 列表。"""
    data = _load_store()
    ids = data.get("ids", {})
    opens = data.get("opens", {})
    # 用 ids 中任意一条记录取 contact_name / company_name（同一 email 可能多条 id）
    email_to_info = {}
    for rec in ids.values():
        e = rec.get("email", "")
        if e and e not in email_to_info:
            email_to_info[e] = {
                "contact_name": rec.get("contact_name", ""),
                "company_name": rec.get("company_name", ""),
            }
    rows = []
    for email, info in opens.items():
        contact_name = email_to_info.get(email, {}).get("contact_name", "")
        company_name = email_to_info.get(email, {}).get("company_name", "")
        rows.append({
            "email": email,
            "contact_name": contact_name,
            "company_name": company_name,
            "open_count": info.get("count", 0),
            "last_at": info.get("last_at") or "",
        })
    rows.sort(key=lambda r: (-r["open_count"], r["last_at"] or ""))
    return rows


@app.route("/stats_opened")
def stats_opened():
    """返回打开统计 JSON。"""
    rows = _build_rows()
    total_opens = sum(r["open_count"] for r in rows)
    return jsonify({
        "contacts_with_opens": len(rows),
        "total_opens": total_opens,
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    })


@app.route("/export_opened")
def export_opened():
    """导出 CSV：邮箱、联系人、公司、打开次数、最后打开时间。"""
    rows = _build_rows()
    import io
    import csv as csv_module
    buf = io.StringIO()
    w = csv_module.writer(buf)
    w.writerow(["email", "contact_name", "company_name", "open_count", "last_opened_at"])
    for r in rows:
        w.writerow([r["email"], r["contact_name"], r["company_name"], r["open_count"], r["last_at"]])
    return Response(
        buf.getvalue().encode("utf-8-sig"),  # BOM 便于 Excel 正确打开
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=opened_report.csv"},
    )


@app.route("/report")
@app.route("/")
def report():
    """网页表格：展示每个客户的打开次数与最后打开时间。"""
    rows = _build_rows()
    html_rows = []
    for r in rows:
        html_rows.append(
            f"<tr><td>{_esc(r['email'])}</td><td>{_esc(r['contact_name'])}</td><td>{_esc(r['company_name'])}</td>"
            f"<td>{r['open_count']}</td><td>{_esc(r['last_at'])}</td></tr>"
        )
    table_body = "\n".join(html_rows) if rows else "<tr><td colspan=\"5\">暂无打开记录</td></tr>"
    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>邮件打开统计</title>
  <style>
    body {{ font-family: sans-serif; margin: 20px; background: #f5f5f5; }}
    h1 {{ color: #333; }}
    table {{ border-collapse: collapse; background: #fff; box-shadow: 0 1px 3px rgba(0,0,0,.1); }}
    th, td {{ border: 1px solid #ddd; padding: 8px 12px; text-align: left; }}
    th {{ background: #2c3e50; color: #fff; }}
    tr:nth-child(even) {{ background: #f9f9f9; }}
    .meta {{ color: #666; margin-bottom: 16px; }}
    a {{ color: #3498db; }}
  </style>
</head>
<body>
  <h1>邮件打开统计</h1>
  <p class="meta">更新于 {_esc(datetime.now().strftime("%Y-%m-%d %H:%M"))} · 
    <a href="/export_opened">下载 CSV</a> · 
    <a href="/stats_opened">JSON 统计</a>
  </p>
  <table>
    <thead><tr><th>邮箱</th><th>联系人</th><th>公司</th><th>打开次数</th><th>最后打开时间</th></tr></thead>
    <tbody>
{table_body}
    </tbody>
  </table>
</body>
</html>"""
    return Response(html, mimetype="text/html; charset=utf-8")


def _esc(s):
    if s is None:
        return ""
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8765"))
    host = os.environ.get("HOST", "0.0.0.0")
    print(f"已读追踪服务: http://{host}:{port}/report  存储: {TRACKING_STORE}")
    app.run(host=host, port=port, debug=False)
