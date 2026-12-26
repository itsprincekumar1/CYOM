"""Student-only filtering before the numbered paper parser."""

import re

from fastapi import HTTPException

from .questions import START, parse

NOISE = re.compile(
    r"^(?:page\s*\d+|p\.?t\.?o\.?|www\.|https?://|roll\s*(?:number|no)|name\s*[:_]|(?:student|candidate|school)\s+name|general instructions|time allowed|max(?:imum)? marks|all questions are compulsory|attempt all questions|answer all questions|copyright|©|invigilator|date\s*:|[-_ ]{4,}|.*\b(?:public school|vidyalaya)\s*$)",
    re.I,
)
SUBJECTS = {
    "Mathematics": r"quadratic|polynomial|trigonometry|find x|solve for|factorise|factorize|hypotenuse|algebra|coefficient|गणित",
    "Biology": r"photosynthesis|chlorophyll|mitochondria|photosynthetic|cell membrane|osmosis|जीव विज्ञान",
    "Physics": r"newton.s laws?|acceleration|kinetic energy|refraction|momentum",
    "Chemistry": r"periodic table|atomic number|oxidation|chemical reaction|valency",
    "History": r"mughal|french revolution|civil disobedience|independence movement",
    "Geography": r"latitude|longitude|tectonic plates|monsoon",
    "Computer Science": r"algorithm|binary search|computer program|python code",
}


def check_subject(text, subject):
    heading = re.search(
        r"(?im)^\s*(?:subject\s*[:\-]\s*)?(mathematics|maths|science|social science|physics|biology|chemistry|english|hindi|urdu|punjabi|sanskrit|history|geography|computer science)\s*$",
        text,
    )
    found = {k for k, v in SUBJECTS.items() if re.search(v, text, re.I)}
    allowed = {subject}
    if subject == "Science":
        allowed.update(["Biology", "Physics", "Chemistry"])
    if subject == "Social Science":
        allowed.update(["History", "Geography"])
    if heading:
        found = {"Mathematics" if heading[1].lower() == "maths" else heading[1].title()}
    if (
        found
        and not found.intersection(allowed)
        and (heading or subject in SUBJECTS or subject in ("Science", "Social Science"))
    ):
        raise HTTPException(
            422,
            "Paper appears to be for another subject. Remove this batch and upload papers for "
            + subject
            + ".",
        )

    return bool(found.intersection(allowed))


def extract(pages, subject):
    text = "\n".join(p["text"] for p in pages)
    matched = check_subject(text, subject)
    lines = []
    skipping = False
    group_end = 0
    for raw in text.splitlines():
        line = raw.strip()
        if not line or NOISE.match(line):
            continue
        if re.match(r"^(?:answer key|solutions|answers)\b", line, re.I):
            break
        if re.match(r"^(?:solution|explanation|ans\.?|answer)\s*[:\-]", line, re.I):
            skipping = True
            continue
        if START.match(line) or re.match(r"^section\s+\w+", line, re.I):
            skipping = False
        if skipping:
            continue
        if re.match(r"(?i)^(?:read|study|case study|passage).*", line):
            span = re.search(r"(?i)questions?\s+(\d{1,3})\s*(?:[–—-]|to)\s*(\d{1,3})", line)
            if span and int(span[2]) >= int(span[1]):
                group_end = int(span[2])
                lines.append("9998. " + line)
                continue
        if group_end:
            sub = START.match(line)
            if sub:
                number = int(next(x for x in sub.groups()[:3] if x))
                if number <= group_end:
                    lines.append("(" + str(number) + ") " + sub[4])
                    if number == group_end:
                        group_end = 0
                    continue
                group_end = 0
            else:
                lines.append(line)
                continue
        if line == "OR":
            lines.append("9999.")
            continue
        if re.match(
            r"^(?:what|why|which|how|when|where|who|define|calculate|evaluate|find|solve|describe|explain|prove|simplify|state|list|draw)\b",
            line,
            re.I,
        ) and not START.match(line):
            if not lines or not re.fullmatch(r"\d+[.)]", lines[-1]):
                line = "9999. " + line
        lines.append(line)
    result = []
    for q in parse([{"text": "\n".join(lines)}]):
        if NOISE.match(q["text"]) or re.match(
            r"^(?:read all instructions|each question carries|this paper contains|do not write|write your name)",
            q["text"],
            re.I,
        ):
            continue
        if q["text"] or q["subparts"]:
            result.append(q)
    grouped = []
    for q in result:
        if grouped and grouped[-1]["number"] == "9998" and q["number"].isdigit():
            span = re.search(r"(?i)questions?\s+(\d{1,3})\s*(?:[–—-]|to)\s*(\d{1,3})", grouped[-1]["text"])
            if span and int(span[1]) <= int(q["number"]) <= int(span[2]):
                parts = [q["text"]] + [f"({x['label']}) {x['text']}" for x in q["options"] + q["subparts"]]
                grouped[-1]["subparts"].append({"label": q["number"], "text": " ".join(parts)})
                grouped[-1]["marks"] = (grouped[-1]["marks"] or 0) + (q["marks"] or 1)
                continue
        grouped.append(q)
    if not matched or not grouped:
        from .selection import recover

        fallback = recover(lines, subject)
        if fallback is not None:
            return fallback
    return grouped
