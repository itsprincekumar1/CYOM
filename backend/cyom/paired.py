"""Recover English question images from paired bilingual Class X maths papers."""

import base64
import re
from io import BytesIO

import pypdfium2 as pdf
from PIL import Image, ImageChops

from .cbse import anchors


def bands(im, x1, x2):
    a = im.crop((x1 * 2, 228, x2 * 2, 1436)).point(lambda x: 255 if x < 145 else 0)
    prev = -30
    groups = []
    for y in range(a.height):
        row = a.crop((0, y, a.width, y + 1)).getbbox()
        if not row:
            continue
        if y - prev > 4:
            groups.append([y, y, row[0], row[2]])
        g = groups[-1]
        g[1] = y
        g[2] = min(g[2], row[0])
        g[3] = max(g[3], row[2])
        prev = y
    return [
        (round(114 + y / 2), round(114 + b / 2), round(x1 + x / 2), round(x1 + w / 2))
        for y, b, x, w in groups
        if b - y >= 6
    ]


def regions(page, scan):
    if not scan:
        for x, y, line in anchors(page):
            number = re.match(r"^(\d+)\.", line)
            if number and 59 <= x <= 64:
                yield 842 - y - 13, int(number[1])
            elif re.match(r"^(SECTION [ABC]|Case Study|OR$)", line, re.I):
                yield 842 - y - 13, 0
        return
    image = page.render(scale=2).to_pil().convert("L")
    body = bands(image, 60, 530)
    # The question numbers occupy a separate left gutter. Case headings
    # span the gutter, whereas isolated digits end before the body column.
    for top, _, left, right in bands(image, 56, 89):
        if (68 <= left <= 75 and right <= 87) or left == 75 and right == 89:
            # Fractions may rise above the question number.
            first = next(
                (start for start, end, _, _ in body if start <= top <= end and top - start <= 12), top
            )
            yield max(119, first - 3), None
        elif left == 71 and right == 89:
            yield top - 4, 0
    for top, bottom, left, right in body:
        section = 243 <= left <= 260 and 74 <= right - left <= 82
        alternative = 165 <= left <= 280 and 17 <= right - left <= 19 and 7 <= bottom - top <= 10
        if section or alternative:
            yield top - 3, 0


def paired(data, pages):
    if len(pages) not in (11, 12, 16):
        return None
    header = " ".join(pages[2]["text"].split())
    if not re.search(r"contains 14 questions", header, re.I) or not re.search("section", header, re.I):
        return None
    if not re.search(r"math(?:ematics)?", pages[0]["text"], re.I):
        return None
    with pdf.PdfDocument(data) as doc:
        scan = not doc[2].get_textpage().count_chars()
        if scan != (len(doc) != 11):
            return None
        starts = []
        count = 0
        for i in range(2, len(doc), 2):
            page = doc[i]
            if tuple(round(v) for v in page.get_size()) != (595, 842) or page.get_rotation():
                return None
            for top, slot in sorted(regions(page, scan)):
                # Centred case-study titles have the same width as a section
                # divider. Keep them together with their supporting material.
                if scan and count >= 13 and slot == 0 and len(doc) == 16:
                    continue
                if slot != 0:
                    count += 1
                    if slot is not None and slot != count:
                        return None
                    slot = count
                starts.append((i, top, slot))
        if count != 14:
            return None
        starts.append((len(doc), 0, 0))
        rows = []
        for (i, y, n), (end, last, _) in zip(starts, starts[1:]):
            if not n:
                continue
            parts = []
            texts = []
            for j in range(i, min(end + 1, len(doc)), 2):
                top = y if i == j else 120
                bottom = last if end == j else (705 if scan else 731)
                if bottom - top < 10:
                    continue
                left, right = (92, 513) if scan else (89, 518)
                page = doc[j]
                picture = (
                    page.render(
                        scale=2.5, crop=(left, page.get_height() - bottom, page.get_width() - right, top)
                    )
                    .to_pil()
                    .convert("RGB")
                )
                box = ImageChops.invert(picture.convert("L")).point(lambda x: 255 if x > 100 else 0).getbbox()
                if not box or box[3] - box[1] < 9:
                    continue
                parts.append(picture.crop(box))
                if not scan:
                    texts.append(page.get_textpage().get_text_bounded(left, 842 - bottom, right, 842 - top))
            if not parts:
                return None
            image = Image.new(
                "RGB", (max(p.width for p in parts) + 16, sum(p.height + 12 for p in parts) + 6), "white"
            )
            offset = 6
            for part in parts:
                image.paste(part, (8, offset))
                offset += part.height + 12
            buf = BytesIO()
            image.save(buf, "JPEG", quality=91)
            section, marks = ("A", 2) if n <= 6 else ("B", 3) if n <= 10 else ("C", 4)
            text = " ".join(" ".join(texts).split()) or "Mathematics question in the image"
            rows.append(
                dict(
                    text=text,
                    section="Section " + section,
                    marks=marks,
                    options=[],
                    subparts=[],
                    figure="data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode(),
                    facsimile="Mathematics",
                    source_slot=n,
                    paired=True,
                )
            )
        return rows
