import os
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from cyom import accounts
from cyom.api import app
from cyom.migrate import migrate

pytestmark = pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="requires test postgres")


@pytest.fixture
def database(monkeypatch):
    url = os.environ["TEST_DATABASE_URL"]
    schema = "test_" + uuid4().hex
    with psycopg.connect(url, autocommit=True) as db:
        db.execute(f"CREATE SCHEMA {schema}")
        try:
            isolated = psycopg.conninfo.make_conninfo(url, options=f"-c search_path={schema}")
            monkeypatch.setattr(accounts, "DATABASE_URL", isolated)
            monkeypatch.setattr("cyom.migrate.DATABASE_URL", isolated)
            migrate()
            migrate()
            yield
        finally:
            db.execute(f"DROP SCHEMA {schema} CASCADE")


def client():
    return TestClient(app, base_url=accounts.origin,
                      headers={"Origin": accounts.origin, "X-CYOM": "1"})


def test_account_lifecycle(database):
    a = client()
    data = {"email": "Student@example.org", "password": "an example for tests only"}
    assert a.get("/workspaces").status_code == 401
    assert a.post("/auth/register", json=data, headers={"Origin": "https://other.example"}).status_code == 403
    bad = a.post("/auth/register", json=dict(data, password="short"))
    assert bad.status_code == 422 and "short" not in bad.text
    result = a.post("/auth/register", json=data)
    assert result.status_code == 201 and "HttpOnly" in result.headers["set-cookie"]
    assert a.get("/auth/me").json()["email"] == "student@example.org"
    assert a.post("/auth/register", json=data).status_code == 409
    assert a.post("/auth/logout").is_success
    assert a.get("/auth/me").status_code == 401
    assert a.post("/auth/login", json=dict(data, password="another wrong password")).status_code == 401
    assert a.post("/auth/login", json=data).is_success
    with psycopg.connect(accounts.DATABASE_URL) as db:
        db.execute("UPDATE sessions SET expires_at=now()-interval '1 minute'")
    assert a.get("/auth/me").status_code == 401


def test_owner_scope(database):
    a, b = client(), client()
    for c, email in [(a, "a@example.org"), (b, "b@example.org")]:
        assert c.post("/auth/register", json={"email": email, "password": "a test passphrase only"}).is_success
    root = "/workspaces"
    first = a.get(root).json()[0]
    assert a.delete(root + "/" + first["id"]).status_code == 409
    data = {"name": "Physics"}
    path = root + "/" + a.post(root, json=data).json()["id"]
    assert a.post(root, json=data).status_code == 409
    assert a.post(root, json={"name": "   "}).status_code == 422
    assert len(b.get(root).json()) == 1
    assert b.get(path).status_code == b.patch(path, json=data).status_code == b.delete(path).status_code == 404
    assert a.patch(path, json={"name": "Math"}).json()["name"] == "Math"
    assert a.get(path).json()["name"] == "Math"
    assert a.delete(path).is_success
    assert a.get(root).json() == [first]


def test_attempt_limit(database):
    c = client()
    data = {"email": "limit@example.org", "password": "a test passphrase only"}
    for _ in range(10):
        assert c.post("/auth/login", json=data).status_code == 401
    assert c.post("/auth/login", json=data).status_code == 429
