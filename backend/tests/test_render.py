import os
from io import BytesIO

import pytest


@pytest.mark.skipif(not os.getenv("CYOM_SOFFICE"), reason="requires isolated rendering worker")
def test_pagination():
    from docx import Document

    from cyom.render import pagination

    doc = Document()
    doc.add_paragraph("First question")
    doc.add_page_break()
    doc.add_paragraph("Second question")
    buf = BytesIO()
    doc.save(buf)
    pages = pagination(buf.getvalue())
    assert len(pages) == 2
    assert any("Second" in box["text"] for box in pages[1]["boxes"])
