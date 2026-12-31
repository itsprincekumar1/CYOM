import secrets
from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from . import documents, mail
from .accounts import Workspace, connection, current, digest, guard, throttle

router = APIRouter(prefix="/student", dependencies=[Depends(guard)])


def verified(user=Depends(current)):
    if not user["verified"]:
        raise HTTPException(403, "Verify your email first.")
    return user


@router.post("/guardian")
def guardian(data: mail.Address, user=Depends(verified), db=Depends(connection)):
    address = data.email.lower()
    if address == user["email"]:
        raise HTTPException(422, "Use your guardian’s email.")
    throttle(db, "guardian:" + user["email"])
    code = secrets.token_urlsafe(24)
    db.execute(
        """INSERT INTO email_actions VALUES (%s,'guardian',%s,now()+interval '20 minutes')
    ON CONFLICT(student_id,purpose) DO UPDATE SET digest=excluded.digest,expires_at=excluded.expires_at""",
        (user["id"], digest(address + ":" + code)),
    )
    mail.deliver(address, "guardian", code)
    return {"sent": True}


class Profile(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, str_max_length=120)
    name: str = Field(min_length=1)
    dob: date
    guardian: EmailStr | None = None
    code: str = ""
    board: Literal["CBSE", "ICSE/ISC", "Bihar", "UP", "MP"]
    grade: int = Field(ge=6, le=12)
    language: Literal["English", "Hindi", "Urdu", "Sanskrit", "Punjabi"]
    subjects: list[str] = Field(min_length=1, max_length=30)
    goal: str = ""
    target: date | None = None
    minutes: int = Field(ge=1, le=1440)
    school: str = ""
    city: str = ""
    state: str = ""
    medium: str = ""
    academic_year: str = ""
    gender: str = ""
    mobile: str = Field(default="", pattern=r"^(?:\+91)?[0-9]{10}$|^$")
    target_percent: int | None = Field(default=None, ge=0, le=100)
    strengths: str = ""
    challenges: str = ""


@router.get("/profile")
def profile(user=Depends(verified), db=Depends(connection)):
    row = db.execute("SELECT details FROM student_profiles WHERE student_id=%s", (user["id"],)).fetchone()
    return {"profile": row["details"] if row else None}


@router.post("/profile")
def onboard(data: Profile, user=Depends(verified), db=Depends(connection)):
    today = date.today()
    age = today.year - data.dob.year - ((today.month, today.day) < (data.dob.month, data.dob.day))
    if age < 1 or not all(data.subjects):
        raise HTTPException(422, "Check birth date and subjects.")
    if age < 18:
        if (
            not data.guardian
            or not data.code
            or mail.consume(db, data.guardian.lower() + ":" + data.code, "guardian") != user["id"]
        ):
            raise HTTPException(403, "Guardian approval required.")
    saved = data.model_dump(mode="json", exclude={"code"})
    if not db.execute(
        """INSERT INTO student_profiles VALUES (%s,%s,CASE WHEN %s THEN now() END)
    ON CONFLICT DO NOTHING RETURNING student_id""",
        (user["id"], Jsonb(saved), age < 18),
    ).fetchone():
        raise HTTPException(409, "Profile already exists.")
    return saved


def ready(user=Depends(verified), db=Depends(connection)):
    info = profile(user, db)["profile"]
    if not info:
        raise HTTPException(403, "Complete your profile first.")
    return dict(user, profile=info)


class Collection(Workspace):
    subject: str = Field(min_length=1, max_length=120)


@router.post("/collections")
def create(data: Collection, user=Depends(ready), db=Depends(connection)):
    info = user["profile"]
    if data.subject not in info["subjects"]:
        raise HTTPException(422, "Choose a profile subject.")
    row = db.execute(
        """INSERT INTO projects(workspace_id,name,subject,grade,board)
    SELECT id,%s,%s,%s,%s FROM workspaces WHERE owner_id=%s ORDER BY created_at LIMIT 1
    ON CONFLICT DO NOTHING RETURNING id""",
        (data.name, data.subject, info["grade"], info["board"], user["id"]),
    ).fetchone()
    if not row:
        raise HTTPException(409, "Choose another collection name.")
    db.execute("INSERT INTO student_collections(project_id) VALUES (%s)", (row["id"],))
    return row


