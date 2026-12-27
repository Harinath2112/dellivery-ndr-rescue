from __future__ import annotations

import hashlib
import json
import logging
import threading
import uuid
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models import NdrEvent, WriteOperation
from app.services.timeline import record_timeline
from app.services.tms_client import TMSClient, TMSError, TMSResponseLostError

logger = logging.getLogger(__name__)

_locks_guard = threading.Lock()
_shipment_locks: dict[str, threading.Lock] = {}


def get_shipment_lock(awb: str) -> threading.Lock:
    with _locks_guard:
        lock = _shipment_locks.get(awb)
        if lock is None:
            lock = threading.Lock()
            _shipment_locks[awb] = lock
        return lock


def make_idempotency_key(awb: str, operation_type: str, payload: dict[str, Any]) -> str:
    canonical = json.dumps({"awb": awb, "op": operation_type, "payload": payload}, sort_keys=True)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]
    return f"{operation_type}-{awb}-{digest}"


def _verify_write_from_tms_state(
    operation_type: str,
    payload: dict[str, Any],
    shipment: dict[str, Any],
) -> bool:
    if operation_type == "reattempt":
        na = shipment.get("next_attempt") or {}
        return (
            shipment.get("status") == "REATTEMPT_SCHEDULED"
            and na.get("date") == payload.get("date")
            and na.get("slot") == payload.get("slot")
        )
    if operation_type == "address":
        addr = shipment.get("address") or {}
        return (
            addr.get("pincode") == payload.get("pincode")
            and addr.get("line1") == payload.get("line1")
        )
    if operation_type == "payment_mode":
        return shipment.get("payment_mode") == "PREPAID_PENDING" or bool(shipment.get("payment_link"))
    if operation_type == "rto":
        return shipment.get("status") == "RTO_CONFIRMED"
    if operation_type == "opt_out":
        return bool(shipment.get("opted_out"))
    return False


def execute_write_operation(
    db: Session,
    tms: TMSClient,
    *,
    awb: str,
    operation_type: str,
    payload: dict[str, Any],
    conversation_id: Optional[str] = None,
    api_key_override: Optional[str] = None,
) -> WriteOperation:
    """
    Execute a TMS write with per-shipment locking, persistent idempotency,
    and lost-response recovery via GET /v1/shipments/{awb}.
    """
    lock = get_shipment_lock(awb)
    with lock:
        idem_key = make_idempotency_key(awb, operation_type, payload)
        op = db.query(WriteOperation).filter(WriteOperation.idempotency_key == idem_key).first()

        if op and op.status == "succeeded":
            logger.info("Idempotent hit for %s on %s (key=%s)", operation_type, awb, idem_key)
            return op

        # Duplicate reschedule prevention
        if operation_type == "reattempt" and op is None:
            ndr = db.query(NdrEvent).filter(NdrEvent.awb == awb).first()
            if ndr and ndr.tms_status == "REATTEMPT_SCHEDULED":
                existing_ok = (
                    db.query(WriteOperation)
                    .filter(
                        WriteOperation.awb == awb,
                        WriteOperation.operation_type == "reattempt",
                        WriteOperation.status == "succeeded",
                    )
                    .first()
                )
                if existing_ok:
                    return existing_ok

        if op is None:
            op = WriteOperation(
                id=f"op_{uuid.uuid4().hex[:16]}",
                awb=awb,
                operation_type=operation_type,
                idempotency_key=idem_key,
                payload_json=payload,
                status="pending",
                attempts=0,
            )
            db.add(op)
            db.flush()

        op.status = "in_flight"
        op.attempts += 1
        db.commit()

        record_timeline(
            db,
            awb=awb,
            conversation_id=conversation_id,
            event_type="TMS_WRITE_ATTEMPT",
            detail=f"{operation_type} (attempt {op.attempts}, key={idem_key})",
            operation_id=op.id,
        )
        db.commit()

        try:
            if operation_type == "reattempt":
                resp = tms.schedule_reattempt(
                    awb,
                    date=payload["date"],
                    slot=payload["slot"],
                    note=payload.get("note", ""),
                    idempotency_key=idem_key,
                    api_key_override=api_key_override,
                )
            elif operation_type == "address":
                resp = tms.update_address(
                    awb,
                    line1=payload["line1"],
                    landmark=payload["landmark"],
                    city=payload["city"],
                    pincode=payload["pincode"],
                    idempotency_key=idem_key,
                    api_key_override=api_key_override,
                )
            elif operation_type == "payment_mode":
                resp = tms.switch_to_prepaid(
                    awb,
                    idempotency_key=idem_key,
                    api_key_override=api_key_override,
                )
            elif operation_type == "rto":
                resp = tms.confirm_rto(
                    awb,
                    reason=payload.get("reason", "Customer refused"),
                    idempotency_key=idem_key,
                    api_key_override=api_key_override,
                )
            elif operation_type == "opt_out":
                resp = tms.opt_out_shipment(
                    awb,
                    idempotency_key=idem_key,
                    api_key_override=api_key_override,
                )
            else:
                raise ValueError(f"Unsupported operation_type: {operation_type}")

            op.status = "succeeded"
            op.response_json = resp
            op.last_error = None
            _sync_ndr_from_tms_response(db, awb, resp)
            record_timeline(
                db,
                awb=awb,
                conversation_id=conversation_id,
                event_type="TMS_WRITE_CONFIRMED",
                detail=f"{operation_type} succeeded",
                operation_id=op.id,
            )
            db.commit()
            return op

        except TMSResponseLostError as exc:
            logger.warning("Write response lost for %s (%s); verifying via GET /v1/shipments/%s", awb, operation_type, awb)
            try:
                shipment = tms.get_shipment(awb, api_key_override=api_key_override)
                if _verify_write_from_tms_state(operation_type, payload, shipment):
                    op.status = "succeeded"
                    op.response_json = shipment
                    op.last_error = "Recovered via GET /v1/shipments after lost write response"
                    _sync_ndr_from_tms_response(db, awb, shipment)
                    record_timeline(
                        db,
                        awb=awb,
                        conversation_id=conversation_id,
                        event_type="TMS_WRITE_CONFIRMED",
                        detail=f"{operation_type} verified via read-after-lost-response",
                        operation_id=op.id,
                    )
                    db.commit()
                    return op
            except TMSError as verify_exc:
                logger.error("Failed to verify shipment %s after lost response: %s", awb, verify_exc)

            op.status = "failed"
            op.last_error = str(exc)
            db.commit()
            raise

        except TMSError as exc:
            op.status = "failed"
            op.last_error = str(exc)
            db.commit()
            raise


def _sync_ndr_from_tms_response(db: Session, awb: str, resp: dict[str, Any]) -> None:
    ndr = db.query(NdrEvent).filter(NdrEvent.awb == awb).first()
    if not ndr:
        return
    if resp.get("status"):
        ndr.tms_status = resp["status"]
    if resp.get("payment_mode"):
        ndr.payment_mode = resp["payment_mode"]
    if resp.get("payment_link"):
        ndr.payment_link = resp["payment_link"]
    if resp.get("next_attempt") is not None:
        ndr.next_attempt_json = resp["next_attempt"]
    if resp.get("address"):
        ndr.address_json = resp["address"]
    db.flush()
