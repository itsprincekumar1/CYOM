import json
import math
import random
import re
from collections import defaultdict

from fastapi import HTTPException

from . import clean, documents
from .storage import cipher

rng = random.SystemRandom()


def seal(value):
    return cipher().encrypt(json.dumps(value, ensure_ascii=False).encode())


def read(value):
    return json.loads(cipher().decrypt(bytes(value))) if value else []


def signature(q):
    words = " ".join([q["text"], *(s["text"] for s in q["subparts"])]).lower()
    words = re.sub(r"^(?:what is|define|explain)(?: the process of)?\s+", "", words)
    return re.sub(r"\d+(?:\.\d+)?", "#", " ".join(words.split()).rstrip("?. "))


def merge(pool, groups):
    entries = {signature(q): q for q in pool}
    for copies in groups:
        first = copies[0]
        prompt = re.split(r"(?im)^\s*(?:solution|answer key|explanation|page \d+|roll no)\b", first["text"])[
            0
        ]
        for text in re.split(r"\n\s*OR\s*\n", prompt):
            q = {k: first[k] for k in ("section", "options", "subparts")}
            q.update(text=text.strip(), marks=first["marks"] or (1 if q["options"] else 2), frequency=0)
            key = signature(q)
            if not key or re.search(
                r"(?i)\b(?:figure|diagram|graph|map|table) (?:below|above|given)|following (?:figure|diagram|graph|map|table)",
                text,
            ):
                continue
            entries.setdefault(key, q)["frequency"] += len({r["document_id"] for r in copies})
    return list(entries.values())


def sample(pool):
    groups = defaultdict(list)
    for q in pool:
        groups[q["section"], q["marks"]].append(q)
    paper = []
    for group in groups.values():
        group.sort(key=lambda q: rng.random() ** (1 / q["frequency"]), reverse=True)
        for q in group[: max(1, round(40 * len(group) / len(pool)))]:
            options = list(q["options"])
            rng.shuffle(options)
            paper.append(dict(q, options=[dict(o, label=chr(65 + i)) for i, o in enumerate(options)]))
    return paper


def generate(db, c):
    pid = c["project_id"]
    files = db.execute("SELECT id,status FROM documents WHERE project_id=%s FOR UPDATE", (pid,)).fetchall()
    if any(f["status"] not in ("ready", "needs_ocr") for f in files):
        raise HTTPException(409, "Wait for processing or remove failed papers.")
    groups = []
    for file in files:
        rows = clean.extract(documents.pages(file["id"], pid, db), c["subject"])
        if not rows:
            raise HTTPException(422, "Cannot extract questions from one paper. Replace this batch.")
        groups.extend([[dict(q, document_id=file["id"])] for q in rows])
    if files and not groups:
        raise HTTPException(422, "No numbered questions found. Try a clearer paper.")
    pool = merge(read(c["pool"]), groups)
    if not pool:
        raise HTTPException(422, "No usable questions found.")
    questions = sample(pool)
    total = sum(q["marks"] for q in questions)
    row = db.execute(
        """INSERT INTO papers(project_id,snapshot,minutes,marks,question_count)
    VALUES (%s,%s,%s,%s,%s) RETURNING id""",
        (pid, seal(questions), min(180, math.ceil(total * 2.25)), total, len(questions)),
    ).fetchone()
    db.execute(
        "UPDATE student_collections SET pool=%s,question_count=%s WHERE project_id=%s",
        (seal(pool), len(pool), pid),
    )
    db.execute("DELETE FROM documents WHERE project_id=%s", (pid,))
    return row
