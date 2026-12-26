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


def test_passage():
    pages = [
        {
            "text": "Read the following passage and answer Questions 1–2.\nA bird sat on a tree.\n1. What sat on a tree? [1]"
        },
        {"text": "2. Where was the bird? [2]\n3. Write a poem."},
    ]
    group, other = extract(pages, "English")
    assert group["marks"] == 3 and len(group["subparts"]) == 2
    assert "A bird" in group["text"] and other["text"] == "Write a poem."


def test_embedded_diagram():
    from io import BytesIO

    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject, NumberObject

    from cyom.figures import pdf_illustrations

    doc = PdfWriter()
    page = doc.add_blank_page(600, 800)
    picture = DecodedStreamObject()
    picture.set_data((bytes([0]) * 100 + bytes([255]) * 100) * 150)
    for name, value in [("Type", "XObject"), ("Subtype", "Image"), ("ColorSpace", "DeviceGray")]:
        picture[NameObject("/" + name)] = NameObject("/" + value)
    for name, n in [("Width", 200), ("Height", 150), ("BitsPerComponent", 8)]:
        picture[NameObject("/" + name)] = NumberObject(n)
    page["/Resources"][NameObject("/XObject")] = DictionaryObject(
        {NameObject("/A"): doc._add_object(picture)}
    )
    stream = DecodedStreamObject()
    stream.set_data(b"q 200 0 0 150 100 400 cm /A Do Q")
    page[NameObject("/Contents")] = doc._add_object(stream)
    buf = BytesIO()
    doc.write(buf)
    text = "Find the area in the diagram below."
    pages = [{"text": "1. " + text}]
    assert pdf_illustrations(buf.getvalue(), pages)[text].startswith("data:image/png;base64,")
    pages[0]["confidence"] = 90
    assert not pdf_illustrations(buf.getvalue(), pages)


def test_docx_inline_diagram():
    from io import BytesIO
    from zipfile import ZipFile

    from PIL import Image, ImageDraw

    from cyom.ocr import docx_pages

    picture = Image.new("RGB", (300, 180), "white")
    ImageDraw.Draw(picture).ellipse((10, 10, 150, 150), outline="black")
    img = BytesIO()
    picture.save(img, "PNG")
    f = BytesIO()
    with ZipFile(f, "w") as archive:
        archive.writestr(
            "word/document.xml",
            """<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><w:p><w:t>1. Study the graph below.</w:t><w:blip r:embed="id"/></w:p></w:document>""",
        )
        archive.writestr(
            "word/_rels/document.xml.rels",
            '<Relationships><Relationship Id="id" Target="media/example.png"/></Relationships>',
        )
        archive.writestr("word/media/example.png", img.getvalue())
    figures = {}
    list(docx_pages(f.getvalue(), figures=figures))
    assert figures["Study the graph below."].startswith("data:image/png;base64,")
