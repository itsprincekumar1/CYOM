from io import BytesIO
from zipfile import ZipFile

from PIL import Image, ImageDraw, ImageFont

from cyom.extract import extract
from cyom.questions import parse


def test_numbered_paper():
    questions = parse(
        [
            {
                "text": """Section A
Q1. Which number is even? [2 marks]
(A) 1 (B) 2
2) Explain both parts.
(a) First part
(b) Second part
Answer key: 1-B"""
            }
        ]
    )
    first, second = questions
    assert first["marks"] == 2 and first["answer"] == "B"
    assert first["options"][1]["text"] == "2"
    assert first["page"] == 1 and first["line"] == 2
    assert second["subparts"][1]["text"] == "Second part"


def test_scanned_pdf_and_docx():
    image = Image.new("RGB", (1400, 600), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=48)
    for n, text in enumerate(["1. What is the capital of France?", "(A) Paris", "(B) London"]):
        draw.text((80, 80 + 100 * n), text, font=font, fill="black")
    pdf, png, docx = BytesIO(), BytesIO(), BytesIO()
    image.save(pdf, format="PDF", resolution=150)
    image.save(png, format="PNG")
    with ZipFile(docx, "w") as z:
        z.writestr(
            "[Content_Types].xml",
            '<Types><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        )
        z.writestr("word/media/page.png", png.getvalue())
        z.writestr(
            "word/_rels/document.xml.rels",
            '<Relationships><Relationship Id="r1" Target="media/page.png"/></Relationships>',
        )
        z.writestr(
            "word/document.xml",
            """<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
          xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:a="drawing">
          <w:body><w:p><a:blip r:embed="r1"/></w:p></w:body></w:document>""",
        )
    for buf, kind in [(pdf, "pdf"), (docx, "docx")]:
        result = extract(buf.getvalue(), kind)
        assert result["pages"][0]["confidence"] is not None
        assert "capital" in result["questions"][0]["text"]
        assert "Paris" in result["questions"][0]["options"][0]["text"]
