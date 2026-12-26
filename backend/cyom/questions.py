"""Deterministic parsing for numbered, predominantly single-column exam papers."""

import re

START = re.compile(
    r"^(?:(?:q(?:uestion)?\.?\s*)?(\d{1,4})[.):]|q(?:uestion)?\.?\s*(\d{1,4})\b|\((\d{1,4})\))\s*(.*)$",
    re.IGNORECASE,
)
LABEL = re.compile(r"(?<!\S)(?:\(([A-Ha-h]|[ivx]+)\)|([A-Ha-h]|[ivx]+)[.)])\s*")
MARK = re.compile(r"[\[(]\s*(\d+(?:\.\d+)?)\s*(?:marks?|pts?)?\s*[\])]\s*$", re.IGNORECASE)
KEY = re.compile(r"^(?:answer\s*key|answers)\s*[:\-]?\s*(.*)$", re.IGNORECASE)
PAIR = re.compile(r"(\d{1,4})\s*[:.)\-]\s*\(?([A-H])\)?\b", re.IGNORECASE)
ANSWER = re.compile(r"^(?:answer|ans|correct answer)\.?\s*[:\-]\s*(.+)", re.IGNORECASE)


def parse(pages):
    questions, keys = [], {}
    current = None
    key_mode = False
    section = ""
    for page, source in enumerate(pages, 1):
        for line_no, raw in enumerate(source["text"].splitlines(), 1):
            line = raw.strip()
            if not line:
                continue
            if re.match(r"^section\s+\w+", line, re.IGNORECASE):
                section, current, key_mode = line, None, False
                continue
            heading = KEY.match(line)
            if heading:
                key_mode = True
                line = heading[1]
            if key_mode:
                for number, answer in PAIR.findall(line):
                    keys[number] = answer.upper()
                continue
            start = START.match(line)
            if start:
                current = dict(
                    number=next(x for x in start.groups()[:3] if x),
                    page=page,
                    line=line_no,
                    section=section,
                    explanation="",
                    text="",
                    marks=None,
                    options=[],
                    subparts=[],
                    answer=None,
                )
                questions.append(current)
                line = start[4]
            if current is None:
                continue
            explanation = re.match(r"^(?:explanation|solution)\s*[:\-]\s*(.+)", line, re.I)
            if explanation:
                current["explanation"] = explanation[1]
                continue
            answer = ANSWER.match(line)
            if answer:
                current["answer"] = answer[1]
                continue
            mark = MARK.search(line)
            if mark:
                current["marks"] = float(mark[1])
                line = line[: mark.start()].strip()
            labels = list(LABEL.finditer(line))
            prefix = line[: labels[0].start()] if labels else line
            if prefix.strip():
                items = current["subparts"] or current["options"]
                target = items[-1] if items else current
                target["text"] = (target["text"] + " " + prefix.strip()).strip()
            for i, match in enumerate(labels):
                label = match[1] or match[2]
                end = labels[i + 1].start() if i + 1 < len(labels) else len(line)
                kind = "options" if label.isupper() else "subparts"
                current[kind].append({"label": label, "text": line[match.end() : end].strip()})
    for q in questions:
        if q["answer"] is None:
            q["answer"] = keys.get(q["number"])
        if (
            q["answer"]
            and not q["options"]
            and q["subparts"]
            and all(part["label"] in "abcdefgh" for part in q["subparts"])
        ):
            if q["answer"].strip("()").lower() in {p["label"] for p in q["subparts"]}:
                q["options"], q["subparts"] = q["subparts"], []
    return questions
