import pytest
from fastapi import HTTPException

from cyom.clean import extract
from cyom.papers import merge


def test_filter():
    pages = [
        {
            "text": "Mathematics\nGeneral instructions\n1. All questions are compulsory\nSection A\n2. Find x if x=4.\nPage 2\nOR\nSolve for y.\nSolution: y=2\nSecret explanation\n3. Factorize x+1.\nAnswer key\n1. X"
        }
    ]
    assert [x["text"] for x in extract(pages, "Mathematics")] == [
        "Find x if x=4.",
        "Solve for y.",
        "Factorize x+1.",
    ]
    with pytest.raises(HTTPException):
        extract(pages, "English")
    with pytest.raises(HTTPException):
        extract([{"text": "1. Define photosynthesis."}], "Mathematics")


def test_frequency():
    rows = [
        dict(q, document_id=i)
        for i, q in enumerate(
            extract(
                [
                    {
                        "text": "What is photosynthesis?\nDefine photosynthesis.\nExplain the process of photosynthesis."
                    }
                ],
                "Science",
            )
        )
    ]
    pool = merge([], [[x] for x in rows])
    assert len(pool) == 1 and pool[0]["frequency"] == 3
