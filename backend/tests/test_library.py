import pytest

from cyom.content import validate
from cyom.preflight import check


def test_release_validation():
    question = dict(section="A", text="Solve x + 1 = 4.", marks=2)
    paper = dict(
        id="term",
        title="Synthetic",
        board="Bihar",
        grade=7,
        subject="Mathematics",
        minutes=10,
        syllabus="Equations",
        type="unit",
        difficulty="mixed",
        questions=[question],
        template=True,
        approved=True,
    )
    assert not any(check({}, {}).values())
    assert validate([dict(paper, approved=False)]) == {}
    assert validate([paper])["term"]["questions"][0]["options"] == []
    for bad in [
        dict(paper, grade=5),
        dict(paper, questions=[]),
        dict(paper, questions=[dict(question, answer="x=3")]),
        dict(paper, questions=[dict(question, text="Use the diagram below.")]),
    ]:
        with pytest.raises(ValueError):
            validate([bad])
    with pytest.raises(ValueError):
        validate([paper, dict(paper, id="second")])
