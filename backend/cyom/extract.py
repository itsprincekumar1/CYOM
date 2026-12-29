"""Parse scanned originals in a time-bounded subprocess."""

import json
import sys
import unicodedata

from .ocr import docx_pages, pdf_pages
from .questions import parse
from .storage import validate


def extract(data, suffix, selected=None):
    validate("upload." + suffix, data)
    figures = {}
    source = pdf_pages(data, selected) if suffix == "pdf" else docx_pages(data, selected, figures)
    if suffix in ("png", "jpg", "jpeg"):
        from io import BytesIO

        from PIL import Image, ImageOps

        from .ocr import recognize

        with Image.open(BytesIO(data)) as image:
            source = [recognize(ImageOps.exif_transpose(image))]
    pages = []
    length = 0
    for raw, score in source:
        text = unicodedata.normalize("NFC", raw.replace("\r\n", "\n").replace("\r", "\n"))
        text = text.replace("\x00", "").strip()
        length += len(text)
        if len(pages) >= 500 or length > 2_000_000:
            raise ValueError("Extraction limit reached")
        pages.append({"text": text, "confidence": score})
    from . import cbse
    from .figures import illustrations
    from .layout import inspect
    from .render import pagination

    return {
        "board_rows": cbse.extract(data, pages) if suffix == "pdf" and not selected else None,
        "rendered": pagination(data) if suffix == "docx" and not selected else None,
        "figures": figures or illustrations(data, suffix, pages),
        "layout": inspect(data, suffix, pages, selected),
        "pages": pages,
        "questions": [] if selected else parse(pages),
    }


if __name__ == "__main__":
    import os

    args = sys.argv[2:]
    if args and args[0].startswith("--lang="):
        os.environ["CYOM_OCR_LANGUAGE"] = args.pop(0).split("=")[1]
    print(json.dumps(extract(sys.stdin.buffer.read(), sys.argv[1], set(map(int, args)))))
