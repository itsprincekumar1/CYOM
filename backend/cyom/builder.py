import re
import secrets
from statistics import mean

from fastapi import HTTPException
from pydantic import BaseModel, Field

from . import reviews
from .retrieval import embed, score
from .storage import cipher


class Settings(BaseModel):
    title: str = Field(default="Practice exam", min_length=1, max_length=120)
    count: int = Field(default=10, ge=1, le=200)
    minutes: int = Field(default=30, ge=1, le=480)
    query: str = Field(default="", max_length=200)
    topics: list[str] = Field(default_factory=list, max_length=100)
    formats: list[str] = Field(default_factory=list, max_length=12)
    difficulty: str = ""
    subject: str = ""
    chapter: str = ""
    quotas: dict[str, int] = Field(default_factory=dict, max_length=50)
    marks: float | None = Field(default=None, gt=0, le=10000, allow_inf_nan=False)
    penalty: float = Field(default=0, ge=0, le=10000, allow_inf_nan=False)
    tolerance: float = Field(default=0, ge=0, le=10000, allow_inf_nan=False)
    shuffle: bool = True
    related: bool = False
    answer_key: bool = True
    confirmed_only: bool = False


def duration(text):
    match = re.search(
        r"(?:duration|time(?: allowed)?)\s*[:=-]?\s*(\d+(?:\.\d+)?)\s*(hours?|hrs?|h|minutes?|mins?)\b",
        text,
        re.I,
    )
    if match and len(match[1]) < 8:
        hours = match[2].lower().startswith("h")
        value = round(float(match[1]) * (60 if hours else 1))
        if hours:
            extra = re.match(r"\s*(\d{1,2})\s*min", text[match.end() :], re.I)
            if extra and int(extra[1]) < 60:
                value += int(extra[1])
        if 1 <= value <= 480:
            return value


def preset(db, pid):
    rows = db.execute(
        """SELECT d.id,d.filename,p.ciphertext FROM documents d JOIN document_pages p
                      ON d.id=p.document_id AND p.number=1 WHERE d.project_id=%s AND d.status IN ('ready','needs_ocr')
                      ORDER BY d.created_at""",
        (pid,),
    ).fetchall()
    papers = []
    groups = reviews.question_bank(db, pid)
    key = cipher()
    for row in rows:
        content = key.decrypt(bytes(row["ciphertext"]))
        if content[:20] != reviews.identity(row["id"], 1):
            raise HTTPException(503, "Source unavailable.")
        qs = [q for group in groups for q in group if q["document_id"] == row["id"]]
        marks = [q["marks"] for q in qs if q["marks"] and 0 < q["marks"] <= 10000]
        papers.append(
            dict(
                name=row["filename"],
                minutes=duration(content[20:].decode()[:2000]),
                count=len(qs),
                marks=round(mean(marks), 2) if marks else None,
                formats=sorted({q["tags"]["format"] for q in qs if q["tags"]["format"]}),
            )
        )

    def average(field, fallback):
        values = [p[field] for p in papers if p[field]]
        if len(values) >= 3:
            from statistics import median

            middle = median(values)
            values = [v for v in values if middle / 3 <= v <= middle * 3]
        return mean(values) if values else fallback

    return dict(
        papers=papers,
        count=min(200, len(groups), round(average("count", 10))),
        minutes=round(average("minutes", 30)),
        marks=round(average("marks", 1), 2),
        tags={
            k: sorted({q["tags"][k] for g in groups for q in g if q["tags"][k]})
            for k in ("difficulty", "topic", "chapter", "subject", "format")
        },
    )


def matches(q, s):
    t = q["tags"]
    return (
        (not s.confirmed_only or q["confirmed"])
        and (not s.formats or t["format"] in s.formats)
        and (not s.topics or t["topic"] in s.topics)
        and all(not getattr(s, k) or getattr(s, k) == t[k] for k in ("subject", "difficulty", "chapter"))
    )


def variation(q):
    # A recall exercise uses the original question and resolved key, without distractors.
    label = (q["answer"] or "").strip("(). ").casefold()
    choices = [p for p in q["options"] if p["label"].casefold() == label]
    if len(choices) != 1 or q["subparts"] or not q["text"] or not choices[0]["text"]:
        return None
    if re.search(
        r"\b(?:above|following|below|which of|all of|none of)\b", q["text"] + " " + choices[0]["text"], re.I
    ):
        return None
    return dict(
        q,
        text="Answer from memory: " + q["text"],
        options=[],
        answer=choices[0]["text"],
        tags={**q["tags"], "format": "Short answer"},
        related=True,
        generated_exact=True,
    )


def generate(db, pid, s):
    candidates = []
    query = embed(s.query)
    for group in reviews.question_bank(db, pid):
        q = next((q for q in group if matches(q, s) and (q["text"] or q["subparts"])), None)
        if q:
            candidates.append(dict(q, related=False, marks=s.marks or q["marks"] or 1))
    if s.shuffle:
        secrets.SystemRandom().shuffle(candidates)
    if query:
        candidates.sort(key=lambda q: -score(query, q))
    chosen = []
    if any(v < 0 for v in s.quotas.values()) or sum(s.quotas.values()) > s.count:
        raise HTTPException(422, "Check topic quotas against the question count.")
    for topic, n in s.quotas.items():
        subset = [q for q in candidates if q["tags"]["topic"] == topic][:n]
        if len(subset) < n:
            raise HTTPException(409, "Not enough questions for " + topic)
        chosen.extend(subset)
    chosen.extend([q for q in candidates if q not in chosen][: s.count - len(chosen)])
    if len(chosen) != s.count:
        raise HTTPException(409, f"Only {len(chosen)} distinct matching questions available.")
    if s.related and (not s.formats or "Short answer" in s.formats):
        for i, q in enumerate(chosen):
            if q["confirmed"] and (item := variation(q)):
                chosen[i] = item
                break
    return chosen
