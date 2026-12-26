import json
import subprocess
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field

from .accounts import connection, current, guard
from .api_tools import pagination
from .builder import Settings, generate, preset
from .documents import project, upload_body
from .grading import estimate, evaluate, map_sheet, report
from .processor import invoke, scan
from .storage import check_header, cipher

router = APIRouter(
    prefix="/workspaces/{workspace_id}/projects/{project_id}/practice", dependencies=[Depends(guard)]
)


def encode(uid, kind, value):
    return cipher().encrypt(uid.bytes + kind.encode() + b":" + json.dumps(jsonable_encoder(value)).encode())


def decode(uid, kind, value):
    prefix = uid.bytes + kind.encode() + b":"
    data = cipher().decrypt(bytes(value))
    if not data.startswith(prefix):
        raise HTTPException(503, "Record unavailable.")
    return json.loads(data[len(prefix) :])


def audit(db, user, action, uid):
    db.execute(
        "INSERT INTO audit_events(student_id,action,resource) VALUES (%s,%s,%s)", (user["id"], action, uid)
    )


@router.get("/preset")
def defaults(pid=Depends(project), db=Depends(connection)):
    return preset(db, pid)


@router.post("/preview")
def preview(data: Settings, pid=Depends(project), db=Depends(connection)):
    return {"settings": data, "items": generate(db, pid, data)}


class Freeze(BaseModel):
    id: UUID
    settings: Settings
    items: list[dict] = Field(min_length=1, max_length=200)


@router.post("/exams")
def freeze(data: Freeze, pid=Depends(project), db=Depends(connection), user=Depends(current)):
    from .builder import matches, variation
    from .reviews import question_bank

    payload = jsonable_encoder(data)
    if data.settings.count != len(data.items):
        raise HTTPException(422, "Count mismatch.")
    source = question_bank(db, pid)
    lookup = {(str(q["document_id"]), q["ordinal"]): (n, q) for n, g in enumerate(source) for q in g}
    seen = set()
    for item in data.items:
        ordinal = item.get("ordinal")
        found = lookup.get((str(item.get("document_id")), ordinal)) if type(ordinal) is int else None
        if not found or found[0] in seen:
            raise HTTPException(409, "Duplicate or unavailable source.")
        n, q = found
        seen.add(n)
        if not matches(q, data.settings):
            raise HTTPException(409, "Source filters changed.")
        original = dict(q, related=False, marks=data.settings.marks or q["marks"] or 1)
        if item.get("related"):
            if not data.settings.related or not q["confirmed"]:
                raise HTTPException(409, "Variation not allowed.")
            original = variation(original)
        if jsonable_encoder(original) != item:
            raise HTTPException(409, "Source changed. Preview again.")
    if any(
        sum(q["tags"]["topic"] == topic for q in data.items) < amount
        for topic, amount in data.settings.quotas.items()
    ):
        raise HTTPException(409, "Topic quota mismatch.")
    saved = db.execute(
        """INSERT INTO exams VALUES (%s,%s,%s,%s,%s,now()) ON CONFLICT DO NOTHING RETURNING id""",
        (data.id, pid, data.settings.title, data.settings.minutes, encode(data.id, "exam", payload)),
    ).fetchone()
    if not saved:
        row = db.execute(
            "SELECT snapshot FROM exams WHERE id=%s AND project_id=%s", (data.id, pid)
        ).fetchone()
        if not row or decode(data.id, "exam", row["snapshot"]) != payload:
            raise HTTPException(409, "Exam already exists.")
    else:
        audit(db, user, "freeze", data.id)
    return {"id": data.id}


@router.get("/exams")
def exams(pid=Depends(project), db=Depends(connection), page=Depends(pagination)):
    return page(
        db.execute(
            "SELECT id,title,minutes,created_at FROM exams WHERE project_id=%s ORDER BY created_at DESC",
            (pid,),
        ).fetchall()
    )


def exam(db, pid, eid):
    row = db.execute("SELECT snapshot FROM exams WHERE id=%s AND project_id=%s", (eid, pid)).fetchone()
    if not row:
        raise HTTPException(404, "Exam unavailable.")
    return decode(eid, "exam", row["snapshot"])


@router.get("/exams/{eid}")
def exam_detail(eid: UUID, pid=Depends(project), db=Depends(connection)):
    return exam(db, pid, eid)


class Start(BaseModel):
    id: UUID
    confirmed: Literal[True]


