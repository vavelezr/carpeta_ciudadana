import time
from jose import jwt
from app.settings import settings

def issue_token(client_id: str, scopes: list[str]):
    now = int(time.time())
    payload = {
        "iss": settings.OPERATOR_ID,
        "sub": client_id,
        "scope": " ".join(scopes),
        "iat": now,
        "exp": now + settings.TOKEN_EXP_SECS
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALG)
