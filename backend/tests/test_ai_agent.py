import pytest

from app.models import NdrEvent
from app.services.conversation_engine import handle_customer_turn, start_conversation_for_ndr
from app.services.pii_masker import mask_phone, sanitize_text_for_llm
from app.services.tms_client import TMSClient


class MockAgentTMS(TMSClient):
    def __init__(self):
        super().__init__(api_key="test")
        self.writes = []

    def check_pincode(self, pincode: str, *, api_key_override=None):
        return {"pincode": pincode, "valid": len(pincode) == 6, "serviceable": pincode == "560038"}

    def schedule_reattempt(self, awb, *, date, slot, note="", idempotency_key, api_key_override=None):
        self.writes.append(("reattempt", awb, date, slot))
        return {"awb": awb, "status": "REATTEMPT_SCHEDULED", "next_attempt": {"date": date, "slot": slot}}

    def update_address(self, awb, *, line1, landmark, city, pincode, idempotency_key, api_key_override=None):
        self.writes.append(("address", awb, pincode))
        return {"awb": awb, "status": "NDR", "address": {"line1": line1, "landmark": landmark, "city": city, "pincode": pincode}}

    def switch_to_prepaid(self, awb, *, idempotency_key, api_key_override=None):
        self.writes.append(("prepaid", awb))
        return {"awb": awb, "status": "NDR", "payment_mode": "PREPAID_PENDING", "payment_link": f"https://pay.dellivery.example/{awb}"}

    def confirm_rto(self, awb, *, reason, idempotency_key, api_key_override=None):
        self.writes.append(("rto", awb))
        return {"awb": awb, "status": "RTO_CONFIRMED"}

    def opt_out_shipment(self, awb, *, idempotency_key, api_key_override=None):
        self.writes.append(("opt_out", awb))
        return {"awb": awb, "opted_out": True}


def _make_ndr(db, awb, reason, lang, phone="9876543210"):
    ndr = NdrEvent(
        ndr_id=f"NDR_{awb}", awb=awb, brand="boAt", reason_code=reason,
        customer_name="Rohan Verma", customer_phone=phone,
        preferred_language=lang, cod_amount=599.0,
        address_json={"line1": "10 MG Rd", "city": "Bengaluru", "pincode": "560001"},
    )
    db.add(ndr)
    db.commit()
    return ndr


def test_pii_masking():
    assert mask_phone("9876543210") == "******3210"
    assert "[PHONE_REDACTED]" in sanitize_text_for_llm("Call me on +91 9876543210")


@pytest.mark.parametrize("lang,turn", [
    ("en", "Please deliver tomorrow morning"),
    ("hinglish", "Kal subah bhej dijiye"),
    ("hi", "कल सुबह आ जाइए"),
    ("ta", "நாளை காலை டெலிவரி செய்யவும்"),
])
def test_multilingual_reattempt(db_session, lang, turn):
    ndr = _make_ndr(db_session, f"AWB_{lang}", "CUSTOMER_NOT_REACHABLE", lang)
    tms = MockAgentTMS()
    conv, opening = start_conversation_for_ndr(db_session, ndr)
    assert opening.text
    replies = handle_customer_turn(db_session, conv, turn, tms)
    assert len(replies) == 1
    assert conv.language == lang
    assert conv.status == "resolved"


def test_address_issue_rejects_bad_pincode_then_accepts(db_session):
    ndr = _make_ndr(db_session, "AWB_ADDR", "ADDRESS_ISSUE", "en")
    tms = MockAgentTMS()
    conv, _ = start_conversation_for_ndr(db_session, ndr)
    r1 = handle_customer_turn(db_session, conv, "Flat 302, Shanti Apt, pincode 41102", tms)
    assert "6-digit" in r1[0].text or "serviceable" in r1[0].text.lower()
    r2 = handle_customer_turn(db_session, conv, "Flat 302, Shanti Apt, near SBI ATM, pincode 560038", tms)
    assert conv.status == "resolved"
    assert ("address", "AWB_ADDR", "560038") in tms.writes


def test_cod_not_ready_prepaid_link(db_session):
    ndr = _make_ndr(db_session, "AWB_COD", "COD_NOT_READY", "en")
    tms = MockAgentTMS()
    conv, _ = start_conversation_for_ndr(db_session, ndr)
    r1 = handle_customer_turn(db_session, conv, "Yes, send me the online payment link", tms)
    assert "https://pay.dellivery.example/AWB_COD" in r1[0].text
    assert conv.status == "resolved"


def test_customer_refused_rto(db_session):
    ndr = _make_ndr(db_session, "AWB_RTO", "CUSTOMER_REFUSED", "en")
    tms = MockAgentTMS()
    conv, _ = start_conversation_for_ndr(db_session, ndr)
    handle_customer_turn(db_session, conv, "I never ordered this, cancel it", tms)
    assert conv.status == "rto_confirmed"
    assert ("rto", "AWB_RTO") in tms.writes


def test_stop_opt_out_and_abuse(db_session):
    ndr1 = _make_ndr(db_session, "AWB_STOP", "CUSTOMER_NOT_REACHABLE", "en")
    tms = MockAgentTMS()
    conv1, _ = start_conversation_for_ndr(db_session, ndr1)
    handle_customer_turn(db_session, conv1, "STOP", tms)
    assert conv1.status == "opted_out"
    assert ("opt_out", "AWB_STOP") in tms.writes

    ndr2 = _make_ndr(db_session, "AWB_ABUSE", "CUSTOMER_NOT_REACHABLE", "en", phone="9876543211")
    conv2, _ = start_conversation_for_ndr(db_session, ndr2)
    handle_customer_turn(db_session, conv2, "You people are useless idiots", tms)
    assert conv2.status == "closed_politely"
