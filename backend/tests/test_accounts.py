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
def database(monkeypatch, request):
    url = os.environ["TEST_DATABASE_URL"]
    schema = "test_" + uuid4().hex
    with psycopg.connect(url, autocommit=True) as db:
        db.execute(f"CREATE SCHEMA {schema}")
        try:
            isolated = psycopg.conninfo.make_conninfo(url, options=f"-c search_path={schema}")
            monkeypatch.setattr(accounts, "DATABASE_URL", isolated)
            monkeypatch.setattr("cyom.migrate.DATABASE_URL", isolated)
            if getattr(request, "param", None) == "legacy":
                from pathlib import Path

                with psycopg.connect(isolated) as old:
                    old.execute(Path(accounts.__file__).with_name("001_accounts.sql").read_text())
                    old.execute(
                        "INSERT INTO students(email,password_hash) VALUES ('seed@example.org','fixture')"
                    )
            migrate()
            migrate()
            yield
        finally:
            db.execute(f"DROP SCHEMA {schema} CASCADE")


def client():
    return TestClient(app, base_url=accounts.origin, headers={"Origin": accounts.origin, "X-CYOM": "1"})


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
        assert c.post(
            "/auth/register", json={"email": email, "password": "a test passphrase only"}
        ).is_success
    root = "/workspaces"
    first = a.get(root).json()[0]
    assert a.delete(root + "/" + first["id"]).status_code == 409
    data = {"name": "Physics"}
    path = root + "/" + a.post(root, json=data).json()["id"]
    assert a.post(root, json=data).status_code == 409
    assert a.post(root, json={"name": "   "}).status_code == 422
    assert len(b.get(root).json()) == 1
    assert (
        b.get(path).status_code == b.patch(path, json=data).status_code == b.delete(path).status_code == 404
    )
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


def test_projects(database):
    a, b = client(), client()
    for c, email in [(a, "one@example.org"), (b, "two@example.org")]:
        assert c.post("/auth/register", json={"email": email, "password": "only for test users"}).is_success
    first = a.get("/workspaces").json()[0]["id"]
    second = a.post("/workspaces", json={"name": "Second"}).json()["id"]
    path = f"/workspaces/{first}/projects"
    other = f"/workspaces/{second}/projects"
    assert a.post(path, json={"name": "Outside coverage", "grade": 5}).status_code == 422
    data = {
        "name": " Mechanics ",
        "board": "State board",
        "state_board": "Example",
        "grade": 12,
        "subject": "Physics",
    }
    assert client().get(path).status_code == 401
    assert b.get(path).status_code == 404
    assert b.post(path, json=data).status_code == 404
    assert a.post(path, json={"name": "  "}).status_code == 422
    created = a.post(path, json=data)
    assert created.status_code == 201 and created.json()["name"] == "Mechanics"
    assert a.post(path, json={"name": "mechanics"}).status_code == 409
    assert a.get(other).json() == []
    assert a.post(other, json=data).status_code == 201
    migrate()
    assert a.get(path).json() == [created.json()]


@pytest.mark.parametrize("database", ["legacy"], indirect=True)
def test_upgrade_preserves_existing_student(database):
    with psycopg.connect(accounts.DATABASE_URL) as db:
        assert db.execute("SELECT email FROM students").fetchone() == ("seed@example.org",)
        assert db.execute("SELECT count(*) FROM projects").fetchone() == (0,)
        assert db.execute("SELECT script FROM schema_migrations ORDER BY script").fetchall()[:2] == [
            ("001_accounts.sql",),
            ("002_projects.sql",),
        ]


