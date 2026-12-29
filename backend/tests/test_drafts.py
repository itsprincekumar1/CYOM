import json
from pathlib import Path

from cyom import catalog, content


def test_original_drafts_are_valid_and_unpublished():
    rows = json.loads(Path(catalog.__file__).with_name("catalog.drafts.json").read_text(encoding="utf8"))
    assert not content.validate(rows)
    candidates = content.validate([dict(row, approved=True) for row in rows])
    assert candidates.keys().isdisjoint(catalog.approved())
    assert [sum(q["marks"] for q in paper["questions"]) for paper in candidates.values()] == [10, 12]
