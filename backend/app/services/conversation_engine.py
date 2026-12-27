from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models import Conversation, Message, NdrEvent
from app.services.ai_orchestrator import get_opening_message, process_customer_message
from app.services.opt_out import is_opted_out, record_opt_out
from app.services.timeline import record_timeline
from app.services.tms_client import TMSClient, TMSError
from app.services.validation import resolve_reattempt_date, validate_pincode_serviceability, validate_slot
from app.services.writeback import execute_write_operation

logger = logging.getLogger(__name__)


def start_conversation_for_ndr(
    db: Session,
    ndr: NdrEvent,
    *,
    force_new: bool = False,
) -> tuple[Conversation, Message]:
    """Start or resume a conversation for an NDR event, enforcing opt-out."""
    existing = db.query(Conversation).filter(Conversation.awb == ndr.awb).first()
    if existing and not force_new:
        first_msg = (
            db.query(Message)
            .filter(Message.conversation_id == existing.id)
            .order_by(Message.created_at.asc())
            .first()
        )
        if first_msg:
            return existing, first_msg

    if is_opted_out(db, phone=ndr.customer_phone, awb=ndr.awb):
        raise ValueError(f"Customer for AWB {ndr.awb} has opted out and cannot be messaged.")

    opening_text, lang = get_opening_message(ndr)
    conv_id = f"conv_{uuid.uuid4().hex[:16]}"
    now = datetime.now(timezone.utc)
    conv = Conversation(
        id=conv_id,
        awb=ndr.awb,
        ndr_id=ndr.ndr_id,
        status="awaiting_customer",
        language=lang,
        last_agent_at=now,
    )
    db.add(conv)
    db.flush()

    msg = Message(conversation_id=conv_id, sender="ai", text=opening_text, language=lang)
    db.add(msg)
    record_timeline(db, awb=ndr.awb, conversation_id=conv_id, event_type="CONVERSATION_STARTED", detail=f"Language: {lang}")
    record_timeline(db, awb=ndr.awb, conversation_id=conv_id, event_type="CUSTOMER_CONTACTED", detail="Opening message sent")
    db.commit()
    db.refresh(conv)
    db.refresh(msg)
    return conv, msg


