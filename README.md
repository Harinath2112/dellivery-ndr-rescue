# Dellivery NDR Rescue Platform

An AI-powered Non-Delivery Report (NDR) rescue platform for **Dellivery**, an Indian last-mile logistics company. It contacts customers via a WhatsApp-style chat in **English, Hindi, Hinglish, and Tamil**, validates re-attempt slots and serviceable pincodes, writes outcomes back to the Dellivery TMS with idempotency and lost-response recovery, and gives the Gurugram NDR desk full visibility and human takeover control.

---

## Architecture

```
React + TypeScript + Tailwind UI  <──HTTP──>  FastAPI Backend (backend/app/)
  - Operations Dashboard                        ├── routers/ (ndr, conversations, chat, dashboard, eval)
  - WhatsApp-Style Customer Chat                └── services/
                                                      ├── ai_orchestrator.py   (Gemini structured JSON + PII masking)
                                                      ├── validation.py        (IST dates, no Sundays, TMS pincode check)
                                                      ├── writeback.py         (Shipment locks, Idempotency-Key, recovery)
                                                      ├── tms_client.py        (30 RPM limiter, backoff+jitter, 5xx retry)
                                                      ├── ndr_ingestion.py     (Paginated /v1/ndr polling + webhook)
                                                      ├── opt_out.py           (Permanent STOP enforcement)
                                                      ├── reminder_worker.py   (Background polling + 1-reminder rule)
                                                      └── analytics.py         (Real-DB KPIs & cost/rescued metrics)
```

## Features

- **5 NDR Workflows:** `CUSTOMER_NOT_REACHABLE`, `ADDRESS_ISSUE`, `FUTURE_DELIVERY_REQUESTED`, `CUSTOMER_REFUSED`, and `COD_NOT_READY` (with live TMS prepaid payment links).
- **Multilingual AI Agent:** Supports English (`en`), Hindi Devanagari (`hi`), Roman-script Hinglish (`hinglish`), and Tamil (`ta`) via Google Gemini structured JSON output.
- **Resilient TMS Integration:** 30 req/min rate limiting, exponential backoff + jitter on `5xx`/`429`, persistent `WriteOperation` idempotency ledger, per-shipment locking, and `GET /v1/shipments/{awb}` verification when write responses are lost.
- **Operations Dashboard:** Overview KPIs, filterable Live NDR Cases, Case Detail Drawer with full shipment timeline, backend-enforced Human Takeover (AI pause/resume + manual messaging), and Analytics.
- **WhatsApp-Style Customer Chat:** Live customer chat connected to the backend agent with shipment info, payment link display, typing indicator, and language badge.
- **Safety & Privacy:** Phone/address masking before LLM calls, prompt-injection separation, permanent `STOP` opt-out enforcement, and no refund/discount promises.

## Technology Stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Lucide Icons
- **Backend:** Python 3.14, FastAPI, Pydantic, SQLAlchemy, HTTPX
- **Database:** PostgreSQL (production) / SQLite (local development)
- **AI:** Google Gemini API (`google-genai`, `gemini-3.5-flash-lite`)

---

## Local Setup & Environment Configuration

1. **Clone & configure environment:**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set:
   - `GEMINI_API_KEY` — Your Google Gemini API key (get one from Google AI Studio).
   - `GEMINI_MODEL` — `gemini-3.5-flash-lite` (default).
   - `TMS_API_KEY` — Your Dellivery TMS sandbox key (`POST https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/tenants`).
   - `DATABASE_URL` — `sqlite:///./ndr_rescue.db` for local dev, or `postgresql+psycopg2://user:pass@host:5432/ndr_rescue` for production.
   - `DASHBOARD_USERNAME`, `DASHBOARD_PASSWORD`, `DASHBOARD_AUTH_SECRET` — Operations dashboard login credentials and HMAC signing secret.
   - `ENABLE_EVAL_ENDPOINTS` — `true` for evaluation, `false` in strict production.
   - `FRONTEND_URL` — Allowed CORS origin (e.g. `http://localhost:5173`).

2. **Backend Startup:**
   ```bash
   cd backend
   python -m venv .venv
   .venv\Scripts\activate   # Windows (or: source .venv/bin/activate on Linux/macOS)
   pip install -r requirements.txt
   uvicorn app.main:app --reload --port 8000
   ```

3. **Frontend Startup:**
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
   Open `http://localhost:5173`.

---

## Evaluation & Testing Commands

```bash
# Run automated pytest suite (21 tests)
cd backend
python -m pytest -v

# Run 300-conversation evaluation harness
# Outputs eval_report_gemini.json when GEMINI_API_KEY is set,
# or eval_report_deterministic.json when running in offline fallback mode.
python eval/run_eval.py
```

---

## Production Deployment

1. Provision a PostgreSQL database and set `DATABASE_URL=postgresql+psycopg2://...`.
2. Set `GEMINI_API_KEY`, `TMS_API_KEY`, `FRONTEND_URL` (your deployed frontend domain), and `ENABLE_EVAL_ENDPOINTS=false` (unless evaluation hooks are required).
3. Start the backend:
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
4. Build the frontend (`cd frontend && npm run build`) and serve `frontend/dist/` behind Nginx, Vercel, or CloudFront, proxying `/api/*` to the FastAPI backend.

---

## Screenshots

- **Operations Overview & Live Cases:** Run `npm run dev` and open `http://localhost:5173` to view the Overview KPIs, Live NDR Cases table, Case Detail Drawer (timeline + human takeover), Analytics charts, and WhatsApp Customer Chat tab.

## Known Limitations

- **Live Gemini Evaluation:** `GEMINI_API_KEY` was not configured in the local audit environment, so live Gemini token usage, live accuracy, and INR cost per rescued shipment are pending execution with a valid key.
- **Schema Migrations:** Tables are auto-created via SQLAlchemy `Base.metadata.create_all()` on startup; Alembic should be added for zero-downtime production schema evolution.

## Documentation

- [Project Walkthrough](docs/walkthrough.md)
- [Discovery Document](docs/discovery.md)
- [System Architecture](docs/architecture.md)
- [API Reference](docs/api.md)
- [TMS Integration](docs/tms-integration.md)
- [Evaluation Methodology](docs/evaluation.md)
- [Deployment Guide](docs/deployment.md)
- [Final Audit Report](docs/final-audit.md)