@router.post("/exams/{eid}/start")
def start(eid: UUID, data: Start, pid=Depends(project), db=Depends(connection), user=Depends(current)):
    frozen = exam(db, pid, eid)
    row = db.execute(
        """INSERT INTO attempts(id,exam_id,deadline,answers)
         VALUES (%s,%s,clock_timestamp()+%s*interval '1 minute',%s)
         ON CONFLICT DO NOTHING RETURNING id""",
        (data.id, eid, frozen["settings"]["minutes"], encode(data.id, "answers", {})),
    ).fetchone()
    if row:
        audit(db, user, "start", data.id)
    elif not db.execute("SELECT id FROM attempts WHERE id=%s AND exam_id=%s", (data.id, eid)).fetchone():
        raise HTTPException(409, "Invalid attempt.")
    return {"id": data.id}


def finish(db, row, frozen):
    uid = row["id"]
    answers = decode(uid, "answers", row["answers"])
    scores = encode(uid, "scores", evaluate(frozen, answers))
    row.update(
        db.execute(
            """UPDATE attempts SET submitted_at=least(clock_timestamp(),deadline),result=%s
         WHERE id=%s AND submitted_at IS NULL RETURNING submitted_at,result""",
            (scores, uid),
        ).fetchone()
    )


def expire(db):
    for row in db.execute("""SELECT a.id,a.answers,a.exam_id,e.snapshot FROM attempts a JOIN exams e ON e.id=a.exam_id
            WHERE a.deadline<=clock_timestamp() AND a.submitted_at IS NULL LIMIT 25 FOR UPDATE OF a SKIP LOCKED""").fetchall():
        finish(db, row, decode(row["exam_id"], "exam", row["snapshot"]))


