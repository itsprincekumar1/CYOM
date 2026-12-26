"""Optional OpenID Connect sign-in. The phone issuer must enforce SMS OTP."""

import os
import secrets

from authlib.integrations.starlette_client import OAuth
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from starlette.middleware.sessions import SessionMiddleware

from . import accounts

router = APIRouter(prefix="/auth/provider")
clients = {}
oauth = OAuth()


def setup(app):
    key = os.getenv("CYOM_OIDC_SESSION_KEY", "")
    if len(key) >= 32:
        app.add_middleware(
            SessionMiddleware,
            secret_key=key,
            session_cookie="cyom_oidc",
            max_age=600,
            https_only=accounts.secure,
            same_site="lax",
        )
        for name, scope in (("google", "email"), ("phone", "phone")):
            prefix = "CYOM_" + name.upper() + "_"
            issuer = (
                "https://accounts.google.com" if name == "google" else os.getenv(prefix + "ISSUER", "")
            ).rstrip("/")
            cid = os.getenv(prefix + "CLIENT_ID")
            secret = os.getenv(prefix + "CLIENT_SECRET")
            if issuer.startswith("https://") and cid and secret:
                client = oauth.register(
                    name,
                    client_id=cid,
                    client_secret=secret,
                    server_metadata_url=issuer + "/.well-known/openid-configuration",
                    client_kwargs={"scope": "openid " + scope, "code_challenge_method": "S256"},
                )
                clients[name] = (issuer, client)
    app.include_router(router)


@router.get("/available")
def providers():
    return list(clients)


def provider(name):
    if name not in clients:
        raise HTTPException(404, "Sign-in method unavailable.")
    return clients[name]


@router.get("/{name}")
async def begin(name: str, request: Request):
    _, client = provider(name)
    return await client.authorize_redirect(
        request, accounts.origin + "/api/auth/provider/" + name + "/callback", max_age=0
    )


def complete(name, issuer, claims, request, db):
    subject = claims.get("sub")
    field = "email" if name == "google" else "phone_number"
    if (
        claims.get("iss") != issuer
        or not subject
        or not claims.get(field)
        or claims.get(field + "_verified") is not True
    ):
        raise HTTPException(403, "A verified identity is required.")
    db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", (issuer + ":" + subject,))
    user = db.execute(
        """SELECT s.id,s.email,s.verified FROM students s JOIN student_identities i ON s.id=i.student_id WHERE i.issuer=%s AND i.subject=%s""",
        (issuer, subject),
    ).fetchone()
    if not user:
        email = claims["email"].lower() if name == "google" else secrets.token_hex(20) + "@phone.invalid"
        user = db.execute(
            """INSERT INTO students(email,password_hash,verified) VALUES (%s,%s,true) ON CONFLICT DO NOTHING RETURNING id,email,verified""",
            (email, accounts.hasher.hash(secrets.token_urlsafe(48))),
        ).fetchone()
        if not user:
            return RedirectResponse(accounts.origin + "/?login=existing", 303)
        db.execute(
            "INSERT INTO student_identities(issuer,subject,student_id) VALUES (%s,%s,%s)",
            (issuer, subject, user["id"]),
        )
        db.execute("INSERT INTO workspaces(owner_id,name) VALUES (%s,'My workspace')", (user["id"],))
    response = RedirectResponse(accounts.origin + "/", 303)
    accounts.issue(db, user, request, response)
    db.execute(
        """UPDATE student_identities SET recent_session=(SELECT digest FROM sessions WHERE student_id=%s),recent_until=now()+interval '5 minutes' WHERE student_id=%s""",
        (user["id"], user["id"]),
    )
    return response


@router.get("/{name}/callback")
async def callback(name: str, request: Request, db=Depends(accounts.connection)):
    issuer, client = provider(name)
    try:
        token = await client.authorize_access_token(request)
        if not token.get("id_token") or not token.get("userinfo"):
            raise ValueError()
        return complete(name, issuer, token["userinfo"], request, db)

    except Exception:
        db.rollback()
        return RedirectResponse(accounts.origin + "/?login=failed", 303)
