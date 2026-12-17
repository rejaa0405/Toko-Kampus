import os
import sqlite3
import secrets
import time
import uuid
from contextlib import closing, contextmanager
from pathlib import Path

import httpx
import jwt
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse

ROOT = Path(__file__).resolve().parent
STATE = Path(os.environ.get("TOKO_DATA", ROOT / ".runtime"))
STATE.mkdir(parents=True, exist_ok=True)
URLS = {"produk": "http://127.0.0.1:8101", "pesanan": "http://127.0.0.1:8102",
        "pembayaran": "http://127.0.0.1:8103"}


@contextmanager
def db(name):
    with closing(sqlite3.connect(STATE / (name + ".sqlite"), timeout=10)) as conn:
        conn.row_factory = sqlite3.Row
        with conn:
            yield conn


def one(conn, statement, args):
    row = conn.execute(statement, args).fetchone()
    if row is None:
        raise HTTPException(404, "Data tidak ditemukan")
    return dict(row)


def token_user(authorization: str = Header(default="")):
    scheme, _, token = authorization.partition(" ")
    headers = {"WWW-Authenticate": "Bearer"}
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "Token diperlukan", headers=headers)
    try:
        claims = jwt.decode(token, os.environ["TOKO_SECRET"], algorithms=["HS256"],
                            issuer="toko-kampus", audience="api-kampus",
                            options={"require": ["exp", "sub", "iss", "aud"]})
        return claims["sub"]
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Token kedaluwarsa", headers=headers)
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Token tidak valid", headers=headers)


def app_for(name):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    with db("telemetri") as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS spans
            (trace TEXT, span TEXT PRIMARY KEY, parent TEXT, svc TEXT, method TEXT,
             path TEXT, start REAL, ms REAL, status INTEGER)""")

    @app.middleware("http")
    async def observe(req: Request, call_next):
        if req.url.path.split("/")[1] not in URLS:
            return await call_next(req)
        gateway = name == "gateway"
        if not gateway and not secrets.compare_digest(req.headers.get("x-internal-key", ""), os.environ["TOKO_INTERNAL"]):
            return JSONResponse({"detail": "Gunakan API Gateway"}, status_code=403)
        trace = (None if gateway else req.headers.get("x-trace-id")) or uuid.uuid4().hex
        parent = "" if gateway else req.headers.get("x-parent-span", "")
        span = uuid.uuid4().hex[:16]
        req.state.link = {"x-trace-id": trace, "x-parent-span": span}
        start, tick, status = time.time(), time.perf_counter(), 500
        try:
            res = await call_next(req)
            status = res.status_code
            res.headers["X-Trace-ID"] = trace
            return res
        finally:
            ms = (time.perf_counter() - tick) * 1000
            with db("telemetri") as conn:
                conn.execute("INSERT INTO spans VALUES(?,?,?,?,?,?,?,?,?)",
                             (trace, span, parent, name, req.method, req.url.path, start, ms, status))
    return app


async def forward(req, target, method, path, body=None):
    headers = dict(req.state.link)
    headers["x-internal-key"] = os.environ["TOKO_INTERNAL"]
    if "authorization" in req.headers:
        headers["authorization"] = req.headers["authorization"]
    if "content-type" in req.headers:
        headers["content-type"] = req.headers["content-type"]
    try:
        async with httpx.AsyncClient(timeout=5, trust_env=False) as client:
            return await client.request(method, URLS[target] + path, headers=headers, content=body)
    except httpx.RequestError:
        raise HTTPException(502, "Service tujuan tidak dapat dihubungi")


async def lookup(req, target, key):
    res = await forward(req, target, "GET", f"/{target}/{key}")
    if res.status_code == 404:
        raise HTTPException(404, f"Referensi {target} tidak ditemukan")
    if res.status_code != 200:
        raise HTTPException(502, f"Gagal membaca service {target}")
    return res.json()
