import json

import httpx
import pytest

from cyom.builder import duration, variation
from cyom.grading import estimate, grade, map_sheet
from cyom.retrieval import rank


@pytest.mark.parametrize(
    "value,state",
    [
        ("0.5", "correct"),
        ("1/2", "correct"),
        ("5e-1", "correct"),
        ("51%", "correct"),
        ("52%", "incorrect"),
        ("1/0", "review"),
        ("", "unanswered"),
    ],
)
def test_tolerance(value, state):
    question = dict(answer="50%", marks=1, options=[], tags={"format": "Numerical"})
    assert grade(question, value, dict(tolerance=0.01, penalty=0.5))[0] == state


def test_local_estimate_contract(monkeypatch):
    monkeypatch.setenv("CYOM_LOCAL_MODEL", "test")
    result = dict(confidence=0.6, correctness=1, coverage=0.5, reason="Partially addressed", evidence="red")

    def local(self, url, **kwargs):
        assert url.startswith("http://127.0.0.1:")
        return httpx.Response(200, json={"response": json.dumps(result)}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.Client, "post", local)
    q = dict(text="Name two colours", answer="red and green", marks=10)
    assert estimate(q, "red")["points"] == 8.5
    with pytest.raises(ValueError):
        estimate(q, "blue")


def test_source_variation_and_retrieval():
    q = dict(
        text="Define gravitational force",
        tags={"format": "MCQ"},
        subparts=[],
        options=[dict(label="A", text="Attraction")],
        answer="A",
        filename="test.pdf",
        page=2,
    )
    derived = variation(q)
    assert derived["answer"] == "Attraction" and derived["page"] == 2
    assert rank("gravity", [[q]]) == [[q]]
    assert not variation(dict(q, answer="B"))
    assert duration("Time: 1 hour 30 minutes") == 90
    assert duration("Time: 8000 hours") is None


def test_answer_mapping():
    mapped = map_sheet([{"text": "1. A\n2(a) red\n(b) blue\n3. B"}], [{}, {}])
    assert mapped == {"0": "A", "1": "(a) red\n(b) blue"}
