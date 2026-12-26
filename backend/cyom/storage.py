import os
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from cryptography.fernet import Fernet
from defusedxml.ElementTree import fromstring
from fastapi import HTTPException
from pypdf import PdfReader

MAX_BYTES = 20 * 1024 * 1024


def cipher():
    key = os.getenv("CYOM_STORAGE_KEY")
    if key:
        return Fernet(key.encode())
    path = Path.home() / ".cyom" / "storage.key"
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not path.exists():
        try:
            with open(path, "xb", opener=lambda p, flags: os.open(p, flags, 0o600)) as f:
                f.write(Fernet.generate_key())
        except FileExistsError:
            pass
    return Fernet(path.read_bytes())


def valid_docx(data):
    with ZipFile(BytesIO(data)) as archive:
        entries = archive.infolist()
        if len(entries) > 1000 or sum(e.file_size for e in entries) > 40 * 1024**2:
            return False
        if len(set(archive.namelist())) != len(entries):
            return False
        if any(e.filename.lower().endswith("vbaproject.bin") for e in entries):
            return False
        types = fromstring(archive.read("[Content_Types].xml"))
        expected = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
        if not any(
            t.get("PartName") == "/word/document.xml" and t.get("ContentType") == expected for t in types
        ):
            return False
        root = fromstring(archive.read("word/document.xml"))
        ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        return root.tag == ns + "document" and root.find(ns + "body") is not None


def check_header(filename, data):
    if not filename or len(filename) > 180 or any(c in "/\\:" or ord(c) < 32 for c in filename):
        raise HTTPException(400, "Choose a valid filename of at most 180 characters.")
    if not (
        (filename.lower().endswith((".jpg", ".jpeg")) and data.startswith(bytes.fromhex("ffd8ff")))
        or (filename.lower().endswith(".png") and data.startswith(bytes.fromhex("89504e470d0a1a0a")))
        or (filename.lower().endswith(".pdf") and data.startswith(b"%PDF-"))
        or (filename.lower().endswith(".docx") and data.startswith(b"PK"))
    ):
        raise HTTPException(415, "Choose a PDF, DOCX, JPEG or PNG file.")


def validate(filename, data):
    check_header(filename, data)
    if filename.lower().endswith((".png", ".jpeg", ".jpg")):
        from PIL import Image

        with Image.open(BytesIO(data), formats=["PNG", "JPEG"]) as image:
            if image.width * image.height > 30_000_000:
                raise ValueError("Image too large")
            image.verify()
        return
    try:
        if filename.lower().endswith(".pdf") and data.startswith(b"%PDF-"):
            pdf = PdfReader(BytesIO(data), strict=True)
            if not pdf.is_encrypted and len(pdf.pages) > 0:
                return
        elif filename.lower().endswith(".docx") and data.startswith(b"PK") and valid_docx(data):
            return
    except Exception:
        # Parser exceptions may include private document contents.
        pass
    raise HTTPException(415, "Choose a readable, unencrypted PDF or DOCX file.")

