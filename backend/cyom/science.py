"""Reading-order recovery for numbered science papers with text and graphics."""

import base64
import re
from io import BytesIO

import pypdfium2 as pdf
from PIL import Image, ImageChops

from .cbse import anchors
from .clean import broken_font

# Marks by section for a complete 39-question, 80-mark science paper.
MARKS = [1] * 9 + [2] * 3 + [3] * 2 + [4, 5] + [1] * 8 + [2, 3, 3, 4, 5] + [1] * 3 + [2, 2, 3, 3, 3, 4, 5]


def crop(page, top, bottom, left):
    w, h = page.get_size()
    if top - bottom < 9:
        return None
    right = w - 57
    text = page.get_textpage().get_text_bounded(left, bottom, right, top)
    text = re.sub(r"(?m)^\s*\d+/\d+\s+\d+\s*(?:P\.?T\.?O\.?)?\s*(?=\r|\n|$)", "", text)
    view = page.render(scale=2.25, crop=(left, bottom, w - right, h - top)).to_pil().convert("RGB")
    box = ImageChops.invert(view.convert("L")).point(lambda v: 255 if v > 85 else 0).getbbox()
    if not box or box[3] - box[1] < 10:
        return None
    return text, view.crop(box)


def extract(data, pages):
    if not pages or not re.search(r"\bSCIENCE\b", pages[0]["text"], re.I):
        return
    if not re.search(r"Maximum Marks\s*:\s*80", pages[0]["text"], re.I):
        return
    with pdf.PdfDocument(data) as doc:
        events = []
        indices = []
        section = ""
        for i, page in enumerate(doc):
            if page.get_rotation() or tuple(map(round, page.get_size())) != (612, 792):
                return
            lines = list(anchors(page))
            # Some bilingual PDFs contain an alternating text layer of
            # punctuation and digits. Require meaningful prose first.
            if sum(len(re.findall(r"[A-Za-z]{3,}", s)) for _, _, s in lines) < 12:
                continue
            indices.append(i)
            for x, y, line in sorted(lines, key=lambda line: -line[1]):
                if not 94 < y < 700:
                    continue
                heading = re.fullmatch(r"SECTION\s+([ABC])", line)
                match = re.match(r"^(\d{1,2})\.(?!\d)", line)
                if heading:
                    section = heading[1]
                    events.append((i, y + 13, 0, section))
                elif section and match and 60 <= x <= 78:
                    events.append((i, y + 13, int(match[1]), section))
                elif section and re.match(r"^For Questions? (?:number|no)", line, re.I):
                    events.append((i, y + 13, -1, section))
                elif section and line == "OR":
                    events.append((i, y + 13, 0, section))
        if [n for _, _, n, _ in events if n > 0] != list(range(1, 40)):
            return
        if [s for _, _, n, s in events if n > 0] != list("A" * 16 + "B" * 13 + "C" * 10):
            return
        events.append((len(doc), 0, 0, ""))
        rows = []
        shared = []
        for (i, top, n, sec), (end, bottom, _, _) in zip(events, events[1:]):
            if not n:
                continue
            parts = []
            for j in indices:
                if not i <= j <= end:
                    continue
                piece = crop(
                    doc[j], top if j == i else 699, bottom if j == end else 94, 64 if n == -1 else 96
                )
                if piece:
                    parts.append(piece)
            if not parts:
                return
            if n == -1:
                shared = parts
                continue
            text = " ".join(" ".join(t for t, _ in parts).split())
            if n in (8, 9, 24, 32) and "assertion" in text.casefold():
                parts = shared + parts
            images = [image for _, image in parts]
            canvas = Image.new(
                "RGB", (max(p.width for p in images) + 20, sum(p.height + 10 for p in images) + 10), "white"
            )
            y = 10
            for image in images:
                canvas.paste(image, (10, y))
                y += image.height + 10
            buf = BytesIO()
            canvas.save(buf, "JPEG", quality=92)
            if not text or broken_font(text):
                return
            rows.append(
                dict(
                    text=text,
                    options=[],
                    subparts=[],
                    section="Section " + sec,
                    marks=MARKS[n - 1],
                    source_slot=n,
                    facsimile="Science",
                    figure="data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode(),
                )
            )
        return rows


def scanned(data, pages):
    """Paired 32-page scans. Verify the English instructions and all 39 gutter anchors."""
    if len(pages) != 32 or pages[2].get("confidence") is None:
        return
    intro = pages[2]["text"].lower()
    if not all(term in intro for term in ("biology", "chemistry", "physics", "39 questions")):
        return
    from .vision import jpeg, strips

    with pdf.PdfDocument(data) as doc:
        images = {}
        starts = []
        for i in range(4, 32, 2):
            page = doc[i]
            if page.get_size() != (612, 792) or page.get_rotation():
                return
            im = page.render(scale=2).to_pil().convert("L")
            images[i] = im
            for a, b in strips(im.crop((140, 116, 190, 1320))):
                if not 9 <= b - a <= 36:
                    return
                starts.append((i, 116 + a - 6))
        if len(starts) != 39:
            return
        rows = []
        starts.append((32, 0))
        for n, ((i, y), (end, bottom)) in enumerate(zip(starts, starts[1:], strict=False), 1):
            parts = []
            for k in range(i, min(end + 1, 32), 2):
                top = y if k == i else 108
                stop = bottom if k == end else 1320
                if k != i and (n in (16, 29) or stop <= 130):
                    continue
                if stop - top < 12:
                    continue
                part = images[k].crop((193, top, 1060, stop))
                box = part.point(lambda v: 255 if v < 145 else 0).getbbox()
                if box and box[3] - box[1] >= 10:
                    parts.append(part.crop((0, max(0, box[1] - 4), part.width, min(part.height, box[3] + 4))))
            if not parts:
                return
            canvas = Image.new("L", (867, sum(p.height + 10 for p in parts)), 255)
            pos = 4
            for part in parts:
                canvas.paste(part, (0, pos))
                pos += part.height + 10
            # The last nine lines contain a three-line introduction with old
            # question numbers and six lines of shared assertion choices.
            if n in (7, 23, 31):
                lines = strips(canvas)
                if len(lines) < 10:
                    return
                offsets = [
                    canvas.crop((0, a, 867, b)).point(lambda v: 255 if v < 145 else 0).getbbox()[0]
                    for a, b in lines[-6:]
                ]
                if [x > 40 for x in offsets] != [False, True, False, True, False, False]:
                    return
                choices = canvas.crop((0, lines[-6][0], 867, canvas.height))
                canvas = canvas.crop((0, 0, 867, lines[-9][0] - 2))
            elif n in (8, 9, 24, 32):
                joined = Image.new("L", (867, canvas.height + choices.height + 12), 255)
                joined.paste(canvas, (0, 0))
                joined.paste(choices, (0, canvas.height + 12))
                canvas = joined
            rows.append(
                dict(
                    text="Question in source image",
                    options=[],
                    subparts=[],
                    section="Section " + ("A" if n <= 16 else "B" if n <= 29 else "C"),
                    marks=MARKS[n - 1],
                    source_slot=n,
                    facsimile="Science",
                    figure=jpeg(canvas),
                )
            )
        return rows
