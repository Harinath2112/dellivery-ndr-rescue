from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Conversation, NdrEvent, TimelineEvent, WriteOperation
from app.services.auth import require_dashboard_auth
from app.services.ndr_ingestion import sync_ndrs_from_tms, upsert_ndr_event
from app.services.pii_masker import mask_address, mask_name, mask_phone
from app.services.tms_client import TMSClient, TMSError

router = APIRouter(prefix="/api/ndr", tags=["ndr"])


@router.get("", dependencies=[Depends(require_dashboard_auth)])
def list_ndrs(
    reason_code: Optional[str] = Query(None),
    brand: Optional[str] = Query(None),
    language: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    date: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    q = db.query(NdrEvent).outerjoin(Conversation, NdrEvent.awb == Conversation.awb)
    if reason_code:
        q = q.filter(NdrEvent.reason_code == reason_code)
    if brand:
        q = q.filter(NdrEvent.brand == brand)
    if language:
        q = q.filter(Conversation.language == language)
    if status:
        if status == "not_contacted":
            q = q.filter(Conversation.id.is_(None))
        else:
            q = q.filter(Conversation.status == status)
    if search:
        like = f"%{search}%"
        q = q.filter((NdrEvent.awb.ilike(like)) | (NdrEvent.brand.ilike(like)))

    total = q.count()
    items = q.order_by(NdrEvent.created_at.desc()).offset(offset).limit(limit).all()

    results = []
    for n in items:
        if date and n.attempted_at and not n.attempted_at.date().isoformat().startswith(date):
            continue
        conv = n.conversation
        results.append({
            "ndr_id": n.ndr_id,
            "awb": n.awb,
            "brand": n.brand,
            "customer_name": mask_name(n.customer_name),
            "customer_phone_masked": mask_phone(n.customer_phone),
            "address_masked": mask_address(n.address_json),
            "reason_code": n.reason_code,
            "courier_remark": n.courier_remark,
            "attempt_no": n.attempt_no,
            "attempted_at": n.attempted_at.isoformat() if n.attempted_at else None,
            "payment_mode": n.payment_mode,
            "cod_amount": n.cod_amount,
            "tms_status": n.tms_status,
            "language": conv.language if conv else (n.preferred_language or "en"),
            "status": conv.status if conv else "not_contacted",
            "conversation_id": conv.id if conv else None,
            "assigned_agent": (conv.assigned_agent or "AI Agent") if conv else "Unassigned",
            "human_takeover": conv.human_takeover if conv else False,
            "last_activity": (
                (conv.last_customer_at or conv.last_agent_at or conv.updated_at).isoformat()
                if conv
                else (n.attempted_at.isoformat() if n.attempted_at else None)
            ),
        })

    brands = [r[0] for r in db.query(NdrEvent.brand).distinct().all()]
    return {"total": total, "items": results, "brands": sorted(brands)}


@router.get("/{awb}", dependencies=[Depends(require_dashboard_auth)])
def get_ndr_detail(awb: str, db: Session = Depends(get_db)):
    ndr = db.query(NdrEvent).filter(NdrEvent.awb == awb).first()
    if not ndr:
        raise HTTPException(status_code=404, detail="NDR event not found")

    conv = ndr.conversation
    timeline = (
        db.query(TimelineEvent)
        .filter(TimelineEvent.awb == awb)
        .order_by(TimelineEvent.created_at.asc())
        .all()
    )
    writes = (
        db.query(WriteOperation)
        .filter(WriteOperation.awb == awb)
        .order_by(WriteOperation.created_at.desc())
        .all()
    )

    return {
        "shipment": {
            "ndr_id": ndr.ndr_id,
            "awb": ndr.awb,
            "brand": ndr.brand,
            "reason_code": ndr.reason_code,
            "courier_remark": ndr.courier_remark,
            "attempt_no": ndr.attempt_no,
            "attempted_at": ndr.attempted_at.isoformat() if ndr.attempted_at else None,
            "payment_mode": ndr.payment_mode,
            "cod_amount": ndr.cod_amount,
            "payment_link": ndr.payment_link,
            "tms_status": ndr.tms_status,
            "next_attempt": ndr.next_attempt_json,
            "customer_name": mask_name(ndr.customer_name),
            "customer_phone_masked": mask_phone(ndr.customer_phone),
            "address_masked": mask_address(ndr.address_json),
            "items": ndr.items_json,
        },
        "conversation": (
            {
                "id": conv.id,
                "status": conv.status,
                "language": conv.language,
                "human_takeover": conv.human_takeover,
                "ai_paused": conv.ai_paused,
                "assigned_agent": conv.assigned_agent or "AI Agent",
                "extracted_intent": conv.extracted_intent,
                "structured_outcome": conv.structured_outcome_json,
                "validation_status": conv.validation_status,
                "tms_write_status": conv.tms_write_status,
                "estimated_cost_inr": round(conv.estimated_cost_inr or 0.0, 4),
                "messages": [
                    {
                        "id": m.id,
                        "sender": m.sender,
                        "text": m.text,
                        "language": m.language,
                        "created_at": m.created_at.isoformat(),
                    }
                    for m in conv.messages
                ],
            }
            if conv
            else None
        ),
        "timeline": [
            {
                "id": t.id,
                "event_type": t.event_type,
                "detail": t.detail,
                "operation_id": t.operation_id,
                "created_at": t.created_at.isoformat(),
            }
            for t in timeline
        ],
        "write_operations": [
            {
                "id": w.id,
                "operation_type": w.operation_type,
                "idempotency_key": w.idempotency_key,
                "status": w.status,
                "attempts": w.attempts,
                "last_error": w.last_error,
                "created_at": w.created_at.isoformat(),
            }
            for w in writes
        ],
    }


@router.post("/sync", dependencies=[Depends(require_dashboard_auth)])
def sync_ndrs(max_pages: int = Query(1, ge=1, le=20), db: Session = Depends(get_db)):
    tms = TMSClient()
    try:
        return sync_ndrs_from_tms(db, tms, max_pages=max_pages, per_page=50)
    except TMSError as exc:
        raise HTTPException(status_code=exc.status_code or 502, detail=str(exc))


@router.post("/webhooks/tms")
def receive_tms_webhook(payload: dict, db: Session = Depends(get_db)):
    data = payload.get("data") or payload
    if "awb" not in data or "ndr_id" not in data:
        raise HTTPException(status_code=400, detail="Invalid webhook payload")
    ev, is_new = upsert_ndr_event(db, data)
    db.commit()
    return {"status": "ok", "awb": ev.awb, "created": is_new}
