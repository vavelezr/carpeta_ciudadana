import uuid, asyncio, hashlib
import httpx

from fastapi import FastAPI, Depends, Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.settings import settings
from app.db import Base, engine, SessionLocal
from app.models import Citizen, Operator, TransferRequest, TransferDocument
from app.auth import bearer_from, verify_token
from app.services.downloader import download_and_verify
from app.schemas import (
    RegisterCitizenRequest, CitizenResponse,
    RegisterOperatorRequest, OperatorResponse, RegisterTransferEndpointRequest,
    AuthenticateDocumentRequest, AuthenticateDocumentResponse,
    TransferCitizenRequest, TransferCitizenResponse, TransferConfirmRequest
)
from app.clients.orchestrator_api import OrchestratorAPI
from app.auth_citizen import issue_citizen_token, verify_citizen_token, citizen_bearer_from
from app.schemas import CitizenSignupRequest, CitizenLoginRequest, CitizenMeResponse

orchestrator = OrchestratorAPI()

app = FastAPI(title="transfer-service")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try: yield db
    finally: db.close()

@app.get("/healthz")
def health(): return {"status":"ok", "service":"transfer", "operator": settings.OPERATOR_ID}

@app.post("/api/transferCitizen", response_model=TransferCitizenResponse, status_code=202)
async def transfer_citizen(req: Request, body: TransferCitizenRequest, db: Session = Depends(get_db)):
    token = bearer_from(req)
    verify_token(token, settings.TRANSFER_RECEIVE_SCOPE)

    idem_key = req.headers.get("Idempotency-Key") or str(uuid.uuid4())
    source_operator = req.headers.get("X-Source-Operator") or "UNKNOWN"

    # idempotencia
    exists = db.query(TransferRequest)\
        .filter(TransferRequest.idem_key==idem_key,
                TransferRequest.citizen_id==str(body.id),
                TransferRequest.source_operator==source_operator).first()
    if exists:
        return TransferCitizenResponse(transferId=exists.transfer_id, status=exists.status)

    transfer_id = "trf_" + uuid.uuid4().hex[:12]
    tr = TransferRequest(
        transfer_id=transfer_id, citizen_id=str(body.id),
        source_operator=source_operator, target_operator=settings.OPERATOR_ID,
        idem_key=idem_key, status="PENDING", confirm_api=body.confirmAPI
    )
    db.add(tr); db.commit()

    async def process():
        tr2 = db.query(TransferRequest).get(transfer_id)
        tr2.status = "IN_PROGRESS"; db.commit()

        manifest = body.manifest or []
        urls = [u for arr in body.urlDocuments.values() for u in arr]
        items = manifest if manifest else [{"url": u} for u in urls]

        for it in items:
            stored = await download_and_verify(it["url"], it.get("sha256"))
            db.add(TransferDocument(transfer_id=transfer_id, url=it["url"],
                                    sha256=it.get("sha256"), size_bytes=it.get("size_bytes") or 0,
                                    stored_uri=stored, verified=bool(it.get("sha256"))))
            db.commit()

        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(tr2.confirm_api, json={"id": body.id, "req_status": 1, "transferId": transfer_id})

        tr2.status = "COMPLETED"; db.commit()

    asyncio.create_task(process())
    return TransferCitizenResponse(transferId=transfer_id, status="PENDING")

@app.post("/api/transferCitizenConfirm")
def transfer_confirm(req: Request, body: TransferConfirmRequest, db: Session = Depends(get_db)):
    token = bearer_from(req)
    verify_token(token, settings.TRANSFER_CONFIRM_SCOPE)

    tr = db.query(TransferRequest).get(body.transferId) if body.transferId else None
    if not tr:
        tr = db.query(TransferRequest).filter(TransferRequest.citizen_id==str(body.id)).order_by(TransferRequest.requested_at.desc()).first()
    if not tr:
        raise HTTPException(status_code=404, detail="transfer_no_encontrada")

    tr.status = "COMPLETED" if body.req_status==1 else "FAILED"
    db.commit()
    return {"ok": True, "status": tr.status}


