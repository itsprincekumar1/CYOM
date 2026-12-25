"""Parse scanned originals in a time-bounded subprocess."""
import json
import sys
import unicodedata
from .ocr import docx_pages, pdf_pages
from .questions import parse
from .storage import validate


def extract(data, suffix):
    validate("upload." + suffix, data)
    source = pdf_pages(data) if suffix == "pdf" else docx_pages(data)
    pages = []
    length = 0
    for raw, score in source:
        text = unicodedata.normalize("NFC", raw.replace("\r\n", "\n").replace("\r", "\n"))
        text = text.replace("\x00", "").strip()
        length += len(text)
        if len(pages) >= 500 or length > 2_000_000:
            raise ValueError("Extraction limit reached")
        pages.append({"text": text, "confidence": score})
    return {"pages": pages, "questions": parse(pages)}


if __name__ == "__main__":
    print(json.dumps(extract(sys.stdin.buffer.read(), sys.argv[1])))
