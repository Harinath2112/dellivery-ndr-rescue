import httpx
import pytest

from app.services.tms_client import PerKeyRateLimiter, TMSClient, TMSResponseLostError


def test_tms_retries_500_and_succeeds(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda _: None)
    calls = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        if calls["count"] < 3:
            return httpx.Response(500, json={"error": {"code": "INTERNAL", "message": "flaky"}})
        return httpx.Response(200, json={"pincode": "560038", "valid": True, "serviceable": True})

    transport = httpx.MockTransport(handler)
    client = TMSClient(
        api_key="test-key",
        rate_limiter=PerKeyRateLimiter(max_requests=100, window_seconds=1.0),
        http_client=httpx.Client(base_url="http://mock", transport=transport),
        max_retries=3,
    )
    res = client.check_pincode("560038")
    assert res["serviceable"] is True
    assert calls["count"] == 3


def test_tms_write_reuses_same_idempotency_key_on_retry(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda _: None)
    seen_keys = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_keys.append(request.headers.get("Idempotency-Key"))
        if len(seen_keys) == 1:
            return httpx.Response(500, json={"error": {"code": "ERR"}})
        return httpx.Response(200, json={"awb": "AWB1", "status": "REATTEMPT_SCHEDULED"})

    client = TMSClient(
        api_key="test-key",
        rate_limiter=PerKeyRateLimiter(max_requests=100, window_seconds=1.0),
        http_client=httpx.Client(base_url="http://mock", transport=httpx.MockTransport(handler)),
        max_retries=2,
    )
    res = client.schedule_reattempt("AWB1", date="2026-12-28", slot="morning", idempotency_key="fixed-idem-1")
    assert res["status"] == "REATTEMPT_SCHEDULED"
    assert seen_keys == ["fixed-idem-1", "fixed-idem-1"]


def test_tms_lost_write_response_raises_response_lost(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda _: None)

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out after server processed")

    client = TMSClient(
        api_key="test-key",
        rate_limiter=PerKeyRateLimiter(max_requests=100, window_seconds=1.0),
        http_client=httpx.Client(base_url="http://mock", transport=httpx.MockTransport(handler)),
        max_retries=1,
    )
    with pytest.raises(TMSResponseLostError):
        client.schedule_reattempt("AWB1", date="2026-12-28", slot="morning", idempotency_key="fixed-idem-2")


def test_tms_pagination_sync(db_session):
    from app.services.ndr_ingestion import sync_ndrs_from_tms

    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params.get("page", 1))
        if page == 1:
            return httpx.Response(200, json={
                "data": [{
                    "ndr_id": "NDR1", "awb": "AWB1", "brand": "boAt",
                    "reason_code": "CUSTOMER_NOT_REACHABLE",
                    "customer": {"name": "A", "phone": "9999999999"},
                    "address": {"line1": "1", "city": "Delhi", "pincode": "110001"},
                }],
                "page": 1, "per_page": 1, "total": 2, "next_page": 2,
            })
        return httpx.Response(200, json={
            "data": [{
                "ndr_id": "NDR2", "awb": "AWB2", "brand": "Plum",
                "reason_code": "ADDRESS_ISSUE",
                "customer": {"name": "B", "phone": "9888888888"},
                "address": {"line1": "2", "city": "Pune", "pincode": "411001"},
            }],
            "page": 2, "per_page": 1, "total": 2, "next_page": None,
        })

    client = TMSClient(
        api_key="test-key",
        rate_limiter=PerKeyRateLimiter(max_requests=100, window_seconds=1.0),
        http_client=httpx.Client(base_url="http://mock", transport=httpx.MockTransport(handler)),
    )
    res = sync_ndrs_from_tms(db_session, client, max_pages=5, per_page=1)
    assert res["fetched"] == 2
    assert res["created"] == 2
    # Second sync deduplicates
    res2 = sync_ndrs_from_tms(db_session, client, max_pages=5, per_page=1)
    assert res2["created"] == 0


def test_rate_limiter_enforces_limit():
    limiter = PerKeyRateLimiter(max_requests=2, window_seconds=0.2)
    assert limiter.acquire("k1") == 0.0
    assert limiter.acquire("k1") == 0.0
    slept = limiter.acquire("k1")
    assert slept > 0.1
