from uuid import uuid4

import psycopg
from psycopg import sql

from fastapi import FastAPI, HTTPException, Request, Query
from fastapi.responses import JSONResponse

from auth import CurrentPrincipal, require_write, report_scope
from database import get_connection
from events import log_event
from models import ReportCreate


app = FastAPI(
    title="ContainerSentinel Reporting Service",
    version="1.0.0",
)


@app.exception_handler(psycopg.Error)
async def database_error(request: Request, exc: psycopg.Error):
    log_event(
        "database_error",
        error_type=type(exc).__name__,
    )

    return JSONResponse(
        status_code=503,
        content={"detail": "Database unavailable"},
    )


@app.get("/health")
def health():
    return {
        "service": "containersentinel",
        "status": "healthy",
        "version": "1.0.0",
    }


@app.get("/ready")
def ready():
    with get_connection() as conn:
        conn.execute(
            "SELECT 1 FROM reporting.reports LIMIT 1"
        )

    return {"status": "ready", "database": "connected"}

@app.post("/api/v1/reports", status_code=201)
def create_report(
    report: ReportCreate,
    principal: CurrentPrincipal,
):
    require_write(principal)

    report_id = f"RPT-{uuid4().hex}"

    with get_connection() as conn:
        result = conn.execute(
            """
            INSERT INTO reporting.reports
                (id, title, owner, classification, rows)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING *
            """,
            (
                report_id,
                report.title,
                principal.id,
                report.classification,
                report.rows,
            ),
        ).fetchone()

    log_event(
        "report_created",
        report_id=report_id,
        principal_id=principal.id,
        role=principal.role,
    )

    return result

@app.get("/api/v1/reports")
def list_reports(
    principal: CurrentPrincipal,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=10000),
):
    scope, params = report_scope(principal)

    with get_connection() as conn:
        reports = conn.execute(
            sql.SQL("""
                SELECT * FROM reporting.reports
                WHERE {}
                ORDER BY created_at DESC, id DESC
                LIMIT %s OFFSET %s
            """).format(scope),
            (*params, limit, offset),
        ).fetchall()

    log_event(
        "reports_listed",
        principal_id=principal.id,
        role=principal.role,
        result_count=len(reports),
        limit=limit,
        offset=offset,
    )

    return reports

@app.get("/api/v1/reports/{report_id}")
def get_report(
    report_id: str,
    principal: CurrentPrincipal,
):
    scope, params = report_scope(principal)

    with get_connection() as conn:
        report = conn.execute(
            sql.SQL("""
                SELECT * FROM reporting.reports
                WHERE id = %s AND ({})
            """).format(scope),
            (report_id, *params),
        ).fetchone()

    if report is None:
        log_event(
            "report_unavailable",
            principal_id=principal.id,
            role=principal.role,
        )

        raise HTTPException(
            status_code=404,
            detail="Report not found",
        )

    log_event(
        "report_retrieved",
        report_id=report_id,
        principal_id=principal.id,
        role=principal.role,
    )

    return report
