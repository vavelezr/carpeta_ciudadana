from fastapi import HTTPException, Request
from jose import jwt, JWTError
from app.settings import settings

def bearer_from(request: Request) -> str:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="falta_bearer")
    return auth[7:]

def verify_token(token: str, scope_required: str):
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALG])
        scopes = (payload.get("scope") or "").split()
        if scope_required not in scopes:
            raise HTTPException(status_code=403, detail="scope_insuficiente")
        return payload
    except JWTError:
        raise HTTPException(status_code=401, detail="token_invalido")
