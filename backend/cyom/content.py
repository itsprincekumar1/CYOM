"""Review-time and runtime checks for predefined exams."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool

from .figures import required


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class Part(Record):
    text: str = Field(min_length=1, max_length=10000)
    label: str = Field(min_length=1, max_length=16)


class Question(Record):
    text: str = Field(min_length=1, max_length=50000)
    section: str = Field(min_length=1, max_length=100)
    marks: float = Field(gt=0, le=1000)
    subparts: list[Part] = Field(default_factory=list, max_length=100)
    options: list[Part] = Field(default_factory=list, max_length=26)
    figure: str | None = Field(
        default=None, pattern=r"^data:image/png;base64,[a-zA-Z0-9+/]+=*$", max_length=700000
    )


class Paper(Record):
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    title: str = Field(min_length=1, max_length=120)
    subject: str = Field(min_length=1, max_length=120)
    grade: int = Field(ge=6, le=12)
    board: Literal["CBSE", "ICSE/ISC", "Bihar", "UP", "MP"]
    minutes: int = Field(ge=1, le=480)
    type: str = Field(min_length=1)
    difficulty: str = Field(min_length=1)
    syllabus: str = Field(min_length=1)
    calculator: StrictBool = False
    template: StrictBool = False
    approved: StrictBool
    questions: list[Question] = Field(min_length=1, max_length=500)


def validate(rows):
    result = {}
    templates = set()
    for row in rows:
        if row.get("approved") is not True:
            continue
        paper = Paper.model_validate(row)
        key = (paper.board, paper.grade, paper.subject.casefold())
        if paper.id in result or (paper.template and key in templates):
            raise ValueError("Duplicate paper ID or template")
        if paper.template:
            templates.add(key)
        for q in paper.questions:
            if len(q.options) == 1 or len({o.label for o in q.options}) != len(q.options):
                raise ValueError("Check answer options")
            if required(q.text) and not q.figure:
                raise ValueError("Missing reference diagram")
        result[paper.id] = paper.model_dump(exclude_none=True)
    return result
