import hashlib
import hmac
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import HTTPException, Request, Response
from sqlalchemy import delete

from app.config import settings
from app.database import LoginSession, Session, User

COOKIE = "agentflow_session"
ITERATIONS = 600_000
TTL = timedelta(hours=8)


def valid_email(email: str) -> bool:
    return len(email) <= 254 and bool(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email))


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"{salt.hex()}:{digest.hex()}"


def verify_password(password: str, saved: str) -> bool:
    try:
        salt, digest = saved.split(":")
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS)
        return hmac.compare_digest(actual, bytes.fromhex(digest))
    except (ValueError, TypeError):
        return False


# Equal-cost check for unknown email addresses to reduce timing leakage.
DUMMY_HASH = hash_password(secrets.token_urlsafe(32))


def csrf(request: Request):
    # Cross-origin browser requests cannot set this header without CORS preflight.
    # No CORS middleware is enabled. SameSite cookie adds further protection.
    if request.headers.get("x-agentflow-request") != "1":
        raise HTTPException(403, "Invalid request header.")


def issue_session(user: User, response: Response):
    now = datetime.now(timezone.utc)
    expires = now + TTL
    sid = str(uuid.uuid4())
    with Session.begin() as db:
        db.execute(delete(LoginSession).where(LoginSession.expires <= now.isoformat()))
        db.add(LoginSession(id=sid, user_id=user.id, expires=expires.isoformat()))
    token = jwt.encode({"sub": user.id, "sid": sid, "iat": now, "exp": expires, "aud": "agentflow"}, settings.jwt_secret, algorithm="HS256")
    response.set_cookie(COOKIE, token, httponly=True, secure=settings.secure_cookie,
                        samesite="strict", max_age=int(TTL.total_seconds()), path="/")


def token_claims(request: Request):
    try:
        return jwt.decode(request.cookies.get(COOKIE, ""), settings.jwt_secret,
                          algorithms=["HS256"], audience="agentflow",
                          options={"require": ["sub", "sid", "exp", "iat", "aud"]})
    except jwt.PyJWTError:
        return None


def current_user(request: Request) -> User:
    claims = token_claims(request)
    if claims:
        with Session() as db:
            session = db.get(LoginSession, claims["sid"])
            if session and session.user_id == claims["sub"] and session.expires > datetime.now(timezone.utc).isoformat():
                user = db.get(User, session.user_id)
                if user:
                    return user
    raise HTTPException(401, "Please sign in.")


def logout(request: Request, response: Response):
    claims = token_claims(request)
    if claims:
        with Session.begin() as db:
            db.execute(delete(LoginSession).where(LoginSession.id == claims["sid"]))
    response.delete_cookie(COOKIE, path="/", secure=settings.secure_cookie, httponly=True, samesite="strict")
