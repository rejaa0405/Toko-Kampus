import sys
import time
import jwt
from common import STATE


def issue(expired=False):
    now = int(time.time())
    claims = {"sub": "mahasiswa-demo", "iss": "toko-kampus", "aud": "api-kampus",
              "iat": now - 3600 if expired else now, "exp": now - 60 if expired else now + 1800}
    return jwt.encode(claims, (STATE / "jwt.key").read_text().strip(), algorithm="HS256")


if __name__ == "__main__":
    print(issue("--expired" in sys.argv))