@app.get("/api/transfer/{transfer_id}")
def get_transfer_status(transfer_id: str, db: Session = Depends(get_db)):
    tr = db.query(TransferRequest).get(transfer_id)
    if not tr:
        raise HTTPException(status_code=404, detail="transfer_no_encontrada")
    return {
        "transfer_id": tr.transfer_id,
        "citizen_id": tr.citizen_id,
        "status": tr.status,
        "source_operator": tr.source_operator,
        "target_operator": tr.target_operator,
        "confirm_api": tr.confirm_api,
        "requested_at": tr.requested_at,
        "completed_at": tr.completed_at,
    }

# ========== CIUDADANOS ==========

# ========== CIUDADANOS (proxy al orquestador) ==========
@app.post("/apis/registerCitizen")
async def register_citizen_proxy(body: RegisterCitizenRequest):
    return await orchestrator.register_citizen(body.model_dump())

@app.get("/apis/validateCitizen/{id}")
async def validate_citizen_proxy(id: int):
    return await orchestrator.validate_citizen(id)

@app.delete("/apis/unregisterCitizen")
async def unregister_citizen_proxy(id: int):
    return await orchestrator.unregister_citizen(id)

# ========== AUTENTICACIÓN DE DOCUMENTO (proxy) ==========
@app.put("/apis/authenticateDocument")
async def authenticate_document_proxy(body: AuthenticateDocumentRequest):
    return await orchestrator.authenticate_document(body.model_dump())

# ========== OPERADORES (proxy) ==========
@app.post("/apis/registerOperator")
async def register_operator_proxy(body: RegisterOperatorRequest):
    return await orchestrator.register_operator(body.model_dump())

@app.put("/apis/registerTransferEndPoint")
async def register_transfer_endpoint_proxy(body: RegisterTransferEndpointRequest):
    return await orchestrator.register_transfer_endpoint(body.model_dump())

@app.get("/apis/getOperators")
async def get_operators_proxy():
    return await orchestrator.get_operators()


# ========== AUTENTICACIÓN DE DOCUMENTO (mock razonable) ==========

TRUSTED_ISSUERS = {
    "MEN", "MINEDUCACION", "MINISTERIO DE EDUCACION",
    "REGISTRADURIA", "REGISTRADURÍA", "REGISTRADURIA NACIONAL",
    "MIN TIC", "MINTIC", "MINISTERIO TIC"
}

async def _compute_sha256_from_url(url: str) -> str:
    # descarga rápida (<=10MB en demo). Si superan eso, podrían streammear.
    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        r = await client.get(url)
        r.raise_for_status()
        h = hashlib.sha256()
        h.update(r.content)
        return h.hexdigest()

@app.put("/apis/authenticateDocument", response_model=AuthenticateDocumentResponse)
async def authenticate_document(body: AuthenticateDocumentRequest):
    """
    Mock simple:
      - Firma válida si signed==True
      - Issuer confiable si está en TRUSTED_ISSUERS (case-insensitive)
      - hashMatch True si:
          a) no se envía sha256 (lo aceptamos en demo), o
          b) se envía sha256 y coincide contra el archivo bajado de url.
      - authenticated = signatureValid AND issuerTrusted AND hashMatch
    """
    # Normalizamos issuer
    issuer = (body.issuer or "").strip().upper()
    issuer_trusted = issuer in TRUSTED_ISSUERS

    signature_valid = bool(body.signed)

    # Validación de hash (si hay url y/o sha esperado)
    hash_match = True
    reason_parts = []

    try:
        if body.sha256:
            # si nos dan el hash esperado, intentamos comprobarlo con la url (si hay)
            if body.url:
                calc = await _compute_sha256_from_url(body.url)
                hash_match = (calc.lower() == body.sha256.lower())
                if not hash_match:
                    reason_parts.append("hash_no_coincide")
            else:
                # no hay url para comparar, asumimos OK porque nos dieron hash (demo)
                hash_match = True
        else:
            # sin sha256: aceptamos para demo (documento no certificado)
            hash_match = True
    except httpx.HTTPError as e:
        hash_match = False
        reason_parts.append(f"error_descarga:{str(e)}")

    authenticated = signature_valid and issuer_trusted and hash_match

    # razones de no autenticación (para trazabilidad)
    if not signature_valid:
        reason_parts.append("sin_firma_valida")
    if not issuer_trusted:
        reason_parts.append("issuer_no_confiable")

    reason = None if authenticated else ", ".join(sorted(set([p for p in reason_parts if p])))

    return AuthenticateDocumentResponse(
        id=body.id,
        authenticated=authenticated,
        signatureValid=signature_valid,
        issuerTrusted=issuer_trusted,
        hashMatch=hash_match,
        reason=reason
    )
    
    
