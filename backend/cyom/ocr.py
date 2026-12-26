import json
import posixpath
import subprocess
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pypdfium2 as pdfium
from defusedxml.ElementTree import fromstring
from PIL import Image, ImageOps
from pypdf import PdfReader


def recognize(image):
    image.thumbnail((2400, 3000))
    png = BytesIO()
    ImageOps.autocontrast(image.convert("L")).save(png, "PNG")
    result = subprocess.run(
        ["node", str(Path(__file__).with_name("ocr.cjs"))],
        input=png.getvalue(),
        capture_output=True,
        check=True,
        timeout=40,
    )
    record = json.loads(result.stdout)
    return record["text"], record["confidence"]


def pdf_pages(data, selected=None):
    reader = PdfReader(BytesIO(data), strict=True)
    if len(reader.pages) > 500:
        raise ValueError("Too many pages")
    with pdfium.PdfDocument(data) as rendered:
        for index, page in enumerate(reader.pages):
            if selected and index + 1 not in selected:
                yield "", None
                continue
            text = page.extract_text()
            # A scanned paper can have a digital page number or header.
            if not text.strip() or (len(text.strip()) < 80 and len(page.images)):
                view = rendered[index]
                scale = min(3, 2800 / max(view.get_size()))
                image = view.render(scale=scale).to_pil()
                recognized, confidence = recognize(image)
                view.close()
                if len(recognized.strip()) > len(text.strip()):
                    yield recognized, confidence
                    continue
            yield text, None


def docx_pages(data, selected=None, figures=None):
    from .figures import encode, required
    from .questions import parse

    remaining = 4000000
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    rel = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    with ZipFile(BytesIO(data)) as archive:
        root = fromstring(archive.read("word/document.xml"))
        links = {}
        path = "word/_rels/document.xml.rels"
        if path in archive.namelist():
            for link in fromstring(archive.read(path)):
                if link.get("TargetMode") != "External":
                    name = posixpath.normpath(posixpath.join("word", link.get("Target", "")))
                    links[link.get("Id")] = name.lstrip("/")
        parts, scores = [], []
        number = 1
        for el in root.iter():
            if el.tag in (ns + "t", "{http://schemas.openxmlformats.org/officeDocument/2006/math}t"):
                parts.append(el.text or "")
            elif el.tag == ns + "tab":
                parts.append("\t")
            elif el.tag == ns + "br" and el.get(ns + "type") == "page":
                yield "".join(parts), min(scores, default=None)
                number += 1
                parts, scores = [], []
            elif el.tag in (ns + "p", ns + "br", ns + "cr"):
                parts.append("\n")
            elif el.tag.endswith("}blip") and (not selected or number in selected):
                name = links.get(el.get(rel + "embed"), "")
                if name.startswith("word/media/") and name.lower().endswith(
                    (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp")
                ):
                    with Image.open(BytesIO(archive.read(name))) as image:
                        if image.width * image.height > 30_000_000:
                            raise ValueError("Image too large")
                        if figures is not None:
                            previous = next((part.strip() for part in reversed(parts) if part.strip()), "")
                            if required(previous):
                                blocks = parse([{"text": previous}])
                                if len(blocks) == 1:
                                    uri = encode(ImageOps.exif_transpose(image))
                                    if uri and len(uri) <= remaining:
                                        figures[blocks[0]["text"]] = uri
                                        remaining -= len(uri)
                                    continue
                        text, score = recognize(ImageOps.exif_transpose(image))
                        parts.extend(["\n", text, "\n"])
                        scores.append(score)
        yield "".join(parts), min(scores, default=None)
