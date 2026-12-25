import psycopg
from fastapi.testclient import TestClient

from cyom.api import app
from cyom.worker import ping

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_unavailable_database(monkeypatch):
    def offline(*args, **kwargs):
        raise psycopg.OperationalError("internal details")

    monkeypatch.setattr(psycopg, "connect", offline)
    response = client.get("/ready")
    assert response.status_code == 503
    assert "internal details" not in response.text


def test_worker_task():
    assert ping.apply().get() == "pong"
