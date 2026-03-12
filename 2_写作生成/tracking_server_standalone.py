# 追踪服务 — VPS 独立部署版
# ========================
# 不依赖 config.py，仅需 Flask。用于部署到 Vultr 等云服务器。
#
# 环境变量：
#   TRACKING_STORE  - 存储文件路径（默认 ./tracking_data/.tracking_store.json）
#   PORT            - 端口（默认 8765）
#
# 用法：
#   pip install flask
#   TRACKING_STORE=/opt/tracking/.tracking_store.json python tracking_server_standalone.py
import os
import json
from pathlib import Path
from datetime import datetime

_STORE = os.environ.get("TRACKING_STORE", str(Path(__file__).resolve().parent / "tracking_data" / ".tracking_store.json"))
GIF_1X1 = b"GIF89a\x01\x00\x01\x00\x80\x00\x00\xff\xff\xff\x00\x00\x00!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"

try:
    from flask import Flask, Response, redirect, request, jsonify
except ImportError:
    print("pip install flask")
    raise

app = Flask(__name__)
SYNC_SECRET = os.environ.get("TRACKING_SYNC_SECRET", "").strip()

def _load():
    p = Path(_STORE)
    if not p.exists():
        return {"ids": {}, "opens": {}, "clicks": {}, "link_clicks": {}, "message_stats": {}}
    try:
        d = json.load(open(p, "r", encoding="utf-8"))
        d.setdefault("ids", {})
        d.setdefault("opens", {})
        d.setdefault("clicks", {})
        d.setdefault("link_clicks", {})
        d.setdefault("message_stats", {})
        return d
    except Exception:
        return {"ids": {}, "opens": {}, "clicks": {}, "link_clicks": {}, "message_stats": {}}

def _save(d):
    p = Path(_STORE)
    p.parent.mkdir(parents=True, exist_ok=True)
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def _merge_for_sync(incoming, current):
    """
    /sync 合并规则：
    - ids/clicks：并集合并（允许本机把新任务补到 VPS）
    - opens/link_clicks/message_stats：以 VPS 现有统计为准，避免被覆盖回滚
    """
    out = {
        "ids": {},
        "opens": {},
        "clicks": {},
        "link_clicks": {},
        "message_stats": {},
    }
    out["ids"] = {**current.get("ids", {}), **incoming.get("ids", {})}
    out["clicks"] = {**current.get("clicks", {}), **incoming.get("clicks", {})}
    out["opens"] = current.get("opens", {})
    out["link_clicks"] = current.get("link_clicks", {})
    out["message_stats"] = current.get("message_stats", {})
    return out

@app.route("/track/<tid>")
def track(tid):
    d = _load()
    ids, opens, message_stats = d.get("ids", {}), d.get("opens", {}), d.get("message_stats", {})
    if tid in ids:
        meta = ids[tid]
        e = meta.get("email", "")
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        opens.setdefault(e, {"count": 0, "last_at": None})
        opens[e]["count"] += 1
        opens[e]["last_at"] = now
        ms = message_stats.setdefault(tid, {
            "tid": tid,
            "email": e,
            "contact_name": meta.get("contact_name", ""),
            "company_name": meta.get("company_name", ""),
            "sequence_number": meta.get("sequence_number", 1),
            "subject": meta.get("subject", ""),
            "body_preview": meta.get("body_preview", ""),
            "sent_at": meta.get("sent_at", ""),
            "open_count": 0,
            "click_count": 0,
            "last_opened_at": "",
            "last_clicked_at": "",
            "links": {},
        })
        ms["open_count"] = int(ms.get("open_count", 0)) + 1
        ms["last_opened_at"] = now
        _save(d)
    return Response(GIF_1X1, mimetype="image/gif", headers={"Cache-Control": "no-store"})

