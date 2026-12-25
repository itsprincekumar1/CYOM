import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from redis import Redis, RedisError

from .documents import router as documents_router
from .projects import router as projects_router
from .accounts import router
from .config import DATABASE_URL, REDIS_URL

app = FastAPI(title="CYOM", version="0.1.0")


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


app.include_router(router)
app.include_router(projects_router)
app.include_router(documents_router)


@app.exception_handler(RequestValidationError)
async def invalid_input(request, exc):
    return JSONResponse({"detail": "Check your input and try again."}, status_code=422)


@app.exception_handler(psycopg.errors.UniqueViolation)
async def duplicate(request, exc):
    return JSONResponse({"detail": "Workspace name already in use."}, status_code=409)


@app.exception_handler(psycopg.OperationalError)
async def unavailable(request, exc):
    return JSONResponse({"detail": "Database unavailable."}, status_code=503)
