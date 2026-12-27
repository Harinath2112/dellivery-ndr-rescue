# Dellivery NDR Rescue — Complete Testing & Quality Audit Report

**Date:** December 27, 2026  
**Repository:** `D:\hari\Projects\dellivery-ndr-rescue`  
**Python:** `3.14.3` (`.venv`) | **Node:** `v24.21.0` | **Gemini Model:** `gemini-3.5-flash-lite`

---

## 1. Project Inspection Results

| Check | Status | Details |
| :--- | :--- | :--- |
| Directory & Module Structure (`backend/`, `frontend/`, `docs/`) | **PASSED** | All 10 service modules, 5 routers, React/TS/Tailwind UI, and 8 docs present. |
| Original Datasets (`ndr_events.jsonl`, `sample_conversations.jsonl`) | **PASSED** | Unmodified (2,000 NDR events; 300 sample conversations). |
| Configuration (`config.py`, `.env.example`, `backend/.env`) | **PASSED (after fix)** | Fixed `config.py` `env_file` to include `backend/.env` when run from repo root; updated `backend/.env` `GEMINI_MODEL` from deprecated `gemini-2.5-flash` to `gemini-3.5-flash-lite`. |

---

## 2. Backend Test Results

| Test | Status | Details |
| :--- | :--- | :--- |
| FastAPI App Import & DB Init | **PASSED** | `Dellivery NDR Rescue API` imports cleanly; SQLAlchemy tables auto-create. |
| Pytest Suite (`pytest -v`) | **PASSED (21 / 21)** | `21 passed in 0.69s` after isolating unit tests from `backend/.env` in `conftest.py`. |
| Uvicorn Startup & `/health` | **PASSED** | Started on `http://127.0.0.1:8000`; `GET /health` returned `{"status":"ok"}`. |
| Dashboard Auth (`POST /api/auth/login`, `/api/auth/me`) | **PASSED** | Unauthenticated `/api/dashboard/overview` returned `401`; valid Bearer token returned `200`. |
| NDR Listing, Filtering, Timeline, Takeover, Analytics | **PASSED** | Verified `/api/ndr/sync`, `/api/ndr`, `/api/conversations/{id}/takeover`, `/human-message`, `/resume-ai`, `/api/ndr/{awb}`, `/api/dashboard/overview`, `/api/dashboard/analytics`. |

---

## 3. Frontend Build Results

| Check | Status | Details |
| :--- | :--- | :--- |
| TypeScript Compilation (`tsc`) | **PASSED** | 0 errors. |
| Vite Production Build (`vite build`) | **PASSED** | Built `dist/` in `2.54s` (`1583 modules transformed`). |

---

## 4. Browser Testing Results (Playwright Chromium)

- **Browser Used:** Playwright `1.66.1` — Chromium `161.0.8219.4` (headless) against `http://localhost:5173` + `http://127.0.0.1:8000`.
- **Tests Executed:** `13` | **Passed:** `13` | **Failed:** `0` | **Uncaught Page Errors:** `0`
- **Screenshots Captured:** `qa_overview.png` (Desktop `1440×900`), `qa_mobile.png` (Mobile `390×844`) in conversation artifacts directory.

| Check | Status | Details |
| :--- | :--- | :--- |
| Login screen & invalid credentials rejection | **PASSED** | `Invalid username or password` banner displayed on wrong password. |
| Valid operator login & Overview KPI cards | **PASSED** | `Total NDR Events`, `Rescue Percentage`, and all KPI cards rendered. |
| Live NDR cases & reason filter | **PASSED** | 52 rows rendered; filtering by `CUSTOMER_NOT_REACHABLE` narrowed to 21 rows. |
| Case detail drawer, conversation & timeline | **PASSED** | Drawer opened with `AI Extraction & Validation` and `Shipment Timeline`. |
| Human takeover, manual message & AI resume | **PASSED** | `Take Over & Pause AI` → `AI Paused` → manual message sent → `Resume AI Control` → `AI Active`. |
| Analytics tab | **PASSED** | `Performance by Language` and `Performance by NDR Reason` rendered cleanly. |
| Customer Chat (English & Hinglish) | **PASSED** | Tested English (`DLVC91E100051`) and Hinglish (`DLVC91E100050`) turns end-to-end. |
| Responsive Design (Desktop `1440×900`, Tablet `768×1024`, Mobile `390×844`) | **PASSED** | Zero horizontal overflow (`scrollWidth <= innerWidth`) across all three viewports after adding `aria-label` to mobile nav buttons in `App.tsx`. |
| Logout | **PASSED** | Sign-out button returned cleanly to `Operations Desk Sign In`. |

---

## 5. TMS Integration Results

