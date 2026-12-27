# System Architecture: Dellivery NDR Rescue

## 1. High-Level Overview

The platform is built as a modular full-stack application with strict separation between **API routes**, **domain services**, **external integrations (TMS & Gemini)**, and **UI components**.

```
┌───────────────────────────┐       ┌──────────────────────────────────────────┐
│  React + TS + Tailwind    │       │           FastAPI Backend                │
│  - Operations Dashboard   │◄─────►│  Routers: ndr, conversations, chat,      │
│  - WhatsApp Web Chat      │ HTTP  │           dashboard, eval                │
└───────────────────────────┘       └────────────────────┬─────────────────────┘
                                                         │
        ┌────────────────────────┬───────────────────────┼───────────────────────┐
        ▼                        ▼                       ▼                       ▼
┌───────────────┐      ┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│ NDR Ingestion │      │ AI Orchestrator │     │ Write-Back Svc  │     │ Reminder Worker │
│ - Poll /ndr   │      │ - PII Masking   │     │ - Shipment Lock │     │ - 1-reminder    │
│ - Webhook     │      │ - Gemini JSON   │     │ - Idempotency   │     │ - Poll loop     │
└───────┬───────┘      └────────┬────────┘     └────────┬────────┘     └────────┬────────┘
        │                       │                       │                       │
        └───────────────────────┴───────────┬───────────┴───────────────────────┘
                                            ▼
                         ┌─────────────────────────────────────┐
                         │         TMS Client Service          │
                         │ - 30 RPM Rate Limiter               │
                         │ - Exp Backoff + Jitter (5xx / 429)  │
                         │ - Lost-Response Recovery            │
                         └──────────────────┬──────────────────┘
                                            ▼
                         ┌─────────────────────────────────────┐
                         │   Dellivery Mock TMS REST API       │
                         │   (d2fx6o52qv8n2b.cloudfront.net)   │
                         └─────────────────────────────────────┘
```

## 2. Core Modules (`backend/app/services/`)

1. **TMS Integration Service (`tms_client.py`):** Thread-safe 30 req/min rate limiter, timeout enforcement, exponential backoff + jitter for 429/5xx, `Idempotency-Key` injection, and read-after-write verification.
2. **NDR Event Ingestion Service (`ndr_ingestion.py`):** Paginated polling (`GET /v1/ndr?status=open&page=N&per_page=50`) and webhook ingestion with `ndr_id` / `awb` deduplication.
3. **PII Masking & Safety (`pii_masker.py`):** Masks phone numbers and street addresses before sending context to Gemini or writing logs.
4. **AI Conversation Orchestrator (`ai_orchestrator.py`):** Uses Google Gemini structured JSON output to detect language (`en`, `hi`, `hinglish`, `ta`), classify intent, extract slot/date/address/payment/opt-out/abuse, and generate natural responses while enforcing no-promise and prompt-injection rules.
5. **Validation Service (`validation.py`):** Validates IST re-attempt dates (today to +3 days, excluding Sunday), slots (`morning`, `afternoon`, `evening`), 6-digit pincode format, and live TMS pincode serviceability (`GET /v1/pincodes/{pincode}`).
6. **TMS Write-Back Service (`writeback.py`):** Acquires per-shipment lock, persists `WriteOperation` with a deterministic `Idempotency-Key` before calling TMS, and recovers safely if an HTTP response is lost.
7. **Customer Opt-Out Service (`opt_out.py`):** Persists permanent opt-out state per customer/phone and AWB, calls `POST /v1/shipments/{awb}/opt-out`, and blocks all future outbound messages.
8. **Timeline Service (`timeline.py`):** Records every lifecycle event (`NDR_RECEIVED`, `CONVERSATION_STARTED`, `CUSTOMER_CONTACTED`, `CUSTOMER_RESPONSE`, `INTENT_EXTRACTED`, `VALIDATION_RESULT`, `HUMAN_TAKEOVER`, `TMS_WRITE_ATTEMPT`, `TMS_WRITE_CONFIRMED`, `FINAL_RESOLUTION`).
9. **Background Worker (`reminder_worker.py`):** Periodically polls TMS for new NDRs and sends at most **one** reminder to unresponsive customers before handing over to Ops.
10. **Analytics Service (`analytics.py`):** Computes real-time KPIs, median resolution time, rescue rate, RTO cost avoided, and AI cost per rescued shipment from database records.

## 3. Database Schema (`backend/app/models.py`)

- `ndr_events`: Deduplicated NDR records (`ndr_id`, `awb`, `brand`, `reason_code`, `attempt_no`, `attempted_at`, `payment_mode`, `cod_amount`, `customer_name`, `customer_phone`, `preferred_language`, `address_json`, `items_json`).
- `conversations`: Per-shipment conversation state (`id`, `awb`, `ndr_id`, `status`, `language`, `human_takeover`, `assigned_agent`, `ai_paused`, `reminder_sent`, `extracted_intent`, `structured_outcome_json`, `validation_status`, `tms_write_status`, `token_input`, `token_output`, `estimated_cost_inr`, `resolved_at`).
- `messages`: Full chat history (`id`, `conversation_id`, `sender` [`ai`|`customer`|`human_agent`|`system`], `text`, `created_at`).
- `write_operations`: Persistent idempotency ledger (`id`, `awb`, `operation_type`, `idempotency_key`, `payload_json`, `status` [`pending`|`in_flight`|`succeeded`|`failed`], `response_json`, `attempts`, `last_error`).
- `opt_outs`: Permanent opt-out registry (`id`, `phone`, `awb`, `opted_out_at`, `tms_confirmed`).
- `timeline_events`: Per-shipment audit trail (`id`, `awb`, `conversation_id`, `event_type`, `detail`, `operation_id`, `created_at`).
