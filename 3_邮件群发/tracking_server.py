"""
3_邮件群发 — 打开追踪
用法: python tracking_server.py  →  http://localhost:8765/report
"""
import os
import json
from pathlib import Path
from datetime import datetime

from config import TRACKING_STORE
_STORE = os.environ.get("TRACKING_STORE", TRACKING_STORE)
GIF_1X1 = b"GIF89a\x01\x00\x01\x00\x80\x00\x00\xff\xff\xff\x00\x00\x00!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"

try:
    from flask import Flask, Response, redirect
except ImportError:
    print("pip install flask")
    raise

app = Flask(__name__)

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
    """链接点击：记录后重定向到目标 URL"""
    d = _load()
    clicks = d.get("clicks", {})
    link_clicks = d.get("link_clicks", {})
    if cid in clicks:
        rec = clicks[cid]
        email = rec.get("email", "")
        dest = rec.get("dest_url", "")
        if email:
            link_clicks.setdefault(email, {"count": 0, "last_at": None})
            link_clicks[email]["count"] += 1
            link_clicks[email]["last_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
            _save(d)
        if dest and dest.startswith(("http://", "https://")):
            return redirect(dest, code=302)
    # 无效 cid 或无 dest：跳到官网
    return redirect("https://unibeautycosmetics.com/", code=302)

def _info_by_email(d):
    info = {}
    for r in d.get("ids", {}).values():
        e = r.get("email")
        if e and e not in info:
            info[e] = {"contact_name": r.get("contact_name", ""), "company_name": r.get("company_name", "")}
    for r in d.get("clicks", {}).values():
        e = r.get("email")
        if e and e not in info:
            info[e] = {"contact_name": r.get("contact_name", ""), "company_name": r.get("company_name", "")}
    return info

def _rows():
    d = _load()
    opens = d.get("opens", {})
    info = _info_by_email(d)
    rows = []
    for e, o in opens.items():
        c = info.get(e, {})
        rows.append({"email": e, "contact_name": c.get("contact_name", ""), "company_name": c.get("company_name", ""), "open_count": o.get("count", 0), "last_at": o.get("last_at") or ""})
    return sorted(rows, key=lambda r: (-r["open_count"], r["last_at"]))

def _rows_clicks():
    d = _load()
    link_clicks = d.get("link_clicks", {})
    info = _info_by_email(d)
    rows = []
    for e, lc in link_clicks.items():
        c = info.get(e, {})
        rows.append({"email": e, "contact_name": c.get("contact_name", ""), "company_name": c.get("company_name", ""), "click_count": lc.get("count", 0), "last_at": lc.get("last_at") or ""})
    return sorted(rows, key=lambda r: (-r["click_count"], r["last_at"]))

@app.route("/export_opened")
def export_opened():
    import io
    import csv as csv_mod
    rows = _rows()
    buf = io.StringIO()
    w = csv_mod.writer(buf)
    w.writerow(["email", "contact_name", "company_name", "open_count", "last_opened_at"])
    for r in rows:
        w.writerow([r["email"], r["contact_name"], r["company_name"], r["open_count"], r["last_at"]])
    return Response(buf.getvalue().encode("utf-8-sig"), mimetype="text/csv; charset=utf-8", headers={"Content-Disposition": "attachment; filename=opened.csv"})


@app.route("/export_clicks")
def export_clicks():
    import io
    import csv as csv_mod
    rows = _rows_clicks()
    buf = io.StringIO()
    w = csv_mod.writer(buf)
    w.writerow(["email", "contact_name", "company_name", "click_count", "last_clicked_at"])
    for r in rows:
        w.writerow([r["email"], r["contact_name"], r["company_name"], r["click_count"], r["last_at"]])
    return Response(buf.getvalue().encode("utf-8-sig"), mimetype="text/csv; charset=utf-8", headers={"Content-Disposition": "attachment; filename=link_clicks.csv"})

def _esc(s):
    return "" if s is None else str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

@app.route("/report")
@app.route("/")
def report():
    rows_open = _rows()
    rows_click = _rows_clicks()
    tb_open = "\n".join(
        "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
            _esc(r["email"]), _esc(r["contact_name"]), _esc(r["company_name"]),
            r["open_count"], _esc(r["last_at"])
        ) for r in rows_open
    )
    if not tb_open:
        tb_open = "<tr><td colspan='5'>暂无打开记录</td></tr>"
    tb_click = "\n".join(
        "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
            _esc(r["email"]), _esc(r["contact_name"]), _esc(r["company_name"]),
            r["click_count"], _esc(r["last_at"])
        ) for r in rows_click
    )
    if not tb_click:
        tb_click = "<tr><td colspan='5'>暂无链接点击记录</td></tr>"
    html = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>邮件追踪统计</title></head><body>
<h1>邮件追踪统计</h1>
<p><a href="/export_opened">下载打开统计CSV</a> &nbsp; <a href="/export_clicks">下载链接点击CSV</a></p>
<h2>打开统计（像素）</h2>
<table border="1"><tr><th>邮箱</th><th>联系人</th><th>公司</th><th>打开次数</th><th>最后打开</th></tr>""" + tb_open + """</table>
<h2>链接点击统计</h2>
<table border="1"><tr><th>邮箱</th><th>联系人</th><th>公司</th><th>点击次数</th><th>最后点击</th></tr>""" + tb_click + """</table>
</body></html>"""
    return Response(html, mimetype="text/html; charset=utf-8")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8765"))
    print("打开统计: http://localhost:{}/report".format(port))
    app.run(host="0.0.0.0", port=port)
