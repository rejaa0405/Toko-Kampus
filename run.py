"""Mulai empat proses. Ctrl+C menghentikan semuanya."""
import os
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path
from common import ROOT, STATE


def secret():
    path = STATE / "jwt.key"
    if not path.exists():
        with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as handle:
            handle.write(secrets.token_hex(32))
    return path.read_text().strip()


if __name__ == "__main__":
    procs = []
    env = dict(os.environ, TOKO_SECRET=secret(), TOKO_INTERNAL=secrets.token_hex(32))
    configs = [("services:catalog", 8101), ("services:orders", 8102),
               ("services:payments", 8103), ("gateway:gateway", 8000)]
    try:
        for _, port in configs:
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", port))
        for app, port in configs:
            p = subprocess.Popen([sys.executable, "-m", "uvicorn", app, "--host", "127.0.0.1",
                                  "--port", str(port), "--log-level", "warning"], env=env, cwd=ROOT)
            procs.append(p)
        for _ in range(150):
            if any(p.poll() is not None for p in procs):
                raise SystemExit("Ada service yang gagal menyala.")
            try:
                for _, port in configs:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                        pass
                break
            except OSError:
                time.sleep(0.1)
        else:
            raise SystemExit("Batas waktu startup terlampaui.")
        print("Siap. Dasbor: http://127.0.0.1:8000/dashboard", flush=True)
        while all(p.poll() is None for p in procs):
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            p.wait()
