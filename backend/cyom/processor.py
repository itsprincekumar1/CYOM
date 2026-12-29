"""Run with python -m cyom.processor after migrating the database."""

import json
import logging
import subprocess
import sys
import time

import psycopg
from psycopg.rows import dict_row

from . import accounts
from .reprocess import merge
from .storage import cipher

LOG = logging.getLogger(__name__)


def connect():
    return psycopg.connect(accounts.DATABASE_URL, row_factory=dict_row)


def claim():
    with connect() as db:
        db.execute("""UPDATE documents SET status=CASE WHEN reprocess_pages IS NULL THEN 'failed' ELSE status END,
                      reprocess_failed=reprocess_pages IS NOT NULL, reprocess_pages=NULL, lease=NULL, due_at=NULL
                      WHERE due_at <= now() AND attempts >= 3""")
        return db.execute("""
            UPDATE documents SET attempts=attempts+1, lease=gen_random_uuid(),
                due_at=now()+interval '12 minutes',
                status=CASE WHEN reprocess_pages IS NOT NULL THEN status WHEN scanned_at IS NULL THEN 'scanning' ELSE 'extracting' END
            WHERE id=(SELECT id FROM documents WHERE due_at <= now()
                      ORDER BY due_at FOR UPDATE SKIP LOCKED LIMIT 1)
            RETURNING id,lease,filename,ciphertext,scanned_at,reprocess_pages,last_ordinal,
            (SELECT CASE WHEN p.subject IN ('English','Hindi','Sanskrit','Punjabi','Urdu') THEN p.subject ELSE s.details->>'language' END FROM projects p JOIN workspaces w ON w.id=p.workspace_id JOIN student_profiles s ON s.student_id=w.owner_id WHERE p.id=documents.project_id) AS language
        """).fetchone()


def invoke(module, data, suffix, selected=()):
    return subprocess.run(
        [sys.executable, "-m", "cyom." + module, suffix, *map(str, selected)],
        input=data,
        capture_output=True,
        timeout=600 if module == "extract" else 65,
    )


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
                db.execute(
                    """UPDATE documents SET status='quarantined',due_at=NULL,lease=NULL
                              WHERE id=%s AND lease=%s""",
                    match,
                )
                return
            if not db.execute(
                """UPDATE documents SET scanned_at=now(),status='extracting'
                                 WHERE id=%s AND lease=%s""",
                match,
            ).rowcount:
                return

    selected = job["reprocess_pages"]
    lang = {"Hindi": "hin", "Urdu": "urd", "Sanskrit": "san", "Punjabi": "pan"}.get(
        job.get("language"), "eng"
    )
    args = selected or ()
    if lang != "eng":
        args = ("--lang=" + lang, *args)
    result = invoke("extract", data, suffix, args)
    result.check_returncode()
    payload = json.loads(result.stdout)
    pages = payload["pages"]
    with connect() as db:
        if not db.execute("SELECT id FROM documents WHERE id=%s AND lease=%s FOR UPDATE", match).fetchone():
            return
        last = (
            merge(db, doc, selected, pages, key, job["last_ordinal"])
            if selected
            else len(payload["questions"])
        )
        status = "needs_ocr" if not all(p["text"] for p in pages) else "ready"
        db.execute(
            """UPDATE documents SET status=%s,due_at=NULL,lease=NULL,
                      last_ordinal=%s,reprocess_pages=NULL,reprocess_failed=false
                      WHERE id=%s AND lease=%s""",
            (status, last, *match),
        )
        from hashlib import sha256
        from importlib.metadata import version
        from pathlib import Path

        from psycopg.types.json import Jsonb

        settings = {
            "parser": sha256(Path(__file__).with_name("questions.py").read_bytes()).hexdigest(),
            "ocr": "Tesseract.js " + lang,
            "ocr_lock": sha256(
                (Path(__file__).resolve().parents[1] / "package-lock.json").read_bytes()
            ).hexdigest(),
            "pypdf": version("pypdf"),
            "prompt": None,
            "thumbnail": [2400, 3000],
        }
        db.execute(
            "INSERT INTO extraction_runs(document_id,selected,settings,payload) VALUES (%s,%s,%s,%s)",
            (doc, selected, Jsonb(settings), key.encrypt(doc.bytes + json.dumps(payload).encode())),
        )
        if selected:
            return
        with db.cursor() as cur:
            cur.executemany(
                "INSERT INTO document_pages VALUES (%s,%s,%s,%s)",
                [
                    (
                        doc,
                        i,
                        key.encrypt(doc.bytes + i.to_bytes(4, "big") + page["text"].encode()),
                        page["confidence"],
                    )
                    for i, page in enumerate(pages, 1)
                ],
            )
            cur.executemany(
                "INSERT INTO extracted_questions(document_id,page_number,ordinal,ciphertext) VALUES (%s,%s,%s,%s)",
                [
                    (
                        doc,
                        q["page"],
                        i,
                        key.encrypt(b"question:" + doc.bytes + i.to_bytes(4, "big") + json.dumps(q).encode()),
                    )
                    for i, q in enumerate(payload["questions"], 1)
                ],
            )


def run_once():
    job = claim()
    if not job:
        return False
    try:
        process(job)
    except Exception as error:
        LOG.warning("Document %s failed: %s", job["id"], type(error).__name__)
        with connect() as db:
            db.execute(
                """
                UPDATE documents SET lease=NULL,
                    status=CASE WHEN reprocess_pages IS NOT NULL THEN status
                                WHEN attempts>=3 THEN 'failed' ELSE 'queued' END,
                    reprocess_failed=attempts>=3 AND reprocess_pages IS NOT NULL,
                    reprocess_pages=CASE WHEN attempts<3 THEN reprocess_pages END,
                    due_at=CASE WHEN attempts<3 THEN now()+attempts*interval '10 seconds' END
                WHERE id=%s AND lease=%s
            """,
                (job["id"], job["lease"]),
            )
    return True


def poll(job):
    while True:
        try:
            if not job():
                time.sleep(2)
        except psycopg.Error:
            LOG.warning("Job database unavailable")
            time.sleep(5)


def evaluate_pending():
    from . import evaluate, issues

    graded = evaluate.run_once()
    checked = issues.run_once()
    return graded or checked


if __name__ == "__main__":
    from threading import Thread

    # Document scanning/rendering runs in subprocesses. A long vision request
    # must not prevent the worker from claiming new document jobs.
    Thread(target=poll, args=(evaluate_pending,), daemon=True).start()
    poll(run_once)
