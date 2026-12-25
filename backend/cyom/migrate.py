from pathlib import Path

import psycopg

from .config import DATABASE_URL


def migrate():
    with psycopg.connect(DATABASE_URL) as db:
        db.execute(Path(__file__).with_name("001_accounts.sql").read_text())


if __name__ == "__main__":
    migrate()
