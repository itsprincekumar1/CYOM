"""Parse scanned originals in a time-bounded subprocess."""

import json
import sys
import unicodedata

from .ocr import docx_pages, pdf_pages
from .questions import parse
from .storage import validate


def extract(data, suffix, selected=None, subject=None, progress=None):
    validate("upload." + suffix, data)
    from . import vision

    if suffix == "pdf" and subject and vision.enabled():
        # Student mocks use whole question groups, even across page boundaries.
        # Never pass failed visual output to the text parser.
        import httpx

        from .budget import AllowanceReached

        progress = {} if progress is None else progress
        from .outline import VerificationError, recover

        try:
            rows, pages = recover(data, subject, progress)
        except (ValueError, httpx.HTTPError, KeyError, IndexError, TypeError) as exc:
            return {
                "issue": "budget"
                if isinstance(exc, AllowanceReached)
                else "service"
                if isinstance(exc, httpx.HTTPError)
                else exc.code
                if isinstance(exc, VerificationError)
                else "format",
                "progress": progress,
                "visual_error": True,
                "visual_required": True,
                "board_rows": None,
                "pages": [],
                "questions": [],
            }
        return {"visual_required": True, "board_rows": rows, "pages": pages, "figures": {}, "questions": []}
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
    from . import cbse, paired, science
    from .figures import illustrations
    from .layout import inspect
    from .render import pagination

    rows = None
    if suffix == "pdf" and not selected:
        rows = (
            paired.paired(data, pages)
            or cbse.extract(data, pages)
            or science.extract(data, pages)
            or science.scanned(data, pages)
        )

    return {
        "board_rows": rows,
        "visual_required": suffix == "pdf" and bool(subject) and vision.enabled(),
        "rendered": pagination(data) if suffix == "docx" and not selected else None,
        "figures": figures or illustrations(data, suffix, pages),
        "layout": inspect(data, suffix, pages, selected),
        "pages": pages,
        "questions": [] if selected else parse(pages),
    }


if __name__ == "__main__":
    import os

    args = sys.argv[2:]
    data = sys.stdin.buffer.read()
    progress = None
    if args and args[0].startswith("--resume="):
        split = int(args.pop(0).split("=")[1])
        progress = json.loads(data[split:])
        data = data[:split]
    subject = args.pop(0).split("=", 1)[1] if args and args[0].startswith("--subject=") else None
    if args and args[0].startswith("--lang="):
        os.environ["CYOM_OCR_LANGUAGE"] = args.pop(0).split("=")[1]
    print(json.dumps(extract(data, sys.argv[1], set(map(int, args)), subject, progress)))
