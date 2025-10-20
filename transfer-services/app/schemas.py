from typing import Optional, Dict, List, Any
from pydantic import BaseModel

# ---------- Ciudadano ----------
class RegisterCitizenRequest(BaseModel):
    id: int
    name: str
    email: str

class CitizenResponse(BaseModel):
    id: int
    name: str
    email: str
    active: bool


# ---------- Operador ----------
class RegisterOperatorRequest(BaseModel):
    operator_id: str
    name: Optional[str] = None
    auth_url: Optional[str] = None
    transfer_url: str
    confirm_url: str
    scopes: Optional[str] = None  # ej: "transfer:receive transfer:confirm"

class RegisterTransferEndpointRequest(BaseModel):
    operator_id: str
    transfer_url: str
    confirm_url: str

class OperatorResponse(BaseModel):
    operator_id: str
    name: Optional[str] = None
    auth_url: Optional[str] = None
    transfer_url: Optional[str] = None
    confirm_url: Optional[str] = None
    scopes: Optional[str] = None


# ---------- Transferencia ----------
class ManifestItem(BaseModel):
    url: str
    sha256: Optional[str] = None
    size_bytes: Optional[int] = None
    signed: Optional[bool] = None
    issuer: Optional[str] = None
    type: Optional[str] = None

class TransferCitizenRequest(BaseModel):
    id: int
    citizenName: str
    citizenEmail: str
    urlDocuments: Dict[str, List[str]]
    confirmAPI: str
    manifest: Optional[List[ManifestItem]] = None

class TransferCitizenResponse(BaseModel):
    transferId: str
    status: str

class TransferConfirmRequest(BaseModel):
    id: int
    req_status: int
    transferId: Optional[str] = None
    message: Optional[str] = None


# ---------- Autenticación de Documento ----------
class AuthenticateDocumentRequest(BaseModel):
    id: Optional[str] = None
    url: Optional[str] = None
    sha256: Optional[str] = None
    signed: bool = False
    issuer: Optional[str] = None
    docType: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

class AuthenticateDocumentResponse(BaseModel):
    id: Optional[str] = None
    authenticated: bool
    signatureValid: bool
    issuerTrusted: bool
    hashMatch: bool
    reason: Optional[str] = None

# ---------- Ciudadano (auth simple) ----------
class CitizenSignupRequest(BaseModel):
    id: int
    name: str
    email: str

class CitizenLoginRequest(BaseModel):
    id: int
    email: str

class CitizenMeResponse(BaseModel):
    id: int
    name: str
    email: str
    active: bool
