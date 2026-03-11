"""
追踪服务 — VPS 独立部署版
========================
不依赖 config.py，仅需 Flask。用于部署到 Vultr 等云服务器。

环境变量：
  TRACKING_STORE  - 存储文件路径（默认 ./tracking_data/.tracking_store.json）
  PORT            - 端口（默认 8765）

用法：
  pip install flask
  TRACKING_STORE=/opt/tracking/.tracking_store.json python tracking_server_standalone.py
"""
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
        return {"ids": {}, "opens": {}, "clicks": {}, "link_clicks": {}}
    try:
        d = json.load(open(p, "r", encoding="utf-8"))
        d.setdefault("ids", {})
        d.setdefault("opens", {})
        d.setdefault("clicks", {})
        d.setdefault("link_clicks", {})
        return d
    except Exception:
        return {"ids": {}, "opens": {}, "clicks": {}, "link_clicks": {}}

def _save(d):
    p = Path(_STORE)
    p.parent.mkdir(parents=True, exist_ok=True)
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def _merge_for_sync(incoming, current):
    """
    /sync 合并规则：
    - ids/clicks：并集合并（允许本机把新任务补到 VPS）
    - opens/link_clicks：以 VPS 现有统计为准，避免被覆盖回滚
    """
    out = {
        "ids": {},
        "opens": {},
        "clicks": {},
        "link_clicks": {},
    }
    out["ids"] = {**current.get("ids", {}), **incoming.get("ids", {})}
    out["clicks"] = {**current.get("clicks", {}), **incoming.get("clicks", {})}
    out["opens"] = current.get("opens", {})
    out["link_clicks"] = current.get("link_clicks", {})
    return out

@app.route("/track/<tid>")
def track(tid):
    d = _load()
    ids, opens = d.get("ids", {}), d.get("opens", {})
    if tid in ids:
        e = ids[tid]["email"]
        opens.setdefault(e, {"count": 0, "last_at": None})
        opens[e]["count"] += 1
        opens[e]["last_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        _save(d)
    return Response(GIF_1X1, mimetype="image/gif", headers={"Cache-Control": "no-store"})

@app.route("/click/<cid>")
def click(cid):
    d = _load()
    clicks, link_clicks = d.get("clicks", {}), d.get("link_clicks", {})
    if cid in clicks:
        rec = clicks[cid]
        email, dest = rec.get("email", ""), rec.get("dest_url", "")
        if email:
            link_clicks.setdefault(email, {"count": 0, "last_at": None})
            link_clicks[email]["count"] += 1
            link_clicks[email]["last_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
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
    rows_o = sorted([{"email": e, **_info_by_email(d).get(e, {}), "open_count": o.get("count", 0), "last_at": o.get("last_at") or ""} for e, o in d.get("opens", {}).items()],
                    key=lambda r: (-r["open_count"], r["last_at"]))
    rows_c = sorted([{"email": e, **_info_by_email(d).get(e, {}), "click_count": lc.get("count", 0), "last_at": lc.get("last_at") or ""} for e, lc in d.get("link_clicks", {}).items()],
                    key=lambda r: (-r["click_count"], r["last_at"]))
    tb_o = "\n".join("<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(_esc(r["email"]), _esc(r.get("contact_name","")), _esc(r.get("company_name","")), r["open_count"], _esc(r["last_at"])) for r in rows_o) or "<tr><td colspan='5'>暂无打开记录</td></tr>"
    tb_c = "\n".join("<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(_esc(r["email"]), _esc(r.get("contact_name","")), _esc(r.get("company_name","")), r["click_count"], _esc(r["last_at"])) for r in rows_c) or "<tr><td colspan='5'>暂无链接点击记录</td></tr>"
    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>邮件追踪</title></head><body>
<h1>邮件追踪统计</h1>
<p><a href="/export_opened">下载打开统计CSV</a> &nbsp; <a href="/export_clicks">下载链接点击CSV</a></p>
<h2>打开统计</h2><table border="1"><tr><th>邮箱</th><th>联系人</th><th>公司</th><th>打开次数</th><th>最后打开</th></tr>{tb_o}</table>
<h2>链接点击</h2><table border="1"><tr><th>邮箱</th><th>联系人</th><th>公司</th><th>点击次数</th><th>最后点击</th></tr>{tb_c}</table>
</body></html>"""
    return Response(html, mimetype="text/html; charset=utf-8")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8765"))
    print("追踪服务: http://0.0.0.0:{}/report".format(port))
    app.run(host="0.0.0.0", port=port)
