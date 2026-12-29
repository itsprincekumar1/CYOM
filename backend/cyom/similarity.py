"""Private, per-collection question matching. Embeddings are opt-in and transient."""

import math
import os
import re
from hashlib import sha256

import httpx


def signature(q):
    words = " ".join([q["text"], *(s["text"] for s in q["subparts"])]).casefold()
    words = re.sub(
        r"^(?:what is|define|explain|describe|give the definition of|what do you mean by)(?: the process of)?\s+",
        "",
        words,
    )
    words = re.sub(r"^(?:calculate|compute|determine|find)(?: the value of)?\s+", "find ", words)
    words = re.sub(r"\d+(?:\.\d+)?", "#", " ".join(words.split()).rstrip("?. "))
    words = re.sub(r"[।॥؟۔?!]+$", "", words).strip()
    words = re.sub(
        r"\s+(?:क्या है|को परिभाषित कीजिए|की परिभाषा लिखिए|क्या होता है|ਕੀ ਹੈ|ਦੀ ਪਰਿਭਾਸ਼ਾ ਦਿਓ|کیا ہے|کی تعریف کریں|किम्)$",
        "",
        words,
    )
    if q.get("figure"):
        words += sha256(q["figure"].encode()).hexdigest()
    return words


def safe_for_similarity(q):
    return not (
        q.get("figure")
        or q["subparts"]
        or any(token in q["text"] for token in ("नहीं", "असत्य", "गलत", "ਨਹੀਂ", "ਗਲਤ", "نہیں", "غلط", "नास्ति"))
        or re.search(r"[\d=<>+−*/]|\b(not|except|false|least|incorrect|never)\b", q["text"], re.I)
    )


def vectors(texts):
    if os.getenv("CYOM_AI_PROVIDER", "openai") != "openai":
        return None
    url = os.getenv("CYOM_EMBEDDING_URL", "")
    key = os.getenv("CYOM_EMBEDDING_KEY")
    model = os.getenv("CYOM_EMBEDDING_MODEL")
    if not (url.startswith("https://") and model and key):
        return None
    result = []
    try:
        for start in range(0, len(texts), 64):
            batch = texts[start : start + 64]
            response = httpx.post(
                url,
                headers={"Authorization": "Bearer " + key},
                json={"model": model, "input": batch},
                timeout=15,
            )
            response.raise_for_status()
            entries = sorted(response.json()["data"], key=lambda x: x["index"])
            if [x["index"] for x in entries] != list(range(len(batch))):
                raise ValueError()
            for entry in entries:
                v = entry["embedding"]
                norm = math.hypot(*v)
                if not math.isfinite(norm) or not norm or (result and len(v) != len(result[0])):
                    raise ValueError()
                result.append([n / norm for n in v])
        return result
    except (httpx.HTTPError, KeyError, TypeError, ValueError, OverflowError):
        # Keep distinct questions when the optional semantic service is down.
        return None


def consolidate(pool, groups):
    entries = {}
    seen = {}
    for q in pool:
        k = signature(q)
        if k in entries:
            entries[k]["frequency"] += q["frequency"]
        else:
            entries[k] = q.copy()
    old = set(entries)
    for copies in groups:
        first = copies[0]
        key = signature(first)
        if not key:
            continue
        if key not in entries:
            q = {k: first[k] for k in ("text", "section", "options", "subparts")}
            if first.get("figure"):
                q["figure"] = first["figure"]
            if first.get("facsimile"):
                q.update(facsimile=first["facsimile"], source_slot=first["source_slot"])
            q.update(marks=first["marks"] or (1 if q["options"] else 2), frequency=0)
            entries[key] = q
        seen.setdefault(key, set()).update(x["document_id"] for x in copies)
    eligible = [k for k, q in entries.items() if safe_for_similarity(q)]
    if len(eligible) > 1 and any(k not in old for k in eligible):
        embeds = vectors(eligible)
        if embeds:
            representatives = []
            for key, v in zip(eligible, embeds, strict=True):
                target = None
                if key not in old:
                    target = next((k for k, u in representatives if math.sumprod(u, v) >= 0.96), None)
                if target is None:
                    representatives.append((key, v))
                else:
                    seen.setdefault(target, set()).update(seen.pop(key))
                    del entries[key]
    for k, documents in seen.items():
        entries[k]["frequency"] += len(documents)
    return list(entries.values())
