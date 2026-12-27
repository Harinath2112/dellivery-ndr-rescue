from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal
from app.models import Conversation, Message, NdrEvent
from app.services.ndr_ingestion import sync_ndrs_from_tms
from app.services.opt_out import is_opted_out
from app.services.timeline import record_timeline
from app.services.tms_client import TMSClient

logger = logging.getLogger(__name__)

REMINDER_TEXTS = {
    "en": "Gentle reminder: Please reply so we can help complete your {brand} delivery ({awb}).",
    "hi": "अनुस्मारक: कृपया उत्तर दें ताकि हम आपका {brand} ऑर्डर ({awb}) डिलीवर कर सकें।",
    "hinglish": "Gentle reminder: Please reply karein taaki hum aapka {brand} order ({awb}) deliver kar sakein.",
    "ta": "நினைவூட்டல்: உங்கள் {brand} ஆர்டரை ({awb}) டெலிவரி செய்ய தயவுசெய்து பதிலளிக்கவும்.",
}


def send_due_reminders(db: Session, *, delay_seconds: int = 1800) -> int:
    """Send at most ONE reminder to unresponsive conversations, then hand to ops if still silent."""
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=delay_seconds)
    candidates = (
        db.query(Conversation)
        .filter(
            Conversation.status == "awaiting_customer",
            Conversation.reminder_sent.is_(False),
            Conversation.human_takeover.is_(False),
            Conversation.ai_paused.is_(False),
            Conversation.last_customer_at.is_(None),
            Conversation.last_agent_at <= cutoff,
        )
        .all()
    )

    sent = 0
    for conv in candidates:
        ndr = db.query(NdrEvent).filter(NdrEvent.awb == conv.awb).first()
        if not ndr or is_opted_out(db, phone=ndr.customer_phone, awb=ndr.awb):
            continue
        tpl = REMINDER_TEXTS.get(conv.language, REMINDER_TEXTS["en"])
        text = tpl.format(brand=ndr.brand, awb=ndr.awb)
        db.add(Message(conversation_id=conv.id, sender="ai", text=text, language=conv.language))
        conv.reminder_sent = True
        conv.last_agent_at = datetime.now(timezone.utc)
        record_timeline(db, awb=conv.awb, conversation_id=conv.id, event_type="CUSTOMER_CONTACTED", detail="Single reminder sent")
        sent += 1

    if sent:
        db.commit()
    return sent


async def background_worker_loop() -> None:
    settings = get_settings()
    if not settings.enable_background_worker:
        return

    logger.info("Background worker started (poll=%ss)", settings.worker_poll_interval_seconds)
    while True:
        try:
            db = SessionLocal()
            try:
                if settings.tms_api_key:
                    tms = TMSClient()
                    sync_ndrs_from_tms(db, tms, max_pages=1, per_page=50)
                send_due_reminders(db, delay_seconds=settings.reminder_delay_seconds)
            finally:
                db.close()
        except Exception as exc:
            logger.warning("Background worker iteration error: %s", exc)
        await asyncio.sleep(settings.worker_poll_interval_seconds)
