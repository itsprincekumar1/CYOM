import json
import math
import random
import re
from collections import defaultdict

from fastapi import HTTPException

from . import clean, documents
from .figures import required
from .similarity import consolidate as merge
from .storage import cipher

rng = random.SystemRandom()


def seal(value):
    return cipher().encrypt(json.dumps(value, ensure_ascii=False).encode())


def read(value):
    return json.loads(cipher().decrypt(bytes(value))) if value else []


def order_paper(rows):
    groups = defaultdict(list)
    for q in rows:
        groups[q["section"], q["marks"]].append(q)
    for items in groups.values():
        rng.shuffle(items)
    output = []
    for slot in rows:
        q = groups[slot["section"], slot["marks"]].pop()
        options = list(q["options"])
        rng.shuffle(options)
        output.append(dict(q, options=[dict(o, label=chr(65 + i)) for i, o in enumerate(options)]))
    return output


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


def cbse_maths(pool):
    """2026–27 Class X Mathematics 041/241. Only use the pattern if all slots fit."""
    groups = defaultdict(list)
    for q in pool:
        section = re.fullmatch(r"section\s*[-–—:]?\s*([a-e])", q["section"], re.I)
        if q["section"] and not section:
            continue
        marks = q["marks"]
        if marks == 1 and len(q["options"]) == 4:
            kind = "assertion" if re.search(r"\bassertion\b", q["text"], re.I) else "mcq"
        elif not q["options"] and marks in (2, 3, 5):
            kind = "written"
        elif marks == 4 and len(q["subparts"]) >= 3:
            kind = "case"
        else:
            continue
        groups[marks, kind, section[1].upper() if section else ""].append(q)
    result = []
    for letter, marks, kind, count in (
        ("A", 1, "mcq", 18),
        ("A", 1, "assertion", 2),
        ("B", 2, "written", 5),
        ("C", 3, "written", 6),
        ("D", 5, "written", 4),
        ("E", 4, "case", 3),
    ):
        candidates = groups[marks, kind, letter] + groups[marks, kind, ""]
        if len(candidates) < count:
            return None
        candidates.sort(key=lambda q: rng.random() ** (1 / q["frequency"]), reverse=True)
        result.extend(dict(q, section="Section " + letter) for q in order_paper(candidates[:count]))
    return result, 180


def assemble(pool, c):
    from .catalog import approved

    if pool and all(q.get("visual") for q in pool):
        slots = defaultdict(list)
        for q in pool:
            slots[q["source_slot"]].append(q)
        chosen = [
            rng.choices(group, weights=[q["frequency"] for q in group])[0]
            for _, group in sorted(slots.items())
        ]
        minutes = max(q.get("minutes", 0) for q in chosen)
        return order_paper(chosen), minutes or min(180, math.ceil(sum(q["marks"] for q in chosen) * 2.25))
    if pool and all(q.get("paired") for q in pool):
        slots = defaultdict(list)
        for q in pool:
            slots[q["source_slot"]].append(q)
        if set(slots) == set(range(1, 15)):
            choices = [
                rng.choices(group, weights=[q["frequency"] for q in group])[0]
                for _, group in sorted(slots.items())
            ]
            return order_paper(choices), 120

    matches = [
        r
        for r in approved().values()
        if r.get("template")
        and (r["board"], r["grade"], r["subject"]) == (c.get("board"), c.get("grade"), c["subject"])
    ]
    for subject, count in (("Mathematics", 38), ("Science", 39)):
        if c.get("board") == "CBSE" and c.get("grade") == 10 and c["subject"] == subject:
            slots = defaultdict(list)
            for q in pool:
                if q.get("facsimile") == subject and not q.get("paired") and not q.get("visual"):
                    slots[q["source_slot"]].append(q)
            if sum(map(len, slots.values())) == len(pool) and set(slots) == set(range(1, count + 1)):
                return order_paper([rng.choice(slots[n]) for n in sorted(slots)]), 180
    if not matches:
        if c.get("board") == "CBSE" and c.get("grade") == 10 and c["subject"] == "Mathematics":
            paper = cbse_maths(pool)
            if paper:
                return paper
        questions = sample(pool)
        return questions, min(180, math.ceil(sum(q["marks"] for q in questions) * 2.25))
    template = matches[0]
    available = list(pool)
    result = []
    for slot in template["questions"]:
        candidates = [
            q
            for q in available
            if q["marks"] == slot["marks"]
            and bool(q["options"]) == bool(slot["options"])
            and (not q["section"] or q["section"].casefold() == slot["section"].casefold())
        ]
        if candidates:
            candidates = [q for q in candidates if q["section"]] or candidates
            chosen = rng.choices(candidates, weights=[q["frequency"] for q in candidates])[0]
            available.remove(chosen)
            result.append(dict(sample([chosen])[0], section=slot["section"]))
    if not result:
        raise HTTPException(422, "No questions match the approved sections and marks. Add another paper.")
    share = sum(q["marks"] for q in result) / sum(q["marks"] for q in template["questions"])
    return result, math.ceil(template["minutes"] * share)


