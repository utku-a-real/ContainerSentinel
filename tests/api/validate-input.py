import json
import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import (
    Request,
    build_opener,
    ProxyHandler,
    HTTPRedirectHandler,
)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


opener = build_opener(ProxyHandler({}), NoRedirect())

token = json.loads(
    (
        Path.home()
        / ".config/containersentinel/auth-v050/client-tokens.json"
    ).read_text()
)["contributor-a"]

url = os.environ.get("CS_TEST_REPORTS_URL", "http://127.0.0.1:8000/api/v1/reports")

base = {
    "title": "HRD11 validation",
    "classification": "public",
    "rows": 1,
}

cases = [
    ("Minimum boundary", base | {"title": "X", "rows": 0}, 201),
    ("Maximum boundary", base | {
        "title": "界" * 200, "rows": 2147483647
    }, 201),
    ("Empty title", base | {"title": ""}, 422),
    ("Blank title", base | {"title": " \t\n"}, 422),
    ("Oversized title", base | {"title": "X" * 201}, 422),
    ("Null character", base | {"title": "Test\x00Title"}, 422),
    ("Null title", base | {"title": None}, 422),
    ("Numeric title", base | {"title": 123}, 422),
    ("Invalid classification", base | {"classification": "unknown"}, 422),
    ("Negative rows", base | {"rows": -1}, 422),
    ("Integer overflow", base | {"rows": 2147483648}, 422),
    ("Boolean rows", base | {"rows": True}, 422),
    ("String rows", base | {"rows": "100"}, 422),
    ("Float rows", base | {"rows": 1.0}, 422),
    ("Missing rows", {
        "title": "Missing rows", "classification": "public"
    }, 422),
    ("Unexpected owner", base | {"owner": "forged"}, 422),
]

for name, payload, expected in cases:
    req = Request(
        url,
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with opener.open(req, timeout=10) as response:
            status = response.status
            body = json.loads(response.read())

    except HTTPError as exc:
        status = exc.code
        body = None
        exc.close()

    assert status == expected, (
        f"FAIL: {name} | expected={expected} actual={status}"
    )

    if expected == 201:
        for field in ("title", "rows", "classification"):
            assert body[field] == payload[field]

    print(f"PASS: {name} | HTTP {status}")

print(f"SUCCESS: {len(cases)} API input checks passed")