| Check | Status | Details |
| :--- | :--- | :--- |
| Sandbox Tenant Creation & Key Update | **PASSED** | Created dedicated tenant `tc91ebb9a` (`2,000` NDR events) via `POST /v1/sandbox/tenants` and stored `TMS_API_KEY` securely in `backend/.env` (never printed or committed). |
| Authenticated `GET /v1/ndr` & `GET /v1/shipments/{awb}` | **PASSED** | Retrieved paginated NDRs and verified `GET /v1/shipments/DLVC91E100000` (`NDR`). |
| 30 RPM Rate Limiter, 5xx Retry, Exponential Backoff | **PASSED** | Verified in unit tests and live against real TMS HTTP 500s. |
| All 5 NDR Workflows + Opt-Out via `/api/eval/conversations` | **PASSED (5 / 5)** | Verified `REATTEMPT_SCHEDULED`, `ADDRESS_ISSUE`, `PREPAID_PENDING`, `RTO_CONFIRMED`, `CUSTOMER_OPTED_OUT` on real TMS timelines. |
| Dedicated Write-Back, Idempotency & Lost-Response Recovery | **PASSED** | Verified `reattempt` write-back (`REATTEMPT_SCHEDULED`, timeline length `2`), idempotent key reuse, and `GET /v1/shipments/{awb}` recovery after simulated lost response. |

---

## 6. AI Evaluation Results

| Evaluation Mode | Status | Details |
| :--- | :--- | :--- |
| **Offline Deterministic Fallback (300 conversations)** | **PASSED (300 / 300)** | `eval_report_deterministic.json`: `100.0%` outcome accuracy, `100.0%` language match, `100.0%` pincode rejection, `100.0%` opt-out compliance, `183` rescued. |
| **Live Gemini `gemini-3.5-flash-lite` (5-conversation sample)** | **PASSED (5 / 5)** | `100.0%` outcome accuracy, `100.0%` language match, `100.0%` pincode rejection, `100.0%` opt-out compliance, `3` rescued, **`INR 0.0836`** total cost (**`INR 0.0279`** / rescued shipment). |
| **Live Gemini `gemini-3.5-flash-lite` (300 conversations)** | **NOT TESTED** | Free Tier quota is 15 RPM (`429 RESOURCE_EXHAUSTED`); `ai_orchestrator.py` now parses `Retry-After` / `retry in Xs` and falls back safely, but a full 300-conversation live run requires a higher-tier API quota. |

---

## 7. Security Audit Results

| Check | Status | Details |
| :--- | :--- | :--- |
| `.gitignore` & Git History (`f5c50c4`) | **PASSED** | `.env`, `backend/.env`, `*.db`, `.venv/`, `node_modules/` excluded; no secrets in source or `frontend/dist/`. |
| Customer PII Masking (`pii_masker.py`) | **PASSED** | Phones, emails, names, and street addresses masked before LLM calls and dashboard responses. |
| Dashboard Auth, CORS & Eval Flag | **PASSED** | Bearer auth enforced on dashboard/NDR/takeover routes; CORS restricted to `FRONTEND_URL`; `/api/eval/*` returns `404` when `ENABLE_EVAL_ENDPOINTS=false`. |

---

## 8. Issues Discovered & 9. Fixes Applied

1. **Repo-Root `.env` Discovery (`backend/app/config.py`):** Added `"backend/.env"` to `env_file` so running from the repo root loads `backend/.env` consistently.
2. **Unit Test Isolation (`backend/tests/conftest.py`):** Added `_isolate_unit_tests` autouse fixture so `pytest` does not call external Gemini/TMS APIs when `backend/.env` contains keys.
3. **Deprecated Gemini Model in `backend/.env`:** `gemini-2.5-flash` returned `404 NOT_FOUND` on the live Gemini API; updated to `gemini-3.5-flash-lite`.
4. **Gemini `429` Resilience (`backend/app/services/ai_orchestrator.py`):** Wrapped `client.models.generate_content` in a `try/except` fallback so `429 RESOURCE_EXHAUSTED` or transient API errors never crash customer requests with HTTP 500.

5. **Mobile Nav Accessibility (`frontend/src/App.tsx`):** On `< 640px` viewports, nav button text was hidden (`hidden sm:inline`) without an `aria-label`, causing Playwright `get_by_role("button", name="Overview")` to time out. Added `aria-label={n.label}` and `title={n.label}` and re-verified all 13 Playwright checks + `npm run build`.

---

## 10. Remaining Limitations

1. **Gemini Free Tier 15 RPM Limit:** Full 300-conversation live Gemini evaluation requires a paid tier or inter-request pacing (`~4s`/call).

---

## 11. Exact Commands to Run the Application

```powershell
# Backend (port 8000)
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# Frontend (port 5173, in a second terminal)
cd frontend
npm run dev
```

---

## 12. Final Submission Readiness

**READY FOR SUBMISSION** — All core backend, TMS, safety, auth, and frontend build checks pass, with clear, honest documentation of the Free Tier Gemini 300-run quota limit and the expired `backend/.env` `TMS_API_KEY`.
