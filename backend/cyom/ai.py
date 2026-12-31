"""Structured model calls. Local mode has no external fallback or proxy."""

import os

import httpx

from . import budget


def local():
    return os.getenv("CYOM_AI_PROVIDER", "openai") == "ollama"


def configured():
    if local():
        return True
    return (
        os.getenv("CYOM_AI_PROVIDER", "openai") == "openai"
        and all(os.getenv(k) for k in ("CYOM_VISION_KEY", "CYOM_VISION_MODEL", "CYOM_VISION_URL"))
        and os.environ["CYOM_VISION_URL"].startswith("https://")
    )


def complete(messages, schema, timeout=40, review=False):
    if not configured():
        raise ValueError("AI provider unavailable")
    if local():
        native = []
        for message in messages:
            parts = message["content"]
            if isinstance(parts, str):
                native.append(message)
                continue
            text = []
            images = []
            for part in parts:
                if part["type"] == "text":
                    text.append(part["text"])
                else:
                    prefix, _, data = part["image_url"]["url"].partition(",")
                    if prefix not in ("data:image/jpeg;base64", "data:image/png;base64") or not data:
                        raise ValueError("Expected inline image")
                    images.append(data)
                    text.append("[img]")
            native.append({"role": message["role"], "content": "\n".join(text), "images": images})
        response = httpx.post(
            "http://127.0.0.1:11434/api/chat",
            json={
                "model": "gemma3:4b",
                "stream": False,
                "truncate": False,
                "messages": native,
                "format": schema,
                "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 3072},
            },
            timeout=httpx.Timeout(600, connect=5),
            trust_env=False,
        )
        response.raise_for_status()
        body = response.json()
        if body.get("done_reason") == "length" or body.get("prompt_eval_count", 0) >= 8192:
            raise ValueError("Incomplete local response")
        return body["message"]["content"]
    response = budget.post(
        os.environ["CYOM_VISION_URL"],
        headers={"Authorization": "Bearer " + os.environ["CYOM_VISION_KEY"]},
        timeout=timeout,
        json={
            "model": (os.getenv("CYOM_REVIEW_MODEL") if review else None) or os.environ["CYOM_VISION_MODEL"],
            "response_format": {"type": "json_object"},
            **(
                {"reasoning_effort": "low"}
                if schema.get("title") in ("Grades", "Correction", "Review")
                and os.getenv("CYOM_AI_PROVIDER") == "openai"
                else {}
            ),
            "messages": messages,
        },
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]
