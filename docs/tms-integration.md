# TMS Integration Design

## 1. Documented Endpoints Used

Base URL: `https://d2fx6o52qv8n2b.cloudfront.net`  
Auth: `Authorization: Bearer <TMS_API_KEY>`

- `POST /v1/sandbox/tenants` — Create sandbox tenant & API key
- `GET /v1/ndr?status=open&page=1&per_page=50` (or `?awb=`) — Paginated NDR feed
- `GET /v1/shipments/{awb}` — Shipment status, next attempt, payment link, timeline
- `GET /v1/pincodes/{pincode}` — Serviceability check before address update
- `POST /v1/shipments/{awb}/reattempt` — Schedule re-attempt (`date`, `slot`, `note`)
- `POST /v1/shipments/{awb}/address` — Update address (`line1`, `landmark`, `city`, `pincode`)
- `POST /v1/shipments/{awb}/payment-mode` — Switch COD to `{"mode": "prepaid"}`
- `POST /v1/shipments/{awb}/rto` — Confirm RTO (`reason`)
- `POST /v1/shipments/{awb}/opt-out` — Record permanent opt-out (`{}`)

## 2. Reliability & Rate Limiting

- **30 RPM Rate Limiter (`PerKeyRateLimiter`):** Thread-safe sliding window per API key. Blocks cleanly before exceeding 30 requests/minute.
- **Retries with Exponential Backoff + Jitter:** Handles HTTP `5xx`, `429` (honoring `Retry-After`), and transport timeouts up to `tms_max_retries` (default 4).
- **Idempotency & Lost-Response Recovery:**
  - Every write generates a deterministic `Idempotency-Key` (`sha256(awb + op + canonical_payload)`) persisted in `write_operations` **before** calling TMS.
  - Retries always reuse the **same** `Idempotency-Key`.
  - If a write raises `TMSResponseLostError` (e.g. `ReadTimeout` after the server processed the request), `execute_write_operation` queries `GET /v1/shipments/{awb}` and verifies whether the expected state change landed on TMS.
- **Per-Shipment Locking:** `threading.Lock` per `awb` prevents concurrent double-booking of re-attempts.
