import hashlib
import hmac
import os
import secrets
from datetime import timedelta
from pathlib import Path
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer
from .db import now, session
from .models import User, Role

bearer = HTTPBearer(auto_error=False)


def secret():
    value = os.getenv("JWT_SECRET")
    if value:
        if len(value) < 32:
            raise RuntimeError("JWT_SECRET requires at least 32 characters")
        return value
    directory = Path(os.getenv("RUNTIME_DIR", "runtime"))
    directory.mkdir(exist_ok=True)
    path = directory / "jwt.key"
    try:
        with path.open("x") as out:
            os.chmod(path, 0o600)
            out.write(secrets.token_hex(48))
    except FileExistsError:
        pass
    return path.read_text()


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(
        password.encode(),
        salt=bytes.fromhex(salt),
        n=2**15,
        r=8,
        p=1,
        maxmem=64 * 1024 * 1024,
    )
    return salt + "." + digest.hex()


def matches(password, stored):
    return hmac.compare_digest(password_hash(password, stored.split(".")[0]), stored)


def token(user):
    return jwt.encode(
        {"sub": user.id, "exp": now() + timedelta(hours=8), "iss": "agentbench"},
        secret(),
        algorithm="HS256",
    )


def current(credentials=Depends(bearer), db=Depends(session)):
    try:
        data = jwt.decode(
            credentials.credentials if credentials else "",
            secret(),
            algorithms=["HS256"],
            issuer="agentbench",
        )
        user = db.get(User, data["sub"])
        if user:
            return user
    except jwt.InvalidTokenError:
        pass
    raise HTTPException(401, "Sign in required")


def roles(*names):
    def authorize(user=Depends(current), db=Depends(session)):
        if db.get(Role, user.role_id).name not in names:
            raise HTTPException(403, "Role does not permit this action")
        return user

    return authorize
