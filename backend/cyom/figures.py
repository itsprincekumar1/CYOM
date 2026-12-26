"""Retain only unambiguous embedded illustrations, never a whole scanned page."""

import base64
import re
from io import BytesIO

import pypdfium2 as pdfium

from .questions import parse

REFERENCE = re.compile(
    r"\b(?:(?:figure|diagram|graph|map|chart|image|table)\s+(?:below|above|given|shown)|(?:following|given|shown|the)\s+(?:figure|diagram|graph|map|chart|image)\b)",
    re.I,
)


def required(text):
    return bool(REFERENCE.search(text)) and not re.match(r"^(?:draw|sketch|construct)\b", text, re.I)


def encode(image):
    if min(image.size) < 80 or max(image.size) < 180:
        return None
    image.thumbnail((1500, 1500))
    if image.convert("L").getextrema()[1] - image.convert("L").getextrema()[0] < 40:
        return None
    buf = BytesIO()
    image.convert("RGB").save(buf, "PNG")
    if buf.tell() <= 512000:
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def pdf_illustrations(data, pages):
    images = {}
    budget = 4_000_000
    with pdfium.PdfDocument(data) as pdf:
        for index, source in enumerate(pages):
            if source.get("confidence") is not None or not REFERENCE.search(source["text"]):
                continue
            matches = [q for q in parse([source]) if required(q["text"])]
            if len(matches) != 1 or re.search(
                r"(?im)^\s*(?:solution|answer key|explanation)", source["text"]
            ):
                continue
            page = pdf[index]
            width, height = page.get_size()
            candidates = []
            for obj in page.get_objects(filter=[pdfium.raw.FPDF_PAGEOBJ_IMAGE]):
                left, bottom, right, top = obj.get_bounds()
                w, h = obj.get_px_size()
                if (
                    w * h <= 8_000_000
                    and min(w, h) >= 80
                    and (right - left) * (top - bottom) < width * height * 0.55
                    and top < height * 0.95
                    and bottom > height * 0.05
                ):
                    candidates.append(obj)
            if len(candidates) == 1:
                bitmap = candidates[0].get_bitmap()
                uri = encode(bitmap.to_pil().copy())
                bitmap.close()
                if uri and len(uri) <= budget:
                    budget -= len(uri)
                    images[matches[0]["text"]] = uri
            page.close()
    return images


def illustrations(data, suffix, pages):
    if suffix != "pdf":
        return {}
    try:
        return pdf_illustrations(data, pages)
    except Exception:
        return {}