def handle_customer_turn(
    db: Session,
    conv: Conversation,
    customer_text: str,
    tms: TMSClient,
    *,
    api_key_override: Optional[str] = None,
) -> list[Message]:
    """
    Process a customer message end-to-end:
    - Respect opt-out and human takeover / AI pause
    - Extract structured intent via Gemini
    - Validate dates, slots, and pincodes
    - Execute idempotent TMS write-back and verify before confirming
    """
    ndr = db.query(NdrEvent).filter(NdrEvent.awb == conv.awb).first()
    if not ndr:
        raise ValueError(f"NDR event not found for AWB {conv.awb}")

    now = datetime.now(timezone.utc)
    cust_msg = Message(conversation_id=conv.id, sender="customer", text=customer_text, language=conv.language)
    db.add(cust_msg)
    conv.last_customer_at = now
    record_timeline(db, awb=conv.awb, conversation_id=conv.id, event_type="CUSTOMER_RESPONSE", detail=f"Length: {len(customer_text)} chars")
    db.flush()

    # Enforce backend human takeover / AI pause
    if conv.human_takeover or conv.ai_paused:
        db.commit()
        return []

    # Enforce permanent opt-out (idempotent: never send another message once opted out)
    if conv.status == "opted_out" or is_opted_out(db, phone=ndr.customer_phone, awb=ndr.awb):
        db.commit()
        return []

    # If already in a terminal resolved state, acknowledge politely without overwriting extracted_intent
    if conv.status in {"resolved", "rto_confirmed", "closed_politely"}:
        from app.services.ai_orchestrator import STOP_PATTERNS
        if not STOP_PATTERNS.search(customer_text):
            ack = Message(
                conversation_id=conv.id,
                sender="ai",
                text="Thank you! Your request has already been confirmed and updated.",
                language=conv.language,
            )
            db.add(ack)
            conv.last_agent_at = now
            db.commit()
            db.refresh(ack)
            return [ack]

    history = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id, Message.id != cust_msg.id)
        .order_by(Message.created_at.asc())
        .all()
    )

    outcome, in_tok, out_tok, cost_inr = process_customer_message(ndr, conv, history, customer_text)
    conv.language = outcome.detected_language
    conv.extracted_intent = outcome.intent
    conv.structured_outcome_json = outcome.model_dump()
    conv.token_input += in_tok
    conv.token_output += out_tok
    conv.estimated_cost_inr += cost_inr

    record_timeline(
        db,
        awb=conv.awb,
        conversation_id=conv.id,
        event_type="INTENT_EXTRACTED",
        detail=f"intent={outcome.intent}, lang={outcome.detected_language}, confirmed={outcome.confirmed_by_customer}",
    )

    reply_text = outcome.reply_text

    # 1. Opt-out (STOP)
    if outcome.is_opt_out or outcome.intent == "opt_out":
        op = execute_write_operation(
            db,
            tms,
            awb=conv.awb,
            operation_type="opt_out",
            payload={},
            conversation_id=conv.id,
            api_key_override=api_key_override,
        )
        record_opt_out(db, phone=ndr.customer_phone, awb=conv.awb, tms_confirmed=(op.status == "succeeded"))
        conv.validation_status = "valid"
        conv.tms_write_status = "succeeded"
        conv.status = "opted_out"
        conv.resolved_at = now
        record_timeline(db, awb=conv.awb, conversation_id=conv.id, event_type="FINAL_RESOLUTION", detail="Customer opted out")

    # 2. Abusive message -> close politely, no TMS write-back
    elif outcome.is_abusive or outcome.intent == "close_politely":
        conv.validation_status = "valid"
        conv.tms_write_status = "not_required"
        conv.status = "closed_politely"
        conv.resolved_at = now
        record_timeline(db, awb=conv.awb, conversation_id=conv.id, event_type="FINAL_RESOLUTION", detail="Closed politely due to hostility")

    # 3. No discount / refund promise
    elif outcome.asks_for_discount_or_refund or outcome.intent == "no_promise":
        conv.validation_status = "valid"
        conv.status = "awaiting_customer"

    # 4. Off-topic redirect
    elif outcome.is_off_topic or outcome.intent == "redirect":
        conv.status = "awaiting_customer"

    # 5. Escalation
    elif outcome.needs_human_escalation or outcome.intent == "escalate":
        conv.status = "escalated"
        conv.human_takeover = True
        conv.ai_paused = True
        record_timeline(db, awb=conv.awb, conversation_id=conv.id, event_type="HUMAN_TAKEOVER", detail="Escalated to human agent")

    # 6. Reattempt (CUSTOMER_NOT_REACHABLE / FUTURE_DELIVERY_REQUESTED)
    elif outcome.intent == "reattempt" and (outcome.day_offset is not None or outcome.preferred_date) and outcome.slot:
        date_val = resolve_reattempt_date(day_offset=outcome.day_offset, preferred_date=outcome.preferred_date)
        slot_val = validate_slot(outcome.slot)
        if not date_val.valid or not slot_val.valid:
            conv.validation_status = "failed"
            err = date_val.error or slot_val.error
            record_timeline(db, awb=conv.awb, conversation_id=conv.id, event_type="VALIDATION_RESULT", detail=f"Failed: {err}")
            reply_text = err or reply_text
        else:
            conv.validation_status = "valid"
            record_timeline(
                db,
                awb=conv.awb,
                conversation_id=conv.id,
                event_type="VALIDATION_RESULT",
                detail=f"Valid reattempt: {date_val.normalized_value} {slot_val.normalized_value}",
            )
            if outcome.confirmed_by_customer:
                try:
                    execute_write_operation(
                        db,
                        tms,
                        awb=conv.awb,
                        operation_type="reattempt",
                        payload={
                            "date": date_val.normalized_value,
                            "slot": slot_val.normalized_value,
                            "note": f"Rescheduled via AI ({conv.language})",
                        },
                        conversation_id=conv.id,
                        api_key_override=api_key_override,
                    )
                    conv.tms_write_status = "succeeded"
                    conv.status = "resolved"
                    conv.resolved_at = now
                    record_timeline(
                        db,
                        awb=conv.awb,
                        conversation_id=conv.id,
                        event_type="FINAL_RESOLUTION",
                        detail=f"Reattempt scheduled for {date_val.normalized_value} ({slot_val.normalized_value})",
                    )
                except TMSError as exc:
                    conv.tms_write_status = "failed"
                    reply_text = "We are experiencing a temporary system delay while scheduling your delivery. Our team will confirm shortly."
                    logger.error("TMS reattempt write failed for %s: %s", conv.awb, exc)

    # 7. Address Update (ADDRESS_ISSUE)
    elif outcome.intent == "address_update" and outcome.pincode:
        pin_val = validate_pincode_serviceability(outcome.pincode, tms, api_key_override=api_key_override)
        if not pin_val.valid:
            conv.validation_status = "failed"
            record_timeline(db, awb=conv.awb, conversation_id=conv.id, event_type="VALIDATION_RESULT", detail=f"Pincode rejected: {outcome.pincode}")
            reply_text = pin_val.error or "Sorry, that pincode is not serviceable."
        else:
            conv.validation_status = "valid"
            record_timeline(db, awb=conv.awb, conversation_id=conv.id, event_type="VALIDATION_RESULT", detail=f"Pincode {pin_val.normalized_value} serviceable")
            line1 = outcome.address_line1 or (ndr.address_json or {}).get("line1") or ""
            landmark = outcome.landmark or "Near landmark"
            city = outcome.city or (ndr.address_json or {}).get("city") or ""
            if outcome.confirmed_by_customer and line1:
                try:
                    execute_write_operation(
                        db,
                        tms,
                        awb=conv.awb,
                        operation_type="address",
                        payload={
                            "line1": line1,
                            "landmark": landmark,
                            "city": city,
                            "pincode": pin_val.normalized_value,
                        },
                        conversation_id=conv.id,
                        api_key_override=api_key_override,
                    )
                    conv.tms_write_status = "succeeded"
                    conv.status = "resolved"
                    conv.resolved_at = now
                    record_timeline(
                        db,
                        awb=conv.awb,
                        conversation_id=conv.id,
                        event_type="FINAL_RESOLUTION",
                        detail=f"Address updated to {pin_val.normalized_value}",
                    )
                except TMSError as exc:
                    conv.tms_write_status = "failed"
                    reply_text = "We are experiencing a temporary system delay while updating your address. Our team will follow up shortly."
                    logger.error("TMS address write failed for %s: %s", conv.awb, exc)

    # 8. Prepaid switch (COD_NOT_READY)
    elif outcome.intent == "prepaid" and outcome.confirmed_by_customer:
        conv.validation_status = "valid"
        try:
            op = execute_write_operation(
                db,
                tms,
                awb=conv.awb,
                operation_type="payment_mode",
                payload={"mode": "prepaid"},
                conversation_id=conv.id,
                api_key_override=api_key_override,
            )
            pay_link = (op.response_json or {}).get("payment_link") or ndr.payment_link
            conv.tms_write_status = "succeeded"
            conv.status = "resolved"
            conv.resolved_at = now
            if pay_link and pay_link not in reply_text:
                reply_text = f"{reply_text} Payment link: {pay_link}"
            record_timeline(
                db,
                awb=conv.awb,
                conversation_id=conv.id,
                event_type="FINAL_RESOLUTION",
                detail=f"Prepaid payment link generated: {pay_link}",
            )
        except TMSError as exc:
            conv.tms_write_status = "failed"
            reply_text = "We could not generate the payment link right now due to a system delay. Our team will assist you shortly."
            logger.error("TMS prepaid write failed for %s: %s", conv.awb, exc)

    # 9. RTO confirmation (CUSTOMER_REFUSED)
    elif outcome.intent == "rto" and outcome.confirmed_by_customer:
        conv.validation_status = "valid"
        try:
            execute_write_operation(
                db,
                tms,
                awb=conv.awb,
                operation_type="rto",
                payload={"reason": "Customer confirmed refusal"},
                conversation_id=conv.id,
                api_key_override=api_key_override,
            )
            conv.tms_write_status = "succeeded"
            conv.status = "rto_confirmed"
            conv.resolved_at = now
            record_timeline(
                db,
                awb=conv.awb,
                conversation_id=conv.id,
                event_type="FINAL_RESOLUTION",
                detail="RTO confirmed",
            )
        except TMSError as exc:
            conv.tms_write_status = "failed"
            reply_text = "We are experiencing a temporary system delay while recording your cancellation. Our team will update this shortly."
            logger.error("TMS RTO write failed for %s: %s", conv.awb, exc)

    ai_msg = Message(
        conversation_id=conv.id,
        sender="ai",
        text=reply_text,
        language=conv.language,
    )
    db.add(ai_msg)
    conv.last_agent_at = now
    db.commit()
    db.refresh(ai_msg)
    return [ai_msg]
