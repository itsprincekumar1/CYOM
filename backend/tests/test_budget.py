import httpx
import pytest
from PIL import Image, ImageDraw

from cyom import budget, clean, outline, similarity, vision


def test_reservations(monkeypatch, tmp_path):
    monkeypatch.setattr(budget.Path, "home", lambda: tmp_path)
    monkeypatch.setenv("CYOM_AI_PROVIDER", "openai")
    url = "https://api.openai.com/v1/chat/completions"

    def send():
        return budget.post(url, headers={}, timeout=1, json={"model": "gpt-5.4-mini", "messages": []})

    def reply(*args, **kwargs):
        assert budget.spent() > 14000000
        assert kwargs["json"]["store"] is False
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"usage": {"prompt_tokens": 10, "completion_tokens": 2}},
        )

    monkeypatch.setattr(httpx, "post", reply)
    send()
    assert budget.spent() == 16500
    monkeypatch.setattr(budget, "LIMIT", 14000000)
    with pytest.raises(budget.BudgetError):
        send()
    assert budget.spent() == 16500


def test_source_region(monkeypatch):
    page = Image.new("RGB", (900, 1100), "white")
    draw = ImageDraw.Draw(page)
    draw.rectangle((120, 100, 430, 120), fill="black")
    draw.polygon([(130, 180), (450, 180), (450, 440)], outline="black", width=4)
    draw.rectangle((260, 455, 280, 475), fill="black")
    draw.rectangle((120, 660, 410, 680), fill="black")
    lines = vision.strips(page)
    monkeypatch.setattr(outline, "render", lambda p: (page, lines, []))
    group = outline.Index(page=1, lang="en", starts=[(1, 1, 3, "A")], end=2)
    review = outline.Review(marks=[(1, 3)], sections=[(1, "A")], shared=[], minutes=0, total=3)
    [row] = outline.build([None], [(group, [1])], review, "Mathematics")
    import base64
    from io import BytesIO

    crop = Image.open(BytesIO(base64.b64decode(row["figure"].split(",")[1])))
    assert 375 < crop.height < 500
    assert row["section"] == "Section A"
    assert row["marks"] == 3


def test_fragment_and_duplicates():
    assert clean.fragment({"text": "(cid:33) abcd"})
    assert not clean.fragment({"text": "x=3"})
    assert similarity.signature(dict(text="Find x + 32.", subparts=[])) == similarity.signature(
        dict(text="Calculate x+42", subparts=[])
    )
    assert similarity.signature(dict(text="Find x", figure="one", subparts=[])) != similarity.signature(
        dict(text="Find x", figure="two", subparts=[])
    )


def test_reject_corrupt_ocr_paper():
    assert clean.fragment(
        {
            "text": "3 Tgfa fered 1 wom shifse fem ae aiw=ro a3 8 Sao fgeiwfiafa str & YTE TY hl TAT TTR : 1",
            "section": "SECTION A (Biology), SECTION B (Chemistry) and SECTION C",
        }
    )
    assert clean.fragment({"text": "Assertion"})
    assert not clean.fragment(
        {"text": "Which gas is released during photosynthesis?", "section": "Section A"}
    )