def test_documents(database, monkeypatch):
    from io import BytesIO
    from zipfile import ZipFile

    from cryptography.fernet import Fernet
    from pypdf import PdfWriter

    from cyom import processor

    monkeypatch.setattr(processor, "scan", lambda *_: True)
    key = Fernet.generate_key()
    monkeypatch.setenv("CYOM_STORAGE_KEY", key.decode())
    a, b = client(), client()
    for c, email in [(a, "a@example.org"), (b, "b@example.org")]:
        assert c.post("/auth/register", json={"email": email, "password": "only for testing docs"}).is_success
    ws = a.get("/workspaces").json()[0]["id"]
    projects = f"/workspaces/{ws}/projects"
    pid = a.post(projects, json={"name": "History"}).json()["id"]
    path = f"{projects}/{pid}/documents"
    pdf = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.write(pdf)
    word = BytesIO()
    with ZipFile(word, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<Types><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        )
        archive.writestr(
            "word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>1. Physics</w:t></w:r></w:p></w:body></w:document>',
        )

    assert client().get(path).status_code == 401
    assert b.get(path).status_code == 404
    for name, data in [("paper.pdf", pdf.getvalue()), ("paper.docx", word.getvalue())]:
        args = {"headers": {"X-Filename": name}, "content": data}
        assert b.post(path, **args).status_code == 404
        result = a.post(path, **args)
        assert result.status_code == 201
        assert a.post(path, **args).json() == result.json()
        doc = path + "/" + result.json()["id"]
        assert a.post(doc + "/ticket").status_code == 404
        assert processor.run_once()
        pages = a.get(doc + "/pages").json()
        assert pages[0]["text"] == ("1. Physics" if name.endswith(".docx") else "")
        assert b.get(doc + "/pages").status_code == 404
        assert b.get(doc + "/questions").status_code == 404
        questions = a.get(doc + "/questions").json()
        if name.endswith(".docx"):
            original = questions[0]
            assert original["text"] == "Physics"
            url = doc + "/questions/1"
            draft = dict(
                revision=0,
                confirmed=False,
                number="4",
                section="Science",
                text="What is speed?",
                marks=2,
                answer="A",
                subparts=[],
                options=[dict(label="A", text="Distance / time"), dict(label="B", text="Time / distance")],
            )
            assert b.put(url, json=draft).status_code == 404
            assert a.put(url, json=dict(draft, page=5)).status_code == 422
            assert a.put(url, json=dict(draft, line=1)).status_code == 422
            assert a.put(url, json=dict(draft, marks=-2)).status_code == 422
            assert a.put(url, json=draft).json()["revision"] == 1
            assert a.put(url, json=draft).status_code == 409
            assert a.put(url, json=dict(draft, revision=1, confirmed=True)).is_success
            saved = a.get(doc + "/questions").json()[0]
            assert saved["confirmed"] and saved["text"] == draft["text"]
            assert saved["original"] == original["original"]
            assert saved["original"]["text"] == "Physics"
            for field in ("page", "line", "document_id", "ordinal"):
                assert saved[field] == original[field]
            assert a.get(doc + "/pages").json() == pages
            reopened = a.put(url, json=dict(draft, revision=2)).json()
            assert not reopened["confirmed"] and reopened["revision"] == 3
            with psycopg.connect(accounts.DATABASE_URL) as db:
                changes = db.execute("SELECT ciphertext FROM question_reviews").fetchall()
                assert len(changes) == 3
                assert all(b"What is speed?" not in bytes(r[0]) for r in changes)
        else:
            assert questions == []
        assert b.post(doc + "/ticket").status_code == 404
        ticket = a.post(doc + "/ticket").json()["ticket"]
        headers = {"X-Ticket": ticket}
        assert b.post(doc + "/download", headers=headers).status_code == 404
        assert a.post(doc + "/download").status_code == 403
        f = Fernet(key)
        expired = f.encrypt_at_time(f.decrypt(ticket.encode()), 1).decode()
        assert a.post(doc + "/download", headers={"X-Ticket": expired}).status_code == 403
        download = a.post(doc + "/download", headers=headers)
        assert download.content == data and "no-store" in download.headers["cache-control"]
        with psycopg.connect(accounts.DATABASE_URL) as db:
            stored = db.execute(
                "SELECT ciphertext FROM documents WHERE id=%s", (result.json()["id"],)
            ).fetchone()[0]
            assert data not in bytes(stored)
    assert len(a.get(path).json()) == 2
    for name in ["fake.pdf", "fake.docx", "test.exe"]:
        assert a.post(path, headers={"X-Filename": name}, content=b"junk").status_code == 415
    monkeypatch.setattr("cyom.documents.MAX_BYTES", 2)
    assert a.post(path, **args).status_code == 413


def test_scan_failure_retry_and_quarantine(database, monkeypatch):
    from cryptography.fernet import Fernet

    from cyom import processor

    monkeypatch.setenv("CYOM_STORAGE_KEY", Fernet.generate_key().decode())
    a = client()
    a.post("/auth/register", json={"email": "scan@example.org", "password": "only for scan tests"})
    path = "/workspaces/" + a.get("/workspaces").json()[0]["id"] + "/projects"
    path += "/" + a.post(path, json={"name": "Science"}).json()["id"] + "/documents"
    row = a.post(path, headers={"X-Filename": "paper.pdf"}, content=b"%PDF-test").json()
    doc = path + "/" + row["id"]

    def unavailable(*args):
        raise TimeoutError()

    monkeypatch.setattr(processor, "scan", unavailable)
    for _ in range(3):
        with psycopg.connect(accounts.DATABASE_URL) as db:
            db.execute("UPDATE documents SET due_at=now()")
        assert processor.run_once()
    assert a.get(path).json()[0]["status"] == "failed"
    assert not processor.run_once()
    assert a.post(doc + "/ticket").status_code == 404
    assert a.post(doc + "/retry").is_success
    monkeypatch.setattr(processor, "scan", lambda *_: False)
    assert processor.run_once()
    assert a.get(path).json()[0]["status"] == "quarantined"
    assert a.post(doc + "/retry").status_code == 409
    assert a.get(doc + "/pages").status_code == 404
    assert a.post(doc + "/ticket").status_code == 404


