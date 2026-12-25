import json
from hashlib import sha256
from urllib.parse import quote, unquote
from uuid import UUID, uuid4

from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Depends, HTTPException, Request, Response

from .accounts import connection, current, guard, owned
from .storage import MAX_BYTES, cipher, check_header

router = APIRouter(
    prefix="/workspaces/{workspace_id}/projects/{project_id}/documents",
    dependencies=[Depends(guard)],
)


def project(project_id: UUID, space=Depends(owned), db=Depends(connection)):
    if not db.execute("SELECT id FROM projects WHERE id=%s AND workspace_id=%s",
                      (project_id, space["id"])).fetchone():
        raise HTTPException(404, "Project not found.")
    return project_id


async def upload_body(request: Request, authorized=Depends(project)):
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Each file must be 8 MiB or smaller.")
        data.extend(chunk)
    return bytes(data)


@router.get("")
def listing(pid=Depends(project), db=Depends(connection)):
    return db.execute(
        """SELECT id,filename,size_bytes,created_at,status FROM documents
           WHERE project_id=%s ORDER BY created_at DESC""", (pid,)
    ).fetchall()


@router.post("", status_code=201)
def upload(request: Request, response: Response, data=Depends(upload_body),
           pid=Depends(project), db=Depends(connection)):
    filename = unquote(request.headers.get("x-filename", "")).strip()
    check_header(filename, data)
    checksum = sha256(data).digest()
    doc_id = uuid4()
    encrypted = cipher().encrypt(doc_id.bytes + data)
    record = db.execute(
        """INSERT INTO documents(id,project_id,filename,size_bytes,checksum,ciphertext)
           VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (project_id,checksum) DO NOTHING
           RETURNING id,filename,size_bytes,created_at,status""",
        (doc_id, pid, filename, len(data), checksum, encrypted)
    ).fetchone()
    if not record:
        response.status_code = 200
        record = db.execute(
            """SELECT id,filename,size_bytes,created_at,status FROM documents
               WHERE project_id=%s AND checksum=%s""", (pid, checksum)
        ).fetchone()
    return record


def grant(uid, pid, doc_id):
    return b"download:" + uid.bytes + pid.bytes + doc_id.bytes


@router.post("/{doc_id}/ticket")
def ticket(doc_id: UUID, pid=Depends(project), user=Depends(current), db=Depends(connection)):
    if not db.execute("SELECT id FROM documents WHERE id=%s AND project_id=%s AND status IN ('ready','needs_ocr')",
                      (doc_id, pid)).fetchone():
        raise HTTPException(404, "Document not found.")
    return {"ticket": cipher().encrypt(grant(user["id"], pid, doc_id)).decode()}


@router.post("/{doc_id}/download")
def download(doc_id: UUID, request: Request, pid=Depends(project),
             user=Depends(current), db=Depends(connection)):
    key = cipher()
    try:
        token = key.decrypt(request.headers.get("x-ticket", "").encode(), ttl=60)
        if token != grant(user["id"], pid, doc_id):
            raise InvalidToken
    except InvalidToken:
        raise HTTPException(403, "Download expired. Try again.") from None
    row = db.execute("SELECT filename,ciphertext FROM documents WHERE id=%s AND project_id=%s AND status IN ('ready','needs_ocr')",
                     (doc_id, pid)).fetchone()
    if not row:
        raise HTTPException(404, "Document not found.")
    try:
        raw = key.decrypt(bytes(row["ciphertext"]))
        if raw[:16] != doc_id.bytes:
            raise InvalidToken
    except InvalidToken:
        raise HTTPException(503, "Document unavailable.") from None
    return Response(raw[16:], media_type="application/octet-stream", headers={
        "Content-Disposition": "attachment; filename*=UTF-8''" + quote(row["filename"]),
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
    })


@router.post("/{doc_id}/retry")
def retry(doc_id: UUID, pid=Depends(project), db=Depends(connection)):
    if not db.execute("""UPDATE documents SET attempts=0, status='queued', due_at=now()
                         WHERE id=%s AND project_id=%s AND status='failed'""",
                      (doc_id, pid)).rowcount:
        raise HTTPException(409, "Only failed documents can be retried.")
    return {"status": "queued"}


@router.get("/{doc_id}/pages")
def pages(doc_id: UUID, pid=Depends(project), db=Depends(connection)):
    rows = db.execute("""SELECT p.number,p.ciphertext,p.ocr_confidence FROM document_pages p
                         JOIN documents d ON d.id=p.document_id
                         WHERE d.id=%s AND d.project_id=%s AND d.status IN ('ready','needs_ocr')
                         ORDER BY p.number""", (doc_id, pid)).fetchall()
    if not rows:
        raise HTTPException(404, "Text unavailable.")
    key = cipher()
    result = []
    for row in rows:
        raw = key.decrypt(bytes(row["ciphertext"]))
        if raw[:20] != doc_id.bytes + row["number"].to_bytes(4, "big"):
            raise HTTPException(503, "Text unavailable.")
        result.append({"number": row["number"], "text": raw[20:].decode(), "confidence": row["ocr_confidence"]})
    return result


@router.get("/{doc_id}/questions")
def questions(doc_id: UUID, pid=Depends(project), db=Depends(connection)):
    if not db.execute("""SELECT id FROM documents WHERE id=%s AND project_id=%s
                         AND status IN ('ready','needs_ocr')""", (doc_id, pid)).fetchone():
        raise HTTPException(404, "Questions unavailable.")
    key = cipher()
    result = []
    for row in db.execute("""SELECT ordinal,ciphertext FROM extracted_questions
                             WHERE document_id=%s ORDER BY ordinal""", (doc_id,)):
        raw = key.decrypt(bytes(row["ciphertext"]))
        prefix = b"question:" + doc_id.bytes + row["ordinal"].to_bytes(4, "big")
        if not raw.startswith(prefix):
            raise HTTPException(503, "Question unavailable.")
        result.append(json.loads(raw[len(prefix):]))
    return result
