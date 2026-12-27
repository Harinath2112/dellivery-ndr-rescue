from typing import Optional
from sqlalchemy.orm import Session
from app.models import TimelineEvent


def record_timeline(
    db: Session,
    *,
    awb: str,
    event_type: str,
    detail: str = "",
    conversation_id: Optional[str] = None,
    operation_id: Optional[str] = None,
) -> TimelineEvent:
    ev = TimelineEvent(
        awb=awb,
        conversation_id=conversation_id,
        event_type=event_type,
        detail=detail,
        operation_id=operation_id,
    )
    db.add(ev)
    db.flush()
    return ev
