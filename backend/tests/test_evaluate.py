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
