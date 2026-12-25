"""Run with python -m cyom.processor after migrating the database."""
import json
import logging
import subprocess
import sys
import time

import psycopg
from psycopg.rows import dict_row

from . import accounts
from .storage import cipher

LOG = logging.getLogger(__name__)


def connect():
    return psycopg.connect(accounts.DATABASE_URL, row_factory=dict_row)


def claim():
    with connect() as db:
        db.execute("""UPDATE documents SET status='failed', lease=NULL, due_at=NULL
                      WHERE due_at <= now() AND attempts >= 3""")
        return db.execute("""
            UPDATE documents SET attempts=attempts+1, lease=gen_random_uuid(),
                due_at=now()+interval '12 minutes',
                status=CASE WHEN scanned_at IS NULL THEN 'scanning' ELSE 'extracting' END
            WHERE id=(SELECT id FROM documents WHERE due_at <= now()
                      ORDER BY due_at FOR UPDATE SKIP LOCKED LIMIT 1)
            RETURNING id,lease,filename,ciphertext,scanned_at
        """).fetchone()


def invoke(module, data, suffix):
    return subprocess.run([sys.executable, "-m", "cyom." + module, suffix],
                          input=data, capture_output=True, timeout=600 if module == 'extract' else 65)


def scan(data, suffix):
    result = invoke("scan", data, suffix)
    if result.returncode not in (0, 1):
        raise RuntimeError("Scanner unavailable")
    return result.returncode == 0


def process(job):
    key = cipher()
    doc = job["id"]
    match = (doc, job["lease"])
    raw = key.decrypt(bytes(job["ciphertext"]))
    if raw[:16] != doc.bytes:
        raise ValueError("Document mismatch")
    data = raw[16:]
    suffix = job["filename"].rsplit(".", 1)[-1].lower()
    if not job["scanned_at"]:
        clean = scan(data, suffix)
        with connect() as db:
            if not clean:
                db.execute("""UPDATE documents SET status='quarantined',due_at=NULL,lease=NULL
                              WHERE id=%s AND lease=%s""", match)
                return
            if not db.execute("""UPDATE documents SET scanned_at=now(),status='extracting'
                                 WHERE id=%s AND lease=%s""", match).rowcount:
                return

    result = invoke("extract", data, suffix)
    result.check_returncode()
    payload = json.loads(result.stdout)
    pages = payload["pages"]
    status = "needs_ocr" if not all(p["text"] for p in pages) else "ready"
    with connect() as db:
        if not db.execute("""UPDATE documents SET status=%s,due_at=NULL,lease=NULL
                             WHERE id=%s AND lease=%s""", (status, *match)).rowcount:
            return
        db.execute("DELETE FROM document_pages WHERE document_id=%s", (doc,))
        with db.cursor() as cur:
            cur.executemany("INSERT INTO document_pages VALUES (%s,%s,%s,%s)", [
                (doc, i, key.encrypt(doc.bytes + i.to_bytes(4, "big") + page["text"].encode()),
                 page["confidence"]) for i, page in enumerate(pages, 1)
            ])
            cur.executemany("INSERT INTO extracted_questions VALUES (%s,%s,%s,%s)", [
                (doc, q["page"], i, key.encrypt(b"question:" + doc.bytes + i.to_bytes(4, "big")
                                              + json.dumps(q).encode()))
                for i, q in enumerate(payload["questions"], 1)
            ])


def run_once():
    job = claim()
    if not job:
        return False
    try:
        process(job)
    except Exception as error:
        LOG.warning("Document %s failed: %s", job["id"], type(error).__name__)
        with connect() as db:
            db.execute("""
                UPDATE documents SET lease=NULL,
                    status=CASE WHEN attempts>=3 THEN 'failed' ELSE 'queued' END,
                    due_at=CASE WHEN attempts<3 THEN now()+attempts*interval '10 seconds' END
                WHERE id=%s AND lease=%s
            """, (job["id"], job["lease"]))
    return True


if __name__ == "__main__":
    while True:
        try:
            if not run_once():
                time.sleep(2)
        except psycopg.Error:
            LOG.warning("Job database unavailable")
            time.sleep(5)