def test_selective_reprocessing(database, monkeypatch):
    import json
    from subprocess import CompletedProcess

    from cryptography.fernet import Fernet

    from cyom import processor
    from cyom.questions import parse

    monkeypatch.setenv("CYOM_STORAGE_KEY", Fernet.generate_key().decode())
    monkeypatch.setattr(processor, "scan", lambda *_: True)
    a, b = client(), client()
    for c, email in [(a, "first@example.org"), (b, "second@example.org")]:
        c.post("/auth/register", json={"email": email, "password": "only for rerun tests"})
    ws = a.get("/workspaces").json()[0]["id"]
    root = f"/workspaces/{ws}/projects"
    path = root + "/" + a.post(root, json={"name": "Math"}).json()["id"] + "/documents"
    doc = path + "/" + a.post(path, headers={"X-Filename": "a.pdf"}, content=b"%PDF-test").json()["id"]

    def simulate(module, data, suffix, selected):
        text = "1. First\n2. Second\n3. Third"
        if selected:
            assert selected == [1]
            text = "3. Third corrected\n1. First changed\n4. New"
        pages = [
            {"text": text, "confidence": 80},
            {"text": "5. Unchanged" if not selected else "", "confidence": None},
        ]
        return CompletedProcess([], 0, json.dumps({"pages": pages, "questions": parse(pages)}))

    monkeypatch.setattr(processor, "invoke", simulate)
    assert processor.run_once()
    url = doc + "/questions"
    original = a.get(doc + "/pages").json()
    for i in (1, 2):
        draft = dict(
            revision=0,
            confirmed=i == 1,
            number=str(i),
            section="Math",
            text=f"Saved {i}",
            marks=3,
            answer=None,
            subparts=[],
            options=[],
        )
        assert a.put(f"{url}/{i}", json=draft).is_success
    before = a.get(url).json()
    rerun = doc + "/reprocess"
    assert b.post(rerun, json={"pages": [1]}).status_code == 404
    for invalid in [[], [0], [3], [-1]]:
        assert a.post(rerun, json={"pages": invalid}).status_code == 422
    assert a.post(rerun, json={"pages": [1]}).status_code == 202
    assert a.post(rerun, json={"pages": [1]}).status_code == 409
    assert a.put(url + "/2", json=dict(draft, revision=1)).status_code == 409
    assert processor.run_once()
    after = a.get(url).json()
    assert len(after) == 5
    assert a.get(doc + "/pages").json()[1] == original[1]
    assert before[3] in after
    for saved in before[:2]:
        item = next(q for q in after if q["ordinal"] == saved["ordinal"])
        source = doc + "/sources/" + item["source_id"]
        assert a.get(source).json()["text"] == original[0]["text"]
        assert b.get(source).status_code == 404
        assert item == dict(saved, source_id=item["source_id"])
    assert a.put(url + "/3", json=draft).status_code == 404
    assert any(q["text"] == "Third corrected" for q in after)
    assert a.post(rerun, json={"pages": [1]}).is_success

    def fail(*args):
        raise RuntimeError()

    monkeypatch.setattr(processor, "invoke", fail)
    with psycopg.connect(accounts.DATABASE_URL) as db:
        db.execute("UPDATE documents SET attempts=2")
    assert processor.run_once()
    assert a.get(path).json()[0]["reprocess_failed"]
    assert a.get(url).json() == after


