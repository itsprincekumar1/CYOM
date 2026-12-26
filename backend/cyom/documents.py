from hashlib import sha256
from urllib.parse import quote, unquote
from uuid import UUID, uuid4

from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, StrictInt

from . import reviews
from .accounts import connection, current, guard, owned
from .api_tools import pagination
from .storage import MAX_BYTES, check_header, cipher

router = APIRouter(
    prefix="/workspaces/{workspace_id}/projects/{project_id}/documents",
    dependencies=[Depends(guard)],
)


def project(project_id: UUID, space=Depends(owned), db=Depends(connection)):
    if not db.execute(
        "SELECT id FROM projects WHERE id=%s AND workspace_id=%s", (project_id, space["id"])
    ).fetchone():
        raise HTTPException(404, "Project not found.")
    return project_id


async def upload_body(request: Request, authorized=Depends(project)):
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Each file must be 20 MiB or smaller.")
        data.extend(chunk)
    return bytes(data)


@router.get("")
def listing(pid=Depends(project), db=Depends(connection), page=Depends(pagination)):
    return page(
        db.execute(
            """SELECT id,filename,size_bytes,created_at,status,reprocess_pages,reprocess_failed FROM documents
           WHERE project_id=%s ORDER BY created_at DESC""",
            (pid,),
        ).fetchall()
    )


@router.post("", status_code=201)
def upload(
    request: Request,
    response: Response,
    data=Depends(upload_body),
    pid=Depends(project),
    db=Depends(connection),
):
    filename = unquote(request.headers.get("x-filename", "")).strip()
    check_header(filename, data)
    checksum = sha256(data).digest()
    db.execute("SELECT id FROM projects WHERE id=%s FOR UPDATE", (pid,))
    if (
        db.execute(
            "SELECT count(*) AS n FROM documents WHERE project_id=%s AND checksum<>%s", (pid, checksum)
        ).fetchone()["n"]
        >= 30
    ):
        raise HTTPException(413, "Limit of 30 source files per project.")
    doc_id = uuid4()
    encrypted = cipher().encrypt(doc_id.bytes + data)
    record = db.execute(
        """INSERT INTO documents(id,project_id,filename,size_bytes,checksum,ciphertext)
           VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (project_id,checksum) DO NOTHING
           RETURNING id,filename,size_bytes,created_at,status,reprocess_pages,reprocess_failed""",
        (doc_id, pid, filename, len(data), checksum, encrypted),
    ).fetchone()
    if not record:
        response.status_code = 200
        record = db.execute(
            """SELECT id,filename,size_bytes,created_at,status,reprocess_pages,reprocess_failed FROM documents
               WHERE project_id=%s AND checksum=%s""",
            (pid, checksum),
        ).fetchone()
    db.execute(
        """INSERT INTO audit_events(student_id,action,resource)
      SELECT w.owner_id,'upload',%s FROM projects p JOIN workspaces w ON p.workspace_id=w.id WHERE p.id=%s""",
        (record["id"], pid),
    )
    return record


def grant(uid, pid, doc_id):
    return b"download:" + uid.bytes + pid.bytes + doc_id.bytes


@router.post("/{doc_id}/ticket")
def ticket(doc_id: UUID, pid=Depends(project), user=Depends(current), db=Depends(connection)):
    if not db.execute(
        "SELECT id FROM documents WHERE id=%s AND project_id=%s AND status IN ('ready','needs_ocr')",
        (doc_id, pid),
    ).fetchone():
        raise HTTPException(404, "Document not found.")
    return {"ticket": cipher().encrypt(grant(user["id"], pid, doc_id)).decode()}


