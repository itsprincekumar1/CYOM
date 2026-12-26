from io import BytesIO

import pytest
from pypdf import PdfWriter

from cyom.evaluate import Mark, images, score


def test_grading():
    a = Mark(
        number=1,
        status="partial",
        awarded=1,
        chapter="Math",
        difficulty="easy",
        explanation="Missing last step",
    )
    q = [{"marks": 2, "options": []}]
    assert score(q, [a], [a])["total"] == 1
    assert score(q, [a], [a.model_copy(update={"awarded": 0})])["maximum"] == 0
    with pytest.raises(ValueError):
        score([{"marks": 1, "options": ["A", "B"]}], [a], [a])
    with pytest.raises(ValueError):
        score(q, [a], [])


def test_render():
    pdf = PdfWriter()
    pdf.add_blank_page(100, 100)
    f = BytesIO()
    pdf.write(f)
    assert list(images(f.getvalue()))[0]["image_url"]["url"].startswith("data:image/jpeg;base64,")


def test_independent_review_path(monkeypatch):
    import json

    import httpx

    from cyom import evaluate

    requests = []

    def service(url, *, json, **kwargs):
        requests.append(json)
        return httpx.Response(
            200, request=httpx.Request("POST", url), json={"choices": [{"message": {"content": payload}}]}
        )

    payload = json.dumps(
        {
            "marks": [
                dict(
                    number=1,
                    awarded=1.5,
                    status="partial",
                    difficulty="medium",
                    chapter="Geometry",
                    explanation="Missing units.",
                )
            ]
        }
    )
    monkeypatch.setenv("CYOM_VISION_URL", "https://grading.example.org/test")
    monkeypatch.setenv("CYOM_VISION_KEY", "dummy")
    monkeypatch.setenv("CYOM_VISION_MODEL", "primary")
    monkeypatch.setenv("CYOM_REVIEW_MODEL", "checker")
    monkeypatch.setattr(httpx, "post", service)
    questions = [{"text": "Find area", "options": [], "marks": 2}]
    a = evaluate.assess(questions, [], ["CBSE", 10, "Mathematics"])
    b = evaluate.assess(questions, [], ["CBSE", 10, "Mathematics"], True)
    assert [r["model"] for r in requests] == ["primary", "checker"]
    assert requests[0]["messages"][0] != requests[1]["messages"][0]
    assert "Missing units" not in str(requests[1])
    assert score(questions, a, b)["total"] == 1.5