def test_question_bank(database, monkeypatch):
    import json
    from subprocess import CompletedProcess

    from cryptography.fernet import Fernet

    from cyom import processor
    from cyom.questions import parse

    monkeypatch.setenv("CYOM_STORAGE_KEY", Fernet.generate_key().decode())
    monkeypatch.setattr(processor, "scan", lambda *_: True)
    a, b = client(), client()
    for c, email in [(a, "tag@example.org"), (b, "another@example.org")]:
        c.post("/auth/register", json={"email": email, "password": "question bank tests"})
    root = "/workspaces/" + a.get("/workspaces").json()[0]["id"] + "/projects"

    def project(name):
        pid = a.post(root, json={"name": name}).json()["id"]
        return root + "/" + pid + "/documents"

    def simulate(module, data, suffix, selected):
        pages = [{"text": data[5:].decode(), "confidence": None}]
        return CompletedProcess([], 0, json.dumps({"pages": pages, "questions": parse(pages)}))

    monkeypatch.setattr(processor, "invoke", simulate)
    path = project("Algebra")
    bank = path + "/question-bank"
    docs = []
    for i, text in enumerate(
        ["1. Find x\n(A) 2 (B) 3", "4. Find   x\n(A) 3 (B) 2", "1. Find x\n(A) 4 (B) 3"]
    ):
        doc = a.post(path, headers={"X-Filename": f"{i}.pdf"}, content=b"%PDF-" + text.encode()).json()
        docs.append(path + "/" + doc["id"])
        assert processor.run_once()
    assert client().get(bank).status_code == 401
    assert b.get(bank).status_code == 404
    assert a.get(project("Other") + "/question-bank").json() == []
    assert sorted(map(len, a.get(bank).json())) == [1, 2]
    url = docs[1] + "/questions"
    q = a.get(url).json()[0]
    assert q["tags"]["format"] == "MCQ"
    edit = {
        k: q[k] for k in ("revision", "number", "section", "options", "subparts", "marks", "text", "answer")
    }
    tags = dict(subject="Math", chapter="Linear equations", topic="Solving", format="MCQ", difficulty="Easy")
    edit.update(confirmed=True, tags=tags)
    assert a.put(url + "/1", json=dict(edit, tags={"difficulty": "invalid"})).status_code == 422
    assert a.put(url + "/1", json=edit).is_success
    assert a.post(docs[1] + "/reprocess", json={"pages": [1]}).is_success
    assert processor.run_once()
    group = next(g for g in a.get(bank).json() if len(g) == 2)
    assert group[0]["confirmed"] and group[0]["tags"] == tags
    assert group[1]["tags"]["topic"] == ""
    assert group[0]["document_id"] != group[1]["document_id"]
    assert a.put(url + "/1", json=dict(edit, revision=1, text="Find y")).is_success
    assert len(a.get(bank).json()) == 3
    assert a.get(docs[0] + "/questions").json()[0]["text"] == "Find x"


def test_signature_keeps_scientific_distinctions():
    from cyom.bank import signature

    keys = {
        signature(dict(text=text, options=[], subparts=[]))
        for text in ["1 m", "1 M", "1 mm", "2 m", "-1 m", "1 m²", "1 m2"]
    }
    assert len(keys) == 7


def test_recovery(database, monkeypatch):
    from cyom import mail

    sent = {}
    monkeypatch.setenv("CYOM_LOCAL_MAIL", "1")
    monkeypatch.setattr(mail, "deliver", lambda email, purpose, code: sent.update({purpose: code}))
    a = client()
    creds = dict(email="verify@example.org", password="a long test password")
    a.post("/auth/register", json=creds).raise_for_status()
    monkeypatch.setattr(mail.secrets, "randbelow", lambda n: 42)
    a.post("/auth/verification").raise_for_status()
    assert sent["verify"] == "000042"
    assert a.post("/auth/verify", json={"code": "000043"}).status_code == 400
    a.post("/auth/verify", json={"code": sent["verify"]}).raise_for_status()
    assert a.post("/auth/verify", json={"code": sent["verify"]}).status_code == 400
    assert a.get("/auth/me").json()["verified"]
    a.post("/auth/forgot", json={"email": creds["email"]}).raise_for_status()
    payload = dict(code=sent["reset"], password="a new strong secret password")
    assert a.post("/auth/reset", json=payload).is_success
    assert a.post("/auth/reset", json=payload).status_code == 400
    assert a.get("/auth/me").status_code == 401
    assert a.post("/auth/login", json=dict(creds, password=payload["password"])).is_success


