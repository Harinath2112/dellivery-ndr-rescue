from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Conversation, NdrEvent
from app.schemas import CustomerChatRequest
from app.services.conversation_engine import handle_customer_turn, start_conversation_for_ndr
from app.services.pii_masker import mask_address, mask_name
from app.services.tms_client import TMSClient

router = APIRouter(prefix="/api/chat", tags=["customer-chat"])


@router.get("/{awb}")
def get_customer_chat(awb: str, db: Session = Depends(get_db)):
    ndr = db.query(NdrEvent).filter(NdrEvent.awb == awb).first()
    if not ndr:
        raise HTTPException(status_code=404, detail="Shipment not found")
    conv = db.query(Conversation).filter(Conversation.awb == awb).first()
    if not conv:
        try:
            conv, _ = start_conversation_for_ndr(db, ndr)
        except ValueError as exc:
            raise HTTPException(status_code=403, detail=str(exc))

    return {
        "conversation_id": conv.id,
        "shipment": {
            "awb": ndr.awb,
            "brand": ndr.brand,
            "reason_code": ndr.reason_code,
            "tms_status": ndr.tms_status,
            "payment_mode": ndr.payment_mode,
            "cod_amount": ndr.cod_amount,
            "payment_link": ndr.payment_link,
            "next_attempt": ndr.next_attempt_json,
            "customer_name": mask_name(ndr.customer_name),
            "address_masked": mask_address(ndr.address_json),
        },
        "status": conv.status,
        "language": conv.language,
        "human_takeover": conv.human_takeover,
        "ai_paused": conv.ai_paused,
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


@router.post("/{awb}/messages")
def post_customer_chat_message(awb: str, body: CustomerChatRequest, db: Session = Depends(get_db)):
    conv = db.query(Conversation).filter(Conversation.awb == awb).first()
    if not conv:
        ndr = db.query(NdrEvent).filter(NdrEvent.awb == awb).first()
        if not ndr:
            raise HTTPException(status_code=404, detail="Shipment not found")
        conv, _ = start_conversation_for_ndr(db, ndr)

    tms = TMSClient()
    replies = handle_customer_turn(db, conv, body.text, tms)
    db.refresh(conv)
    return {
        "status": conv.status,
        "language": conv.language,
        "human_takeover": conv.human_takeover,
        "replies": [
            {
                "id": m.id,
                "sender": m.sender,
                "text": m.text,
                "language": m.language,
                "created_at": m.created_at.isoformat(),
            }
            for m in replies
        ],
    }
