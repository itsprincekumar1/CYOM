import pytest
from fastapi import HTTPException

from cyom import clean, papers


def test_font_failures_are_detected_before_generation():
    damaged = "H$ Ho$ go_r"
    with pytest.raises(HTTPException, match="Unreadable PDF font"):
        clean.extract([{"text": "Mathematics\n1. " + damaged}], "Mathematics")
    assert clean.damaged([dict(text="Find x", options=[dict(text=damaged)])])
    assert clean.damaged([dict(text="(cid:104) + (cid:42)")])
    assert not clean.damaged([dict(text="Solve $x_1+x_2+x_3=5$.")])
    assert not clean.damaged([dict(text="त्रिभुज का क्षेत्रफल ज्ञात कीजिए।")])
    rows = clean.extract([{"text": "Mathematics\n1. 15\n2. Find x if x + 4 = 5."}], "Mathematics")
    assert [q["text"] for q in rows] == ["Find x if x + 4 = 5."]


def test_paired_variants_fill_each_position_once():
    pool = [
        dict(
            text=f"Item {n} version {v}",
            marks=2 if n <= 6 else 3 if n <= 10 else 4,
            section="ABC"[(n > 6) + (n > 10)],
            source_slot=n,
            paired=True,
            frequency=1,
            options=[],
            subparts=[],
        )
        for n in range(1, 15)
        for v in range(3)
    ]
    exam, minutes = papers.assemble(pool, {"subject": "Mathematics"})
    assert sorted(q["source_slot"] for q in exam) == list(range(1, 15))
    assert sum(q["marks"] for q in exam) == 40
    assert minutes == 120
