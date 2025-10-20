from sqlalchemy import (
    Column, String, Integer, DateTime, Text, Boolean,
    UniqueConstraint, Index
)
from sqlalchemy.sql import func
from app.db import Base


class Citizen(Base):
    __tablename__ = "citizens"
    id = Column(String, primary_key=True)          # cédula o ID
    name = Column(String, nullable=False)
    email = Column(String, nullable=False)
    active = Column(Boolean, default=True, index=True)
    created_at = Column(DateTime, server_default=func.now())


class Operator(Base):
    """
    Operador registrado (para interoperabilidad).
    scopes: string con scopes separados por espacio, ej: "transfer:receive transfer:confirm"
    """
    __tablename__ = "operators"
    operator_id = Column(String, primary_key=True)
    name = Column(String, nullable=True)
    auth_url = Column(String, nullable=True)
    transfer_url = Column(String, nullable=True)
    confirm_url = Column(String, nullable=True)
    scopes = Column(String, nullable=True)  # dejamos string simple para demo

    __table_args__ = (
        Index('ix_operator_name', 'name'),
    )


class TransferRequest(Base):
    """
    Solicitud de transferencia (A -> B).
    Estados: PENDING | IN_PROGRESS | COMPLETED | FAILED
    """
    __tablename__ = "transfer_requests"

    transfer_id = Column(String, primary_key=True)  # ej: trf_ab12...
    citizen_id = Column(String, index=True)
    source_operator = Column(String, index=True)
    target_operator = Column(String, index=True)
    idem_key = Column(String, index=True)
    status = Column(String, index=True)            # PENDING|IN_PROGRESS|COMPLETED|FAILED
    confirm_api = Column(String)

    requested_at = Column(DateTime, server_default=func.now())
    completed_at = Column(DateTime, nullable=True)
    last_error = Column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint('idem_key', 'citizen_id', 'source_operator',
                         name='uq_transfer_idem_source_citizen'),
        Index('ix_transfer_status', 'status'),
    )


class TransferDocument(Base):
    __tablename__ = "transfer_documents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    transfer_id = Column(String, index=True)       # FK lógico a TransferRequest.transfer_id
    url = Column(String)
    sha256 = Column(String)
    size_bytes = Column(Integer)
    stored_uri = Column(String)
    verified = Column(Boolean, default=False)
    created_at = Column(DateTime, server_default=func.now())

    __table_args__ = (
        Index('ix_doc_transfer', 'transfer_id'),
    )


class AuditLog(Base):
    __tablename__ = "audit_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ts = Column(DateTime, server_default=func.now(), index=True)
    actor = Column(String)
    action = Column(String)
    entity_id = Column(String)
    ip = Column(String)
    correlation_id = Column(String, index=True)
    payload_digest = Column(String)
