# Deployment Guide

## Environment Variables
Copy `.env.example` to `.env` and configure:
- `GEMINI_API_KEY`: Google Gemini API key
- `GEMINI_MODEL`: `gemini-3.5-flash-lite` (default)
- `DATABASE_URL`: `postgresql+psycopg2://user:pass@host:5432/ndr_rescue` (or `sqlite:///./ndr_rescue.db` for local dev)
- `TMS_BASE_URL`: `https://d2fx6o52qv8n2b.cloudfront.net`
- `TMS_API_KEY`: Your Dellivery TMS API key
- `DASHBOARD_USERNAME`: Operator login email (default `ops@dellivery.in`)
- `DASHBOARD_PASSWORD`: Operator login password (change in production)
- `DASHBOARD_AUTH_SECRET`: Long random HMAC signing secret for dashboard bearer tokens
- `ENABLE_EVAL_ENDPOINTS`: `true` (or `false` in strict production)
- `FRONTEND_URL`: Allowed CORS origin (e.g., `https://ndr.dellivery.in`)

## Local Development

### Backend
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate   # or source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Production Deployment
- **Backend:** Run with `uvicorn app.main:app --host 0.0.0.0 --port 8000` backed by PostgreSQL (`DATABASE_URL=postgresql+psycopg2://...`). Tables are auto-created on startup via SQLAlchemy.
- **Frontend:** Run `npm run build` in `frontend/` and serve `frontend/dist/` via Nginx, Vercel, or CloudFront, proxying `/api/*` to the FastAPI backend.
