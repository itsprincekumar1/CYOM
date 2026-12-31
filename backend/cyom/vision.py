"""Recover page regions from model-selected row ids. Never render generated wording."""

import base64
import os
from io import BytesIO

from PIL import Image


def jpeg(image):
    buf = BytesIO()
    image.save(buf, "JPEG", quality=92)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def strips(image):
    mask = image.convert("L").point(lambda x: 255 if x < 150 else 0)
    runs = []
    for y in range(image.height):
        if not mask.crop((0, y, image.width, y + 1)).getbbox():
            continue
        if not runs or y - runs[-1][1] > 5:
            runs.append([y, y])
        runs[-1][1] = y
    regions = []
    for a, b in runs:
        if b - a < 3:
            continue
        # Axis labels and measurements often sit just outside the drawing.
        box = mask.crop((0, a, image.width, b + 1)).getbbox()
        if (
            regions
            and regions[-1][1] - regions[-1][0] > 100
            and a - regions[-1][1] < 45
            and box
            and box[2] - box[0] < image.width * 0.22
            and box[0] > image.width * 0.12
        ):
            regions[-1][1] = min(b + 3, image.height)
        else:
            regions.append([max(0, a - 2), min(b + 3, image.height)])
    return regions


def enabled():
    return os.getenv("CYOM_AI_EXTRACTION") == "1" and os.getenv("CYOM_AI_PROVIDER") == "openai"


def preferred(subject):
    if subject in ("Hindi", "English", "Urdu", "Punjabi", "Sanskrit"):
        return subject
    return {"hin": "Hindi", "pan": "Punjabi", "urd": "Urdu", "san": "Sanskrit"}.get(
        os.getenv("CYOM_OCR_LANGUAGE"), "English"
    )


def join(images):
    canvas = Image.new("RGB", (max(i.width for i in images), sum(i.height + 8 for i in images)), "white")
    y = 4
    for image in images:
        canvas.paste(image, (0, y))
        y += image.height + 8
    return canvas
