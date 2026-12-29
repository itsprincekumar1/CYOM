import os
import secrets
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, EmailStr, Field

from .accounts import connection, cookie, current, digest, guard, hasher, secure, throttle

router = APIRouter(prefix="/auth", dependencies=[Depends(guard)])


def deliver(email, purpose, code):
    msg = EmailMessage()
    msg["To"] = email
    msg["From"] = os.getenv("MAIL_FROM", "CYOM <local@localhost>")
    msg["Subject"] = "CYOM email verification" if purpose == "verify" else "CYOM password reset"
    msg.set_content(f"Your single-use {purpose} code expires in 20 minutes.\n\n{code}")
    if purpose == "guardian":
        msg["Subject"] = "CYOM guardian permission"
        msg.set_content(
            f"Only share this code if you are the guardian and approve a student profile, private question storage and AI processing of handwritten exams. Scores and feedback are retained. Code expires in 20 minutes.\n\n{code}"
        )
    if host := os.getenv("SMTP_HOST"):
        with smtplib.SMTP_SSL(
            host, int(os.getenv("SMTP_PORT", "465")), timeout=10, context=ssl.create_default_context()
        ) as smtp:
            smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            smtp.send_message(msg)
    elif not secure and os.getenv("CYOM_LOCAL_MAIL") == "1":
        path = Path.home() / ".cyom" / "mail"
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        with open(
            path / (secrets.token_hex(10) + ".eml"), "xb", opener=lambda p, f: os.open(p, f, 0o600)
        ) as f:
            f.write(msg.as_bytes())
    else:
        raise HTTPException(503, "Email delivery is not configured.")


class Address(BaseModel):
    email: EmailStr


class Code(BaseModel):
    code: str = Field(min_length=24, max_length=100)


class VerificationCode(BaseModel):
    code: str = Field(pattern=r"^[0-9]{6}$")


class Reset(Code):
    password: str = Field(min_length=15, max_length=128)


def send(db, email, purpose):
    throttle(db, purpose + ":" + email)
    user = db.execute("SELECT id FROM students WHERE email=%s", (email,)).fetchone()
    if not os.getenv("SMTP_HOST") and (secure or os.getenv("CYOM_LOCAL_MAIL") != "1"):
        raise HTTPException(503, "Email delivery is not configured.")
    if user:
        if purpose == "verify":
            code = f"{secrets.randbelow(1_000_000):06d}"
            fingerprint = digest(f"verify:{user['id']}:{code}")
        else:
            code = secrets.token_urlsafe(24)
            fingerprint = digest(code)
        db.execute(
            """INSERT INTO email_actions VALUES (%s,%s,%s,now()+interval '20 minutes')
        ON CONFLICT(student_id,purpose) DO UPDATE SET digest=excluded.digest,expires_at=excluded.expires_at""",
            (user["id"], purpose, fingerprint),
        )
        deliver(email, purpose, code)
    return {"requested": True}


def consume(db, code, purpose):
    row = db.execute(
        """DELETE FROM email_actions WHERE digest=%s AND purpose=%s
                       AND expires_at>now() RETURNING student_id""",
        (digest(code), purpose),
    ).fetchone()
    if not row:
        raise HTTPException(400, "Invalid or expired code.")
    return row["student_id"]


@router.post("/verification")
def verification(user=Depends(current), db=Depends(connection)):
    return send(db, user["email"], "verify")


@router.post("/verify")
def verify(data: VerificationCode, user=Depends(current), db=Depends(connection)):
    throttle(db, f"verify-attempt:{user['id']}")
    if consume(db, f"verify:{user['id']}:{data.code}", "verify") != user["id"]:
        raise HTTPException(400, "Invalid code.")
    db.execute("UPDATE students SET verified=true WHERE id=%s", (user["id"],))
    return {"verified": True}


@router.post("/forgot")
def forgot(data: Address, db=Depends(connection)):
    return send(db, data.email.lower(), "reset")


@router.post("/reset")
def reset(data: Reset, response: Response, db=Depends(connection)):
    uid = consume(db, data.code, "reset")
    db.execute(
        "UPDATE students SET password_hash=%s,verified=true WHERE id=%s", (hasher.hash(data.password), uid)
    )
    db.execute("DELETE FROM sessions WHERE student_id=%s", (uid,))
    db.execute("DELETE FROM email_actions WHERE student_id=%s", (uid,))
    response.delete_cookie(cookie, path="/", secure=secure)
    return {"reset": True}