@app.route("/click/<cid>")
def click(cid):
    d = _load()
    clicks, link_clicks, message_stats = d.get("clicks", {}), d.get("link_clicks", {}), d.get("message_stats", {})
    if cid in clicks:
        rec = clicks[cid]
        email, dest = rec.get("email", ""), rec.get("dest_url", "")
        tid = rec.get("tid", "")
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        if email:
            link_clicks.setdefault(email, {"count": 0, "last_at": None})
            link_clicks[email]["count"] += 1
            link_clicks[email]["last_at"] = now
            if tid:
                ms = message_stats.setdefault(tid, {
                    "tid": tid,
                    "email": email,
                    "contact_name": rec.get("contact_name", ""),
                    "company_name": rec.get("company_name", ""),
                    "sequence_number": rec.get("sequence_number", 1),
                    "subject": rec.get("subject", ""),
                    "body_preview": "",
                    "sent_at": rec.get("sent_at", ""),
                    "open_count": 0,
                    "click_count": 0,
                    "last_opened_at": "",
                    "last_clicked_at": "",
                    "links": {},
                })
                ms["click_count"] = int(ms.get("click_count", 0)) + 1
                ms["last_clicked_at"] = now
                if dest:
                    links = ms.setdefault("links", {})
                    lk = links.setdefault(dest, {"count": 0, "last_at": ""})
                    lk["count"] = int(lk.get("count", 0)) + 1
                    lk["last_at"] = now
            _save(d)
        if dest and dest.startswith(("http://", "https://")):
            return redirect(dest, code=302)
    return redirect("https://unibeautycosmetics.com/", code=302)


@app.route("/sync", methods=["POST"])
def sync():
    req_secret = (request.headers.get("X-Tracking-Secret") or "").strip()
    if SYNC_SECRET and req_secret != SYNC_SECRET:
        return jsonify({"ok": False, "error": "unauthorized"}), 401

    payload = request.get_json(silent=True) or {}
    incoming = payload.get("data", payload)
    if not isinstance(incoming, dict):
        return jsonify({"ok": False, "error": "invalid_payload"}), 400

    current = _load()
    before_ids = len(current.get("ids", {}))
    before_clicks = len(current.get("clicks", {}))

    merged = _merge_for_sync(incoming, current)
    _save(merged)

    after_ids = len(merged.get("ids", {}))
    after_clicks = len(merged.get("clicks", {}))
    return jsonify({
        "ok": True,
        "added_ids": max(0, after_ids - before_ids),
        "added_clicks": max(0, after_clicks - before_clicks),
        "total_ids": after_ids,
        "total_clicks": after_clicks,
    })

def _info_by_email(d):
    info = {}
    for r in list(d.get("ids", {}).values()) + list(d.get("clicks", {}).values()):
        e = r.get("email")
        if e and e not in info:
            info[e] = {"contact_name": r.get("contact_name", ""), "company_name": r.get("company_name", "")}
    return info