# ========== CIUDADANO: registro / login / mi cuenta / baja ==========

@app.post("/citizen/signup", response_model=CitizenMeResponse)
async def citizen_signup(body: CitizenSignupRequest, db: Session = Depends(get_db)):
    """
    Registra ciudadano en tu operador y también lo registra en el orquestador.
    Devuelve un token de ciudadano (demo) en el header `X-Citizen-Token`.
    """
    # local
    c = db.query(Citizen).get(str(body.id))
    if c:
        c.name, c.email, c.active = body.name, body.email, True
    else:
        c = Citizen(id=str(body.id), name=body.name, email=body.email, active=True)
        db.add(c)
    db.commit()

    # orquestador (usa tus proxies existentes)
    await orchestrator.register_citizen({"id": body.id, "name": body.name, "email": body.email})

    token = issue_citizen_token(str(body.id), body.email)
    resp = CitizenMeResponse(id=int(c.id), name=c.name, email=c.email, active=c.active)
    # metemos el token en header para el front
    from fastapi.responses import JSONResponse
    r = JSONResponse(content=resp.model_dump())
    r.headers["X-Citizen-Token"] = token
    return r

@app.post("/citizen/login")
async def citizen_login(body: CitizenLoginRequest, db: Session = Depends(get_db)):
    """
    Login simplificado: si (id,email) coinciden y está activo → emite token.
    """
    c = db.query(Citizen).get(str(body.id))
    if not c or not c.active or c.email.lower() != body.email.lower():
        raise HTTPException(status_code=401, detail="credenciales_invalidas")
    token = issue_citizen_token(str(c.id), c.email)
    return {"token": token, "citizen": {"id": int(c.id), "name": c.name, "email": c.email, "active": c.active}}

@app.get("/citizen/me", response_model=CitizenMeResponse)
async def citizen_me(req: Request, db: Session = Depends(get_db)):
    token = citizen_bearer_from(req)
    claims = verify_citizen_token(token)
    c = db.query(Citizen).get(str(claims["sub"]))
    if not c:
        raise HTTPException(status_code=404, detail="ciudadano_no_encontrado")
    return CitizenMeResponse(id=int(c.id), name=c.name, email=c.email, active=c.active)

@app.delete("/citizen/me")
async def citizen_self_delete(req: Request, db: Session = Depends(get_db)):
    """
    Darse de baja (self-service):
      - Desactiva localmente
      - Llama al orquestador para dar de baja
    """
    token = citizen_bearer_from(req)
    claims = verify_citizen_token(token)
    c = db.query(Citizen).get(str(claims["sub"]))
    if not c or not c.active:
        raise HTTPException(status_code=404, detail="ciudadano_no_encontrado_o_inactivo")

    # baja local
    c.active = False
    db.commit()

    # baja en el orquestador
    await orchestrator.unregister_citizen(int(c.id))

    return {"ok": True, "message": "Cuenta desactivada"}