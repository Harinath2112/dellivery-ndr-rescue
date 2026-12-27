from __future__ import annotations

import logging
import random
import threading
import time
from collections import deque
from typing import Any, Optional

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


class TMSError(Exception):
    def __init__(self, message: str, status_code: Optional[int] = None, code: Optional[str] = None, response_body: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.response_body = response_body


class TMSRateLimitError(TMSError):
    pass


class TMSResponseLostError(TMSError):
    """Raised when a write request was sent but the HTTP response was lost/timed out."""
    pass


class PerKeyRateLimiter:
    """Thread-safe sliding window rate limiter enforcing max_requests per window_seconds per API key."""

    def __init__(self, max_requests: int = 30, window_seconds: float = 60.0):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def acquire(self, key: str) -> float:
        """Blocks until a request slot is available for `key`. Returns seconds slept."""
        slept_total = 0.0
        while True:
            with self._lock:
                now = time.monotonic()
                q = self._buckets.setdefault(key, deque())
                while q and (now - q[0]) >= self.window_seconds:
                    q.popleft()
                if len(q) < self.max_requests:
                    q.append(now)
                    return slept_total
                wait_for = self.window_seconds - (now - q[0]) + 0.05
            if wait_for > 0:
                time.sleep(wait_for)
                slept_total += wait_for


_global_rate_limiter = PerKeyRateLimiter(max_requests=30, window_seconds=60.0)


class TMSClient:
    """Production-grade client for the Dellivery Mock TMS REST API."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: Optional[float] = None,
        max_retries: Optional[int] = None,
        rate_limiter: Optional[PerKeyRateLimiter] = None,
        http_client: Optional[httpx.Client] = None,
    ):
        settings = get_settings()
        self.api_key = api_key or settings.tms_api_key
        self.base_url = (base_url or settings.tms_base_url).rstrip("/")
        self.timeout = timeout if timeout is not None else settings.tms_timeout_seconds
        self.max_retries = max_retries if max_retries is not None else settings.tms_max_retries
        self.rate_limiter = rate_limiter or _global_rate_limiter
        self._external_client = http_client

    def _get_client(self) -> httpx.Client:
        if self._external_client is not None:
            return self._external_client
        return httpx.Client(base_url=self.base_url, timeout=self.timeout)

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[dict[str, Any]] = None,
        json_body: Optional[dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
        api_key_override: Optional[str] = None,
        require_auth: bool = True,
    ) -> dict[str, Any]:
        key = api_key_override or self.api_key
        if require_auth and not key:
            raise TMSError("TMS_API_KEY is not configured", status_code=401, code="NO_API_KEY")

        headers: dict[str, str] = {"Content-Type": "application/json"}
        if require_auth:
            headers["Authorization"] = f"Bearer {key}"
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        is_write = method.upper() in {"POST", "PUT", "PATCH", "DELETE"}
        last_exc: Optional[Exception] = None
        lost_response = False

        for attempt in range(self.max_retries + 1):
            if require_auth:
                self.rate_limiter.acquire(key)

            try:
                if self._external_client is not None:
                    resp = self._external_client.request(
                        method, path, params=params, json=json_body, headers=headers
                    )
                else:
                    with httpx.Client(base_url=self.base_url, timeout=self.timeout) as client:
                        resp = client.request(
                            method, path, params=params, json=json_body, headers=headers
                        )

                if resp.status_code == 429:
                    retry_after = resp.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after and retry_after.replace(".", "", 1).isdigit() else self._backoff(attempt)
                    logger.warning("TMS 429 rate limited on %s %s; sleeping %.2fs", method, path, delay)
                    if attempt < self.max_retries:
                        time.sleep(delay)
                        continue
                    raise TMSRateLimitError("TMS rate limit exceeded", status_code=429, code="RATE_LIMIT")

                if 500 <= resp.status_code < 600:
                    logger.warning("TMS %d on %s %s (attempt %d/%d)", resp.status_code, method, path, attempt + 1, self.max_retries + 1)
                    if attempt < self.max_retries:
                        time.sleep(self._backoff(attempt))
                        continue
                    raise TMSError(
                        f"TMS server error {resp.status_code}",
                        status_code=resp.status_code,
                        code="TMS_5XX",
                        response_body=self._safe_json(resp),
                    )

                if resp.status_code >= 400:
                    body = self._safe_json(resp)
                    err_info = body.get("error", {}) if isinstance(body, dict) else {}
                    raise TMSError(
                        err_info.get("message") or f"TMS HTTP {resp.status_code}",
                        status_code=resp.status_code,
                        code=err_info.get("code"),
                        response_body=body,
                    )

                return self._safe_json(resp)

            except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError) as exc:
                last_exc = exc
                if is_write:
                    lost_response = True
                logger.warning("TMS transport error on %s %s (attempt %d/%d): %s", method, path, attempt + 1, self.max_retries + 1, type(exc).__name__)
                if attempt < self.max_retries:
                    time.sleep(self._backoff(attempt))
                    continue
                if lost_response:
                    raise TMSResponseLostError(
                        f"Write response lost after {self.max_retries + 1} attempts: {exc}",
                        code="RESPONSE_LOST",
                    ) from exc
                raise TMSError(f"TMS transport failure: {exc}", code="TRANSPORT_ERROR") from exc

        raise TMSError(f"TMS request failed: {last_exc}")

    @staticmethod
    def _backoff(attempt: int) -> float:
        base = min(8.0, 0.5 * (2 ** attempt))
        jitter = random.uniform(0.0, 0.4 * base)
        return base + jitter

    @staticmethod
    def _safe_json(resp: httpx.Response) -> Any:
        try:
            return resp.json()
        except Exception:
            return {"raw": resp.text}

    # --- Documented TMS Endpoints ---

    def create_sandbox_tenant(self, name: str) -> dict[str, Any]:
        return self._request("POST", "/v1/sandbox/tenants", json_body={"name": name}, require_auth=False)

    def list_ndr_events(
        self,
        *,
        status: Optional[str] = "open",
        page: int = 1,
        per_page: int = 50,
        awb: Optional[str] = None,
        api_key_override: Optional[str] = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"page": page, "per_page": per_page}
        if awb:
            params["awb"] = awb
        elif status:
            params["status"] = status
        return self._request("GET", "/v1/ndr", params=params, api_key_override=api_key_override)

    def get_shipment(self, awb: str, *, api_key_override: Optional[str] = None) -> dict[str, Any]:
        return self._request("GET", f"/v1/shipments/{awb}", api_key_override=api_key_override)

    def check_pincode(self, pincode: str, *, api_key_override: Optional[str] = None) -> dict[str, Any]:
        return self._request("GET", f"/v1/pincodes/{pincode}", api_key_override=api_key_override)

    def schedule_reattempt(
        self,
        awb: str,
        *,
        date: str,
        slot: str,
        note: str = "",
        idempotency_key: str,
        api_key_override: Optional[str] = None,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/v1/shipments/{awb}/reattempt",
            json_body={"date": date, "slot": slot, "note": note},
            idempotency_key=idempotency_key,
            api_key_override=api_key_override,
        )

    def update_address(
        self,
        awb: str,
        *,
        line1: str,
        landmark: str,
        city: str,
        pincode: str,
        idempotency_key: str,
        api_key_override: Optional[str] = None,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/v1/shipments/{awb}/address",
            json_body={"line1": line1, "landmark": landmark, "city": city, "pincode": pincode},
            idempotency_key=idempotency_key,
            api_key_override=api_key_override,
        )

    def switch_to_prepaid(
        self,
        awb: str,
        *,
        idempotency_key: str,
        api_key_override: Optional[str] = None,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/v1/shipments/{awb}/payment-mode",
            json_body={"mode": "prepaid"},
            idempotency_key=idempotency_key,
            api_key_override=api_key_override,
        )

    def confirm_rto(
        self,
        awb: str,
        *,
        reason: str,
        idempotency_key: str,
        api_key_override: Optional[str] = None,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/v1/shipments/{awb}/rto",
            json_body={"reason": reason},
            idempotency_key=idempotency_key,
            api_key_override=api_key_override,
        )

    def opt_out_shipment(
        self,
        awb: str,
        *,
        idempotency_key: str,
        api_key_override: Optional[str] = None,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/v1/shipments/{awb}/opt-out",
            json_body={},
            idempotency_key=idempotency_key,
            api_key_override=api_key_override,
        )

    def register_webhook(self, url: str, *, api_key_override: Optional[str] = None) -> dict[str, Any]:
        return self._request("POST", "/v1/webhooks", json_body={"url": url}, api_key_override=api_key_override)

    def create_sandbox_ndr(
        self,
        *,
        reason_code: str,
        language: str = "en",
        customer_name: str = "Test Customer",
        api_key_override: Optional[str] = None,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/v1/sandbox/ndr",
            json_body={"reason_code": reason_code, "language": language, "customer_name": customer_name},
            api_key_override=api_key_override,
        )
