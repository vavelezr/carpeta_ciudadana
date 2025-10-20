import httpx
from typing import Any, Dict, Optional, Union, List
from app.settings import settings

BASE = settings.ORCHESTRATOR_BASE_URL.rstrip("/")


class OrchestratorAPI:
    def __init__(self, base_url: Optional[str] = None):
        self.base = (base_url or BASE).rstrip("/")

    # ---------- Operadores ----------
    async def register_operator(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{self.base}/apis/registerOperator"
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as c:
            r = await c.post(url, json=payload)
            r.raise_for_status()
            return r.json()

    async def register_transfer_endpoint(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{self.base}/apis/registerTransferEndPoint"
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as c:
            r = await c.put(url, json=payload)
            r.raise_for_status()
            return r.json()

    async def get_operators(self) -> Union[List[Dict[str, Any]], Dict[str, Any]]:
        url = f"{self.base}/apis/getOperators"
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as c:
            r = await c.get(url)
            r.raise_for_status()
            return r.json()

    # ---------- Ciudadanos (best-effort: muchos despliegues no lo implementan) ----------
    async def register_citizen(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{self.base}/apis/registerCitizen"
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as c:
            r = await c.post(url, json=payload)
            if r.status_code in (404, 501) or r.status_code >= 500:
                # No implementado en el orquestador → no rompas tu flujo
                return {"ok": False, "skipped": True, "status": r.status_code}
            r.raise_for_status()
            return r.json()

    async def validate_citizen(self, citizen_id: int) -> Dict[str, Any]:
        url = f"{self.base}/apis/validateCitizen/{citizen_id}"
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as c:
            r = await c.get(url)
            if r.status_code in (404, 501) or r.status_code >= 500:
                return {"ok": False, "skipped": True, "status": r.status_code}
            r.raise_for_status()
            return r.json()

    async def unregister_citizen(self, citizen_id: int) -> Dict[str, Any]:
        # Swagger: DELETE ?id=
        url = f"{self.base}/apis/unregisterCitizen"
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as c:
            r = await c.delete(url, params={"id": citizen_id})
            if r.status_code in (404, 501) or r.status_code >= 500:
                return {"ok": False, "skipped": True, "status": r.status_code}
            # puede venir vacío
            try:
                return r.json()
            except Exception:
                return {"ok": True}

    # ---------- Autenticación de documento ----------
    async def authenticate_document(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{self.base}/apis/authenticateDocument"
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as c:
            r = await c.put(url, json=payload)
            r.raise_for_status()
            return r.json()
