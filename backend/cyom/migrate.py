from pathlib import Path

import psycopg

from .config import DATABASE_URL


def migrate():
    scripts = sorted(Path(__file__).parent.glob("[0-9][0-9][0-9]_*.sql"))
    with psycopg.connect(DATABASE_URL) as db:
        db.execute("SELECT pg_advisory_xact_lock(7492311)")
        db.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
            script text PRIMARY KEY, applied_at timestamptz DEFAULT now())""")
        applied = [r[0] for r in db.execute("SELECT script FROM schema_migrations ORDER BY script")]
        if applied != [script.name for script in scripts[: len(applied)]]:
            raise RuntimeError("Unexpected migration history")
        for script in scripts[len(applied) :]:
            db.execute(script.read_text(encoding="utf-8"))
            db.execute("INSERT INTO schema_migrations(script) VALUES (%s)", (script.name,))


if __name__ == "__main__":
    migrate()
