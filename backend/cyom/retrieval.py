"""Local sparse lexical/concept embeddings. No source material leaves the project."""

import re
from collections import Counter
from math import sqrt

SYNONYMS = {
    word: group[0]
    for group in [
        ("gravity", "gravitation", "gravitational"),
        ("speed", "velocity"),
        ("energy", "joule", "joules"),
        ("equation", "equations"),
        ("triangle", "triangles", "triangular"),
        ("cell", "cells", "cellular"),
        ("electric", "electrical", "electricity"),
        ("light", "optics", "optical"),
        ("fraction", "fractions"),
        ("atom", "atomic", "atoms"),
        ("chemical", "chemistry"),
        ("area", "areas"),
        ("calculate", "compute", "find"),
        ("photosynthesis", "chlorophyll"),
        ("water", "h2o"),
        ("motion", "kinematics"),
        ("probability", "chance"),
    ]
    for word in group
}


def embed(text):
    terms = re.findall(r"\w+", text.casefold())
    values = Counter(
        SYNONYMS.get(t, t) for t in terms if t not in {"the", "of", "in", "a", "is", "what", "to", "and"}
    )
    length = sqrt(sum(n * n for n in values.values())) or 1
    return {k: v / length for k, v in values.items()}


def score(query, q):
    text = " ".join([q["text"], *q["tags"].values(), *(p["text"] for p in q["subparts"] + q["options"])])
    vector = embed(text)
    return sum(v * vector.get(k, 0) for k, v in query.items())


def rank(query, groups):
    vector = embed(query)
    pairs = [(max(score(vector, q) for q in group), group) for group in groups]
    return [g for value, g in sorted(pairs, key=lambda pair: -pair[0]) if value > 0]
