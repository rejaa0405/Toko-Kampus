"""Delapan skenario PDF melalui executable curl. ID berasal dari hasil request."""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from common import ROOT
from token_demo import issue

BASE = "http://127.0.0.1:8000"
LOG = []


def check(method, path, expected, token=None, payload=None):
    with tempfile.TemporaryDirectory() as tmp:
        headers = Path(tmp) / "headers"
        body = Path(tmp) / "body"
        cmd = [shutil.which("curl") or "curl", "--silent", "--show-error", "--max-time", "12",
               "--noproxy", "*", "-X", method, "-D", str(headers), "-o", str(body),
               "-w", "%{http_code}", BASE + path]
        if token:
            cmd += ["-H", "Authorization: Bearer " + token]
        if payload is not None:
            cmd += ["-H", "Content-Type: application/json", "--data-binary", json.dumps(payload)]
        actual = int(subprocess.check_output(cmd, text=True))
        trace = next(s.split(":", 1)[1].strip() for s in headers.read_text().splitlines()
                     if s.lower().startswith("x-trace-id:"))
        data = json.loads(body.read_bytes())
    LOG.append(dict(no=len(LOG)+1, method=method, path=path, expected=expected, actual=actual,
                    trace=trace, response=data))
    print(f"{len(LOG)}. {method:4} {path:28} harapan={expected} aktual={actual}")
    if actual != expected:
        raise AssertionError(f"Respons tidak sesuai: {data}")
    return data


if __name__ == "__main__":
    valid, expired = issue(), issue(expired=True)
    check("GET", "/produk", 200)
    p = check("POST", "/produk", 201, payload={"nama": "Buku Tulis", "harga": 12000})
    check("GET", "/produk/-1", 404)
    order = check("POST", "/pesanan", 201, valid, {"produk_id": p["id"], "jumlah": 2})
    assert order["total"] == 24000
    check("GET", "/pesanan/-1", 404, valid)
    pay = check("POST", "/pembayaran", 201, valid, {"pesanan_id": order["id"], "metode": "transfer"})
    assert pay["nominal"] == order["total"] and pay["status"] == "menunggu"
    rejected = check("PUT", f"/pembayaran/{pay['id']}/status", 401, expired, {"status": "lunas"})
    assert rejected["detail"] == "Token kedaluwarsa"
    check("GET", f"/pesanan/{order['id']}", 401)
    out = ROOT / "bukti" / "hasil-uji.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(LOG, indent=2, ensure_ascii=False), encoding="utf-8")
    print("8/8 lulus. Bukti disimpan di bukti/hasil-uji.json")
