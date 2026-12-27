from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class NdrEvent(Base):
    __tablename__ = "ndr_events"

    id = Column(Integer, primary_key=True, index=True)
    ndr_id = Column(String(64), unique=True, nullable=False, index=True)
    awb = Column(String(64), unique=True, nullable=False, index=True)
    brand = Column(String(128), nullable=False, index=True)
    reason_code = Column(String(64), nullable=False, index=True)
    courier_remark = Column(Text, default="")
    attempt_no = Column(Integer, default=1)
    attempted_at = Column(DateTime(timezone=True), nullable=True)
    payment_mode = Column(String(32), default="COD")
    cod_amount = Column(Float, default=0.0)
    customer_name = Column(String(128), nullable=False)
    customer_phone = Column(String(32), nullable=False, index=True)
    preferred_language = Column(String(16), nullable=True)
    address_json = Column(JSON, nullable=False, default=dict)
    items_json = Column(JSON, nullable=False, default=list)
    tms_status = Column(String(64), default="NDR", index=True)
    payment_link = Column(String(256), nullable=True)
    next_attempt_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    conversation = relationship("Conversation", back_populates="ndr_event", uselist=False)


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(String(64), primary_key=True, index=True)
    awb = Column(String(64), ForeignKey("ndr_events.awb"), unique=True, nullable=False, index=True)
    ndr_id = Column(String(64), nullable=False, index=True)
    status = Column(String(64), default="active", index=True)
    # active, awaiting_customer, resolved, escalated, rto_confirmed, opted_out, closed_politely
    language = Column(String(16), default="en", index=True)
    human_takeover = Column(Boolean, default=False)
    ai_paused = Column(Boolean, default=False)
    assigned_agent = Column(String(128), nullable=True)
    reminder_sent = Column(Boolean, default=False)
    extracted_intent = Column(String(64), nullable=True)
    structured_outcome_json = Column(JSON, nullable=True)
    validation_status = Column(String(32), default="pending")
    tms_write_status = Column(String(32), default="pending")
    pending_confirmation = Column(Boolean, default=False)
    token_input = Column(Integer, default=0)
    token_output = Column(Integer, default=0)
    estimated_cost_inr = Column(Float, default=0.0)
    last_customer_at = Column(DateTime(timezone=True), nullable=True)
    last_agent_at = Column(DateTime(timezone=True), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    ndr_event = relationship("NdrEvent", back_populates="conversation")
    messages = relationship("Message", back_populates="conversation", order_by="Message.created_at")


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(String(64), ForeignKey("conversations.id"), nullable=False, index=True)
    sender = Column(String(32), nullable=False)  # ai, customer, human_agent, system
    text = Column(Text, nullable=False)
    language = Column(String(16), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)

    conversation = relationship("Conversation", back_populates="messages")


class WriteOperation(Base):
    __tablename__ = "write_operations"
    __table_args__ = (
        UniqueConstraint("awb", "operation_type", "idempotency_key", name="uq_awb_op_idem"),
    )

    id = Column(String(64), primary_key=True, index=True)
    awb = Column(String(64), nullable=False, index=True)
    operation_type = Column(String(64), nullable=False, index=True)
    # reattempt, address, payment_mode, rto, opt_out
    idempotency_key = Column(String(128), nullable=False, unique=True, index=True)
    payload_json = Column(JSON, nullable=False, default=dict)
    status = Column(String(32), default="pending", index=True)
    # pending, in_flight, succeeded, failed
    response_json = Column(JSON, nullable=True)
    attempts = Column(Integer, default=0)
    last_error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class OptOut(Base):
    __tablename__ = "opt_outs"

    id = Column(Integer, primary_key=True, index=True)
    phone = Column(String(32), unique=True, nullable=False, index=True)
    awb = Column(String(64), nullable=True, index=True)
    tms_confirmed = Column(Boolean, default=False)
    opted_out_at = Column(DateTime(timezone=True), default=utcnow)


class TimelineEvent(Base):
    __tablename__ = "timeline_events"

    id = Column(Integer, primary_key=True, index=True)
    awb = Column(String(64), nullable=False, index=True)
    conversation_id = Column(String(64), nullable=True, index=True)
    event_type = Column(String(64), nullable=False)
    detail = Column(Text, default="")
    operation_id = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)
