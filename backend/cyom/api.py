import psycopg
from fastapi import FastAPI, HTTPException
from redis import Redis, RedisError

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
