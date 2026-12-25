"""Owner-scoped, append-only revisions referencing immutable extracted questions."""

import json
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import bank
from .storage import cipher


class Part(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    label: str = Field(min_length=1, max_length=32)
    text: str = Field(min_length=1, max_length=10000)


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)
    revision: int = Field(ge=0, le=2147483646)
    tags: bank.Tags | None = None
    confirmed: bool = Field(strict=True)
    number: str = Field(min_length=1, max_length=40)
    section: str = Field(max_length=500)
    text: str = Field(max_length=50000)
    options: list[Part] = Field(max_length=50)
    subparts: list[Part] = Field(max_length=100)
    marks: float | None = Field(ge=0, le=100000)
    answer: str | None = Field(max_length=10000)

    @model_validator(mode="after")
    def check_content(self):
        if not self.text and not self.subparts:
            raise ValueError("Missing question")
        for parts in [self.options, self.subparts]:
            if len({part.label.casefold() for part in parts}) != len(parts):
                raise ValueError("Duplicate labels")
        if self.confirmed and len(self.options) == 1:
            raise ValueError("Incomplete options")
        return self


def identity(doc, ordinal):
    return doc.bytes + ordinal.to_bytes(4, "big")


def decode(key, encrypted, prefix):
    raw = key.decrypt(bytes(encrypted))
    if not raw.startswith(prefix):
        raise HTTPException(503, "Question unavailable.")
    return json.loads(raw[len(prefix) :])


def present(key, doc, row):
    ordinal = row["ordinal"]
    ref = identity(doc, ordinal)
    original = decode(key, row["ciphertext"], b"question:" + ref)
    revision = row["revision"] or 0
    latest = {"confirmed": False}
    if revision:
        prefix = b"review:" + ref + revision.to_bytes(4, "big")
        latest = decode(key, row["edited"], prefix)
    if not latest.get("tags"):
        latest["tags"] = bank.defaults({**original, **latest})
    return {
        **original,
        **latest,
        "ordinal": ordinal,
        "revision": revision,
        "source_id": row["source_id"],
        "original": original,
        "document_id": doc,
    }


SELECT = """
    SELECT d.filename,d.id AS document_id,q.ordinal,q.source_id,q.ciphertext,r.revision,r.edited FROM extracted_questions q
    JOIN documents d ON d.id=q.document_id
    LEFT JOIN LATERAL (
        SELECT revision,ciphertext AS edited FROM question_reviews
        WHERE document_id=q.document_id AND ordinal=q.ordinal
        ORDER BY revision DESC LIMIT 1
    ) r ON true
    WHERE d.project_id=%s AND d.status IN ('ready','needs_ocr')
"""


def listing(db, doc: UUID, project):
    key = cipher()
    rows = db.execute(SELECT + " AND d.id=%s ORDER BY q.ordinal", (project, doc))
    return sorted((present(key, doc, row) for row in rows), key=lambda q: (q["page"], q["line"]))


def save(db, doc: UUID, project, ordinal, review):
    state = db.execute(
        "SELECT reprocess_pages FROM documents WHERE id=%s AND project_id=%s FOR UPDATE", (doc, project)
    ).fetchone()
    if state and state["reprocess_pages"]:
        raise HTTPException(409, "Reprocessing in progress. Reopen the review when it finishes.")
    args = (project, doc, ordinal)
    row = db.execute(SELECT + " AND d.id=%s AND q.ordinal=%s", args).fetchone()
    if not row:
        raise HTTPException(404, "Question unavailable.")
    conflict = HTTPException(409, "This question changed. Reopen the review to load the latest version.")
    if (row["revision"] or 0) != review.revision:
        raise conflict
    key = cipher()
    if review.tags is None:
        previous = present(key, doc, row)
        review.tags = bank.Tags(**previous["tags"])
    revision = review.revision + 1
    prefix = b"review:" + identity(doc, ordinal) + revision.to_bytes(4, "big")
    encrypted = key.encrypt(prefix + review.model_dump_json(exclude={"revision"}).encode())
    if not db.execute(
        """INSERT INTO question_reviews(document_id,ordinal,revision,ciphertext)
                         VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
        (doc, ordinal, revision, encrypted),
    ).rowcount:
        raise conflict
    return present(key, doc, dict(row, revision=revision, edited=encrypted))


def question_bank(db, project):
    key = cipher()
    rows = db.execute(SELECT + " ORDER BY d.created_at,d.id,q.page_number,q.ordinal", (project,))
    return bank.group(dict(present(key, row["document_id"], row), filename=row["filename"]) for row in rows)