def locked(db, pid, aid):
    row = db.execute(
        """SELECT a.id,a.exam_id,a.started_at,a.deadline,a.submitted_at,a.answers,a.revision,a.result
      FROM attempts a JOIN exams e ON a.exam_id=e.id WHERE a.id=%s AND e.project_id=%s FOR UPDATE OF a""",
        (aid, pid),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Attempt unavailable.")
    frozen = exam(db, pid, row["exam_id"])
    if not row["submitted_at"] and row["deadline"] <= datetime.now(timezone.utc):
        finish(db, row, frozen)
    return row, frozen


def view(row, frozen):
    aid = row["id"]
    state = {k: row[k] for k in ("id", "exam_id", "started_at", "deadline", "revision", "submitted_at")}
    state.update(
        answers=decode(aid, "answers", row["answers"]),
        server_time=datetime.now(timezone.utc),
        settings=frozen["settings"],
    )
    if row["submitted_at"]:
        rows = decode(aid, "scores", row["result"])
        state.update(scores=rows, summary=report(frozen, rows), items=frozen["items"])
    else:
        state["items"] = [
            {k: v for k, v in item.items() if k not in ("answer", "generated_exact", "explanation")}
            for item in frozen["items"]
        ]
    return state


@router.get("/attempts")
def history(pid=Depends(project), db=Depends(connection), page=Depends(pagination)):
    rows = db.execute(
        """SELECT a.id,e.title,a.exam_id,a.started_at,a.deadline,a.submitted_at,a.result,e.snapshot
         FROM attempts a JOIN exams e ON e.id=a.exam_id WHERE e.project_id=%s ORDER BY a.started_at DESC""",
        (pid,),
    ).fetchall()
    result = []
    for row in page(rows):
        scores = row.pop("result")
        snapshot = row.pop("snapshot")
        if scores:
            row["summary"] = report(
                decode(row["exam_id"], "exam", snapshot), decode(row["id"], "scores", scores)
            )
        result.append(row)
    return result


@router.get("/attempts/{aid}")
def resume(aid: UUID, pid=Depends(project), db=Depends(connection)):
    return view(*locked(db, pid, aid))


class Save(BaseModel):
    revision: int = Field(ge=0)
    answers: dict[str, str] = Field(max_length=200)
    submit: bool = False


@router.put("/attempts/{aid}")
def save(aid: UUID, data: Save, pid=Depends(project), db=Depends(connection), user=Depends(current)):
    row, frozen = locked(db, pid, aid)
    if row["submitted_at"]:
        return view(row, frozen)
    if any(
        k not in {str(i) for i in range(len(frozen["items"]))} or len(v) > 10000
        for k, v in data.answers.items()
    ):
        raise HTTPException(422, "Check answer number or length.")
    if row["revision"] != data.revision and decode(aid, "answers", row["answers"]) != data.answers:
        raise HTTPException(409, "Newer answers saved. Reopen this attempt.")
    updated = db.execute(
        """UPDATE attempts SET revision=revision+1,answers=%s WHERE id=%s AND deadline>clock_timestamp()
                          RETURNING answers,revision""",
        (encode(aid, "answers", data.answers), aid),
    ).fetchone()
    if updated:
        row.update(updated)
    if data.submit or not updated:
        finish(db, row, frozen)
        audit(db, user, "submit", aid)
    return view(row, frozen)


@router.post("/attempts/{aid}/sheet")
def sheet(
    aid: UUID,
    request: Request,
    data=Depends(upload_body),
    pid=Depends(project),
    db=Depends(connection),
    user=Depends(current),
):
    name = request.headers.get("x-filename", "").lower()
    suffix = name.rsplit(".", 1)[-1]
    if suffix not in {"png", "jpg", "jpeg", "pdf"}:
        raise HTTPException(415, "Choose PDF, PNG or JPEG.")
    check_header(name, data)
    row, frozen = locked(db, pid, aid)
    if row["submitted_at"]:
        raise HTTPException(409, "Attempt ended.")
    db.commit()
    try:
        if not scan(data, suffix):
            raise HTTPException(422, "Sheet blocked.")
        output = invoke("extract", data, suffix)
        output.check_returncode()
        pages = json.loads(output.stdout)["pages"]
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as exc:
        raise HTTPException(503, "Sheet processing unavailable.") from exc
    if not db.execute(
        """UPDATE attempts SET sheet=%s WHERE id=%s AND submitted_at IS NULL
        AND deadline>clock_timestamp()""",
        (cipher().encrypt(aid.bytes + data), aid),
    ).rowcount:
        raise HTTPException(409, "Attempt ended.")
    audit(db, user, "sheet", aid)
    mapped = map_sheet(pages, frozen["items"])
    flags = []
    if any(p["confidence"] is not None and p["confidence"] < 80 for p in pages):
        flags.append("Low OCR confidence. Compare every response with the original.")
    for i, q in enumerate(frozen["items"]):
        value = mapped.get(str(i), "")
        if not value or (
            q["options"] and value.casefold() not in [o["label"].casefold() for o in q["options"]]
        ):
            flags.append(f"Check answer {i + 1} before applying.")
    return {"pages": pages, "mapped": mapped, "flags": flags}


class Change(BaseModel):
    points: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    reason: str = Field(default="", max_length=1000)


@router.post("/attempts/{aid}/scores/{index}")
def change(
    aid: UUID, index: int, data: Change, pid=Depends(project), db=Depends(connection), user=Depends(current)
):
    row, frozen = locked(db, pid, aid)
    if not row["submitted_at"] or not 0 <= index < len(frozen["items"]):
        raise HTTPException(409, "Result unavailable.")
    items = decode(aid, "scores", row["result"])
    current_score = items[index]
    q = frozen["items"][index]
    if data.points is None:
        try:
            ai = estimate(q, current_score["response"])
        except Exception:
            raise HTTPException(503, "Practice estimator unavailable.") from None
        if not ai:
            raise HTTPException(409, "A local model, response and reference answer are required.")
        current_score["estimate"] = ai
    else:
        if not data.reason.strip() or data.points > q["marks"]:
            raise HTTPException(422, "Enter valid marks and a reason.")
        current_score.update(
            points=data.points,
            reason=data.reason,
            state="correct" if data.points == q["marks"] else "partial" if data.points else "incorrect",
        )
    db.execute(
        "INSERT INTO score_changes(attempt_id,details) VALUES (%s,%s)",
        (aid, encode(aid, "change", [index, current_score])),
    )
    audit(db, user, "score_review", aid)
    row["result"] = encode(aid, "scores", items)
    db.execute("UPDATE attempts SET result=%s WHERE id=%s", (row["result"], aid))
    return view(row, frozen)


@router.post("/attempts/{aid}/revision")
def revision_exam(
    aid: UUID, data: Start, pid=Depends(project), db=Depends(connection), user=Depends(current)
):
    row, frozen = locked(db, pid, aid)
    if not row["submitted_at"]:
        raise HTTPException(409, "Submit the original attempt first.")
    results = decode(aid, "scores", row["result"])
    missed = [q for q, s in zip(frozen["items"], results) if s["state"] != "correct"]
    if not missed:
        raise HTTPException(409, "All questions correct. Use Reattempt for another practice run.")
    settings = dict(
        frozen["settings"],
        title="Revision · " + frozen["settings"]["title"][:100],
        count=len(missed),
        quotas={},
    )
    snapshot = dict(id=data.id, items=missed, settings=settings, revision_of=aid)
    if not db.execute(
        """INSERT INTO exams(id,project_id,title,minutes,snapshot)
        VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
        (data.id, pid, settings["title"], settings["minutes"], encode(data.id, "exam", snapshot)),
    ).rowcount:
        if exam(db, pid, data.id).get("revision_of") != str(aid):
            raise HTTPException(409, "Exam already exists.")
    else:
        audit(db, user, "revision", data.id)
    return {"id": data.id}