def test_exam_journey(database, monkeypatch):
    from io import BytesIO

    from cryptography.fernet import Fernet
    from PIL import Image, ImageDraw, ImageFont

    from cyom import processor
    from cyom.grading import grade

    monkeypatch.setenv("CYOM_STORAGE_KEY", Fernet.generate_key().decode())
    monkeypatch.setattr(processor, "scan", lambda *_: True)
    a, b = client(), client()
    for c, email in [(a, "exam@example.org"), (b, "other@example.org")]:
        c.post(
            "/auth/register", json=dict(email=email, password="exam password for tests")
        ).raise_for_status()
    root = "/workspaces/" + a.get("/workspaces").json()[0]["id"] + "/projects"
    token = {"Idempotency-Key": str(uuid4())}
    params = dict(headers=token, json={"name": "Science"})
    proj = a.post(root, **params).json()
    assert a.post(root, **params).json() == proj
    assert len(a.get(root + "?limit=1").json()) == 1
    path = root + "/" + proj["id"]
    for i, word in enumerate(["France", "Italy", "Germany"]):
        image = Image.new("RGB", (1400, 640), "white")
        draw = ImageDraw.Draw(image)
        font = ImageFont.load_default(size=48)
        for n, t in enumerate(
            ["Time: 30 minutes", f"1. Name the capital of {word}", "(A) Paris", "(B) London", "Answer: A"]
        ):
            draw.text((60, 50 + n * 100), t, font=font, fill="black")
        buf = BytesIO()
        image.save(buf, format="PNG")
        upload = a.post(path + "/documents", headers={"X-Filename": f"sample{i}.png"}, content=buf.getvalue())
        upload.raise_for_status()
        assert processor.run_once()
    p = path + "/practice"
    assert len(a.get(p + "/preset").json()["papers"]) == 3
    data = a.post(p + "/preview", json={"count": 3, "penalty": 0.25}).json()
    assert len(data["items"]) == 3
    data["id"] = str(uuid4())
    a.post(p + "/exams", json=data).raise_for_status()
    start = p + "/exams/" + data["id"] + "/start"
    uid = str(uuid4())
    a.post(start, json={"id": uid, "confirmed": True}).raise_for_status()
    url = p + "/attempts/" + uid
    assert b.get(url).status_code == 404
    assert "answer" not in a.get(url).json()["items"][0]
    from cyom import practice

    monkeypatch.setattr(practice, "scan", lambda *_: True)
    answer_image = Image.new("RGB", (1200, 540), "white")
    pen = ImageDraw.Draw(answer_image)
    for index, line in enumerate(["1. A", "2. B", "3. A"]):
        pen.text((80, 50 + index * 130), line, font=font, fill="black")
    sheet = BytesIO()
    answer_image.save(sheet, format="JPEG", quality=95)
    sheet_headers = {"X-Filename": "answers.jpeg"}
    assert b.post(url + "/sheet", headers=sheet_headers, content=sheet.getvalue()).status_code == 404
    reviewed = a.post(url + "/sheet", headers=sheet_headers, content=sheet.getvalue())
    reviewed.raise_for_status()
    assert len(reviewed.json()["pages"]) == 1
    assert a.get(url).json()["answers"] == {}
    ans = {"0": "A", "1": "B"}
    a.put(url, json=dict(revision=0, answers=ans)).raise_for_status()
    assert a.get(url).json()["answers"] == ans
    result = a.put(url, json=dict(revision=1, answers=ans, submit=True)).json()
    assert result["summary"]["total"] == 0.75
    revision = {"id": str(uuid4()), "confirmed": True}
    assert a.post(url + "/revision", json=revision).is_success
    assert len(a.get(p + "/exams/" + revision["id"]).json()["items"]) == 2
    assert a.post(url + "/scores/1", json={"points": 0}).status_code == 422
    reviewed = a.post(url + "/scores/1", json={"points": 0.5, "reason": "Correct method"})
    assert reviewed.json()["summary"]["total"] == 1.5
    assert b.post(url + "/scores/1", json={"points": 1, "reason": "Wrong owner"}).status_code == 404
    assert a.put(url, json=dict(revision=0, answers={}, submit=True)).json()["answers"] == ans
    assert b.get(p + "/attempts").status_code == 404
    assert grade(
        {"tags": {"format": "Numerical"}, "marks": 2, "answer": "1/2", "options": []}, "50%", {"tolerance": 0}
    ) == ("correct", 2)
    uid = str(uuid4())
    a.post(start, json={"id": uid, "confirmed": True}).raise_for_status()
    from concurrent.futures import ThreadPoolExecutor

    url = p + "/attempts/" + uid

    def save_one(i):
        return a.put(url, json=dict(revision=0, answers={"0": str(i)})).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        statuses = list(pool.map(save_one, range(8)))
    assert statuses.count(200) == 1 and statuses.count(409) == 7
    with psycopg.connect(accounts.DATABASE_URL) as db:
        db.execute("UPDATE attempts SET deadline=now() WHERE id=%s", (uid,))
    assert a.get(p + "/attempts/" + uid).json()["submitted_at"]
    from zipfile import ZipFile

    creds = {"password": "exam password for tests"}
    export = a.post("/account/export", json=creds)
    export.raise_for_status()
    with ZipFile(BytesIO(export.content)) as z:
        assert len([name for name in z.namelist() if name.endswith("original.png")]) == 3
    assert a.post("/account/delete", json=creds).is_success
    assert a.get("/auth/me").status_code == 401
    assert b.get("/auth/me").is_success


