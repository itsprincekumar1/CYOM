import asyncio
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from psycopg.rows import dict_row
from redis import Redis, RedisError

from . import accounts, catalog, federation, portrait, practice, privacy, student
from .accounts import router
from .api_tools import problem, setup
from .config import DATABASE_URL, REDIS_URL
from .documents import router as documents_router
from .mail import router as mail_router
from .projects import router as projects_router


def sweep():
    with psycopg.connect(accounts.DATABASE_URL, row_factory=dict_row, connect_timeout=3) as db:
        practice.expire(db)
        student.expire(db)
        for table in ["sessions", "auth_limits", "email_actions"]:
            from psycopg import sql

            db.execute(sql.SQL("DELETE FROM {} WHERE expires_at<=now()").format(sql.Identifier(table)))


@asynccontextmanager
async def lifespan(app):
    async def runner():
        while True:
            try:
                await asyncio.to_thread(sweep)
            except Exception:
                import logging

                logging.getLogger("uvicorn.error").warning("Scheduled cleanup or expiry unavailable")
            await asyncio.sleep(5)

    task = asyncio.create_task(runner())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


app = FastAPI(title="CYOM", version="0.2.0", lifespan=lifespan)
federation.setup(app)
app.include_router(student.router)
app.include_router(portrait.router)
app.include_router(catalog.router)
app.include_router(privacy.router)
app.include_router(practice.router)
setup(app)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready():
    try:
        with psycopg.connect(DATABASE_URL, connect_timeout=2) as db:
            db.execute("SELECT 1")
        with Redis.from_url(REDIS_URL, socket_connect_timeout=2, socket_timeout=2) as cache:
            cache.ping()
    except (psycopg.Error, RedisError):
        raise HTTPException(503, "Storage unavailable") from None
    return {"status": "ready"}


app.include_router(mail_router)
app.include_router(router)
app.include_router(projects_router)
app.include_router(documents_router)


@app.exception_handler(RequestValidationError)
async def invalid_input(request, exc):
    return problem(request, 422, "Check your input and try again.")


@app.exception_handler(psycopg.errors.UniqueViolation)
async def duplicate(request, exc):
    return problem(request, 409, "Workspace name already in use.")


@app.exception_handler(psycopg.OperationalError)
async def unavailable(request, exc):
    return problem(request, 503, "Database unavailable.")
