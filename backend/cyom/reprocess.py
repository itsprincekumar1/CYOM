"""Merge selected pages under the document lock held by the worker."""

import json

from .questions import parse
from .reviews import decode, identity


def merge(db, doc, selected, pages, key, last):
    old = db.execute(
        """SELECT number,ciphertext,ocr_confidence FROM document_pages
                        WHERE document_id=%s ORDER BY number""",
        (doc,),
    ).fetchall()
    if len(old) != len(pages):
        raise ValueError("Page boundaries changed")
    for row in old:
        number = row["number"]
        if number not in selected:
            raw = key.decrypt(bytes(row["ciphertext"]))
            if raw[:20] != identity(doc, number):
                raise ValueError("Page mismatch")
            pages[number - 1]["text"] = raw[20:].decode()
    if sum(len(p["text"]) for p in pages) > 2_000_000:
        raise ValueError("Extraction limit reached")

    # Only replace machine drafts. Review history and identifiers never move.
    db.execute(
        """DELETE FROM extracted_questions q WHERE document_id=%s
                  AND page_number=ANY(%s) AND NOT EXISTS (
                      SELECT FROM question_reviews r WHERE r.document_id=q.document_id
                      AND r.ordinal=q.ordinal)""",
        (doc, selected),
    )
    protected = {}
    for row in db.execute(
        """SELECT ordinal,page_number,ciphertext,source_id
                             FROM extracted_questions WHERE document_id=%s
                             AND page_number=ANY(%s) ORDER BY ordinal""",
        (doc, selected),
    ):
        number = row["page_number"]
        original = decode(key, row["ciphertext"], b"question:" + identity(doc, row["ordinal"]))
        protected.setdefault(number, []).append(original)

    for number in selected:
        page = pages[number - 1]
        if number in protected:
            missing = db.execute(
                """SELECT FROM extracted_questions WHERE document_id=%s
                                    AND page_number=%s AND source_id IS NULL LIMIT 1""",
                (doc, number),
            ).fetchone()
            if missing is not None:
                snapshot = db.execute(
                    """INSERT INTO review_sources
                    (document_id,page_number,ciphertext,ocr_confidence)
                    SELECT document_id,number,ciphertext,ocr_confidence FROM document_pages
                    WHERE document_id=%s AND number=%s RETURNING id""",
                    (doc, number),
                ).fetchone()
                db.execute(
                    """UPDATE extracted_questions SET source_id=%s WHERE document_id=%s
                              AND page_number=%s AND source_id IS NULL""",
                    (snapshot["id"], doc, number),
                )
        db.execute(
            """UPDATE document_pages SET ciphertext=%s,ocr_confidence=%s
                      WHERE document_id=%s AND number=%s""",
            (key.encrypt(identity(doc, number) + page["text"].encode()), page["confidence"], doc, number),
        )

    # Parse with the original surrounding context, including later answer keys.
    for question in parse(pages):
        number = question["page"]
        if number not in selected:
            continue
        candidates = protected.get(number, [])
        match = next(
            (
                q
                for q in candidates
                if q["number"] == question["number"] and q["section"] == question["section"]
            ),
            None,
        )
        if not match:
            match = next((q for q in candidates if q["text"] and q["text"] == question["text"]), None)
        if match:
            candidates.remove(match)
            continue
        last += 1
        encrypted = key.encrypt(b"question:" + identity(doc, last) + json.dumps(question).encode())
        db.execute(
            """INSERT INTO extracted_questions(document_id,page_number,ordinal,ciphertext)
                      VALUES (%s,%s,%s,%s)""",
            (doc, number, last, encrypted),
        )
    return last
