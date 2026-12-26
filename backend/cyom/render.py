"""Optional pagination for a dedicated, network-isolated LibreOffice worker."""

import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import pypdfium2 as pdfium


def pagination(data):
    executable = os.getenv("CYOM_SOFFICE")
    if not executable:
        return None
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "document.docx").write_bytes(data)
        subprocess.run(
            [
                executable,
                "-env:UserInstallation=" + (folder / "profile").as_uri(),
                "--headless",
                "--norestore",
                "--convert-to",
                "pdf",
                "--outdir",
                tmp,
                str(folder / "document.docx"),
            ],
            cwd=tmp,
            timeout=50,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env={"PATH": os.environ.get("PATH", ""), "HOME": tmp, "LANG": "C.UTF-8"},
        )
        result = []
        with pdfium.PdfDocument(str(folder / "document.pdf")) as pdf:
            if len(pdf) > 500:
                raise ValueError("Too many rendered pages")
            for idx in range(len(pdf)):
                page = pdf[idx]
                text = page.get_textpage()
                boxes = []
                for i in range(min(text.count_rects(), 2000)):
                    bounds = text.get_rect(i)
                    boxes.append(dict(bounds=bounds, text=text.get_text_bounded(*bounds)[:500]))
                result.append(dict(page=idx + 1, size=page.get_size(), boxes=boxes))
                text.close()
                page.close()
        return result
