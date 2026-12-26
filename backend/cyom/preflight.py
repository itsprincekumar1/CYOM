"""Offline deployment configuration checks. Never prints configuration values."""

import os
from urllib.parse import urlsplit

from .catalog import approved


def check(env, library):
    def supplied(*names):
        return all(env.get(n, "").strip() for n in names)

    def https(name):
        try:
            parsed = urlsplit(env.get(name, ""))
            return (
                parsed.scheme == "https"
                and bool(parsed.hostname)
                and not parsed.username
                and not parsed.password
            )
        except ValueError:
            return False

    oidc = https("WEB_ORIGIN") and len(env.get("CYOM_OIDC_SESSION_KEY", "")) >= 32
    vision = https("CYOM_VISION_URL") and supplied("CYOM_VISION_KEY", "CYOM_VISION_MODEL")
    return {
        "Google login": oidc and supplied("CYOM_GOOGLE_CLIENT_ID", "CYOM_GOOGLE_CLIENT_SECRET"),
        "Phone OTP": oidc
        and https("CYOM_PHONE_ISSUER")
        and supplied("CYOM_PHONE_CLIENT_ID", "CYOM_PHONE_CLIENT_SECRET"),
        "Mail": supplied("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "MAIL_FROM"),
        "AI extraction": vision and env.get("CYOM_AI_EXTRACTION") == "1",
        "AI evaluation": vision,
        "Semantic matching": https("CYOM_EMBEDDING_URL")
        and supplied("CYOM_EMBEDDING_MODEL", "CYOM_EMBEDDING_KEY"),
        "Approved library": bool(library),
        "Approved templates": any(x.get("template") for x in library.values()),
    }


if __name__ == "__main__":
    flags = check(os.environ, approved())
    for label, ok in flags.items():
        print(label, "configured" if ok else "missing")
    raise SystemExit(0 if all(flags.values()) else 1)
