import json

import httpx
import pytest

from cyom import evaluate, issues, selection, similarity


def test_local_no_cloud(monkeypatch):
    monkeypatch.setenv("CYOM_AI_PROVIDER", "ollama")
    for name in ("VISION", "EMBEDDING"):
        monkeypatch.setenv(f"CYOM_{name}_KEY", "private")
        monkeypatch.setenv(f"CYOM_{name}_URL", "https://example.org")
        monkeypatch.setenv(f"CYOM_{name}_MODEL", "paid")
    results = iter([{"matches": True, "groups": [[1]]}, {"verdict": "clear"}, {"marks": []}])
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
