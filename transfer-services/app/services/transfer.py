import uuid, asyncio, httpx
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.models import TransferRequest, TransferDocument
from app.db import SessionLocal
from app.services.downloader import download_and_verify

async def process_transfer_async(transfer_id: str, body: dict, source_operator: str):
    db: Session = SessionLocal()
    try:
        tr: TransferRequest = db.query(TransferRequest).get(transfer_id)
        tr.status = "IN_PROGRESS"
        db.commit()

        manifest = body.get("manifest") or []
        urls_from_map = []
        for _, arr in (body.get("urlDocuments") or {}).items():
            urls_from_map.extend(arr)
        # En caso de no enviar manifest, descargamos igual sin validar hash:
        items = manifest if manifest else [{"url": u} for u in urls_from_map]

        for item in items:
            stored_uri = await download_and_verify(item["url"], item.get("sha256"))
            db.add(TransferDocument(
                transfer_id=transfer_id,
                url=item["url"],
                sha256=item.get("sha256"),
                size_bytes=item.get("size_bytes") or 0,
                stored_uri=stored_uri,
                verified=True if item.get("sha256") else False
            ))
            db.commit()

        # Confirmar al emisor:
        confirm_api = tr.confirm_api
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(confirm_api, json={
                "id": tr.citizen_id, "req_status": 1, "transferId": transfer_id
            })
            resp.raise_for_status()

        tr.status = "COMPLETED"
        db.commit()
    except Exception as e:
        tr = db.query(TransferRequest).get(transfer_id)
        if tr:
            tr.status = "FAILED"
            tr.last_error = str(e)
            db.commit()
        # Intentar confirmación de fallo (opcional)
    finally:
        db.close()

def new_transfer_and_enqueue(citizen_id: int, source_operator: str, target_operator: str, idem_key: str, confirm_api: str):
    db = SessionLocal()
    try:
        # idempotencia: ¿ya existe?
        exists = db.query(TransferRequest)\
            .filter(TransferRequest.idem_key == idem_key,
                    TransferRequest.citizen_id == str(citizen_id),
                    TransferRequest.source_operator == source_operator)\
            .first()
        if exists:
            return exists.transfer_id, exists.status

        transfer_id = "trf_" + uuid.uuid4().hex[:12]
        tr = TransferRequest(
            transfer_id=transfer_id, citizen_id=str(citizen_id),
            source_operator=source_operator, target_operator=target_operator,
            idem_key=idem_key, status="PENDING", confirm_api=confirm_api
        )
        db.add(tr); db.commit()

        # lanza tarea asíncrona (simple):
        asyncio.create_task(process_transfer_async(transfer_id, body={}, source_operator=source_operator))
        return transfer_id, "PENDING"
    finally:
        db.close()
