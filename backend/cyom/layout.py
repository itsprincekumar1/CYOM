"""Record layout hints separately from editable question text."""

import re
from io import BytesIO
from zipfile import ZipFile

import pypdfium2 as pdfium
from defusedxml.ElementTree import fromstring


def inspect(data, suffix, pages, selected):
    layout = {}
    for i, page in enumerate(pages, 1):
        if selected and i not in selected:
            continue
        text = page["text"]
        layout[i] = {
            "regions": [
                {"line": n, "type": kind}
                for n, line in enumerate(text.splitlines(), 1)
                for kind, pattern in [
                    ("section", r"^\s*section\s+\w"),
                    ("answer-key", r"^\s*answer\s*key"),
                    ("equation", r"[=∫∑√±]"),
                    ("diagram", r"\b(figure|diagram|graph)\b"),
                    ("table", r"\S+\s{3,}\S+\s{3,}\S+|\t.*\t"),
                ]
                if re.search(pattern, line, re.I)
            ][:2000]
        }
    if suffix == "pdf":
        with pdfium.PdfDocument(data) as pdf:
            for i, info in layout.items():
                page = pdf[i - 1]
                textpage = page.get_textpage()
                info["size"] = page.get_size()
                info["units"] = "PDF points from bottom left"
                info["boxes"] = [textpage.get_rect(j) for j in range(min(2000, textpage.count_rects()))]
                mid = info["size"][0] / 2
                info["possible_columns"] = (
                    sum(b[2] < mid for b in info["boxes"]) >= 3
                    and sum(b[0] > mid for b in info["boxes"]) >= 3
                )
                textpage.close()
                page.close()
    if suffix == "docx":
        with ZipFile(BytesIO(data)) as z:
            root = fromstring(z.read("word/document.xml"))
        i = 1
        for pos, node in enumerate(root.iter()):
            tag = node.tag.split("}")[-1]
            if tag == "br" and "page" in node.attrib.values():
                i += 1
            if i in layout and tag in ("tbl", "drawing", "oMath", "cols", "lastRenderedPageBreak"):
                layout[i]["regions"].append({"xml_index": pos, "type": tag})
    return layout
