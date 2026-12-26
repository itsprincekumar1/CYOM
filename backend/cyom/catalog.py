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
def browse(user=Depends(ready)):
    return [
        {
            k: r[k]
            for k in ("id", "title", "subject", "board", "grade", "minutes", "syllabus", "type", "difficulty")
        }
        | {"marks": sum(q["marks"] for q in r["questions"]), "count": len(r["questions"])}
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
    db.execute("INSERT INTO student_collections(project_id) VALUES (%s)", (pid,))
    return db.execute(
        """INSERT INTO papers(project_id,snapshot,minutes,marks,question_count) VALUES (%s,%s,%s,%s,%s) RETURNING id""",
        (pid, seal(questions), row["minutes"], sum(q["marks"] for q in questions), len(questions)),
    ).fetchone()
