from fastapi import HTTPException, Request, Response
from html import escape
from string import Template
from fastapi.responses import HTMLResponse
from common import ROOT, URLS, app_for, db, forward

gateway = app_for("gateway")


@gateway.get("/dashboard", response_class=HTMLResponse)
def dashboard(trace: str = ""):
    data = metrics()
    traces = data["traces"]
    if not any(t["trace"] == trace for t in traces):
        trace = traces[0]["trace"] if traces else ""
    spans = trace_detail(trace)
    names = {s["span"]: s["svc"] for s in spans}
    labels = {"total": "Total request", "sukses": "Sukses · 2xx", "ditolak": "Kesalahan klien · 4xx",
              "galat": "Kesalahan server · 5xx", "rerata_ms": "Latensi rata-rata · ms"}
    cards = "".join(f'<td>{label}<strong>{data["metrik"][key]}</strong></td>' for key, label in labels.items())
    options = []
    for t in traces:
        selected = " selected" if t["trace"] == trace else ""
        label = f'{t["method"]} {t["path"]} · {t["status"]} · {t["trace"][:8]}'
        options.append(f'<option value="{escape(t["trace"])}"{selected}>{escape(label)}</option>')
    rows = []
    for s in spans:
        values = [s["svc"], names.get(s["parent"], "klien"), s["method"] + " " + s["path"],
                  str(s["status"]), f'{s["ms"]:.1f} ms']
        rows.append("<tr>" + "".join("<td>" + escape(v) + "</td>" for v in values) + "</tr>")
    template = Template((ROOT / "dashboard.html").read_text(encoding="utf-8"))
    return template.substitute(cards=cards, options="".join(options), rows="".join(rows),
                               trace=escape(trace) or "Belum ada request")


@gateway.get("/telemetri")
def metrics():
    with db("telemetri") as conn:
        spans = conn.execute("""SELECT count(*) AS total, count(CASE WHEN status BETWEEN 200 AND 299 THEN 1 END) AS sukses,
            count(CASE WHEN status BETWEEN 400 AND 499 THEN 1 END) AS ditolak,
            count(CASE WHEN status >= 500 THEN 1 END) AS galat, round(coalesce(avg(ms),0),1) AS rerata_ms
            FROM spans WHERE svc='gateway'""").fetchone()
        traces = conn.execute("SELECT * FROM spans WHERE svc='gateway' ORDER BY start DESC LIMIT 30").fetchall()
        return {"metrik": dict(spans), "traces": [dict(t) for t in traces]}


@gateway.get("/telemetri/{trace}")
def trace_detail(trace: str):
    with db("telemetri") as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM spans WHERE trace=? ORDER BY start", (trace,))]


@gateway.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy(path: str, request: Request):
    service = path.split("/", 1)[0]
    if service not in URLS:
        raise HTTPException(404, "Rute tidak ditemukan")
    res = await forward(request, service, request.method, request.url.path, await request.body())
    headers = {k: v for k, v in res.headers.items() if k in ("content-type", "www-authenticate", "allow")}
    return Response(content=res.content, status_code=res.status_code, headers=headers)
