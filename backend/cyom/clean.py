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


ALIASES = {
    "Mathematics": ["गणित", "गणितम्", "ریاضی", "ਗਣਿਤ"],
    "Science": ["विज्ञान", "विज्ञानम्", "سائنس", "ਵਿਗਿਆਨ"],
    "Social Science": ["सामाजिक विज्ञान", "سماجی علوم", "ਸਮਾਜਿਕ ਵਿਗਿਆਨ"],
    "History": ["इतिहास", "تاریخ", "ਇਤਿਹਾਸ"],
    "Geography": ["भूगोल", "جغرافیہ", "ਭੂਗੋਲ"],
    "Physics": ["भौतिक विज्ञान", "भौतिकी", "طبیعیات", "ਭੌਤਿਕ ਵਿਗਿਆਨ"],
    "Chemistry": ["रसायन विज्ञान", "کیمیا", "ਰਸਾਇਣ ਵਿਗਿਆਨ"],
    "Biology": ["जीव विज्ञान", "जीवविज्ञान", "حیاتیات", "ਜੀਵ ਵਿਗਿਆਨ"],
    "Hindi": ["हिंदी", "हिन्दी"],
    "English": ["अंग्रेजी", "انگریزی", "ਅੰਗਰੇਜ਼ੀ"],
    "Sanskrit": ["संस्कृत", "संस्कृतम्"],
    "Punjabi": ["ਪੰਜਾਬੀ"],
    "Urdu": ["اردو"],
}
HEADING = {alias: name for name, aliases in ALIASES.items() for alias in aliases}
SPAN = re.compile(
    r"(?:questions?|q(?:uestions?)?\.?\s*(?:nos?\.?)?|प्रश्न(?:ों)?|سوالات|ਪ੍ਰਸ਼ਨ)\s*"
    r"(\d{1,3})\s*(?:[–—-]|to|से|تا|ਤੋਂ)\s*(\d{1,3})",
    re.I,
)
INLINE_ANSWER = re.compile(
    r"\s+(?:correct answer|solution|explanation|ans(?:wer)?\.?|हल|उत्तर|جواب|ਹੱਲ)\s*[:：]\s*", re.I
)
INSTRUCTION = re.compile(
    r"^(?:attempt all questions|all questions are compulsory|each question carries|this (?:question )?paper (?:contains|consists)|do not write|write your (?:name|roll)|use of calculators|general instructions|maximum marks|time allowed|instructions to candidates)\b",
    re.I,
)


def question_lines(text):
    for raw in text.splitlines():
        line = raw.strip()
        if local_header(line) or re.fullmatch(
            r"(?:subject\s*[:–-]\s*)?(?:maths|mathematics|science|social science|physics|biology|chemistry|english|hindi|urdu|punjabi|sanskrit|history|geography|computer science)",
            line,
            re.I,
        ):
            continue
        if re.match(
            r"^(?:printed pages|paper code|set code|download (?:our|more)|follow us|subscribe to|turn over|end of (?:question )?paper)\b",
            line,
            re.I,
        ):
            continue
        numbered = START.match(line)
        if INSTRUCTION.match(numbered[4] if numbered else line):
            continue
        # A standalone divider or punctuation followed by OR can introduce a
        # second question. Preserve conjunctions inside ordinary sentences.
        parts = re.split(r"(?<=[?.।؟\]])\s+(?:OR|अथवा|یا|ਜਾਂ)\s+(?=\S)", line)
        for index, part in enumerate(parts):
            if index:
                yield "OR"
            answer = INLINE_ANSWER.search(part)
            if answer:
                yield part[: answer.start()]
                yield "Solution:"
            else:
                yield part


def local_header(line):
    return HEADING.get(re.sub(r"^(?:विषय|विषयः|مضمون|ਵਿਸ਼ਾ)\s*[:–-]?\s*", "", line.strip()))


def check_subject(text, subject):
    heading = re.search(
        r"(?im)^\s*(?:subject\s*[:\-]\s*)?(mathematics|maths|science|social science|physics|biology|chemistry|english|hindi|urdu|punjabi|sanskrit|history|geography|computer science)\s*$",
        text,
    )
    local = {local_header(line) for line in text.splitlines() if local_header(line)}
    found = {k for k, v in SUBJECTS.items() if re.search(v, text, re.I)}
    allowed = {subject, re.sub(r" (?:Core|Elective|Literature)$", "", subject)}
    if subject == "Applied Mathematics":
        allowed.add("Mathematics")
    if subject == "Science":
        allowed.update(["Biology", "Physics", "Chemistry"])
    if subject == "Social Science":
        allowed.update(["History", "Geography"])
    if heading:
        found = {"Mathematics" if heading[1].lower() == "maths" else heading[1].title()}
    if local:
        found = local
    if (
        found
        and not found.intersection(allowed)
        and (heading or local or subject in SUBJECTS or subject in ("Science", "Social Science"))
    ):
        raise HTTPException(
            422,
            "Paper appears to be for another subject. Remove this batch and upload papers for "
            + subject
            + ".",
        )

    return bool(found.intersection(allowed))


