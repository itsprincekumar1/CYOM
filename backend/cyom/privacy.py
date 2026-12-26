import json
from tempfile import SpooledTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .accounts import connection, cookie, current, guard, hasher, secure, throttle
from .practice import decode
from .reviews import listing
from .storage import cipher

router = APIRouter(prefix="/account", dependencies=[Depends(guard)])


class Password(BaseModel):
    password: str = Field(min_length=0, max_length=128)


def authenticate(request: Request, data: Password, user=Depends(current), db=Depends(connection)):
    from .accounts import digest

    if (
        not data.password
        and db.execute(
            "SELECT 1 FROM student_identities WHERE student_id=%s AND recent_session=%s AND recent_until>now()",
            (user["id"], digest(request.cookies.get(cookie, ""))),
        ).fetchone()
    ):
        return user
    throttle(db, "private:" + user["email"])
    row = db.execute("SELECT password_hash FROM students WHERE id=%s", (user["id"],)).fetchone()
    try:
        hasher.verify(row["password_hash"], data.password)
    except VerifyMismatchError:
        raise HTTPException(403, "Incorrect password.") from None
    return user


@router.post("/delete")
def delete(response: Response, user=Depends(authenticate), db=Depends(connection)):
    db.execute("DELETE FROM students WHERE id=%s", (user["id"],))
    response.delete_cookie(cookie, path="/", secure=secure)
    return {"deleted": True}


def chunks(f):
    with f:
        while data := f.read(65536):
            yield data


@router.post("/export")
def export(user=Depends(authenticate), db=Depends(connection)):
    key = cipher()
    f = SpooledTemporaryFile(max_size=8 * 1024**2)
    with ZipFile(f, "w", compression=ZIP_DEFLATED) as z:

        def write(path, data):
            z.writestr(path + ".json", json.dumps(data, default=str, indent=2))

        write("student", user)
        photo = db.execute(
            "SELECT portrait FROM student_profiles WHERE student_id=%s", (user["id"],)
        ).fetchone()
        if photo and photo["portrait"]:
            raw = key.decrypt(bytes(photo["portrait"]))
            if raw[:16] == user["id"].bytes:
                z.writestr("profile.jpg", raw[16:])
        write(
            "profile",
            db.execute(
                "SELECT details,guardian_approved_at FROM student_profiles WHERE student_id=%s", (user["id"],)
            ).fetchone(),
        )
        write(
            "history",
            db.execute(
                "SELECT id,started,finished,state,result FROM sittings WHERE student_id=%s", (user["id"],)
            ).fetchall(),
        )
        write(
            "activity",
            db.execute(
                "SELECT action,resource,created_at FROM audit_events WHERE student_id=%s", (user["id"],)
            ).fetchall(),
        )
        for space in db.execute("SELECT id,name FROM workspaces WHERE owner_id=%s", (user["id"],)).fetchall():
            folder = str(space["id"]) + "/"
            write(folder + "workspace", space)
            for project in db.execute(
                "SELECT id,name,board,state_board,grade,subject FROM projects WHERE workspace_id=%s",
                (space["id"],),
            ).fetchall():
                path = folder + str(project["id"]) + "/"
                pid = project["id"]
                write(path + "project", project)
                for doc in db.execute(
                    "SELECT id,filename,status FROM documents WHERE project_id=%s", (pid,)
                ).fetchall():
                    uid = doc["id"]
                    base = path + str(uid) + "/"
                    write(base + "metadata", doc)
                    if doc["status"] not in ("ready", "needs_ocr"):
                        continue
                    encrypted = db.execute("SELECT ciphertext FROM documents WHERE id=%s", (uid,)).fetchone()[
                        "ciphertext"
                    ]
                    raw = key.decrypt(bytes(encrypted))
                    if raw[:16] != uid.bytes:
                        raise HTTPException(503, "Source unavailable.")
                    z.writestr(base + "original." + doc["filename"].rsplit(".", 1)[-1], raw[16:])
                    write(base + "questions", listing(db, uid, pid))
                    for run in db.execute(
                        "SELECT id,payload FROM extraction_runs WHERE document_id=%s", (uid,)
                    ):
                        write(base + str(run["id"]), json.loads(key.decrypt(bytes(run["payload"]))[16:]))
                for exam in db.execute(
                    "SELECT id,snapshot FROM exams WHERE project_id=%s", (pid,)
                ).fetchall():
                    eid = exam["id"]
                    write(path + str(eid), decode(eid, "exam", exam["snapshot"]))
                    for row in db.execute("SELECT * FROM attempts WHERE exam_id=%s", (eid,)).fetchall():
                        aid = row["id"]
                        sheet = row.pop("sheet")
                        row["answers"] = decode(aid, "answers", row["answers"])
                        if row["result"]:
                            row["result"] = decode(aid, "scores", row["result"])
                        if sheet:
                            z.writestr(path + str(aid) + ".sheet", key.decrypt(bytes(sheet))[16:])
                        row["reviews"] = [
                            decode(aid, "change", r["details"])
                            for r in db.execute(
                                "SELECT details FROM score_changes WHERE attempt_id=%s ORDER BY id", (aid,)
                            )
                        ]
                        write(path + str(aid), row)
    f.seek(0)
    return StreamingResponse(
        chunks(f),
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=cyom.zip", "Cache-Control": "no-store"},
    )