@app.route("/export_opened")
def export_opened():
    import io, csv as csv_mod
    d = _load()
    opens, info = d.get("opens", {}), _info_by_email(d)
    rows = sorted([{"email": e, **info.get(e, {}), "open_count": o.get("count", 0), "last_at": o.get("last_at") or ""} for e, o in opens.items()],
                  key=lambda r: (-r["open_count"], r["last_at"]))
    buf = io.StringIO()
    w = csv_mod.writer(buf)
    w.writerow(["email", "contact_name", "company_name", "open_count", "last_opened_at"])
    for r in rows:
        w.writerow([r["email"], r.get("contact_name", ""), r.get("company_name", ""), r["open_count"], r["last_at"]])
    return Response(buf.getvalue().encode("utf-8-sig"), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=opened.csv"})

@app.route("/export_clicks")
def export_clicks():
    import io, csv as csv_mod
    d = _load()
    link_clicks, info = d.get("link_clicks", {}), _info_by_email(d)
    rows = sorted([{"email": e, **info.get(e, {}), "click_count": lc.get("count", 0), "last_at": lc.get("last_at") or ""} for e, lc in link_clicks.items()],
                  key=lambda r: (-r["click_count"], r["last_at"]))
    buf = io.StringIO()
    w = csv_mod.writer(buf)
    w.writerow(["email", "contact_name", "company_name", "click_count", "last_clicked_at"])
    for r in rows:
        w.writerow([r["email"], r.get("contact_name", ""), r.get("company_name", ""), r["click_count"], r["last_at"]])
    return Response(buf.getvalue().encode("utf-8-sig"), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=link_clicks.csv"})

def _esc(s):
    return "" if s is None else str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

@app.route("/report")
@app.route("/")
def report():
    d = _load()
    info = _info_by_email(d)
    opens = d.get("opens", {})
    link_clicks = d.get("link_clicks", {})
    message_stats = d.get("message_stats", {})
    rows_o = sorted(
        [{"email": e, **info.get(e, {}), "open_count": o.get("count", 0), "last_at": o.get("last_at") or ""} for e, o in opens.items()],
        key=lambda r: (-r["open_count"], r["last_at"])
    )
    rows_c = sorted(
        [{"email": e, **info.get(e, {}), "click_count": lc.get("count", 0), "last_at": lc.get("last_at") or ""} for e, lc in link_clicks.items()],
        key=lambda r: (-r["click_count"], r["last_at"])
    )

    # 汇总视图：每个联系人一行同时看打开/点击
    all_emails = sorted(set(opens.keys()) | set(link_clicks.keys()))
    rows_all = []
    for e in all_emails:
        rows_all.append({
            "email": e,
            "contact_name": info.get(e, {}).get("contact_name", ""),
            "company_name": info.get(e, {}).get("company_name", ""),
            "open_count": opens.get(e, {}).get("count", 0),
            "open_last": opens.get(e, {}).get("last_at") or "",
            "click_count": link_clicks.get(e, {}).get("count", 0),
            "click_last": link_clicks.get(e, {}).get("last_at") or "",
        })
    rows_all.sort(key=lambda r: (-(r["open_count"] + r["click_count"]), r["email"]))

    rows_msg = sorted(
        [
            {
                "tid": tid,
                "email": rec.get("email", ""),
                "contact_name": rec.get("contact_name", ""),
                "company_name": rec.get("company_name", ""),
                "sequence_number": rec.get("sequence_number", 1),
                "subject": rec.get("subject", ""),
                "body_preview": rec.get("body_preview", ""),
                "open_count": int(rec.get("open_count", 0)),
                "click_count": int(rec.get("click_count", 0)),
                "last_opened_at": rec.get("last_opened_at", ""),
                "last_clicked_at": rec.get("last_clicked_at", ""),
                "links": rec.get("links", {}) or {},
            }
            for tid, rec in message_stats.items()
        ],
        key=lambda r: (-(r["open_count"] + r["click_count"]), r["email"], -int(r.get("sequence_number", 1)))
    )

    total_contacts = len(rows_all)
    total_opens = sum(r["open_count"] for r in rows_all)
    total_clicks = sum(r["click_count"] for r in rows_all)
    active_contacts = sum(1 for r in rows_all if (r["open_count"] > 0 or r["click_count"] > 0))
    total_messages = len(rows_msg)

    def _fmt_time(v):
        return _esc(v) if v else "—"

    tb_all = "\n".join(
        "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
            _esc(r["email"]),
            _esc(r.get("contact_name", "")),
            _esc(r.get("company_name", "")),
            r["open_count"],
            _fmt_time(r["open_last"]),
            r["click_count"],
            _fmt_time(r["click_last"]),
        ) for r in rows_all
    ) or "<tr><td colspan='7'>暂无追踪记录</td></tr>"

    tb_o = "\n".join(
        "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
            _esc(r["email"]), _esc(r.get("contact_name", "")), _esc(r.get("company_name", "")), r["open_count"], _fmt_time(r["last_at"])
        ) for r in rows_o
    ) or "<tr><td colspan='5'>暂无打开记录</td></tr>"
    tb_c = "\n".join(
        "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
            _esc(r["email"]), _esc(r.get("contact_name", "")), _esc(r.get("company_name", "")), r["click_count"], _fmt_time(r["last_at"])
        ) for r in rows_c
    ) or "<tr><td colspan='5'>暂无链接点击记录</td></tr>"

    def _links_badges(links):
        if not links:
            return "—"
        arr = sorted(links.items(), key=lambda kv: (-int((kv[1] or {}).get("count", 0)), kv[0]))
        top = []
        for url, meta in arr[:3]:
            c = int((meta or {}).get("count", 0))
            top.append(f'<div class="pill"><span>{_esc(url)}</span><b>{c}</b></div>')
        extra = len(arr) - len(top)
        if extra > 0:
            top.append(f'<div class="pill more">+{extra} 个链接</div>')
        return "".join(top)

    tb_msg = "\n".join(
        "<tr class='msg-row' data-search='{} {} {} {} {}'><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td class='subject'>{}</td><td class='preview'>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
            _esc((r["email"] or "").lower()),
            _esc((r.get("contact_name", "") or "").lower()),
            _esc((r.get("company_name", "") or "").lower()),
            _esc((r.get("subject", "") or "").lower()),
            _esc((r.get("body_preview", "") or "").lower()),
            _esc(r["email"]),
            _esc(r.get("contact_name", "")),
            _esc(r.get("company_name", "")),
            int(r.get("sequence_number", 1)),
            _esc(r.get("subject", "") or "（无主题）"),
            _esc(r.get("body_preview", "") or "—"),
            r["open_count"],
            r["click_count"],
            _fmt_time(r.get("last_opened_at", "")),
            _fmt_time(r.get("last_clicked_at", "")),
            _links_badges(r.get("links", {})),
        ) for r in rows_msg
    ) or "<tr><td colspan='11'>暂无按邮件维度的追踪数据（需新发送并产生打开/点击后才会出现）。</td></tr>"

    html = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>邮件追踪</title>
  <style>
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", Arial, sans-serif;
      margin: 24px;
      color: #1f2937;
      background: #f7f8fa;
    }}
    .header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
      margin-bottom: 16px;
    }}
    .actions a {{
      display: inline-block;
      padding: 8px 12px;
      margin-left: 8px;
      border-radius: 8px;
      text-decoration: none;
      border: 1px solid #d1d5db;
      background: #fff;
      color: #111827;
      font-size: 14px;
    }}
    .cards {{
      display: grid;
      grid-template-columns: repeat(5, minmax(120px, 1fr));
      gap: 12px;
      margin-bottom: 18px;
    }}
    .card {{
      background: #fff;
      border: 1px solid #e5e7eb;
      border-radius: 12px;
      padding: 12px 14px;
    }}
    .card .label {{
      color: #6b7280;
      font-size: 12px;
      margin-bottom: 4px;
    }}
    .card .value {{
      font-size: 24px;
      font-weight: 600;
      line-height: 1.2;
    }}
    h1 {{ margin: 0; font-size: 24px; }}
    h2 {{ margin-top: 22px; margin-bottom: 10px; font-size: 18px; }}
    .panel {{
      background: #fff;
      border: 1px solid #e5e7eb;
      border-radius: 12px;
      padding: 12px;
      overflow: auto;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 14px;
      background: #fff;
    }}
    th, td {{
      border-bottom: 1px solid #eceff3;
      padding: 9px 10px;
      text-align: left;
      white-space: nowrap;
    }}
    th {{
      background: #f9fafb;
      color: #374151;
      position: sticky;
      top: 0;
      z-index: 1;
    }}
    tr:hover td {{ background: #fafafa; }}
    .subject {{ max-width: 320px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
    .preview {{ max-width: 420px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: #6b7280; }}
    .pill {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      max-width: 420px;
      margin: 2px 6px 2px 0;
      padding: 2px 8px;
      border: 1px solid #e5e7eb;
      border-radius: 999px;
      background: #fff;
      font-size: 12px;
      vertical-align: middle;
    }}
    .pill span {{
      max-width: 280px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      color: #4b5563;
    }}
    .pill b {{
      min-width: 20px;
      text-align: center;
      color: #111827;
    }}
    .pill.more {{ color: #2563eb; border-color: #bfdbfe; background: #eff6ff; }}
    .toolbar {{
      display: flex;
      align-items: center;
      gap: 10px;
      margin-bottom: 8px;
    }}
    .toolbar input {{
      width: 420px;
      max-width: 100%;
      padding: 8px 10px;
      border: 1px solid #d1d5db;
      border-radius: 8px;
      font-size: 14px;
    }}
    .hint {{
      color: #6b7280;
      font-size: 13px;
      margin-top: 6px;
      margin-bottom: 0;
    }}
  </style>
</head>
<body>
  <div class="header">
    <h1>邮件追踪统计</h1>
    <div class="actions">
      <a href="/export_opened">下载打开统计 CSV</a>
      <a href="/export_clicks">下载链接点击 CSV</a>
    </div>
  </div>

  <div class="cards">
    <div class="card"><div class="label">联系人总数</div><div class="value">{total_contacts}</div></div>
    <div class="card"><div class="label">有行为联系人</div><div class="value">{active_contacts}</div></div>
    <div class="card"><div class="label">追踪邮件数</div><div class="value">{total_messages}</div></div>
    <div class="card"><div class="label">总打开次数</div><div class="value">{total_opens}</div></div>
    <div class="card"><div class="label">总点击次数</div><div class="value">{total_clicks}</div></div>
  </div>

  <h2>总览（每个联系人一行）</h2>
  <div class="panel">
    <table>
      <tr><th>邮箱</th><th>联系人</th><th>公司</th><th>打开次数</th><th>最后打开</th><th>点击次数</th><th>最后点击</th></tr>
      {tb_all}
    </table>
  </div>
  <p class="hint">用于快速查看每个联系人的互动情况（打开 + 点击）。</p>

  <h2>按邮件追踪（客户 × 邮件）</h2>
  <div class="toolbar">
    <input id="searchBox" type="text" placeholder="搜索：邮箱 / 联系人 / 公司 / 邮件主题 / 内容摘要" />
  </div>
  <div class="panel">
    <table id="msgTable">
      <tr><th>邮箱</th><th>联系人</th><th>公司</th><th>序列</th><th>邮件主题</th><th>内容摘要</th><th>打开次数</th><th>点击次数</th><th>最后打开</th><th>最后点击</th><th>链接点击分布</th></tr>
      {tb_msg}
    </table>
  </div>
  <p class="hint">提示：该表按邮件维度的统计仅覆盖升级后新发送并产生行为的邮件，历史旧数据不会回填到单封邮件行。</p>
  <p class="hint">同一客户同一封邮件多次点击会累计在该邮件行，不会新增重复记录。</p>

  <h2>打开统计（明细）</h2>
  <div class="panel">
    <table>
      <tr><th>邮箱</th><th>联系人</th><th>公司</th><th>打开次数</th><th>最后打开</th></tr>
      {tb_o}
    </table>
  </div>

  <h2>链接点击（明细）</h2>
  <div class="panel">
    <table>
      <tr><th>邮箱</th><th>联系人</th><th>公司</th><th>点击次数</th><th>最后点击</th></tr>
      {tb_c}
    </table>
  </div>
  <script>
    (function() {{
      var input = document.getElementById("searchBox");
      var rows = Array.prototype.slice.call(document.querySelectorAll("#msgTable .msg-row"));
      if (!input || !rows.length) return;
      input.addEventListener("input", function() {{
        var q = (input.value || "").trim().toLowerCase();
        rows.forEach(function(row) {{
          var hay = (row.getAttribute("data-search") || "").toLowerCase();
          row.style.display = (!q || hay.indexOf(q) >= 0) ? "" : "none";
        }});
      }});
    }})();
  </script>
</body>
</html>"""
    return Response(html, mimetype="text/html; charset=utf-8")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8765"))
    print("追踪服务: http://0.0.0.0:{}/report".format(port))
    app.run(host="0.0.0.0", port=port)
