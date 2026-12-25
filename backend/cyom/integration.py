"""Compose smoke test, run only with a dedicated development broker."""

import psycopg
from celery.contrib.testing.worker import start_worker

from .config import DATABASE_URL, REDIS_URL
from .worker import app, ping


def verify():
    with psycopg.connect(DATABASE_URL) as db:
        assert db.execute("SELECT '[1,2]'::vector <-> '[1,2]'::vector").fetchone()[0] == 0
    app.conf.result_backend = REDIS_URL
    with start_worker(app, perform_ping_check=False, pool="solo", concurrency=1):
        result = ping.apply_async(ignore_result=False)
        assert result.get(timeout=15, disable_sync_subtasks=False) == "pong"


if __name__ == "__main__":
    verify()
