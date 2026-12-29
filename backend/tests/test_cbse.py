"""Synthetic checks and optional real-layout integration with private local PDFs."""

import os
from pathlib import Path

import pytest

from cyom import cbse, evaluate, papers
from cyom.extract import extract
from cyom.similarity import consolidate


def test_fallback_for_other_pdfs():
    assert cbse.extract(b"", [{"text": "Independent class 10 assessment"}]) is None


def test_sparse_local_grading(monkeypatch):
    monkeypatch.setenv("CYOM_AI_PROVIDER", "ollama")
    monkeypatch.setattr(evaluate, "complete", lambda *a, **kw: '{"numbers":[4],"uncertain":false}')

    def batch(numbered, pages, context, review):
        assert [n for n, q in numbered] == [4]
        return [
            evaluate.Mark(
                number=4,
                awarded=1,
                status="correct",
                chapter="Test",
                difficulty="easy",
                explanation="Correct",
            )
        ]

    monkeypatch.setattr(evaluate, "batch", batch)
    questions = [dict(marks=1, options=[]) for _ in range(39)]
    first = evaluate.assess(questions, [{}], [])
    assert [m.number for m in first if m.status == "correct"] == [4]
    assert evaluate.score(questions, first, first)["maximum"] == 39
    monkeypatch.setattr(evaluate, "complete", lambda *a, **kw: '{"numbers":[],"uncertain":true}')
    with pytest.raises(ValueError):
        evaluate.assess(questions, [{}] * 7, [])


@pytest.mark.skipif(not os.getenv("CYOM_CBSE_DIR"), reason="requires official Class X sample PDFs")
@pytest.mark.parametrize(
    "filename,subject,size,slots",
    [
        ("MathsStandard-SQP.pdf", "Mathematics", 44, 38),
        ("Science-SQP.pdf", "Science", 39, 39),
    ],
)
def test_cbse_layout(filename, subject, size, slots):
    rows = extract((Path(os.environ["CYOM_CBSE_DIR"]) / filename).read_bytes(), "pdf")["board_rows"]
    assert len(rows) == size
    assert all(r["figure"].startswith("data:image/jpeg;base64,") and r["text"] for r in rows)
    assert all(
        "General Instructions" not in r["text"] and "Assessment Pattern" not in r["text"] for r in rows
    )
    assert all(len(r["options"]) == 4 for r in rows if "Assertion" in r["text"])
    pool = consolidate([], [[dict(row, document_id=1)] for row in rows])
    assert len(pool) == size
    exam, duration = papers.assemble(pool, dict(subject=subject, grade=10, board="CBSE"))
    assert {q["source_slot"] for q in exam} == set(range(1, slots + 1))
    assert len(exam) == slots and duration == 180 and sum(q["marks"] for q in exam) == 80
