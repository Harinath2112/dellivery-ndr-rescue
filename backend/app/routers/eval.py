from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import Conversation
from app.schemas import EvalMessageItem, EvalStartRequest, EvalStartResponse, EvalTurnRequest, EvalTurnResponse
from app.services.conversation_engine import handle_customer_turn, start_conversation_for_ndr
from app.services.ndr_ingestion import fetch_single_ndr_by_awb
from app.services.tms_client import TMSClient, TMSError

router = APIRouter(prefix="/api/eval", tags=["evaluation"])

# Stores the per-conversation tms_api_key provided at eval start
_eval_tms_keys: dict[str, str] = {}


def _require_eval_enabled():
    if not get_settings().enable_eval_endpoints:
        raise HTTPException(status_code=404, detail="Evaluation endpoints are disabled")


@router.post("/conversations", response_model=EvalStartResponse)
def eval_start_conversation(body: EvalStartRequest, db: Session = Depends(get_db)):
    _require_eval_enabled()
    tms = TMSClient(api_key=body.tms_api_key)
    try:
        ndr = fetch_single_ndr_by_awb(db, tms, body.awb, api_key_override=body.tms_api_key)
    except (TMSError, ValueError) as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    try:
        conv, opening_msg = start_conversation_for_ndr(db, ndr)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    _eval_tms_keys[conv.id] = body.tms_api_key
    return EvalStartResponse(
        conversation_id=conv.id,
        messages=[EvalMessageItem(text=opening_msg.text)],
    )


@router.post("/conversations/{conversation_id}/messages", response_model=EvalTurnResponse)
def eval_customer_message(conversation_id: str, body: EvalTurnRequest, db: Session = Depends(get_db)):
    _require_eval_enabled()
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    api_key = _eval_tms_keys.get(conversation_id) or get_settings().tms_api_key
    tms = TMSClient(api_key=api_key)
    replies = handle_customer_turn(db, conv, body.text, tms, api_key_override=api_key)
    return EvalTurnResponse(messages=[EvalMessageItem(text=m.text) for m in replies])
