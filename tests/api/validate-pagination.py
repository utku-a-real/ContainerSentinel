import json
import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import (
    Request, build_opener, ProxyHandler, HTTPRedirectHandler
)
from datetime import datetime
from uuid import uuid4


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


opener = build_opener(ProxyHandler({}), NoRedirect())

tokens = json.loads(
    (
        Path.home()
        / ".config/containersentinel/auth-v050/client-tokens.json"
    ).read_text()
)

URL = os.environ.get("CS_TEST_REPORTS_URL", "http://127.0.0.1:8000/api/v1/reports")
RUN = f"CS-HRD12-{uuid4().hex[:12]}"
checks = 0


def request(actor=None, query="", payload=None):
    headers = {"Accept": "application/json"}

    if actor:
        headers["Authorization"] = f"Bearer {tokens[actor]}"

    data = None
    method = "GET"

    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode()
        method = "POST"

    req = Request(
        URL + query,
        headers=headers,
        data=data,
        method=method,
    )

    try:
        with opener.open(req, timeout=10) as response:
            return response.status, json.loads(response.read())
    except HTTPError as exc:
        status = exc.code
        exc.close()
        return status, None


def verify(condition, label):
    global checks
    assert condition, f"FAIL: {label}"
    checks += 1
    print(f"PASS: {label}")


def collect_pages(actor, limit):
    collected = []

    for offset in range(0, 10001, limit):
        status, page = request(
            actor,
            f"?limit={limit}&offset={offset}",
        )

        assert status == 200
        assert len(page) <= limit

        collected.extend(page)

        if len(page) < limit:
            return collected

    raise AssertionError("Pagination boundary reached")


def ids(records):
    return [report["id"] for report in records]


# Create controlled fixtures.

owners = {}

specifications = [
    ("contributor-a", "public"),
    ("contributor-a", "internal"),
    ("contributor-a", "confidential"),
    ("contributor-b", "public"),
    ("contributor-b", "internal"),
    ("contributor-b", "confidential"),
    ("admin", "confidential"),
    ("admin", "public"),
]

for index, (actor, classification) in enumerate(specifications * 3):
    status, report = request(
        actor,
        payload={
            "title": f"{RUN}-{index}",
            "classification": classification,
            "rows": 1,
        },
    )

    verify(status == 201, f"Create fixture {index}")
    owners[actor] = report["owner"]


# Default and explicit limits.

all_reports = collect_pages("admin", 100)

verify(len(all_reports) > 20, "Sufficient test dataset")

status, default_page = request("admin")

verify(
    status == 200 and len(default_page) == 20,
    "Default limit of 20",
)

verify(
    ids(default_page) == ids(all_reports[:20]),
    "Default page ordering",
)

for limit, offset in [(1, 0), (3, 0), (3, 3), (100, 0)]:
    status, page = request(
        "admin", f"?limit={limit}&offset={offset}"
    )

    verify(
        status == 200
        and ids(page) == ids(all_reports[offset:offset + limit]),
        f"limit={limit}, offset={offset}",
    )


# Invalid parameters.

for query in [
    "?limit=0",
    "?limit=-1",
    "?limit=101",
    "?limit=abc",
    "?limit=1.5",
    "?offset=-1",
    "?offset=10001",
    "?offset=abc",
]:
    status, _ = request("admin", query)
    verify(status == 422, f"Reject {query}")

status, page = request("admin", "?limit=1&offset=10000")
verify(status == 200 and page == [], "Maximum offset")

status, _ = request(None, "?limit=3&offset=0")
verify(status == 401, "Anonymous paginated request rejected")


# Ordering and authorization across multiple pages.

for actor in ("admin", "contributor-a", "contributor-b", "viewer"):
    records = collect_pages(actor, 3)

    verify(
        len(ids(records)) == len(set(ids(records))),
        f"{actor}: no duplicate records across pages",
    )

    if actor == "admin":
        expected = all_reports

    elif actor == "viewer":
        expected = [
            report for report in all_reports
            if report["classification"] == "public"
        ]

    else:
        expected = [
            report for report in all_reports
            if report["classification"] in ("public", "internal")
            or (
                report["classification"] == "confidential"
                and report["owner"] == owners[actor]
            )
        ]

    verify(
        ids(records) == ids(expected),
        f"{actor}: complete authorized pagination",
    )

    ordered = sorted(
        records,
        key=lambda report: (
            datetime.fromisoformat(report["created_at"]),
            report["id"],
        ),
        reverse=True,
    )

    verify(
        ids(records) == ids(ordered),
        f"{actor}: correct record ordering",
    )


print(f"\nSUCCESS: {checks} pagination checks passed")
