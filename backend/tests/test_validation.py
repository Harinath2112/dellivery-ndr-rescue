from datetime import datetime, timedelta, timezone

from app.services.tms_client import TMSClient
from app.services.validation import IST, resolve_reattempt_date, validate_pincode_serviceability, validate_slot


class MockPinTMS(TMSClient):
    def __init__(self):
        super().__init__(api_key="test")

    def check_pincode(self, pincode: str, *, api_key_override=None):
        return {"pincode": pincode, "valid": True, "serviceable": pincode == "560038"}


def test_reattempt_date_rules():
    # 2026-12-27 is a Sunday!
    sunday_ist = datetime(2026, 12, 27, 10, 0, tzinfo=IST)
    res_sun = resolve_reattempt_date(day_offset=0, today_ist=sunday_ist)
    assert res_sun.valid is False
    assert "Sunday" in res_sun.error

    res_mon = resolve_reattempt_date(day_offset=1, today_ist=sunday_ist)
    assert res_mon.valid is True
    assert res_mon.normalized_value == "2026-12-28"

    res_far = resolve_reattempt_date(day_offset=4, today_ist=sunday_ist)
    assert res_far.valid is False


def test_slot_validation():
    assert validate_slot("Morning").valid is True
    assert validate_slot("midnight").valid is False


def test_pincode_validation():
    tms = MockPinTMS()
    assert validate_pincode_serviceability("560038", tms).valid is True
    assert validate_pincode_serviceability("999999", tms).valid is False
    assert validate_pincode_serviceability("41102", tms).valid is False