def generate(db, c, *, frequent=False):
    pid = c["project_id"]
    files = db.execute("SELECT id,status FROM documents WHERE project_id=%s FOR UPDATE", (pid,)).fetchall()
    if any(f["status"] not in ("ready", "needs_ocr") for f in files):
        raise HTTPException(409, "Wait for processing or remove failed papers.")
    groups = []
    excluded = 0
    for file in files:
        pages = documents.pages(file["id"], pid, db)
        record = db.execute(
            "SELECT payload FROM extraction_runs WHERE document_id=%s ORDER BY created_at DESC LIMIT 1",
            (file["id"],),
        ).fetchone()
        payload = {}
        if record:
            raw = cipher().decrypt(bytes(record["payload"]))
            if raw[:16] != file["id"].bytes:
                raise HTTPException(503, "Source unavailable.")
            payload = json.loads(raw[16:])
        rows = payload.get("board_rows")
        if not rows and payload.get("visual_required"):
            raise HTTPException(422, "Question images could not be verified. No mock was created.")
        if rows and rows[0]["facsimile"] != c["subject"]:
            raise HTTPException(422, "Paper does not match the selected subject.")
        if (
            not rows
            and any(p.get("confidence") is not None for p in pages)
            and any(clean.fragment({"text": p["text"]}) for p in pages if p["text"].strip())
        ):
            raise HTTPException(
                422,
                "We could not verify the scanned questions. No mock was created. Your upload is still available.",
            )
        rows = rows or clean.extract(pages, c["subject"])
        if not rows:
            raise HTTPException(422, "Cannot extract questions from one paper. Replace this batch.")
        figures = payload.get("figures", {})
        for q in rows:
            if clean.fragment(q):
                excluded += 1
                continue
            if not q.get("figure") and required(q["text"]):
                if q["text"] not in figures:
                    excluded += 1
                    continue
                q["figure"] = figures[q["text"]]
            groups.append([dict(q, document_id=file["id"])])
    if files and not groups:
        raise HTTPException(422, "No numbered questions found. Try a clearer paper.")
    previous = read(c["pool"])
    if clean.damaged(previous):
        raise HTTPException(422, clean.REUPLOAD)
    pool = merge(previous, groups)
    duplicates = len(groups) + len(previous) - len(pool)
    if not pool:
        raise HTTPException(422, "No usable questions found.")
    candidates = [q for q in pool if q["frequency"] >= 2] if frequent else pool
    if not candidates:
        raise HTTPException(422, "No repeated questions yet. Add another paper or generate a regular mock.")
    questions, minutes = assemble(candidates, c)
    total = sum(q["marks"] for q in questions)
    row = db.execute(
        """INSERT INTO papers(project_id,snapshot,minutes,marks,question_count)
    VALUES (%s,%s,%s,%s,%s) RETURNING id""",
        (pid, seal(questions), minutes, total, len(questions)),
    ).fetchone()
    db.execute(
        "UPDATE student_collections SET pool=%s,question_count=%s WHERE project_id=%s",
        (seal(pool), len(pool), pid),
    )
    db.execute("DELETE FROM documents WHERE project_id=%s", (pid,))
    return dict(
        row, excluded=excluded, identified=len(groups) + excluded, duplicates=duplicates, unique=len(pool)
    )
