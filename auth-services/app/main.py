from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from app.auth import issue_token
from app.settings import settings

app = FastAPI(title="auth-service")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

class TokenRequest(BaseModel):
    client_id: str
    client_secret: str
    grant_type: str
    scope: str | None = None

@app.get("/healthz")
def health(): return {"status": "ok", "service": "auth", "operator": settings.OPERATOR_ID}

REGISTERED_CLIENTS = {
    "OP_EMISOR": {"secret": "X", "scopes": ["transfer:receive", "transfer:confirm"]},
    "OP_RECEPTOR": {"secret": "Y", "scopes": ["transfer:receive", "transfer:confirm"]}
}

@app.post("/auth/token")
def auth_token(form: TokenRequest):
    client = REGISTERED_CLIENTS.get(form.client_id)
    if not client or client["secret"] != form.client_secret:
        raise HTTPException(status_code=401, detail="Credenciales inválidas")
    token = issue_token(form.client_id, client["scopes"])
    return {"access_token": token, "token_type": "Bearer", "expires_in": settings.TOKEN_EXP_SECS}