@router.get("/collections")
def listing(user=Depends(ready), db=Depends(connection)):
    return db.execute(
        """SELECT p.id,p.name,p.subject,c.question_count,c.catalog_key,
    ARRAY(SELECT status FROM documents WHERE project_id=p.id ORDER BY created_at) AS files,
    ARRAY(SELECT json_build_object('name',filename,'reason',processing_issue) FROM documents
    WHERE project_id=p.id AND status='failed' AND processing_issue IS NOT NULL) AS upload_errors,
    ARRAY(SELECT DISTINCT processing_issue FROM documents WHERE project_id=p.id
          AND status='failed' AND processing_issue IS NOT NULL) AS upload_issues,
    ARRAY(SELECT json_build_object('id',id,'minutes',minutes,'marks',marks,'count',question_count)
    FROM papers WHERE project_id=p.id ORDER BY created_at DESC) AS papers
    FROM projects p JOIN student_collections c ON p.id=c.project_id JOIN workspaces w ON w.id=p.workspace_id
    WHERE w.owner_id=%s ORDER BY p.created_at DESC""",
        (user["id"],),
    ).fetchall()


def owned(cid: UUID, user=Depends(ready), db=Depends(connection)):
    row = db.execute(
        """SELECT c.*,p.subject,p.board,p.grade FROM student_collections c JOIN projects p ON p.id=c.project_id
    JOIN workspaces w ON w.id=p.workspace_id WHERE p.id=%s AND w.owner_id=%s FOR UPDATE OF p,c""",
        (cid, user["id"]),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Collection unavailable.")
    return row


@router.post("/collections/{cid}/upload")
async def upload(request: Request, response: Response, c=Depends(owned), db=Depends(connection)):
    if c["catalog_key"]:
        raise HTTPException(403, "Create a separate collection for uploads.")
    if not request.headers.get("x-filename", "").lower().endswith((".pdf", ".docx")):
        raise HTTPException(415, "Select PDF or DOCX.")
    pid = c["project_id"]
    if db.execute("SELECT count(*) n FROM documents WHERE project_id=%s", (pid,)).fetchone()["n"] >= 20:
        raise HTTPException(413, "Generate a paper before adding more files.")
    data = await documents.upload_body(request, pid)
    return documents.upload(request, response, data, pid, db)


@router.post("/collections/{cid}/retry")
def retry_uploads(c=Depends(owned), db=Depends(connection)):
    if c["catalog_key"]:
        raise HTTPException(403, "Private collections only.")
    retry = db.execute(
        """UPDATE documents SET status='queued',due_at=now(),attempts=0,processing_issue=NULL
                        WHERE project_id=%s AND status='failed' AND processing_issue IS NOT NULL
                        AND scanned_at IS NOT NULL AND lease IS NULL""",
        (c["project_id"],),
    )
    return {"queued": retry.rowcount}


@router.post("/collections/{cid}/generate")
def generate(frequent: bool = False, c=Depends(owned), db=Depends(connection)):
    from . import papers

    if c["catalog_key"]:
        raise HTTPException(403, "Library papers cannot be customized.")
    return papers.generate(db, c, frequent=frequent)


@router.post("/collections/{cid}/clear")
def clear(c=Depends(owned), db=Depends(connection)):
    db.execute(
        "DELETE FROM documents WHERE project_id=%s",
        (c["project_id"],),
    )
    return {"cleared": True}


def expire(db):
    db.execute("""UPDATE sittings SET state='incomplete',sheet=NULL,grading_issue='expired' WHERE state='submitted'
    AND finished<=statement_timestamp()-interval '24 hours'""")
    db.execute("""UPDATE sittings SET state='upload',finished=deadline
    WHERE state='writing' AND deadline<=statement_timestamp()""")
    db.execute("""UPDATE sittings SET state='incomplete'
    WHERE state='upload' AND finished+interval '30 minutes'<=statement_timestamp()""")


def active(db, uid):
    expire(db)
    return db.execute(
        """SELECT s.id,s.paper_id,s.state,s.exits,j.subject, c.catalog_key,
    CASE WHEN s.state='writing' THEN s.deadline ELSE s.finished+interval '30 minutes' END AS ends,
    statement_timestamp() AS clock,CASE WHEN s.state='writing' THEN p.snapshot END AS snapshot
    FROM sittings s JOIN papers p ON p.id=s.paper_id JOIN projects j ON j.id=p.project_id JOIN student_collections c ON c.project_id=j.id WHERE s.student_id=%s
    AND s.state IN ('writing','upload') FOR UPDATE OF s""",
        (uid,),
    ).fetchone()


def present(row):
    from .papers import read

    if not row:
        return {"state": "closed"}
    row["questions"] = read(row.pop("snapshot"))
    from .catalog import approved

    key = row.pop("catalog_key")
    row["calculator"] = (
        approved().get(key, {}).get("calculator", False)
        if key
        else row["subject"] in {"Physics", "Chemistry", "Mathematics", "Accountancy"}
    )
    return row


@router.get("/active")
def resume(user=Depends(ready), db=Depends(connection)):
    return present(active(db, user["id"]))


@router.post("/papers/{pid}/start")
def start(pid: UUID, user=Depends(ready), db=Depends(connection)):
    from . import clean, papers

    uid = user["id"]
    db.execute("SELECT id FROM students WHERE id=%s FOR UPDATE", (uid,))
    if active(db, uid):
        raise HTTPException(409, "Finish your current exam first.")
    original = db.execute(
        """SELECT p.snapshot FROM papers p JOIN projects j ON p.project_id=j.id
        JOIN workspaces w ON w.id=j.workspace_id WHERE p.id=%s AND w.owner_id=%s""",
        (pid, uid),
    ).fetchone()
    if original and clean.damaged(papers.read(original["snapshot"])):
        raise HTTPException(422, clean.REUPLOAD)
    if not db.execute(
        """INSERT INTO sittings(student_id,paper_id,deadline)
    SELECT w.owner_id,p.id,now()+make_interval(mins=>p.minutes)
    FROM papers p JOIN projects j ON j.id=p.project_id JOIN workspaces w ON w.id=j.workspace_id
    WHERE p.id=%s AND w.owner_id=%s RETURNING id""",
        (pid, uid),
    ).fetchone():
        raise HTTPException(404, "Paper unavailable.")
    return present(active(db, uid))


@router.post("/sittings/{sid}/{event}")
def act(
    sid: UUID,
    event: Literal["finish", "exit", "tab"],
    token: UUID | None = None,
    user=Depends(ready),
    db=Depends(connection),
):
    row = active(db, user["id"])
    if not row or row["id"] != sid or row["state"] != "writing":
        return present(row)
    if (
        token
        and not db.execute(
            "INSERT INTO sitting_events VALUES (%s,%s,%s) ON CONFLICT DO NOTHING RETURNING token",
            (sid, token, event),
        ).fetchone()
    ):
        return present(row)
    if event == "exit" and row["exits"] < 2:
        db.execute("UPDATE sittings SET exits=exits+1 WHERE id=%s", (sid,))
    else:
        db.execute(
            "UPDATE sittings SET state=%s,finished=now() WHERE id=%s",
            ("upload" if event == "finish" else "terminated", sid),
        )
    return present(active(db, user["id"]))


@router.post("/submit/{sid}")
async def submit(sid: UUID, request: Request, user=Depends(ready), db=Depends(connection)):
    import asyncio

    from . import evaluate, processor, storage

    if not evaluate.available(db):
        raise HTTPException(503, "Grading unavailable. Keep your PDF and retry within the upload window.")

    body = await documents.upload_body(request, None)
    # Start the submission transaction when the complete body is available.
    db.commit()
    current(request, db)
    row = active(db, user["id"])
    if not row or row["id"] != sid or row["state"] != "upload":
        raise HTTPException(409, "Submission window closed.")
    storage.check_header("answers.pdf", body)
    if not await asyncio.to_thread(processor.scan, body, "pdf"):
        raise HTTPException(422, "Sheet rejected.")
    await asyncio.to_thread(storage.validate, "answers.pdf", body)
    from io import BytesIO

    from pypdf import PdfReader

    if len(PdfReader(BytesIO(body)).pages) > 30:
        raise HTTPException(422, "Use a PDF of up to 30 pages.")
    db.execute(
        "UPDATE sittings SET state='submitted',sheet=%s WHERE id=%s", (storage.cipher().encrypt(body), sid)
    )
    return {"submitted": True}


@router.get("/history")
def history(user=Depends(ready), db=Depends(connection)):
    expire(db)
    return db.execute(
        """SELECT s.id,s.started,s.finished,s.state,s.result,s.viewed,s.grading_issue,s.retry_at,
        s.finished + interval '24 hours' AS delete_at,
        p.marks,j.name,j.subject, ARRAY(SELECT position+1 FROM question_flags WHERE sitting_id=s.id ORDER BY position) as reports,
    c.catalog_key IS NOT NULL AS predefined, (SELECT json_object_agg(position+1,verdict) FROM question_flags WHERE sitting_id=s.id) AS reviews
    FROM sittings s JOIN papers p ON p.id=s.paper_id JOIN projects j ON j.id=p.project_id JOIN student_collections c ON c.project_id=j.id
    WHERE s.student_id=%s ORDER BY started DESC""",
        (user["id"],),
    ).fetchall()


@router.post("/retry/{sid}/{kind}")
def retry(sid: UUID, kind: Literal["incorrect", "unanswered"], user=Depends(ready), db=Depends(connection)):
    import math

    from .papers import read, seal

    row = db.execute(
        """SELECT s.result,p.project_id,p.snapshot FROM sittings s JOIN papers p ON p.id=s.paper_id
    WHERE s.id=%s AND s.student_id=%s AND s.state='graded'""",
        (sid, user["id"]),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Result unavailable.")
    questions = [
        q for q, m in zip(read(row["snapshot"]), row["result"]["items"], strict=True) if m["status"] == kind
    ]
    if not questions:
        raise HTTPException(422, "No matching questions.")
    secrets.SystemRandom().shuffle(questions)
    questions.sort(key=lambda q: (q["section"], q["marks"]))
    total = sum(q["marks"] for q in questions)
    return db.execute(
        """INSERT INTO papers(project_id,snapshot,minutes,marks,question_count)
    VALUES (%s,%s,%s,%s,%s) RETURNING id""",
        (row["project_id"], seal(questions), min(180, math.ceil(total * 2.25)), total, len(questions)),
    ).fetchone()


class Preferences(BaseModel):
    board: Literal["CBSE", "ICSE/ISC", "Bihar", "UP", "MP"]
    grade: int = Field(ge=6, le=12)
    subjects: list[str] = Field(min_length=1, max_length=30)
    goal: str = Field(max_length=120)
    target: date | None
    minutes: int = Field(ge=1, le=1440)
    reset: bool = False
    reminder: int = Field(default=1, ge=0, le=30)


@router.post("/preferences")
def preferences(data: Preferences, user=Depends(ready), db=Depends(connection)):
    uid = user["id"]
    db.execute("SELECT id FROM students WHERE id=%s FOR UPDATE", (uid,))
    current_profile = profile(user, db)["profile"]
    subjects = list(dict.fromkeys(s.strip() for s in data.subjects))
    if not all(0 < len(s) <= 120 for s in subjects):
        raise HTTPException(422, "Check subject names.")
    reset = (
        data.board != current_profile["board"]
        or data.grade != current_profile["grade"]
        or set(subjects) != set(current_profile["subjects"])
    )
    if reset:
        if not data.reset:
            raise HTTPException(409, "Confirm the progress reset.")
        if db.execute(
            "SELECT id FROM sittings WHERE student_id=%s AND state IN ('writing','upload','submitted')",
            (uid,),
        ).fetchone():
            raise HTTPException(409, "Finish pending examinations first.")
        db.execute("DELETE FROM sittings WHERE student_id=%s", (uid,))
    saved = current_profile | data.model_dump(mode="json", exclude={"reset"}) | {"subjects": subjects}
    db.execute("UPDATE student_profiles SET details=%s WHERE student_id=%s", (Jsonb(saved), uid))
    return saved


@router.get("/capabilities")
def capabilities(user=Depends(ready), db=Depends(connection)):
    from . import evaluate

    return {"grading": evaluate.available(db)}


@router.post("/abandon/{sid}")
def abandon(sid: UUID, user=Depends(ready), db=Depends(connection)):
    row = active(db, user["id"])
    if not row or row["id"] != sid or row["state"] != "upload":
        raise HTTPException(409, "No open submission window.")
    db.execute("UPDATE sittings SET state='incomplete' WHERE id=%s", (sid,))
    return {"state": "closed"}


class Correction(BaseModel):
    revision: str
    index: int = Field(ge=0)
    text: str | None = Field(default=None, min_length=1, max_length=50000)


@router.get("/collections/{cid}/questions")
def questions(c=Depends(owned), user=Depends(ready), db=Depends(connection)):
    from hashlib import sha256

    from . import clean
    from .papers import read

    if active(db, user["id"]):
        raise HTTPException(409, "Finish your examination before reviewing questions.")
    items = read(c["pool"])
    unreadable = [index for index, item in enumerate(items) if clean.damaged([item])]
    return {
        "items": items,
        "revision": sha256(c["pool"] or b"").hexdigest(),
        "warning": clean.REUPLOAD if unreadable else None,
        "unreadable": unreadable,
    }


@router.post("/collections/{cid}/questions")
def correct(data: Correction, c=Depends(owned), user=Depends(ready), db=Depends(connection)):
    from .papers import seal

    current = questions(c, user, db)
    items = current["items"]
    if data.revision != current["revision"] or data.index >= len(items):
        raise HTTPException(409, "Questions changed. Reopen review.")
    if data.text is None:
        items.pop(data.index)
    elif data.text.strip():
        item = items[data.index]
        if item.pop("facsimile", None):
            item.pop("paired", None)
            item.pop("figure", None)
            item.pop("source_slot", None)
        item["text"] = data.text.strip()
    else:
        raise HTTPException(422, "Enter the corrected question.")
    db.execute(
        "UPDATE student_collections SET pool=%s,question_count=%s WHERE project_id=%s",
        (seal(items), len(items), c["project_id"]),
    )
    return {"saved": True}


@router.post("/report/{sid}/{position}")
def report(sid: UUID, position: int, user=Depends(ready), db=Depends(connection)):
    from .papers import read

    row = active(db, user["id"])
    if (
        not row
        or row["state"] != "writing"
        or row["id"] != sid
        or not 0 <= position < len(read(row["snapshot"]))
    ):
        raise HTTPException(404, "Question unavailable.")
    db.execute(
        "INSERT INTO question_flags(sitting_id,position) VALUES (%s,%s) ON CONFLICT DO NOTHING",
        (sid, position),
    )
    return {"reported": True}


class Viewing(BaseModel):
    seconds: list[int] = Field(min_length=1, max_length=1000)


@router.post("/viewing/{sid}")
def viewing(sid: UUID, data: Viewing, user=Depends(ready), db=Depends(connection)):
    if min(data.seconds) < 0 or max(data.seconds) > 86400:
        raise HTTPException(422, "Invalid time estimate.")
    db.execute(
        """UPDATE sittings s SET viewed=%s FROM papers p WHERE s.id=%s AND s.student_id=%s
    AND p.id=s.paper_id AND p.question_count=%s AND s.state IN ('writing','upload')
    AND %s <= extract(epoch from (least(now(),s.deadline)-s.started))+2
    AND %s >= coalesce((SELECT sum(t) FROM unnest(s.viewed) t),0)""",
        (data.seconds, sid, user["id"], len(data.seconds), sum(data.seconds), sum(data.seconds)),
    )
    return {"recorded": True}
