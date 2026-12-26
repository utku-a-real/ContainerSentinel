import json
import os
import re
import secrets
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import (
    Request,
    build_opener,
    ProxyHandler,
    HTTPRedirectHandler,
)
from uuid import uuid4


BASE = os.environ.get("CS_TEST_REPORTS_URL", "http://127.0.0.1:8000/api/v1/reports")

TOKENS = json.loads(
    (
        Path.home()
        / ".config/containersentinel/auth-v050/client-tokens.json"
    ).read_text()
)

RUN = f"CS-HRD03-{uuid4().hex[:12]}"
checks = 0


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


opener = build_opener(ProxyHandler({}), NoRedirect())


def request(method, path="", actor=None, payload=None, token=None):
    headers = {"Accept": "application/json"}

    if actor is not None:
        token = TOKENS[actor]

    if token is not None:
        headers["Authorization"] = f"Bearer {token}"

    data = None

    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode()

    req = Request(
        BASE + path,
        data=data,
        headers=headers,
        method=method,
    )

    try:
        with opener.open(req, timeout=10) as response:
            status = response.status
            raw = response.read()
            headers = response.headers

    except HTTPError as exc:
        status = exc.code
        raw = exc.read()
        headers = exc.headers
        exc.close()

    try:
        body = json.loads(raw)
    except (ValueError, UnicodeError):
        body = None

    return status, body, headers


def verify(condition, label):
    global checks

    if not condition:
        raise AssertionError(f"FAIL: {label}")

    checks += 1
    print(f"PASS: {label}")


def expect(label, expected, response):
    status, body, headers = response

    verify(
        status == expected,
        f"{label} | expected={expected} actual={status}",
    )

    return body, headers


def payload(name, classification="public"):
    return {
        "title": f"{RUN}-{name}",
        "classification": classification,
        "rows": 1,
    }


print(f"Test run: {RUN}")

# Authentication tests

_, headers = expect(
    "Anonymous report listing",
    401,
    request("GET"),
)

verify(
    headers.get("WWW-Authenticate") == "Bearer",
    "Authentication challenge present",
)

expect(
    "Invalid bearer token",
    401,
    request("GET", token=secrets.token_urlsafe(32)),
)

expect(
    "Anonymous report creation",
    401,
    request("POST", payload=payload("anonymous")),
)

# Vertical privilege testing

for classification in ("public", "internal", "confidential"):
    expect(
        f"Viewer cannot create {classification} report",
        403,
        request(
            "POST",
            actor="viewer",
            payload=payload("viewer-denied", classification),
        ),
    )

# Create synthetic report fixtures

fixtures = {}

specifications = {
    "public": ("contributor-a", "public"),
    "internal": ("contributor-a", "internal"),
    "confidential-a": ("contributor-a", "confidential"),
    "confidential-b": ("contributor-b", "confidential"),
    "confidential-admin": ("admin", "confidential"),
}

owners = {}

for name, (actor, classification) in specifications.items():
    report, _ = expect(
        f"{actor} creates {name}",
        201,
        request(
            "POST",
            actor=actor,
            payload=payload(name, classification),
        ),
    )

    fixtures[name] = report

    verify(
        bool(re.fullmatch(r"principal:[a-f0-9]{32}", report["owner"])),
        f"{name}: server-generated owner",
    )

    if actor in owners:
        verify(
            owners[actor] == report["owner"],
            f"{actor}: consistent principal identity",
        )

    owners[actor] = report["owner"]

    print(f"Fixture: {name} -> {report['id']}")

verify(
    len(set(owners.values())) == 3,
    "Distinct authenticated principal identities",
)

# Ownership spoofing

spoof = payload("spoofed-owner")
spoof["owner"] = owners["contributor-b"]

expect(
    "Reject client-supplied ownership",
    422,
    request("POST", actor="contributor-a", payload=spoof),
)

# Expected visibility policy

visibility = {
    "admin": set(fixtures),
    "contributor-a": {
        "public", "internal", "confidential-a",
    },
    "contributor-b": {
        "public", "internal", "confidential-b",
    },
    "viewer": {"public"},
}

fixture_ids = {
    name: report["id"]
    for name, report in fixtures.items()
}

# Object-level and collection-level authorization

for actor, allowed in visibility.items():
    reports, _ = expect(
        f"{actor}: list reports",
        200,
        request("GET", actor=actor),
    )

    returned_ids = {report["id"] for report in reports}
    observed = {
        name for name, report_id in fixture_ids.items()
        if report_id in returned_ids
    }

    verify(
        observed == allowed,
        f"{actor}: correct list visibility",
    )

    if actor == "admin":
        run_records = [
            report for report in reports
            if report["title"].startswith(RUN)
        ]

        verify(
            len(run_records) == len(fixtures),
            "Denied creation requests produced no extra reports",
        )

    for name, report_id in fixture_ids.items():
        expected = 200 if name in allowed else 404

        body, _ = expect(
            f"{actor}: read {name}",
            expected,
            request("GET", f"/{report_id}", actor=actor),
        )

        if expected == 200:
            verify(
                body["id"] == report_id,
                f"{actor}: correct object returned",
            )

# Unauthenticated direct-object access

expect(
    "Anonymous direct report access",
    401,
    request("GET", f"/{fixture_ids['public']}"),
)

# Nonexistent resource

expect(
    "Nonexistent report",
    404,
    request("GET", f"/RPT-{uuid4().hex}", actor="admin"),
)

print(f"\nSUCCESS: {checks} checks passed")
