from app.models import NdrEvent, WriteOperation
from app.services.tms_client import TMSClient, TMSResponseLostError
from app.services.writeback import execute_write_operation


class LostResponseThenVerifiedTMS(TMSClient):
    def __init__(self):
        super().__init__(api_key="test")
        self.write_calls = 0

    def schedule_reattempt(self, awb, *, date, slot, note="", idempotency_key, api_key_override=None):
        self.write_calls += 1
        raise TMSResponseLostError("Response lost on wire")

    def get_shipment(self, awb, *, api_key_override=None):
        return {
            "awb": awb,
            "status": "REATTEMPT_SCHEDULED",
            "next_attempt": {"date": "2026-12-28", "slot": "morning"},
        }


def test_lost_write_response_recovers_via_get_shipment(db_session):
    ndr = NdrEvent(
        ndr_id="NDR100", awb="AWB100", brand="boAt", reason_code="CUSTOMER_NOT_REACHABLE",
        customer_name="Test", customer_phone="9876543210", address_json={"city": "Pune", "pincode": "411001"},
    )
    db_session.add(ndr)
    db_session.commit()

    tms = LostResponseThenVerifiedTMS()
    op = execute_write_operation(
        db_session, tms, awb="AWB100", operation_type="reattempt",
        payload={"date": "2026-12-28", "slot": "morning", "note": "test"},
    )
    assert op.status == "succeeded"
    assert ndr.tms_status == "REATTEMPT_SCHEDULED"

    # Duplicate reschedule prevention: calling again should return existing succeeded op without calling TMS
    op2 = execute_write_operation(
        db_session, tms, awb="AWB100", operation_type="reattempt",
        payload={"date": "2026-12-29", "slot": "evening", "note": "dup"},
    )
    assert op2.id == op.id
    assert tms.write_calls == 1
