"""Local OpenAI cost ledger. Store counts and charges only, never input or keys."""

import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

import httpx

# Nanodollars per token, standard pricing. Reserve before sending and keep
# the reservation on ambiguous failures, including response timeouts.
LIMIT = 2_000_000_000
RATES = {"gpt-5.4-mini": (750, 4500), "text-embedding-3-small": (20, 0)}


class BudgetError(httpx.HTTPError):
    pass


class AllowanceReached(BudgetError):
    pass


def ledger():
    path = Path.home() / ".cyom" / "openai-usage.sqlite3"
    path.parent.mkdir(exist_ok=True, parents=True)
    db = sqlite3.connect(path, timeout=10)
    db.execute(
        "CREATE TABLE IF NOT EXISTS usage (id INTEGER PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP, model TEXT, charge INTEGER, inputs INTEGER, outputs INTEGER)"
    )
    return db


def spent():
    with closing(ledger()) as db:
        return db.execute("SELECT COALESCE(SUM(charge),0) FROM usage").fetchone()[0]


def post(url, *, headers, json: dict, timeout):
    if os.getenv("CYOM_AI_PROVIDER") != "openai" and not url.startswith("https://api.openai.com/"):
        return httpx.post(url, headers=headers, json=json, timeout=timeout)
    model = json["model"]
    chat = "messages" in json
    endpoint = "chat/completions" if chat else "embeddings"
    if url != "https://api.openai.com/v1/" + endpoint or model != (
        "gpt-5.4-mini" if chat else "text-embedding-3-small"
    ):
        raise BudgetError("Unpriced provider or model")
    rin, rout = RATES[model]
    if chat:
        json.update(
            max_completion_tokens=3072, reasoning_effort=json.get("reasoning_effort", "none"), store=False
        )
    reserve = bound(json) * rin + json.get("max_completion_tokens", 0) * rout
    with closing(ledger()) as db:
        with db:
            db.execute("BEGIN IMMEDIATE")
            total = db.execute("SELECT COALESCE(SUM(charge),0) FROM usage").fetchone()[0]
            if total + reserve > LIMIT:
                raise AllowanceReached("CYOM OpenAI spending allowance reached")
            row = db.execute("INSERT INTO usage(model,charge) VALUES(?,?)", (model, reserve)).lastrowid
        response = httpx.post(url, headers=headers, json=json, timeout=timeout, trust_env=False)
        if response.status_code in (400, 401, 403, 404, 429):
            with db:
                db.execute("UPDATE usage SET charge=0 WHERE id=?", (row,))
        response.raise_for_status()
        usage = response.json().get("usage", {})
        inputs = usage.get("prompt_tokens")
        outputs = usage.get("completion_tokens", None if chat else 0)
        if all(isinstance(n, int) and n >= 0 for n in (inputs, outputs)):
            with db:
                db.execute(
                    "UPDATE usage SET charge=?,inputs=?,outputs=? WHERE id=?",
                    (inputs * rin + outputs * rout, inputs, outputs, row),
                )
        return response


def bound(payload):
    if "input" in payload:
        return 256 + sum(len(s.encode()) + 8 for s in payload["input"])
    # Text byte count overestimates ordinary token counts. High image detail
    # has a 2500 patch maximum with a 1.2 multiplier on this model.
    cost = 1024
    for message in payload["messages"]:
        content = message["content"]
        if isinstance(content, str):
            cost += len(content.encode()) + 32
            continue
        for part in content:
            if part["type"] == "image_url":
                part["image_url"]["detail"] = "high"
                cost += 3200
            else:
                cost += len(json.dumps(part, ensure_ascii=False).encode()) + 32
    return cost
