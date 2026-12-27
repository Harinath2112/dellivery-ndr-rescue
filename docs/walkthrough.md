# Project Walkthrough: Dellivery NDR Rescue

## 1. Business Problem
Roughly **18% of Dellivery's COD shipments** fail on the first delivery attempt (NDR). Previously, a 40-person NDR desk in Gurugram called customers manually from spreadsheets, reaching only **35%**—often after the courier had already marked the shipment for Return-to-Origin (RTO). Each RTO costs brands **INR 150–200** in two-way freight and drives pilot-brand churn (31% baseline RTO rate).

**Pilot Goals:**
- Contact every NDR customer within 30 minutes via WhatsApp-style chat in **English, Hindi, Hinglish, or Tamil**.
- Resolve actionable issues (re-attempt slot, address/pincode fix, COD-to-prepaid conversion) and write them back to the TMS.
- Cut pilot RTO rate from **31% to < 24%**, achieve **> 70%** re-attempt success, keep median resolution **< 2 hours**, and keep AI cost **< INR 10 per rescued shipment**.

---

## 2. Architecture
The system separates **FastAPI routers**, **domain services**, **external integrations (TMS & Gemini)**, and the **React + TypeScript + Tailwind UI**:
- **Ingestion (`ndr_ingestion.py`):** Polls `GET /v1/ndr` (paginated, 50/page) and accepts `ndr.created` webhooks with `ndr_id`/`awb` deduplication.
- **AI Orchestrator (`ai_orchestrator.py`):** Uses Google Gemini (`gemini-3.5-flash-lite`) structured JSON output (`ExtractedOutcome`) with PII masking and a deterministic offline fallback.
- **Validation (`validation.py`):** Enforces IST date windows (today to +3 days, no Sundays), allowed slots (`morning`, `afternoon`, `evening`), and live TMS pincode serviceability (`GET /v1/pincodes/{pincode}`).
- **Write-Back (`writeback.py`):** Uses per-shipment locking, persistent `WriteOperation` records, deterministic `Idempotency-Key` headers, and read-after-write verification.
- **Operations Dashboard & Chat (`frontend/src/`):** Protected by HMAC-signed Bearer token login (`POST /api/auth/login`), offering Overview KPIs, filterable Live NDR Cases, Case Detail Drawer with full shipment timeline, Human Takeover controls, Analytics, and a WhatsApp-style Customer Chat interface.

---

## 3. Multilingual AI Agent
- Detects and responds in **English (`en`)**, **Hindi Devanagari (`hi`)**, **Roman-script Hinglish (`hinglish`)**, and **Tamil (`ta`)**, preserving language context across short confirmations and `STOP` turns.
- Handles all 5 NDR reason codes (`CUSTOMER_NOT_REACHABLE`, `ADDRESS_ISSUE`, `FUTURE_DELIVERY_REQUESTED`, `CUSTOMER_REFUSED`, `COD_NOT_READY`) plus edge cases: abusive customers (`close_politely`), off-topic questions (`redirect`), discount/refund requests (`no_promise`), and `STOP` (`opt_out`).

---

## 4. TMS Integration & Idempotency
- **Rate Limiting:** `PerKeyRateLimiter` enforces **30 requests/minute/key**.
- **Resilience:** Exponential backoff with jitter retries HTTP `5xx`, `429` (honoring `Retry-After`), and transport timeouts.
- **Idempotency & Lost-Response Recovery:** Every write persists a deterministic `Idempotency-Key` in `write_operations` *before* calling TMS and always reuses that same key on retry. If a write's HTTP response is lost (`TMSResponseLostError`), `execute_write_operation` queries `GET /v1/shipments/{awb}` to verify whether the TMS already processed it—preventing duplicate courier run entries.

---

## 5. Safety & Privacy
- **PII Masking (`pii_masker.py`):** Strips phone numbers, emails, full names, and street addresses before sending context to Gemini or rendering dashboard lists.
- **Prompt Injection Defense:** System instructions are isolated from customer turns, and all extracted outcomes pass strict Pydantic + deterministic validation before any TMS write.
- **Permanent Opt-Out (`opt_out.py`):** `STOP` in any supported language immediately records permanent opt-out, writes to `POST /v1/shipments/{awb}/opt-out`, and blocks all future AI/reminder messages.

---

## 6. Measurable Business Impact
- **Offline 300-Conversation Benchmark (`eval_report_deterministic.json`):** `100.0%` outcome accuracy (`300/300`), `100.0%` language match, `100.0%` pincode rejection accuracy, `100.0%` opt-out compliance, and `183` shipments rescued (`INR 32,025` estimated two-way freight avoided at `INR 175/RTO`).
- **Automated Pilot Operations:** Replaces manual spreadsheet calling with sub-minute automated resolution, full per-shipment audit timelines, and seamless human takeover for escalated cases.
