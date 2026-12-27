from datetime import datetime, timedelta, timezone

from app.models import Message, NdrEvent
from app.services.conversation_engine import handle_customer_turn, start_conversation_for_ndr
from app.services.reminder_worker import send_due_reminders
from app.services.tms_client import TMSClient


def test_human_takeover_enforced_by_backend(client, db_session):
    ndr = NdrEvent(
        ndr_id="NDR_HT", awb="AWB_HT", brand="Plum", reason_code="CUSTOMER_NOT_REACHABLE",
        customer_name="Amit", customer_phone="9811111111", address_json={"city": "Delhi", "pincode": "110001"},
    )
    db_session.add(ndr)
    db_session.commit()

    conv, _ = start_conversation_for_ndr(db_session, ndr)
    res = client.post(f"/api/conversations/{conv.id}/takeover", json={"agent_name": "Fatima", "pause_ai": True})
    assert res.status_code == 200

    # Customer sends message while AI is paused -> AI must NOT reply
    replies = handle_customer_turn(db_session, conv, "Hello?", TMSClient(api_key="test"))
    assert replies == []

    # Human sends manual reply
    res_msg = client.post(f"/api/conversations/{conv.id}/human-message", json={"text": "Hi Amit, Fatima here!", "agent_name": "Fatima"})
    assert res_msg.status_code == 200
    assert res_msg.json()["sender"] == "human_agent"


def test_single_reminder_only(db_session):
    ndr = NdrEvent(
        ndr_id="NDR_REM", awb="AWB_REM", brand="Wakefit", reason_code="CUSTOMER_NOT_REACHABLE",
        customer_name="Neha", customer_phone="9822222222", address_json={"city": "Mumbai", "pincode": "400001"},
    )
    db_session.add(ndr)
    db_session.commit()

    conv, _ = start_conversation_for_ndr(db_session, ndr)
    conv.last_agent_at = datetime.now(timezone.utc) - timedelta(hours=1)
    db_session.commit()

    assert send_due_reminders(db_session, delay_seconds=1800) == 1
    # Calling again must NOT send a second reminder
    conv.last_agent_at = datetime.now(timezone.utc) - timedelta(hours=1)
    db_session.commit()
    assert send_due_reminders(db_session, delay_seconds=1800) == 0
