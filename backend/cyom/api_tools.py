import json
import logging
import time
from uuid import UUID, uuid4

from fastapi import HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as HTTPError

log = logging.getLogger("uvicorn.error")


def setup(app):
    @app.middleware("http")
    async def trace(request: Request, call_next):
        start = time.monotonic()
        request.state.trace = str(uuid4())
        r = await call_next(request)
        r.headers["X-Request-ID"] = request.state.trace
        r.headers["Cache-Control"] = "no-store"
        route = getattr(request.scope.get("route"), "path", "unknown")
        log.info(
            json.dumps(
                dict(
                    request_id=request.state.trace,
                    method=request.method,
                    route=route,
                    status=r.status_code,
                    elapsed_ms=round(1000 * (time.monotonic() - start), 1),
                )
            )
        )
        return r

    @app.exception_handler(HTTPError)
    async def error(request, exc):
        return problem(request, exc.status_code, exc.detail)


def problem(request, status, detail):
    return JSONResponse(
        {"detail": detail, "status": status, "request_id": request.state.trace}, status_code=status
    )


def pagination(
    response: Response,
    offset: int = Query(0, ge=0, le=1000000),
    limit: int | None = Query(None, ge=1, le=200),
):
    def page(rows):
        response.headers["X-Total-Count"] = str(len(rows))
        return rows[offset : offset + limit if limit else None]

    return page


def replay(db, request, table, field, owner, name):
    value = request.headers.get("Idempotency-Key")
    if not value:
        return None, None
    try:
        token = UUID(value)
    except ValueError:
        raise HTTPException(400, "Use a UUID for Idempotency-Key.") from None
    db.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (str(token),))
    from psycopg import sql

    statement = sql.SQL("SELECT id,name FROM {} WHERE {}=%s AND creation_key=%s").format(
        sql.Identifier(table), sql.Identifier(field)
    )
    row = db.execute(statement, (owner, token)).fetchone()
    if row and row["name"] != name:
        raise HTTPException(409, "Request key already used for different data.")
    return token, row
