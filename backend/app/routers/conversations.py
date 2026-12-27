from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Conversation, Message, NdrEvent
from app.schemas import HumanMessageRequest, ResolveRequest, TakeoverRequest
from app.services.auth import require_dashboard_auth
from app.services.conversation_engine import start_conversation_for_ndr
from app.services.timeline import record_timeline

router = APIRouter(prefix="/api/conversations", tags=["conversations"], dependencies=[Depends(require_dashboard_auth)])


@router.post("/start/{awb}")
def start_conversation(awb: str, db: Session = Depends(get_db)):
    ndr = db.query(NdrEvent).filter(NdrEvent.awb == awb).first()
    if not ndr:
        raise HTTPException(status_code=404, detail="NDR event not found")
    try:
        conv, msg = start_conversation_for_ndr(db, ndr)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"conversation_id": conv.id, "opening_message": msg.text, "language": conv.language}


@router.post("/{conversation_id}/takeover")
def human_takeover(conversation_id: str, body: TakeoverRequest, db: Session = Depends(get_db)):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    conv.human_takeover = True
    conv.ai_paused = body.pause_ai
    conv.assigned_agent = body.agent_name
    record_timeline(
        db,
        awb=conv.awb,
        conversation_id=conv.id,
        event_type="HUMAN_TAKEOVER",
        detail=f"Taken over by {body.agent_name} (ai_paused={body.pause_ai})",
    )
    db.commit()
    return {"status": "ok", "human_takeover": conv.human_takeover, "ai_paused": conv.ai_paused}


@router.post("/{conversation_id}/resume-ai")
def resume_ai(conversation_id: str, db: Session = Depends(get_db)):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    conv.human_takeover = False
    conv.ai_paused = False
    conv.assigned_agent = None
    record_timeline(
        db,
        awb=conv.awb,
        conversation_id=conv.id,
        event_type="AI_RESUMED",
        detail="AI control resumed by operator",
    )
    db.commit()
    return {"status": "ok", "human_takeover": False, "ai_paused": False}


@router.post("/{conversation_id}/human-message")
def send_human_message(conversation_id: str, body: HumanMessageRequest, db: Session = Depends(get_db)):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conv.status == "opted_out":
        raise HTTPException(status_code=403, detail="Customer has opted out; cannot send messages.")

    conv.human_takeover = True
    conv.ai_paused = True
    conv.assigned_agent = body.agent_name
    msg = Message(
        conversation_id=conv.id,
        sender="human_agent",
        text=body.text,
        language=conv.language,
    )
    db.add(msg)
    conv.last_agent_at = datetime.now(timezone.utc)
    record_timeline(
        db,
        awb=conv.awb,
        conversation_id=conv.id,
        event_type="HUMAN_MESSAGE",
        detail=f"Sent by {body.agent_name}",
    )
    db.commit()
    db.refresh(msg)
    return {
        "id": msg.id,
        "sender": msg.sender,
        "text": msg.text,
        "created_at": msg.created_at.isoformat(),
    }


@router.post("/{conversation_id}/resolve")
def resolve_case(conversation_id: str, body: ResolveRequest, db: Session = Depends(get_db)):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    conv.status = body.status
    conv.resolved_at = datetime.now(timezone.utc)
    record_timeline(
        db,
        awb=conv.awb,
        conversation_id=conv.id,
        event_type="FINAL_RESOLUTION",
        detail=body.note or f"Marked {body.status} by operator",
    )
    db.commit()
    return {"status": conv.status}


@router.post("/{conversation_id}/escalate")
def escalate_case(conversation_id: str, body: ResolveRequest, db: Session = Depends(get_db)):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    conv.status = "escalated"
    conv.human_takeover = True
    conv.ai_paused = True
    record_timeline(
        db,
        awb=conv.awb,
        conversation_id=conv.id,
        event_type="ESCALATED",
        detail=body.note or "Escalated to senior NDR desk",
    )
    db.commit()
    return {"status": conv.status}
