from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models import NdrEvent
from app.services.timeline import record_timeline
from app.services.tms_client import TMSClient

logger = logging.getLogger(__name__)


def _parse_dt(val: Optional[str]) -> Optional[datetime]:
    if not val:
        return None
    try:
        return datetime.fromisoformat(val.replace("Z", "+00:00"))
    except Exception:
        return None


def upsert_ndr_event(db: Session, item: dict[str, Any]) -> tuple[NdrEvent, bool]:
    """Insert or update an NDR event. Returns (event, created_new)."""
    awb = item["awb"]
    ndr_id = item["ndr_id"]
    existing = db.query(NdrEvent).filter((NdrEvent.awb == awb) | (NdrEvent.ndr_id == ndr_id)).first()
    if existing:
        existing.attempt_no = item.get("attempt_no", existing.attempt_no)
        existing.courier_remark = item.get("courier_remark", existing.courier_remark)
        existing.payment_mode = item.get("payment_mode", existing.payment_mode)
        if item.get("status"):
            existing.tms_status = item["status"]
        db.flush()
        return existing, False

    cust = item.get("customer") or {}
    ev = NdrEvent(
        ndr_id=ndr_id,
        awb=awb,
        brand=item.get("brand", "Unknown"),
        reason_code=item["reason_code"],
        courier_remark=item.get("courier_remark", ""),
        attempt_no=item.get("attempt_no", 1),
        attempted_at=_parse_dt(item.get("attempted_at")),
        payment_mode=item.get("payment_mode", "COD"),
        cod_amount=float(item.get("cod_amount") or 0),
        customer_name=cust.get("name", "Customer"),
        customer_phone=cust.get("phone", ""),
        preferred_language=cust.get("preferred_language"),
        address_json=item.get("address") or {},
        items_json=item.get("items") or [],
        tms_status=item.get("status", "NDR"),
    )
    db.add(ev)
    db.flush()
    record_timeline(db, awb=awb, event_type="NDR_RECEIVED", detail=f"{ev.reason_code} (Attempt #{ev.attempt_no})")
    return ev, True


def sync_ndrs_from_tms(
    db: Session,
    tms: TMSClient,
    *,
    max_pages: int = 2,
    per_page: int = 50,
    api_key_override: Optional[str] = None,
) -> dict[str, int]:
    """Poll paginated NDR feed from TMS with duplicate prevention."""
    page = 1
    fetched = 0
    created = 0
    while page <= max_pages:
        resp = tms.list_ndr_events(
            status="open",
            page=page,
            per_page=per_page,
            api_key_override=api_key_override,
        )
        items = resp.get("data") or []
        fetched += len(items)
        for item in items:
            _, is_new = upsert_ndr_event(db, item)
            if is_new:
                created += 1
        next_page = resp.get("next_page")
        if not next_page:
            break
        page = next_page

    db.commit()
    return {"fetched": fetched, "created": created, "pages_polled": page}


def fetch_single_ndr_by_awb(
    db: Session,
    tms: TMSClient,
    awb: str,
    *,
    api_key_override: Optional[str] = None,
) -> NdrEvent:
    existing = db.query(NdrEvent).filter(NdrEvent.awb == awb).first()
    if existing:
        return existing
    resp = tms.list_ndr_events(awb=awb, api_key_override=api_key_override)
    items = resp.get("data") or []
    if not items:
        raise ValueError(f"NDR not found in TMS for AWB {awb}")
    ev, _ = upsert_ndr_event(db, items[0])
    db.commit()
    return ev