REUPLOAD = (
    "This saved mock contains unreadable text or incomplete questions. "
    "Create a new collection and upload the original papers again."
)


def broken_font(text):
    # Legacy encodings often map Devanagari glyphs to combinations of
    # Latin letters, dollar signs and braces rather than Unicode words.
    if re.search(r"\(cid:\d+\)|\ufffd{2,}|[\ue000-\uf8ff]{3,}", text):
        return True
    markers = re.findall(r"H(?:o)?\$|go_r|[a-zA-Z]\{O[Ee]|[A-Za-z][§Ì¥à][A-Za-z]", text)
    return len(markers) >= 2 or bool(markers and len(re.findall(r"[$_§{}àÌ¥°±]", text)) >= 3)


def fragment(q):
    if q.get("facsimile"):
        return False
    text = " ".join([q["text"], *(part["text"] for part in q.get("options", []) + q.get("subparts", []))])
    if re.search(
        r"minute[s]? time has been allotted|will read the question paper|write the q\.?p\.? code|this question paper (?:contains|consists)",
        text,
        re.I,
    ):
        return True
    if re.search(r"\bsection\s+[a-z]\b.*\bsection\s+[a-z]\b", q.get("section") or "", re.I):
        return True
    if re.fullmatch(r"assertion|reason|attempt either option|section [a-z]", q["text"].strip(" .:"), re.I):
        return True
    if (
        len(re.findall(r"\b\d+[a-z]{3,}\b|[a-z]{2,}[@$=][a-z]{2,}|\b[a-z]+\d+\b", text, re.I)) >= 3
        and len(re.findall(r"\b[a-z]{3,}\b", text, re.I)) >= 8
        and not re.search(r"\b(the|which|find|is|of|and|for|given|explain)\b", text, re.I)
    ):
        return True
    if broken_font(text):
        return True
    if re.search(r"[\u0900-\u097f\u0600-\u06ff\u0a00-\u0a7f]", text):
        return False
    if re.search(r"[=+×÷√∫≤≥]", text) and any(c.isalnum() for c in text):
        return False
    return sum(c.isalpha() for c in text) < 4


def damaged(items):
    return any(fragment(q) for q in items)


def extract(pages, subject):
    text = "\n".join(p["text"] for p in pages)
    if any(broken_font(line) for line in text.splitlines()):
        raise HTTPException(422, "Unreadable PDF font. Upload a clear scan or an English-only copy.")
    matched = check_subject(text, subject)
    lines = []
    skipping = False
    group_end = 0
    for raw in question_lines(text):
        line = raw.strip()
        if (
            not line
            or NOISE.match(line)
            or re.fullmatch(
                r"(?:[\w&-]+\s+){0,7}(?:worksheet|practice paper|question paper|sample paper)(?:\s*[-:#]?\s*\d+)?",
                line,
                re.I,
            )
            and not lines
            or local_header(line)
            or re.match(r"^(?:सामान्य निर्देश|पृष्ठ संख्या|अनुक्रमांक|عام ہدایات|رول نمبر|ਆਮ ਹਦਾਇਤਾਂ|ਰੋਲ ਨੰਬਰ)", line)
        ):
            continue
        if re.match(r"^(?:उत्तर कुंजी|उत्तरमाला|جوابی کلید|ਉੱਤਰ ਕੁੰਜੀ)", line):
            break
        if re.match(r"^(?:हल|उत्तर|جواب|ਹੱਲ|ਉੱਤਰ)\s*[:–-]", line):
            skipping = True
            continue
        if line in ("अथवा", "वा", "یا", "ਜਾਂ"):
            line = "OR"
        line = re.sub(r"^(?:प्रश्न|प्रश्नः|سوال|ਪ੍ਰਸ਼ਨ)\s*(\d+)\s*[:.)۔।-]\s*", r"\1. ", line)
        if not line:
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
        if re.match(r"^(?:read|study|case[ -]study|passage|निम्न|दिए|अनुच्छेद|درج|ਹੇਠ)", line, re.I):
            span = SPAN.search(line)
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
        if line.upper() in ("OR", "(OR)"):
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
        if re.fullmatch(r"\s*\d+\s*", q["text"]) and not (q["options"] or q["subparts"]):
            continue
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
            span = SPAN.search(grouped[-1]["text"])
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
