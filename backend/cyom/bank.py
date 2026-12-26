"""Build an owner-scoped bank from the latest encrypted revisions."""

import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Tags(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    subject: str = Field(default="", max_length=100)
    topic: str = Field(default="", max_length=120)
    chapter: str = Field(default="", max_length=120)
    format: Literal[
        "",
        "MCQ",
        "Multiple select",
        "Numerical",
        "Short answer",
        "Long answer",
        "True/false",
        "Multipart",
        "Other",
    ] = ""
    difficulty: Literal["", "Easy", "Medium", "Hard"] = ""


def defaults(question):
    fmt = "MCQ" if question["options"] else "Multipart" if question["subparts"] else ""
    return Tags(format=fmt).model_dump()


def normalize(value):
    # Preserve case, signs, exponents, and units, which can change the answer.
    return " ".join(unicodedata.normalize("NFC", value).split())


def signature(question):
    prompt = normalize(question["text"])
    parts = tuple(normalize(p["text"]) for p in question["subparts"])
    options = tuple(sorted(normalize(p["text"]) for p in question["options"]))
    if not prompt and not any(parts):
        return question["document_id"], question["ordinal"]
    return prompt, parts, options


def group(questions):
    groups = {}
    for q in questions:
        entry = groups.setdefault(signature(q), [])
        entry.append(
            {
                k: q.get(k, "")
                for k in (
                    "filename",
                    "document_id",
                    "ordinal",
                    "section",
                    "explanation",
                    "number",
                    "page",
                    "line",
                    "revision",
                    "confirmed",
                    "tags",
                    "answer",
                    "marks",
                    "options",
                    "subparts",
                    "text",
                )
            }
        )
    for copies in groups.values():
        copies.sort(key=lambda q: (not q["confirmed"], not q["revision"]))
    return list(groups.values())
