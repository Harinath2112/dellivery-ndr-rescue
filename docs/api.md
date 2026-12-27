# API Reference

## 1. Automated Evaluation Hooks (`ENABLE_EVAL_ENDPOINTS=true`)

### `POST /api/eval/conversations`
Starts an NDR conversation by fetching the shipment's NDR from the TMS using the supplied `tms_api_key`.

**Request:**
```json
{
  "awb": "DLVE704100000",
  "tms_api_key": "tms_..."
}
```
**Response:**
```json
{
  "conversation_id": "conv_...",
  "messages": [
    { "text": "Hi Kavya, your Wakefit order..." }
  ]
}
```

### `POST /api/eval/conversations/{id}/messages`
Processes a customer turn, validates dates/slots/pincodes, executes idempotent TMS write-back, waits for completion, and returns the agent reply.

**Request:**
```json
{
  "text": "Tomorrow morning please"
}
```
**Response:**
```json
{
  "messages": [
    { "text": "Your re-attempt has been scheduled..." }
  ]
}
```

---

## 2. Operations Dashboard & NDR Endpoints (Bearer Auth Required)

Authenticate via `POST /api/auth/login` (`{"username", "password"}`) to obtain a Bearer token, then pass `Authorization: Bearer <token>` on all dashboard, NDR, and human-takeover routes.

| Method | Path | Description |
| :--- | :--- | :--- |
| `POST` | `/api/auth/login` | Sign in to Operations Dashboard and receive Bearer token |
| `GET` | `/api/auth/me` | Verify current authenticated operator |
| `GET` | `/api/dashboard/overview` | Overview KPIs (rescued, RTO, median resolve time, AI cost/rescued) |
| `GET` | `/api/dashboard/analytics` | Breakdown by language, NDR reason, contact/resolution/RTO rates |
| `GET` | `/api/ndr` | Paginated & filterable live NDR cases (PII masked) |
| `GET` | `/api/ndr/{awb}` | Full case detail, messages, write operations, and shipment timeline |
| `POST` | `/api/ndr/sync` | Poll TMS `GET /v1/ndr` and ingest new events |
| `POST` | `/api/ndr/webhooks/tms` | Receive `ndr.created` webhook events |

---

## 3. Human Takeover & Customer Chat

| Method | Path | Description |
| :--- | :--- | :--- |
| `POST` | `/api/conversations/start/{awb}` | Initiate AI conversation for an AWB |
| `POST` | `/api/conversations/{id}/takeover` | Pause AI and assign human operator |
| `POST` | `/api/conversations/{id}/resume-ai` | Resume AI control |
| `POST` | `/api/conversations/{id}/human-message` | Send manual message from NDR desk |
| `POST` | `/api/conversations/{id}/resolve` | Mark case resolved |
| `POST` | `/api/conversations/{id}/escalate` | Escalate case |
| `GET` | `/api/chat/{awb}` | Load WhatsApp-style customer chat state |
| `POST` | `/api/chat/{awb}/messages` | Send customer message to backend AI agent |
