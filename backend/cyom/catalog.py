import json
import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException

from .accounts import connection, guard
from .papers import seal
from .student import ready

router = APIRouter(prefix="/student/library", dependencies=[Depends(guard)])


def approved():
    rows = json.loads(Path(__file__).with_name("catalog.json").read_text(encoding="utf-8-sig"))
    return {x["id"]: x for x in rows if x.get("approved") is True}


@router.get("")
def browse(user=Depends(ready), db=Depends(connection)):
    saved = {
        r["catalog_key"]
        for r in db.execute("SELECT catalog_key FROM paper_bookmarks WHERE student_id=%s", (user["id"],))
    }
    finished = {
        r["catalog_key"]
        for r in db.execute(
            """SELECT c.catalog_key FROM sittings s JOIN papers p ON s.paper_id=p.id JOIN student_collections c ON c.project_id=p.project_id WHERE s.student_id=%s AND s.state IN ('submitted','graded','incomplete')""",
            (user["id"],),
        )
    }
    return [
        {
            k: r[k]
            for k in ("id", "title", "subject", "board", "grade", "minutes", "syllabus", "type", "difficulty")
        }
        | {
            "saved": r["id"] in saved,
            "download": r["id"] in finished,
            "marks": sum(q["marks"] for q in r["questions"]),
            "count": len(r["questions"]),
        }
        for r in approved().values()
    ]


@router.post("/{key}")
def choose(key: str, user=Depends(ready), db=Depends(connection)):
    row = approved().get(key)
    if not row:
        raise HTTPException(404, "Paper unavailable.")
    questions = row["questions"]
    secrets.SystemRandom().shuffle(questions)
    questions.sort(key=lambda q: (q["section"], q["marks"]))
    pid = db.execute(
        """INSERT INTO projects(workspace_id,name,subject,grade,board)
    SELECT id,%s,%s,%s,%s FROM workspaces WHERE owner_id=%s ORDER BY created_at LIMIT 1 RETURNING id""",
        (
            row["title"][:60] + " · " + secrets.token_hex(4),
            row["subject"],
            row["grade"],
            row["board"],
            user["id"],
        ),
    ).fetchone()["id"]
    db.execute("INSERT INTO student_collections(project_id,catalog_key) VALUES (%s,%s)", (pid, key))
    return db.execute(
        """INSERT INTO papers(project_id,snapshot,minutes,marks,question_count) VALUES (%s,%s,%s,%s,%s) RETURNING id""",
        (pid, seal(questions), row["minutes"], sum(q["marks"] for q in questions), len(questions)),
    ).fetchone()


@router.post("/{key}/bookmark")
def bookmark(key: str, user=Depends(ready), db=Depends(connection)):
    if key not in approved():
        raise HTTPException(404, "Paper unavailable.")
    if db.execute(
        "DELETE FROM paper_bookmarks WHERE student_id=%s AND catalog_key=%s RETURNING catalog_key",
        (user["id"], key),
    ).fetchone():
        return {"saved": False}
    db.execute("INSERT INTO paper_bookmarks VALUES (%s,%s) ON CONFLICT DO NOTHING", (user["id"], key))
    return {"saved": True}


@router.get("/{key}/print")
def printable(key: str, user=Depends(ready), db=Depends(connection)):
    from .papers import read
    from .student import active

    if active(db, user["id"]) or key not in approved():
        raise HTTPException(403, "Finish the exam first.")
    row = db.execute(
        """SELECT p.snapshot FROM sittings s JOIN papers p ON s.paper_id=p.id
    JOIN student_collections c ON c.project_id=p.project_id WHERE s.student_id=%s AND c.catalog_key=%s
    AND s.state IN ('submitted','graded','incomplete') ORDER BY s.started DESC LIMIT 1""",
        (user["id"], key),
    ).fetchone()
    if not row:
        raise HTTPException(403, "Attempt this paper first.")
    return read(row["snapshot"])
