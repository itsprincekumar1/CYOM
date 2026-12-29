import pytest
from fastapi import HTTPException

from cyom.clean import extract
from cyom.papers import merge


def test_inline_choices_and_instructions():
    pages = [
        {
            "text": """Mathematics
1. This question paper contains 12 questions.
2. Find x if x+1=4. OR Solve for y if y+1=5. Answer: 4
Here is the calculation.
3. Is the statement true or false?
End of question paper"""
        }
    ]
    assert [q["text"] for q in extract(pages, "Mathematics")] == [
        "Find x if x+1=4.",
        "Solve for y if y+1=5.",
        "Is the statement true or false?",
    ]


def test_offline_matching_preserves_distinct_prompts(monkeypatch):
    import httpx

    from cyom import similarity

    def unavailable(*args, **kwargs):
        raise httpx.ConnectError("offline")

    for name in ("URL", "KEY", "MODEL"):
        monkeypatch.setenv("CYOM_EMBEDDING_" + name, "https://example.invalid")
    monkeypatch.setattr(similarity.httpx, "post", unavailable)
    rows = extract([{"text": "Biology\n1. Define photosynthesis.\n2. Explain osmosis."}], "Biology")
    assert len(merge([], [[dict(q, document_id=1)] for q in rows])) == 2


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


def test_similar_questions_once_per_source(monkeypatch):
    from cyom import similarity
    from cyom.questions import parse

    prompts = parse(
        [
            {
                "text": "1. Explain photosynthesis.\n2. How do plants use light to make food?\n3. What is not photosynthesis?\n4. Find x = 12.\n5. Calculate x = 35."
            }
        ]
    )

    def embeddings(inputs):
        assert len(inputs) == 2
        return [[1.0, 0.0], [1.0, 0.0]]

    monkeypatch.setattr(similarity, "vectors", embeddings)
    questions = merge([], [[dict(q, document_id=1)] for q in prompts])
    assert len(questions) == 3
    assert all(q["frequency"] == 1 for q in questions)
    assert merge(questions, [[dict(prompts[1], document_id=2)]])[0]["frequency"] == 2


def test_board_template(monkeypatch):
    from cyom import catalog
    from cyom.papers import assemble

    profile = dict(subject="English", board="UP", grade=10)
    q = dict(text="Write a letter.", section="", marks=5, frequency=1, options=[], subparts=[])
    slots = [dict(q, section="Section B"), dict(q, section="Section A", marks=1)]
    monkeypatch.setattr(
        catalog, "approved", lambda: {"sample": dict(profile, template=True, minutes=60, questions=slots)}
    )
    paper, minutes = assemble([q], profile)
    assert paper == [dict(q, section="Section B")] and minutes == 50
    with pytest.raises(HTTPException):
        assemble([dict(q, marks=2)], profile)


def test_cbse_maths_slots():
    from cyom.papers import cbse_maths

    pool = []
    for count, marks in [(20, 1), (5, 2), (6, 3), (4, 5), (3, 4)]:
        for i in range(count):
            pool.append(
                dict(
                    text=("Assertion " if i >= 18 else "Prompt ") + str(i),
                    options=[dict(label=x, text=x) for x in "ABCD"] if marks == 1 else [],
                    subparts=[dict(label=x, text=x) for x in "abc"] if marks == 4 else [],
                    marks=marks,
                    section="",
                    frequency=1,
                )
            )
    questions, minutes = cbse_maths(pool)
    assert minutes == 180 and len(questions) == 38 and sum(q["marks"] for q in questions) == 80
    assert questions[18]["text"].startswith("Assertion")
    assert questions[-1]["section"] == "Section E"
    assert cbse_maths(pool[:-1]) is None


def test_source_bound_fallback(monkeypatch):
    from cyom import evaluate, selection

    monkeypatch.setattr(evaluate, "configured", lambda: True)
    monkeypatch.setenv("CYOM_AI_EXTRACTION", "1")
    pages = [{"text": "Page 2\nPreamble\nEnumerate three reasons for the change.\nSolution: do not keep"}]
    monkeypatch.setattr(
        selection, "select", lambda subject, lines: selection.Selection(matches=True, groups=[[1]])
    )
    assert extract(pages, "History")[0]["text"] == "Enumerate three reasons for the change."
    monkeypatch.setattr(
        selection, "select", lambda subject, lines: selection.Selection(matches=True, groups=[[1, 900]])
    )
    with pytest.raises(HTTPException) as err:
        extract(pages, "History")
    assert err.value.status_code == 503
    monkeypatch.setattr(
        selection, "select", lambda subject, lines: selection.Selection(matches=False, groups=[])
    )
    with pytest.raises(HTTPException) as err:
        extract(pages, "History")
    assert err.value.status_code == 422


def test_vector_diagram():
    from io import BytesIO

    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, NameObject

    from cyom.figures import pdf_illustrations

    doc = PdfWriter()
    page = doc.add_blank_page(600, 800)
    stream = DecodedStreamObject()
    stream.set_data(b"q 3 w 100 200 m 300 200 l 100 400 l h S Q")
    page[NameObject("/Contents")] = doc._add_object(stream)
    buf = BytesIO()
    doc.write(buf)
    text = "Find the perimeter of the figure below."
    pages = [{"text": "1. " + text}]
    assert pdf_illustrations(buf.getvalue(), pages)[text].startswith("data:image/png")


@pytest.mark.parametrize(
    "heading,question",
    [
        ("विषय: गणित", "प्रश्न १. मान ज्ञात कीजिए।"),
        ("مضمون: ریاضی", "سوال ۱۔ قدر معلوم کریں۔"),
        ("ਵਿਸ਼ਾ: ਗਣਿਤ", "ਪ੍ਰਸ਼ਨ ੧. ਮੁੱਲ ਲੱਭੋ।"),
        ("गणितम्", "प्रश्नः १. गणयतु।"),
    ],
)
def test_local_headings(heading, question):
    pages = [{"text": heading + "\n" + question}]
    assert extract(pages, "Mathematics")[0]["text"] == question.replace("۱۔", "۱.").split(". ")[1]
    with pytest.raises(HTTPException):
        extract(pages, "Biology")


@pytest.mark.parametrize(
    "first,second",
    [
        ("जल क्या है?", "जल को परिभाषित कीजिए।"),
        ("پانی کیا ہے؟", "پانی کی تعریف کریں۔"),
        ("ਪਾਣੀ ਕੀ ਹੈ?", "ਪਾਣੀ ਦੀ ਪਰਿਭਾਸ਼ਾ ਦਿਓ।"),
        ("गणयतु १२ + ३।", "गणयतु ४ + ५।"),
    ],
)
def test_local_variants(first, second):
    rows = [
        [dict(text=text, subparts=[], options=[], section="", marks=2, document_id=i)]
        for i, text in enumerate([first, second])
    ]
    result = merge([], rows)
    assert len(result) == 1 and result[0]["frequency"] == 2
    assert result[0]["text"] == first
