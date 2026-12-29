"""CBSE 2026-27 Class X two-column question and marks layouts."""

import base64
import re
from io import BytesIO

import pypdfium2 as pdf
from PIL import Image, ImageChops

MATH = "Mathematics"
SCI = "Science"


def anchors(page):
    # PDF content streams may append the question number after the options.
    # Preserve PDFium character indices even for supplementary math glyphs.
    text = page.get_textpage()
    raw = "".join(chr(pdf.raw.FPDFText_GetUnicode(text, i)) for i in range(text.count_chars()))
    for match in re.finditer(r"[^\r\n]+", raw):
        line = match[0].strip()
        if line:
            index = match.start() + len(match[0]) - len(match[0].lstrip())
            x, y, *_ = text.get_charbox(index)
            yield round(x), round(y), line


def extract(data, pages):
    header = pages[0]["text"][:600] if pages else ""
    if "SAMPLE QUESTION PAPER" not in header or "2026" not in header:
        return None
    maths = "MATHEMATICS STANDARD (041)" in header
    if not maths and not re.search(r"SCIENCE\s*.\s*CODE NO\. 086", header):
        return None
    if len(pages) != (6 if maths else 15):
        return None
    with pdf.PdfDocument(data) as doc:
        w, h = doc[0].get_size()
        if (round(w), round(h)) != ((612, 1008) if maths else (595, 842)):
            return None
        stops = []
        marks = {}
        for i, page in enumerate(doc):
            if page.get_size() != (w, h) or page.get_rotation():
                return None
            lines = list(anchors(page))
            for x, y, line in lines:
                match = re.match(r"^(\d{1,2})(?:\(([AB])\))?\." if maths else r"^(\d{1,2})\b", line)
                if match and 34 <= x < 64 and y > 60:
                    n = int(match[1])
                    stops.append((i, -y, n))
                    if maths:
                        marks[n] = 1 if n <= 20 else 2 if n <= 25 else 3 if n <= 31 else 5 if n <= 35 else 4
                    else:
                        for mx, my, s in lines:
                            if mx > 515 and abs(my - y) <= 14 and re.fullmatch("[1-5]", s):
                                marks[n] = int(s)
                elif line.lower() == "or" or re.match(
                    r"^For visually|^Direction|^Assertion.Reason Based|^The following (?:one |two )?question|^Section\s*[-–]",
                    line,
                    re.I,
                ):
                    stops.append((i, -y, 0))
        stops.sort()
        if len(stops) > 160:
            return None
        expected = set(range(1, 39 if maths else 40))
        if set(marks) != expected or sum(marks.values()) != 80 or {n for _, _, n in stops if n} != expected:
            return None
        stops.append((len(doc), 0, 0))
        # Assertion/reason options are printed once for the whole group.
        choices = []
        for page_index, page in enumerate(doc):
            for x, y, line in anchors(page):
                if maths and 720 <= y <= 805 and len(choices) < 4 and page_index == 2:
                    if re.match(r"^\([A-D]\)", line):
                        choices.append(line[3:].strip())
                    elif choices:
                        choices[-1] += " " + line
                elif not maths and 70 <= x <= 78 and re.match(r"^[A-D]\. ", line) and len(choices) < 4:
                    choices.append(line[3:])
        if len(choices) != 4:
            return None
        rows = []
        # Each crop omits both margin columns and the repeating footer.
        # An unnumbered OR ends the current item. Numbered alternatives
        # share a slot and are sampled separately when assembling the exam.
        for (i, neg, n), (end, last, _) in zip(stops, stops[1:]):
            if not n:
                continue
            pieces = []
            words = []
            for j in range(i, min(end + 1, len(doc))):
                top = -neg + 13 if j == i else (978 if maths else 783)
                bottom = -last + 13 if j == end else (101 if maths else 61)
                if top <= bottom:
                    continue
                page = doc[j]
                right = 536 if maths else 514
                body = page.get_textpage().get_text_bounded(80, bottom, right, top).strip()
                if not body:
                    continue
                words.append(body)
                image = page.render(scale=2, crop=(80, bottom, w - right, h - top)).to_pil().convert("RGB")
                box = ImageChops.invert(image.convert("L")).point(lambda x: 255 if x > 70 else 0).getbbox()
                if box:
                    pieces.append(image.crop(box))
            if not pieces:
                return None
            combined = Image.new(
                "RGB", (max(p.width for p in pieces) + 16, sum(p.height + 12 for p in pieces) + 8), "white"
            )
            y = 6
            for piece in pieces:
                combined.paste(piece, (8, y))
                y += piece.height + 12
            buf = BytesIO()
            combined.save(buf, "JPEG", quality=92)
            subject = MATH if maths else SCI
            section = (
                "ABCDE"[sum(n > limit for limit in (20, 25, 31, 35))]
                if maths
                else "ABC"[sum(n > limit for limit in (16, 29))]
            )
            rows.append(
                dict(
                    text=" ".join(" ".join(words).split()),
                    figure="data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode(),
                    section="Section " + section,
                    marks=marks[n],
                    options=[dict(label=chr(65 + k), text=v) for k, v in enumerate(choices)]
                    if n in ((19, 20) if maths else (8, 9, 24, 32))
                    else [],
                    subparts=[],
                    source_slot=n,
                    facsimile=subject,
                )
            )
        return rows
