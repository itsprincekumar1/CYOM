import hashlib
import os
import secrets
from typing import Annotated
from uuid import UUID

import psycopg
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from psycopg.rows import dict_row
from pydantic import BaseModel, EmailStr, Field, StringConstraints

from .api_tools import pagination, replay
from .config import DATABASE_URL

origin = os.getenv("WEB_ORIGIN", "http://localhost:3000").rstrip("/")
secure = origin.startswith("https://")
cookie = "__Host-cyom" if secure else "cyom_session"
hasher = PasswordHasher()
dummy = hasher.hash(secrets.token_urlsafe())
lifetime = 86400


def guard(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    if request.method != "GET" and (
        request.headers.get("origin") != origin or request.headers.get("x-cyom") != "1"
    ):
        raise HTTPException(403, "Invalid request origin.")


router = APIRouter(dependencies=[Depends(guard)])


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=15, max_length=128)


class Workspace(BaseModel):
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[^\x00-\x1f]+$")
    ]


def connection():
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as db:
        yield db


def digest(token):
    return hashlib.sha256(token.encode()).digest()


def current(request: Request, db=Depends(connection)):
    user = db.execute(
        """SELECT s.id, s.email, s.verified FROM students s JOIN sessions t ON t.student_id=s.id
           WHERE t.digest=%s AND t.expires_at > now()""",
        (digest(request.cookies.get(cookie, "")),),
    ).fetchone()
    if not user:
        raise HTTPException(401, "Please sign in.")
    return user


def throttle(db, email):
    db.execute("DELETE FROM auth_limits WHERE expires_at <= now()")
    count = db.execute(
        """INSERT INTO auth_limits VALUES (%s, 1, now()+interval '10 minutes')
           ON CONFLICT (bucket) DO UPDATE SET attempts=auth_limits.attempts+1
           RETURNING attempts""",
        (digest(email).hex(),),
    ).fetchone()["attempts"]
    db.commit()  # Count failed attempts even when authentication rolls back.
    if count > 10:
        raise HTTPException(429, "Too many attempts. Try again in 10 minutes.")


def issue(db, user, request, response):
    db.execute("SELECT id FROM students WHERE id=%s FOR UPDATE", (user["id"],))
    db.execute("DELETE FROM sessions WHERE student_id=%s", (user["id"],))
    token = secrets.token_urlsafe(32)
    db.execute(
        "DELETE FROM sessions WHERE expires_at <= now() OR digest=%s",
        (digest(request.cookies.get(cookie, "")),),
    )
    db.execute("INSERT INTO sessions VALUES (%s, %s, now()+interval '1 day')", (digest(token), user["id"]))
    response.set_cookie(
        cookie, token, max_age=lifetime, httponly=True, secure=secure, samesite="lax", path="/"
    )
    return {"id": user["id"], "email": user["email"], "verified": user["verified"]}


@router.post("/auth/register", status_code=201)
def register(data: Credentials, request: Request, response: Response, db=Depends(connection)):
    email = data.email.lower()
    throttle(db, email)
    user = db.execute(
        """INSERT INTO students(email,password_hash) VALUES (%s,%s)
           ON CONFLICT DO NOTHING RETURNING id,email,verified""",
        (email, hasher.hash(data.password)),
    ).fetchone()
    if not user:
        raise HTTPException(409, "Unable to register. Try signing in.")
    db.execute("INSERT INTO workspaces(owner_id,name) VALUES (%s,'My workspace')", (user["id"],))
    return issue(db, user, request, response)


@router.post("/auth/login")
def login(data: Credentials, request: Request, response: Response, db=Depends(connection)):
    email = data.email.lower()
    throttle(db, email)
    user = db.execute("SELECT * FROM students WHERE email=%s", (email,)).fetchone()
    try:
        hasher.verify(user["password_hash"] if user else dummy, data.password)
    except VerifyMismatchError:
        raise HTTPException(401, "Incorrect email or password.") from None
    if not user:
        raise HTTPException(401, "Incorrect email or password.")
    db.execute("DELETE FROM auth_limits WHERE bucket=%s", (digest(email).hex(),))
    return issue(db, user, request, response)


@router.get("/auth/me")
def me(user=Depends(current)):
    return user


@router.post("/auth/logout")
def logout(request: Request, response: Response, db=Depends(connection)):
    db.execute("DELETE FROM sessions WHERE digest=%s", (digest(request.cookies.get(cookie, "")),))
    response.delete_cookie(cookie, path="/", secure=secure, httponly=True, samesite="lax")
    return {"signed_out": True}


@router.get("/workspaces")
def listing(user=Depends(current), db=Depends(connection), page=Depends(pagination)):
    return page(
        db.execute(
            "SELECT id,name FROM workspaces WHERE owner_id=%s ORDER BY created_at,id", (user["id"],)
        ).fetchall()
    )


def owned(workspace_id: UUID, user=Depends(current), db=Depends(connection)):
    row = db.execute(
        "SELECT id,name FROM workspaces WHERE id=%s AND owner_id=%s", (workspace_id, user["id"])
    ).fetchone()
    if not row:
        raise HTTPException(404, "Workspace not found.")
    return row


@router.get("/workspaces/{workspace_id}")
def detail(workspace=Depends(owned)):
    return workspace


@router.post("/workspaces", status_code=201)
def create(request: Request, data: Workspace, user=Depends(current), db=Depends(connection)):
    token, row = replay(db, request, "workspaces", "owner_id", user["id"], data.name)
    if row:
        return row
    return db.execute(
        "INSERT INTO workspaces(owner_id,name,creation_key) VALUES (%s,%s,%s) RETURNING id,name",
        (user["id"], data.name, token),
    ).fetchone()


@router.patch("/workspaces/{workspace_id}")
def rename(workspace_id: UUID, data: Workspace, user=Depends(current), db=Depends(connection)):
    row = db.execute(
        "UPDATE workspaces SET name=%s WHERE id=%s AND owner_id=%s RETURNING id,name",
        (data.name, workspace_id, user["id"]),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Workspace not found.")
    return row


@router.delete("/workspaces/{workspace_id}")
def remove(workspace_id: UUID, user=Depends(current), db=Depends(connection)):
    db.execute("SELECT id FROM students WHERE id=%s FOR UPDATE", (user["id"],))
    owned(workspace_id, user, db)
    if len(listing(user, db, list)) <= 1:
        raise HTTPException(409, "Keep at least one workspace.")
    db.execute("DELETE FROM workspaces WHERE id=%s AND owner_id=%s", (workspace_id, user["id"]))
    return {"deleted": True}

