import time, jwt
from fastapi import HTTPException, Request
from app.settings import settings

def issue_citizen_token(citizen_id: str, email: str) -> str:
    now = int(time.time())
    payload = {
        "iss": "operator",
        "sub": citizen_id,
        "email": email,
        "scope": "citizen:self",
        "iat": now,
        "exp": now + settings.CITIZEN_TOKEN_EXP_SECS
    }
    return jwt.encode(payload, settings.CITIZEN_JWT_SECRET, algorithm=settings.CITIZEN_JWT_ALG)

def verify_citizen_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.CITIZEN_JWT_SECRET, algorithms=[settings.CITIZEN_JWT_ALG])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="token_invalido")

def citizen_bearer_from(req: Request) -> str:
    auth = req.headers.get("Authorization") or ""
    if not auth.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="sin_token")
    return auth.split(" ", 1)[1]
