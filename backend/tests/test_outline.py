from cyom import extract, outline


def test_student_pdf_starts_with_vision_and_never_uses_ocr(monkeypatch):
    monkeypatch.setenv("CYOM_AI_PROVIDER", "openai")
    monkeypatch.setenv("CYOM_AI_EXTRACTION", "1")
    monkeypatch.setattr(extract, "validate", lambda *args: None)

    def forbidden(*args):
        raise AssertionError("OCR invoked")

    monkeypatch.setattr(extract, "pdf_pages", forbidden)
    monkeypatch.setattr(outline, "recover", lambda data, subject, progress: ([{"marks": 1}], [{"text": ""}]))
    assert extract.extract(b"x", "pdf", subject="Science")["board_rows"] == [{"marks": 1}]

    def failure(*args):
        raise ValueError("unverified boundaries")

    monkeypatch.setattr(outline, "recover", failure)
    assert extract.extract(b"x", "pdf", subject="Science")["visual_error"]


def test_bilingual_duplicate_pages():
    pages = [
        outline.Index(page=i, lang="hi" if i % 2 else "en", starts=[((i + 1) // 2, 3, 1, "A")])
        for i in range(1, 7)
    ]
    assert [p.page for p in outline.choose(pages, "Science")] == [2, 4, 6]


def test_validate_printed_marks_without_subject_defaults():
    import pytest

    review = outline.Review(
        marks=[(1, 2), (2, 3), (3, 5)],
        sections=[(1, "A"), (3, "B")],
        limits=[(1, 5), (3, 5)],
        shared=[],
        minutes=30,
        total=10,
    )
    assert outline.marking(review, 3, "Science") == outline.marking(review, 3, "History")
    review.marks = [(1, 2), (2, 2), (3, 6)]
    with pytest.raises(outline.VerificationError, match="section/1"):
        outline.marking(review, 3)
    review.count = 4
    with pytest.raises(outline.VerificationError, match="count/3/4"):
        outline.marking(review, 3)


def test_budget_failure_is_distinct(monkeypatch):
    from cyom import budget

    monkeypatch.setenv("CYOM_AI_PROVIDER", "openai")
    monkeypatch.setenv("CYOM_AI_EXTRACTION", "1")
    monkeypatch.setattr(extract, "validate", lambda *args: None)

    def exhausted(*args):
        raise budget.AllowanceReached("limit")

    monkeypatch.setattr(outline, "recover", exhausted)
    result = extract.extract(b"x", "pdf", subject="Science")
    assert result["issue"] == "budget"
    assert result["visual_error"]
    assert not result["questions"]


def test_corner_code_near_circuit():
    from PIL import Image, ImageDraw

    from cyom.vision import strips

    page = Image.new("RGB", (1314, 1700), "white")
    draw = ImageDraw.Draw(page)
    for x, y in [(154, 65), (196, 65), (154, 107)]:
        draw.rectangle((x, y, x + 17, y + 17), fill="black")
    draw.rectangle((171, 80, 197, 110), fill="black")
    draw.rectangle((156, 155, 188, 175), fill="black")
    draw.rectangle((230, 128, 730, 450), outline="black", width=3)
    assert outline.anchors(page, strips(page)) == []
    outline.remove_corner_code(page)
    assert outline.anchors(page, strips(page)) == [1]
    assert page.getpixel((230, 200)) == (0, 0, 0)


def test_unnumbered_continuation_is_not_an_extra_question(monkeypatch):
    from PIL import Image

    page = Image.new("RGB", (400, 500), "white")
    monkeypatch.setattr(outline, "render", lambda _: (page, [(1, 50)], []))
    pages = [
        outline.Index(page=1, lang="en", starts=[(1, 1, 5, "C")]),
        outline.Index(page=2, lang="en", starts=[(0, 1, 5, "")], carry=True),
    ]
    groups = outline.boundaries([page, page], pages)
    assert [pos for _, pos in groups] == [[1], []]


def test_retry_only_missing_pages(monkeypatch):
    seen = []
    monkeypatch.setattr(outline, "render", lambda p: p)

    def partial(images, subject, context):
        seen.append(list(images))
        return [outline.Index(page=i, lang="en", starts=[]) for i in images if i != 2 or len(seen) > 1]

    monkeypatch.setattr(outline, "index_batch", partial)
    state = {}
    result = outline.index([1, 2, 3], "Geography", state)
    assert [p.page for p in result] == [1, 2, 3]
    assert outline.index([1, 2, 3], "Geography", state) == result
    assert seen == [[1, 2, 3], [2]]


def test_recheck_includes_rules_but_skips_balanced_section(monkeypatch):
    seen = []
    monkeypatch.setattr(outline, "render", lambda p: (p, [], []))
    monkeypatch.setattr(outline, "label", lambda p, *args: seen.append(p) or "mock")
    monkeypatch.setattr(outline.ai, "complete", lambda *a, **kw: '{"marks":[[2,3]]}')
    review = outline.Review(
        marks=[(1, 2), (2, 1)],
        sections=[(1, "A"), (2, "B")],
        limits=[(1, 2), (2, 3)],
        shared=[],
        minutes=10,
        total=5,
    )
    pages = [outline.Index(page=i, lang="en", starts=[]) for i in range(1, 5)]
    progress = {}
    outline.recheck([1, 2, 3, 4], pages, [(pages[2], [1]), (pages[3], [1])], review, "Language", progress)
    assert seen == [1, 2, 4]
    assert outline.marking(review, 2)[0] == {1: 2, 2: 3}
    assert progress["review"]["marks"] == [(1, 2), (2, 3)]
