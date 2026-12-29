import json
import os

import httpx
import pytest

from cyom import evaluate, issues, selection, similarity


def test_local_no_cloud(monkeypatch):
    monkeypatch.setenv("CYOM_AI_PROVIDER", "ollama")
    for name in ("VISION", "EMBEDDING"):
        monkeypatch.setenv(f"CYOM_{name}_KEY", "private")
        monkeypatch.setenv(f"CYOM_{name}_URL", "https://example.org")
        monkeypatch.setenv(f"CYOM_{name}_MODEL", "paid")
    results = iter([{"matches": True, "labels": ["drop", "start"]}, {"verdict": "clear"}, {"marks": []}])
    calls = []

    def post(url, **kwargs):
        assert url == "http://127.0.0.1:11434/api/chat"
        assert kwargs["trust_env"] is False
        assert "headers" not in kwargs
        data = kwargs["json"]
        assert data["model"] == "gemma3:4b" and data["format"]["properties"]
        calls.append(data)
        return httpx.Response(
            200, request=httpx.Request("POST", url), json={"message": {"content": json.dumps(next(results))}}
        )

    monkeypatch.setattr(httpx, "post", post)
    assert similarity.vectors(["question"]) is None
    assert selection.select("Mathematics", ["Title", "What is 2+2?"]).groups == [[1]]
    assert issues.inspect({"text": "Q", "figure": "data:image/png;base64,Zm9v"}) == "clear"
    assert calls[1]["messages"][1]["images"] == ["Zm9v"]
    assert evaluate.assess([], [], [], True) == []
    with pytest.raises(ValueError):
        issues.inspect({"text": "Q", "figure": "https://example.org/image"})
    monkeypatch.setenv("CYOM_AI_PROVIDER", "off")
    with pytest.raises(ValueError):
        selection.select("Math", ["Q"])


def test_local_outage_never_retries_remote(monkeypatch):
    monkeypatch.setenv("CYOM_AI_PROVIDER", "ollama")

    def offline(url, **kwargs):
        assert url.startswith("http://127.0.0.1:")
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx, "post", offline)
    with pytest.raises(httpx.ConnectError):
        issues.inspect({"text": "Question"})


def test_fallback_excludes_worksheet_title_and_answer_key(monkeypatch):
    from cyom import selection
    from cyom.clean import extract

    prompt = "Determine the value of x if x + 2 = 5."

    def select(subject, lines):
        assert lines == [prompt]
        return selection.Selection(matches=True, groups=[[0]])

    monkeypatch.setenv("CYOM_AI_PROVIDER", "ollama")
    monkeypatch.setenv("CYOM_AI_EXTRACTION", "1")
    monkeypatch.setattr(selection, "select", select)
    rows = extract([{"text": f"School practice worksheet\n{prompt}\nAnswer key\nx = 3"}], "Mathematics")
    assert [r["text"] for r in rows] == [prompt]


@pytest.mark.skipif(os.getenv("CYOM_TEST_OLLAMA") != "1", reason="requires local Gemma 3")
def test_live_local_questions(monkeypatch):
    from cyom.clean import extract

    monkeypatch.setenv("CYOM_AI_PROVIDER", "ollama")
    monkeypatch.setenv("CYOM_AI_EXTRACTION", "1")
    prompt = "Determine the value of x if x + 2 = 5."
    rows = extract([{"text": f"School practice worksheet\n{prompt}\nAnswer key\nx = 3"}], "Mathematics")
    assert [row["text"] for row in rows] == [prompt]
    assert selection.select(
        "Mathematics", ["Determine x if x + 1 = 4.", "Determine y if y - 5 = 3."]
    ).groups == [[0], [1]]
    assert issues.inspect({"text": prompt}) == "clear"
    assert (
        issues.inspect({"text": "Find the area of the shaded triangle in the missing diagram."})
        == "incomplete"
    )
