from __future__ import annotations

import statistics
from collections import defaultdict
from typing import Any

from sqlalchemy.orm import Session

from app.models import Conversation, NdrEvent


def compute_overview_metrics(db: Session) -> dict[str, Any]:
    total_ndrs = db.query(NdrEvent).count()
    convs = db.query(Conversation).all()

    contacted = len(convs)
    in_progress = sum(1 for c in convs if c.status in {"active", "awaiting_customer", "escalated"})
    resolved_statuses = {"resolved", "rto_confirmed", "opted_out", "closed_politely"}
    successfully_resolved = sum(1 for c in convs if c.status in resolved_statuses)
    rescued = sum(1 for c in convs if c.status == "resolved")
    rto_confirmed = sum(1 for c in convs if c.status == "rto_confirmed")

    rescue_pct = round((rescued / contacted) * 100, 1) if contacted else 0.0

    durations_min = []
    for c in convs:
        if c.resolved_at and c.created_at:
            delta = (c.resolved_at - c.created_at).total_seconds() / 60.0
            if delta >= 0:
                durations_min.append(round(delta, 1))

    median_resolve_min = round(statistics.median(durations_min), 1) if durations_min else 0.0
    avg_resolve_min = round(statistics.mean(durations_min), 1) if durations_min else 0.0

    # Estimated RTO cost avoided: INR 175 avg two-way freight per rescued shipment
    estimated_rto_cost_avoided_inr = round(rescued * 175.0, 2)
    total_ai_cost_inr = round(sum(c.estimated_cost_inr or 0.0 for c in convs), 4)
    ai_cost_per_rescued_inr = round(total_ai_cost_inr / rescued, 4) if rescued else 0.0

    return {
        "total_ndr_events": total_ndrs,
        "customers_contacted": contacted,
        "conversations_in_progress": in_progress,
        "successfully_resolved": successfully_resolved,
        "rescued_shipments": rescued,
        "rto_confirmed": rto_confirmed,
        "rescue_percentage": rescue_pct,
        "median_time_to_resolve_minutes": median_resolve_min,
        "avg_time_to_resolve_minutes": avg_resolve_min,
        "estimated_rto_cost_avoided_inr": estimated_rto_cost_avoided_inr,
        "total_ai_cost_inr": total_ai_cost_inr,
        "ai_cost_per_rescued_shipment_inr": ai_cost_per_rescued_inr,
    }


def compute_detailed_analytics(db: Session) -> dict[str, Any]:
    overview = compute_overview_metrics(db)
    ndrs = {n.awb: n for n in db.query(NdrEvent).all()}
    convs = db.query(Conversation).all()

    total_ndrs = overview["total_ndr_events"]
    contacted = overview["customers_contacted"]
    contact_rate = round((contacted / total_ndrs) * 100, 1) if total_ndrs else 0.0
    resolution_rate = round((overview["successfully_resolved"] / contacted) * 100, 1) if contacted else 0.0
    rto_rate = round((overview["rto_confirmed"] / contacted) * 100, 1) if contacted else 0.0

    by_lang: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "rescued": 0, "rto": 0})
    by_reason: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "rescued": 0, "rto": 0})

    for c in convs:
        lang = c.language or "en"
        by_lang[lang]["total"] += 1
        if c.status == "resolved":
            by_lang[lang]["rescued"] += 1
        elif c.status == "rto_confirmed":
            by_lang[lang]["rto"] += 1

        ndr = ndrs.get(c.awb)
        reason = ndr.reason_code if ndr else "UNKNOWN"
        by_reason[reason]["total"] += 1
        if c.status == "resolved":
            by_reason[reason]["rescued"] += 1
        elif c.status == "rto_confirmed":
            by_reason[reason]["rto"] += 1

    return {
        **overview,
        "contact_rate": contact_rate,
        "resolution_rate": resolution_rate,
        "rto_rate": rto_rate,
        "performance_by_language": [
            {
                "language": k,
                "total": v["total"],
                "rescued": v["rescued"],
                "rto": v["rto"],
                "rescue_rate": round((v["rescued"] / v["total"]) * 100, 1) if v["total"] else 0.0,
            }
            for k, v in by_lang.items()
        ],
        "performance_by_reason": [
            {
                "reason_code": k,
                "total": v["total"],
                "rescued": v["rescued"],
                "rto": v["rto"],
                "rescue_rate": round((v["rescued"] / v["total"]) * 100, 1) if v["total"] else 0.0,
            }
            for k, v in by_reason.items()
        ],
    }
