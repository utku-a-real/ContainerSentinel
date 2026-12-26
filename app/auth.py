import hashlib
import hmac
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from psycopg import sql

from events import log_event


REGISTRY_PATH = Path("/app/identities.json")
VALID_ROLES = {"admin", "contributor", "viewer"}
bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Principal:
    id: str
    name: str
    role: str


def load_registry():
    entries = []
    seen_ids = set()
    seen_names = set()
    seen_hashes = set()

    try:
        registry = json.loads(REGISTRY_PATH.read_text())

        if registry["version"] != 1:
            raise ValueError("Invalid version")

        for record in registry["identities"]:
            principal = Principal(
                id=record["id"],
                name=record["name"],
                role=record["role"],
            )
            digest = record["token_sha256"]

            if not re.fullmatch(r"principal:[a-f0-9]{32}", principal.id):
                raise ValueError("Invalid principal ID")

            if not re.fullmatch(r"[a-z][a-z0-9-]{0,63}", principal.name):
                raise ValueError("Invalid principal name")

            if principal.role not in VALID_ROLES:
                raise ValueError("Invalid role")

            if not re.fullmatch(r"[a-f0-9]{64}", digest):
                raise ValueError("Invalid token digest")

            if (
                principal.id in seen_ids
                or principal.name in seen_names
                or digest in seen_hashes
            ):
                raise ValueError("Duplicate identity")

            seen_ids.add(principal.id)
            seen_names.add(principal.name)
            seen_hashes.add(digest)
            entries.append((principal, digest))

        if not entries:
            raise ValueError("Empty registry")

    except (OSError, ValueError, KeyError, TypeError):
        raise RuntimeError("Invalid authentication registry") from None

    return tuple(entries)


IDENTITIES = load_registry()


def authenticate(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer),
    ],
) -> Principal:

    if credentials is not None:
        token = credentials.credentials

        if re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
            digest = hashlib.sha256(token.encode()).hexdigest()

            for principal, expected in IDENTITIES:
                if hmac.compare_digest(digest, expected):
                    log_event(
                        "authentication_success",
                        principal_id=principal.id,
                        role=principal.role,
                    )
                    return principal

    log_event("authentication_failed")

    raise HTTPException(
        status_code=401,
        detail="Invalid or missing credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


CurrentPrincipal = Annotated[Principal, Depends(authenticate)]


def require_write(principal: Principal):
    if principal.role not in {"admin", "contributor"}:
        log_event(
            "authorization_denied",
            principal_id=principal.id,
            role=principal.role,
            operation="create_report",
        )

        raise HTTPException(
            status_code=403,
            detail="Insufficient permissions",
        )


def report_scope(principal: Principal):
    if principal.role == "admin":
        return sql.SQL("TRUE"), ()

    if principal.role == "contributor":
        return sql.SQL("""
            (
                classification IN ('public', 'internal')
                OR (
                    classification = 'confidential'
                    AND owner = %s
                )
            )
        """), (principal.id,)

    if principal.role == "viewer":
        return sql.SQL("classification = 'public'"), ()

    return sql.SQL("FALSE"), ()