@router.post("/{doc_id}/download")
def download(
    doc_id: UUID, request: Request, pid=Depends(project), user=Depends(current), db=Depends(connection)
):
    key = cipher()
    try:
        token = key.decrypt(request.headers.get("x-ticket", "").encode(), ttl=60)
        if token != grant(user["id"], pid, doc_id):
            raise InvalidToken
    except InvalidToken:
        raise HTTPException(403, "Download expired. Try again.") from None
    row = db.execute(
        "SELECT filename,ciphertext FROM documents WHERE id=%s AND project_id=%s AND status IN ('ready','needs_ocr')",
        (doc_id, pid),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Document not found.")
    try:
        raw = key.decrypt(bytes(row["ciphertext"]))
        if raw[:16] != doc_id.bytes:
            raise InvalidToken
    except InvalidToken:
        raise HTTPException(503, "Document unavailable.") from None
    return Response(
        raw[16:],
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": "attachment; filename*=UTF-8''" + quote(row["filename"]),
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/{doc_id}/retry")
def retry(doc_id: UUID, pid=Depends(project), db=Depends(connection)):
    if not db.execute(
        """UPDATE documents SET attempts=0, status='queued', due_at=now()
                         WHERE id=%s AND project_id=%s AND status='failed'""",
        (doc_id, pid),
    ).rowcount:
        raise HTTPException(409, "Only failed documents can be retried.")
    return {"status": "queued"}


@router.get("/{doc_id}/pages")
def pages(doc_id: UUID, pid=Depends(project), db=Depends(connection)):
    rows = db.execute(
        """SELECT p.number,p.ciphertext,p.ocr_confidence FROM document_pages p
                         JOIN documents d ON d.id=p.document_id
                         WHERE d.id=%s AND d.project_id=%s AND d.status IN ('ready','needs_ocr')
                         ORDER BY p.number""",
        (doc_id, pid),
    ).fetchall()
    if not rows:
        raise HTTPException(404, "Text unavailable.")
    key = cipher()
    result = []
    for row in rows:
        raw = key.decrypt(bytes(row["ciphertext"]))
        if raw[:20] != doc_id.bytes + row["number"].to_bytes(4, "big"):
            raise HTTPException(503, "Text unavailable.")
        result.append(
            {"number": row["number"], "text": raw[20:].decode(), "confidence": row["ocr_confidence"]}
        )
    return result


@router.get("/{doc_id}/questions")
def questions(doc_id: UUID, pid=Depends(project), db=Depends(connection)):
    if not db.execute(
        """SELECT id FROM documents WHERE id=%s AND project_id=%s
                         AND status IN ('ready','needs_ocr')""",
        (doc_id, pid),
    ).fetchone():
        raise HTTPException(404, "Questions unavailable.")
    return reviews.listing(db, doc_id, pid)


@router.put("/{doc_id}/questions/{ordinal}")
def update_question(
    doc_id: UUID, ordinal: int, review: reviews.Review, pid=Depends(project), db=Depends(connection)
):
    saved = reviews.save(db, doc_id, pid, ordinal, review)
    db.execute(
        """INSERT INTO audit_events(student_id,action,resource)
      SELECT w.owner_id,'edit',%s FROM projects p JOIN workspaces w ON p.workspace_id=w.id WHERE p.id=%s""",
        (doc_id, pid),
    )
    return saved


class Selection(BaseModel):
    pages: list[StrictInt] = Field(min_length=1, max_length=500)


@router.post("/{doc_id}/reprocess", status_code=202)
def reprocess(doc_id: UUID, selection: Selection, pid=Depends(project), db=Depends(connection)):
    row = db.execute(
        """SELECT status,reprocess_pages FROM documents
                        WHERE id=%s AND project_id=%s FOR UPDATE""",
        (doc_id, pid),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Document unavailable.")
    if row["status"] not in ("ready", "needs_ocr") or row["reprocess_pages"]:
        raise HTTPException(409, "Document unavailable for reprocessing.")
    numbers = sorted(set(selection.pages))
    available = {
        r["number"] for r in db.execute("SELECT number FROM document_pages WHERE document_id=%s", (doc_id,))
    }
    if not available.issuperset(numbers):
        raise HTTPException(422, "Select existing pages or sections.")
    db.execute(
        """UPDATE documents SET reprocess_pages=%s, reprocess_failed=false,
                  attempts=0,due_at=now() WHERE id=%s""",
        (numbers, doc_id),
    )
    return {"pages": numbers}


@router.get("/{doc_id}/sources/{source_id}")
def review_source(doc_id: UUID, source_id: UUID, pid=Depends(project), db=Depends(connection)):
    row = db.execute(
        """SELECT s.page_number,s.ciphertext,s.ocr_confidence FROM review_sources s
                         JOIN documents d ON s.document_id=d.id
                         WHERE s.id=%s AND d.id=%s AND d.project_id=%s
                         AND d.status IN ('ready','needs_ocr')""",
        (source_id, doc_id, pid),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Source unavailable.")
    raw = cipher().decrypt(bytes(row["ciphertext"]))
    if raw[:20] != reviews.identity(doc_id, row["page_number"]):
        raise HTTPException(503, "Source unavailable.")
    return {"text": raw[20:].decode(), "confidence": row["ocr_confidence"]}


@router.get("/question-bank")
def question_bank(query: str = "", pid=Depends(project), db=Depends(connection), page=Depends(pagination)):
    from .retrieval import rank

    groups = reviews.question_bank(db, pid)
    return page(rank(query, groups) if query else groups)


@router.get("/{doc_id}/runs")
def history(doc_id: UUID, pid=Depends(project), db=Depends(connection)):
    rows = db.execute(
        """SELECT r.id,r.created_at,r.settings,r.selected FROM extraction_runs r
      JOIN documents d ON d.id=r.document_id WHERE d.id=%s AND d.project_id=%s ORDER BY r.created_at DESC""",
        (doc_id, pid),
    )
    return rows.fetchall()


@router.get("/{doc_id}/runs/{run_id}")
def version(doc_id: UUID, run_id: UUID, pid=Depends(project), db=Depends(connection)):
    row = db.execute(
        """SELECT r.payload FROM extraction_runs r JOIN documents d ON d.id=r.document_id
      WHERE d.id=%s AND d.project_id=%s AND r.id=%s""",
        (doc_id, pid, run_id),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Run unavailable.")
    return reviews.decode(cipher(), row["payload"], doc_id.bytes)