def test_student_paper(database, monkeypatch):
    import json
    from subprocess import CompletedProcess

    from cryptography.fernet import Fernet

    from cyom import mail, processor
    from cyom.questions import parse

    monkeypatch.setenv("CYOM_STORAGE_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("CYOM_LOCAL_MAIL", "1")
    sent = {}
    monkeypatch.setattr(mail, "deliver", lambda email, purpose, code: sent.update({purpose: code}))
    a, b = client(), client()
    creds = {"email": "new@example.org", "password": "a test password long enough"}
    assert a.post("/auth/register", json=creds).is_success
    assert b.post("/auth/login", json=creds).is_success
    assert a.get("/auth/me").status_code == 401
    assert b.get("/student/profile").status_code == 403
    assert b.post("/auth/verification").is_success
    assert b.post("/auth/verify", json={"code": sent["verify"]}).is_success
    info = dict(
        name="Sam",
        grade=9,
        board="UP",
        language="Hindi",
        subjects=["Mathematics"],
        minutes=30,
        dob="2013-01-01",
        guardian="parent@example.org",
    )
    assert b.post("/student/profile", json=info).status_code == 403
    assert b.post("/student/guardian", json={"email": info["guardian"]}).is_success
    assert b.post("/student/profile", json=dict(info, code=sent["guardian"])).is_success
    from io import BytesIO as PhotoBytes

    from PIL import Image

    photo = PhotoBytes()
    Image.new("RGB", (240, 320), "blue").save(photo, "PNG")
    assert b.post("/student/portrait", content=photo.getvalue()).is_success
    assert b.get("/student/portrait").json()["photo"].startswith("data:image/jpeg;base64,")
    assert b.post("/student/portrait", content=b"invalid").status_code == 422
    assert b.post("/student/portrait/remove").is_success
    assert b.get("/student/portrait").json()["photo"] is None
    path = "/student/collections"
    cid = b.post(path, json={"name": "Terms", "subject": "Mathematics"}).json()["id"]
    base = path + "/" + cid

    def simulate(*args):
        pages = [
            {
                "text": "1. Find x if x+1=3 [2 marks]\n2. Find x if x+5=8 [2 marks]\nAnswer: 3",
                "confidence": None,
            }
        ]
        return CompletedProcess([], 0, json.dumps({"pages": pages, "questions": parse(pages)}))

    monkeypatch.setattr(processor, "scan", lambda *_: True)
    monkeypatch.setattr(processor, "invoke", simulate)
    assert b.post(base + "/upload", headers={"X-Filename": "exam.pdf"}, content=b"%PDF-example").is_success
    assert processor.run_once()
    pid = b.post(base + "/generate").json()["id"]
    assert b.get(path).json()[0]["question_count"] == 1
    assert not b.get(path).json()[0]["files"]
    assert b.post(base + "/generate?frequent=true").status_code == 422
    assert b.post(base + "/upload", headers={"X-Filename": "second.pdf"}, content=b"%PDF-example").is_success
    assert processor.run_once()
    assert b.post(base + "/generate?frequent=true").json()["unique"] == 1
    assert b.post(base + "/generate").is_success
    start = "/student/papers/" + pid + "/start"
    sitting = b.post(start).json()
    assert "answer" not in sitting["questions"][0]
    assert b.post(start).status_code == 409
    action = "/student/sittings/" + sitting["id"]
    for i in (1, 2):
        url = action + "/exit?token=" + str(uuid4())
        assert b.post(url).json()["exits"] == i
        assert b.post(url).json()["exits"] == i
    assert b.post(action + "/exit").json()["state"] == "closed"
    assert b.get("/student/history").json()[0]["state"] == "terminated"
    sid = b.post(start).json()["id"]
    assert b.post("/student/sittings/" + sid + "/tab").json()["state"] == "closed"
    assert b.post(start).is_success
    with psycopg.connect(accounts.DATABASE_URL) as db:
        db.execute("UPDATE sittings SET deadline=now()-interval '1 minute' WHERE state='writing'")
    row = b.get("/student/active").json()
    assert row["state"] == "upload" and not row["questions"]
    with psycopg.connect(accounts.DATABASE_URL) as db:
        db.execute("UPDATE sittings SET finished=now()-interval '31 minutes' WHERE state='upload'")
    assert b.get("/student/active").json()["state"] == "closed"
    from io import BytesIO

    from pypdf import PdfWriter

    from cyom import evaluate

    sid = b.post(start).json()["id"]
    assert b.post("/student/sittings/" + sid + "/finish").json()["state"] == "upload"
    monkeypatch.setattr(evaluate, "configured", lambda: True)
    monkeypatch.setattr(
        evaluate,
        "assess",
        lambda *_: [
            evaluate.Mark(
                number=1,
                status="correct",
                awarded=2,
                explanation="Correct",
                chapter="Algebra",
                difficulty="easy",
            )
        ],
    )
    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    f = BytesIO()
    writer.write(f)
    assert b.post("/student/submit/" + sid, content=f.getvalue()).is_success
    import httpx

    with monkeypatch.context() as outage:

        def offline(*args):
            raise httpx.ConnectError("Offline")

        outage.setattr(evaluate, "assess", offline)
        for _ in range(3):
            assert evaluate.run_once()
            assert not evaluate.run_once()
            with psycopg.connect(accounts.DATABASE_URL) as db:
                assert db.execute(
                    "SELECT state,sheet IS NOT NULL,grading_issue FROM sittings WHERE id=%s", (sid,)
                ).fetchone() == ("submitted", True, "provider")
                db.execute("DELETE FROM grading_outage")
                db.execute("UPDATE sittings SET retry_at=now() WHERE id=%s", (sid,))
    assert evaluate.run_once()
    assert b.get("/student/history").json()[0]["result"]["total"] == 2
    with psycopg.connect(accounts.DATABASE_URL) as db:
        assert db.execute("SELECT sheet FROM sittings WHERE id=%s", (sid,)).fetchone()[0] is None
    with psycopg.connect(accounts.DATABASE_URL) as db:
        db.execute(
            "UPDATE sittings SET state='submitted',finished=now()-interval '25 hours',sheet=%s WHERE id=%s",
            (b"stale", sid),
        )
    assert b.get("/student/history").json()[0]["state"] == "incomplete"
    with psycopg.connect(accounts.DATABASE_URL) as db:
        assert db.execute("SELECT sheet FROM sittings WHERE id=%s", (sid,)).fetchone()[0] is None
    prefs = dict(grade=10, board="UP", subjects=["Mathematics"], minutes=30, goal="Term", target=None)
    assert b.post("/student/preferences", json=prefs).status_code == 409
    assert b.get("/student/history").json()
    assert b.post("/student/preferences", json=dict(prefs, reset=True)).is_success
    assert b.get("/student/history").json() == []
    assert b.get(path).json()[0]["papers"]
    from cyom import catalog

    assert b.get("/student/library").json() == []
    monkeypatch.setattr(
        catalog,
        "approved",
        lambda: {
            "demo": dict(
                id="demo",
                title="Sample",
                grade=10,
                subject="Mathematics",
                board="UP",
                minutes=30,
                questions=[dict(section="A", text="Private prompt", marks=2, options=[], subparts=[])],
                difficulty="easy",
                type="unit",
                syllabus="Algebra",
            )
        },
    )
    result = b.get("/student/library")
    assert result.json()[0]["marks"] == 2 and "Private prompt" not in result.text
    assert b.post("/student/library/demo").is_success
    review = base + "/questions"
    rev = b.get(review).json()["revision"]
    assert b.post(review, json=dict(revision=rev, index=0, text="Find x.")).is_success
    assert b.post(review, json=dict(revision=rev, index=0)).status_code == 409
    updated = b.get(review).json()
    assert updated["items"][0]["text"] == "Find x."
    assert b.post(review, json=dict(revision=updated["revision"], index=0)).is_success
    assert not b.get(review).json()["items"]
    original = b.post(start).json()
    assert original["questions"] == sitting["questions"]
    assert b.post("/student/report/" + original["id"] + "/0").is_success
    assert b.get("/student/history").json()[0]["reports"] == [1]
    assert b.get(review).status_code == 409
    assert b.post("/student/sittings/" + original["id"] + "/finish").is_success
    phone = client()
    assert phone.post("/auth/login", json=creds).is_success
    assert b.get("/student/active").status_code == 401
    b = phone
    assert b.get("/student/active").json()["id"] == original["id"]
    assert b.post("/student/abandon/" + original["id"]).is_success
    assert b.post("/student/library/demo/bookmark").json()["saved"]
    assert b.get("/student/library").json()[0]["saved"]
    assert b.get("/student/library/demo/print").status_code == 403
    library_id = b.post("/student/library/demo").json()["id"]
    attempt = b.post("/student/papers/" + library_id + "/start").json()["id"]
    assert b.get("/student/library/demo/print").status_code == 403
    from cyom import issues

    assert b.post("/student/report/" + attempt + "/0").is_success
    monkeypatch.setattr(issues, "inspect", lambda question: "ambiguous")
    assert not issues.run_once()
    assert b.post("/student/sittings/" + attempt + "/finish").is_success
    assert b.post("/student/abandon/" + attempt).is_success
    assert issues.run_once()
    assert b.get("/student/history").json()[0]["reviews"] == {"1": "ambiguous"}
    assert b.get("/student/library/demo/print").json()[0]["text"] == "Private prompt"

    with psycopg.connect(accounts.DATABASE_URL) as db:
        db.execute(
            "UPDATE sittings SET state='graded',result=%s WHERE id=%s",
            (json.dumps({"items": [{"status": "incorrect"}]}), attempt),
        )
    assert b.post("/student/retry/" + attempt + "/incorrect").is_success
    assert b.post("/student/retry/" + attempt + "/unanswered").status_code == 422
    with psycopg.connect(accounts.DATABASE_URL) as db:
        db.execute(
            "UPDATE sittings SET result=%s WHERE id=%s",
            (json.dumps({"items": [{"status": "unanswered"}]}), attempt),
        )
    assert b.post("/student/retry/" + attempt + "/unanswered").is_success
    current = b.post(start).json()["id"]
    assert b.post("/student/viewing/" + current, json={"seconds": [1]}).is_success
    assert b.get("/student/history").json()[0]["viewed"] == [1]
    assert b.post("/student/viewing/" + current, json={"seconds": [-5]}).status_code == 422
    with psycopg.connect(accounts.DATABASE_URL) as db:
        db.execute("UPDATE sittings SET deadline=now() WHERE id=%s", (current,))
    assert b.post("/student/sittings/" + current + "/tab").json()["state"] == "upload"
    with psycopg.connect(accounts.DATABASE_URL) as db:
        db.execute("UPDATE sittings SET finished=now()-interval '30 minutes' WHERE id=%s", (current,))
    assert b.post("/student/submit/" + current, content=f.getvalue()).status_code == 409
    assert b.get("/student/active").json()["state"] == "closed"


def test_federation(database, monkeypatch):
    from cyom import federation

    issuer = "https://accounts.google.com"
    claims = {"iss": issuer, "sub": "fixture", "email": "test@example.org", "email_verified": True}

    class Provider:
        async def authorize_access_token(self, request):
            return {"id_token": "fixture", "userinfo": claims}

    monkeypatch.setitem(federation.clients, "google", (issuer, Provider()))
    a = client()
    callback = "/auth/provider/google/callback"
    assert a.get(callback, follow_redirects=False).status_code == 303
    assert a.get("/auth/me").json()["verified"]
    b = client()
    assert b.get(callback, follow_redirects=False).status_code == 303
    assert a.get("/auth/me").status_code == 401
    claims["email_verified"] = False
    c = client()
    assert "failed" in c.get(callback, follow_redirects=False).headers["location"]
    assert c.get("/auth/me").status_code == 401
    assert b.post("/account/delete", json={"password": ""}).is_success
    claims.clear()
    claims.update(
        iss="https://phone.example.org",
        sub="test-student",
        phone_number="+910000000000",
        phone_number_verified=True,
    )
    monkeypatch.setitem(federation.clients, "phone", (claims["iss"], Provider()))
    assert c.get("/auth/provider/phone/callback", follow_redirects=False).status_code == 303
    assert c.get("/auth/me").json()["verified"]
    assert c.post("/account/delete", json={"password": ""}).is_success


def test_google_link(database, monkeypatch):
    from fastapi.responses import RedirectResponse

    from cyom import federation

    issuer = "https://accounts.google.com"
    claims = dict(iss=issuer, sub="example", email_verified=True, email="another@example.org")

    class Provider:
        async def authorize_redirect(self, request, redirect_uri, state, prompt):
            return RedirectResponse(issuer + "/?state=" + state)

        async def authorize_access_token(self, request):
            return {"id_token": "fixture", "userinfo": claims}

    monkeypatch.setitem(federation.clients, "google", (issuer, Provider()))
    a = client()
    password = "an example for tests only"
    a.post("/auth/register", json=dict(email="my@example.org", password=password)).raise_for_status()
    with psycopg.connect(accounts.DATABASE_URL) as db:
        db.execute("UPDATE students SET verified=true")
    link = "/auth/provider/google/link"
    callback = "/auth/provider/google/callback"
    assert a.post(link, json=dict(password="bad")).status_code == 403

    def start():
        return callback + "?" + a.post(link, json=dict(password=password)).json()["url"].split("?")[1]

    mismatch = start()
    assert "link-failed" in a.get(mismatch, follow_redirects=False).headers["location"]
    claims["email"] = "my@example.org"
    assert "link-failed" in a.get(mismatch, follow_redirects=False).headers["location"]
    assert "existing" in client().get(callback, follow_redirects=False).headers["location"]
    current = start()
    assert "failed" in client().get(current, follow_redirects=False).headers["location"]
    assert "linked" in a.get(current, follow_redirects=False).headers["location"]
    assert a.get("/auth/provider/google/status").json()["linked"]
    b = client()
    b.get(callback, follow_redirects=False)
    assert b.get("/auth/me").json()["email"] == "my@example.org"
    assert a.get("/auth/me").status_code == 401
