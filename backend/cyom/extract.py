"""Parse scanned originals in a time-bounded subprocess."""
import json
import sys
import unicodedata
from io import BytesIO
from zipfile import ZipFile

from defusedxml.ElementTree import fromstring
from pypdf import PdfReader

from .storage import validate


def docx_pages(data):
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with ZipFile(BytesIO(data)) as archive:
        root = fromstring(archive.read("word/document.xml"))
    parts = []
    for element in root.iter():
        if element.tag == ns + "t":
            parts.append(element.text or "")
        elif element.tag == ns + "tab":
            parts.append("\t")
        elif element.tag == ns + "br" and element.get(ns + "type") == "page":
            yield "".join(parts)
            parts = []
        elif element.tag in (ns + "p", ns + "br", ns + "cr"):
            parts.append("\n")
    yield "".join(parts)


def extract(data, suffix):
    validate("upload." + suffix, data)
    if suffix == "pdf":
        pdf = PdfReader(BytesIO(data), strict=True)
        source = (page.extract_text() for page in pdf.pages)
    else:
        source = docx_pages(data)
    pages = []
    length = 0
    for raw in source:
        text = unicodedata.normalize("NFC", raw.replace("\r\n", "\n").replace("\r", "\n"))
        text = text.replace("\x00", "").strip()
        length += len(text)
        if len(pages) >= 500 or length > 2_000_000:
            raise ValueError("Extraction limit reached")
        pages.append(text)
    return pages


if __name__ == "__main__":
    print(json.dumps(extract(sys.stdin.buffer.read(), sys.argv[1])))
