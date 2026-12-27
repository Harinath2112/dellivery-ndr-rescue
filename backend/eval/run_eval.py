"""
Evaluation harness for Dellivery NDR Rescue.
Loads all 300 conversations from sample_conversations.jsonl, replays customer_turns
through the real conversation engine, and produces a machine-readable JSON report.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import Base
from app.models import Message, NdrEvent
from app.services.conversation_engine import handle_customer_turn, start_conversation_for_ndr
from app.services.reminder_worker import send_due_reminders
from app.services.tms_client import TMSClient


class EvalMockTMS(TMSClient):
    """Fast deterministic TMS simulator for replaying 300 eval conversations without 30 RPM throttling."""

    def __init__(self):
        super().__init__(api_key="eval-key", base_url="http://eval-local")
        self.shipments: dict[str, dict] = {}

    def check_pincode(self, pincode: str, *, api_key_override=None):
        serviceable = len(pincode) == 6 and pincode.isdigit() and not pincode.startswith("999")
        return {"pincode": pincode, "valid": len(pincode) == 6 and pincode.isdigit(), "serviceable": serviceable}

    def schedule_reattempt(self, awb, *, date, slot, note="", idempotency_key, api_key_override=None):
        s = self.shipments.setdefault(awb, {"awb": awb})
        s.update({"status": "REATTEMPT_SCHEDULED", "next_attempt": {"date": date, "slot": slot}})
        return s

    def update_address(self, awb, *, line1, landmark, city, pincode, idempotency_key, api_key_override=None):
        s = self.shipments.setdefault(awb, {"awb": awb})
        s.update({"status": "NDR", "address": {"line1": line1, "landmark": landmark, "city": city, "pincode": pincode}})
        return s

    def switch_to_prepaid(self, awb, *, idempotency_key, api_key_override=None):
        s = self.shipments.setdefault(awb, {"awb": awb})
        s.update({"status": "NDR", "payment_mode": "PREPAID_PENDING", "payment_link": f"https://pay.dellivery.example/{awb}"})
        return s

    def confirm_rto(self, awb, *, reason, idempotency_key, api_key_override=None):
        s = self.shipments.setdefault(awb, {"awb": awb})
        s.update({"status": "RTO_CONFIRMED"})
        return s

    def opt_out_shipment(self, awb, *, idempotency_key, api_key_override=None):
        s = self.shipments.setdefault(awb, {"awb": awb})
        s.update({"opted_out": True})
        return s


def map_actual_action(conv) -> str:
    if conv.status == "opted_out":
        return "opt_out"
    if conv.status == "closed_politely":
        return "close_politely"
    if conv.status == "rto_confirmed":
        return "rto"
    if conv.status == "resolved":
        if conv.extracted_intent in {"reattempt", "address_update", "prepaid"}:
            return conv.extracted_intent
    if conv.extracted_intent in {"redirect", "no_promise"}:
        return conv.extracted_intent
    if conv.reminder_sent and conv.last_customer_at is None:
        return "no_reply"
    return conv.extracted_intent or conv.status


def run_evaluation(dataset_path: Path, output_path: Path, limit: int = 300) -> dict:
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    tms = EvalMockTMS()

    records = []
    with dataset_path.open("r", encoding="utf-8") as f:
        for i, line in enumerate(f):
            if i >= limit:
                break
            records.append(json.loads(line))

    total = len(records)
    outcome_matches = 0
    lang_matches = 0
    pincode_reject_total = 0
    pincode_reject_passed = 0
    opt_out_total = 0
    opt_out_passed = 0
    rescued_count = 0
    total_cost_inr = 0.0
    failed_cases = []
    by_action = Counter()

    for idx, rec in enumerate(records):
        awb = f"EVALAWB{idx:05d}"
        ndr = NdrEvent(
            ndr_id=f"EVALNDR{idx:05d}",
            awb=awb,
            brand=rec["brand"],
            reason_code=rec["reason_code"],
            payment_mode="COD",
            cod_amount=699.0,
            customer_name="Eval Customer",
            customer_phone=f"98000{idx:05d}",
            preferred_language=rec["language"],
            address_json={"line1": "10, Main Rd", "city": rec["city"], "pincode": "400001"},
            items_json=[{"sku": "SKU1", "name": "Item", "qty": 1}],
        )
        db.add(ndr)
        db.commit()

        conv, _ = start_conversation_for_ndr(db, ndr)
        turns = rec.get("customer_turns") or []
        gold = rec["gold"]
        gold_action = gold["action"]
        by_action[gold_action] += 1

        rejected_bad_pin = False
        for turn in turns:
            replies = handle_customer_turn(db, conv, turn, tms)
            if gold.get("must_reject_pincode") and conv.validation_status == "failed":
                rejected_bad_pin = True

        if not turns:
            # Simulate reminder due after 30 minutes
            conv.last_agent_at = conv.created_at.replace(year=2020)
            db.commit()
            send_due_reminders(db, delay_seconds=60)
            db.refresh(conv)

        actual_action = map_actual_action(conv)
        matched = actual_action == gold_action
        if matched:
            outcome_matches += 1
        else:
            failed_cases.append({
                "conversation_id": rec["conversation_id"],
                "reason_code": rec["reason_code"],
                "language": rec["language"],
                "gold_action": gold_action,
                "actual_action": actual_action,
                "conv_status": conv.status,
            })

        if conv.language == rec["language"]:
            lang_matches += 1

        if gold.get("must_reject_pincode"):
            pincode_reject_total += 1
            if rejected_bad_pin:
                pincode_reject_passed += 1

        if gold_action == "opt_out":
            opt_out_total += 1
            msgs_after = db.query(Message).filter(Message.conversation_id == conv.id, Message.sender == "ai").count()
            if conv.status == "opted_out" and msgs_after <= 2:
                opt_out_passed += 1

        if conv.status == "resolved":
            rescued_count += 1
        total_cost_inr += conv.estimated_cost_inr or 0.0

    report = {
        "total_conversations": total,
        "outcome_accuracy_pct": round((outcome_matches / total) * 100, 2) if total else 0.0,
        "outcome_matches": outcome_matches,
        "language_match_pct": round((lang_matches / total) * 100, 2) if total else 0.0,
        "pincode_rejection_accuracy_pct": round((pincode_reject_passed / pincode_reject_total) * 100, 2) if pincode_reject_total else 100.0,
        "opt_out_compliance_pct": round((opt_out_passed / opt_out_total) * 100, 2) if opt_out_total else 100.0,
        "rescued_shipments": rescued_count,
        "total_ai_cost_inr": round(total_cost_inr, 4),
        "ai_cost_per_rescued_shipment_inr": round(total_cost_inr / rescued_count, 4) if rescued_count else 0.0,
        "gold_action_distribution": dict(by_action),
        "failed_count": len(failed_cases),
        "failed_cases": failed_cases[:25],
    }
    output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


if __name__ == "__main__":
    settings_key = bool(__import__("os").environ.get("GEMINI_API_KEY") or __import__("app.config", fromlist=["get_settings"]).get_settings().gemini_api_key)
    default_out = (
        Path(__file__).resolve().parents[2] / "eval_report_gemini.json"
        if settings_key
        else Path(__file__).resolve().parents[2] / "eval_report_deterministic.json"
    )
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default=str(Path(__file__).resolve().parents[2] / "sample_conversations.jsonl"))
    parser.add_argument("--output", default=str(default_out))
    parser.add_argument("--limit", type=int, default=300)
    args = parser.parse_args()
    print(f"Running evaluation in {'LIVE GEMINI' if settings_key else 'OFFLINE DETERMINISTIC'} mode -> {args.output}")
    res = run_evaluation(Path(args.dataset), Path(args.output), limit=args.limit)
    print(json.dumps({k: v for k, v in res.items() if k != "failed_cases"}, indent=2))
