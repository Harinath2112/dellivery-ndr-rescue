# Discovery Document: Dellivery NDR Rescue Pilot

**Prepared by:** Forward Deployed Engineer  
**Stakeholders:** Ritu Malhotra (Head of Last-Mile Operations), Karan (TMS Engineering), Fatima (NDR Desk Lead)  
**Date:** December 27, 2026

---

## 1. Users & Personas

1. **End Customers (COD Shoppers across India)**  
   - Receive failed-delivery notifications on WhatsApp-style chat in **English, Hindi (Devanagari), Hinglish (Roman script), or Tamil**.  
   - Need a frictionless way to confirm a re-attempt slot, fix an incomplete address/pincode, switch COD to prepaid, or confirm cancellation/opt-out.
2. **NDR Desk Agents (40-person Ops Team in Gurugram, led by Fatima)**  
   - Monitor live AI conversations, handle escalated/abusive/uncertain cases, and use **Human Takeover** to pause AI and message customers directly.
3. **Operations & Finance Leadership (Ritu Malhotra)**  
   - Track rescue rate, RTO reduction, median time to resolve, and **AI cost per rescued shipment** (target: under INR 10 per rescued shipment).

---

## 2. Current Workflow & Pain Points

- **Current state:** ~18% of COD shipments fail on the first attempt. The 40-person NDR desk manually calls customers from spreadsheets, reaching only ~35%—often after the courier has already marked the shipment for Return-to-Origin (RTO).
- **Business impact:** Each RTO costs brands **INR 150–200** in two-way freight; pilot brands are experiencing a **31% RTO rate** and threatening churn.
- **Technical constraints:**
  - Legacy TMS API is rate-limited to **30 requests/minute/key**, returns intermittent **HTTP 500s**, and webhooks drop events (requiring paginated polling as the primary ingestion path).
  - Retrying a write without an `Idempotency-Key` causes duplicate courier run entries and penalties.
  - Legal mandates: **no customer phone numbers or addresses in third-party AI logs**, strict **STOP opt-out** enforcement, and **no promises of refunds, discounts, or free delivery**.

---

## 3. Success Metrics (4-Week Pilot Targets)

| Metric | Baseline | 4-Week Target |
| :--- | :--- | :--- |
| Pilot Brand RTO Rate | 31% | **< 24%** |
| Re-attempt Delivery Success | ~35% contact | **> 70%** |
| Median Time to Resolve | > 4 hours (manual) | **< 2 hours** (contact within 30 min) |
| AI Cost per Rescued Shipment | N/A | **< INR 10** |
| Opt-out & Policy Compliance | Manual | **100%** (zero post-STOP messages, zero discount promises) |

---

## 4. Scope & Non-Scope

### In Scope
- Paginated TMS NDR polling (`GET /v1/ndr`) + webhook ingestion with deduplication.
- Multilingual AI chat agent (English, Hindi, Hinglish, Tamil) handling all 5 NDR reason codes (`CUSTOMER_NOT_REACHABLE`, `ADDRESS_ISSUE`, `FUTURE_DELIVERY_REQUESTED`, `CUSTOMER_REFUSED`, `COD_NOT_READY`).
- Real-time validation (IST date rules: today to +3 days, no Sundays; `morning|afternoon|evening` slots; TMS pincode serviceability check).
- Idempotent TMS write-back with lost-response recovery and per-shipment locking.
- Operations Dashboard with live cases, shipment timelines, human takeover, and real-DB analytics.
- WhatsApp-style customer web chat and automated evaluation hooks (`/api/eval/...`).

### Out of Scope (Non-Scope)
- Direct WhatsApp Business API / Meta BSP provisioning (simulated via realistic WhatsApp-style web chat).
- Automated payment gateway settlement webhooks (TMS generates the prepaid payment link).
- Courier mobile app modifications (courier app reads updated TMS state).
- Modifying the 2,000-event or 300-conversation reference datasets.

---

## 5. Key Risks & Mitigations

1. **TMS 5xx / Lost Write Responses:** Mitigated via persistent `WriteOperation` records, deterministic `Idempotency-Key` headers, exponential backoff + jitter, and read-after-write verification via `GET /v1/shipments/{awb}`.
2. **Rate Limit Exhaustion (30 req/min):** Mitigated via a centralized token-bucket rate limiter, prioritizing live write-backs over background polling.
3. **PII Leakage to LLM:** Mitigated by masking phone numbers and street addresses before calling Gemini and stripping PII from application logs.
4. **Prompt Injection / Unauthorized Promises:** Mitigated by separating system instructions from user turns, strict Pydantic schema validation, and deterministic policy guards.

---

## 6. Five-Day Implementation Plan

- **Day 1:** Discovery, architecture, TMS sandbox verification, PostgreSQL/SQLite schema, and rate-limited TMS client.
- **Day 2:** Gemini multilingual orchestrator, PII masker, reason-specific workflows, and date/pincode validation.
- **Day 3:** Idempotent TMS write-back service, shipment locking, timeline service, opt-out, and reminder worker.
- **Day 4:** Operations Dashboard (Overview, Live Cases, Case Detail, Human Takeover, Analytics) + WhatsApp-style Customer Chat.
- **Day 5:** 300-conversation evaluation harness, comprehensive pytest suite, deployment configuration, and final documentation.
