# GRIEVANCE360 AI — Free Public Deployment Guide

This guide deploys **GRIEVANCE360 AI** on public HTTPS URLs using **free tiers (no credit card required)** while leaving your local development environment, n8n workflow, Gmail SMTP setup, and database records untouched.

---

## Architecture (Separate Frontend & Backend)

- **Database:** PostgreSQL on **Neon** (free tier, no credit card) or **Supabase** (free tier)
- **Backend (FastAPI):** **Render Free Web Service** (uses [`backend/Dockerfile`](backend/Dockerfile) and [`render.yaml`](render.yaml)) — *or* **Hugging Face Spaces (Docker, 16 GB RAM free)** if you want full `faster-whisper small` live voice transcription on CPU
- **Frontend (React + Vite):** **Vercel** (uses [`frontend/vercel.json`](frontend/vercel.json)), **Netlify** (uses [`frontend/public/_redirects`](frontend/public/_redirects)), or **Render Static Site** (via [`render.yaml`](render.yaml))

> **Important RAM note for Speech-to-Text (`faster-whisper`):**
> Render's free web service has **512 MB RAM**. That runs the full REST API, AI classification, smart routing, CivicPulse, n8n webhook forwarding, Gmail SMTP, and Power BI exports cleanly — and [`render.yaml`](render.yaml) sets `WHISPER_MODEL_SIZE=tiny` (~75 MB) to stay safer on memory.
> If you need **`WHISPER_MODEL_SIZE=small` (~466 MB model, ~1.5–2 GB runtime RAM)** on a free cloud tier, deploy [`backend/Dockerfile`](backend/Dockerfile) to a **Hugging Face Space (Docker SDK — 2 vCPU / 16 GB RAM free)** and point `VITE_API_BASE_URL` there. Your local machine continues using `WHISPER_MODEL_SIZE=small`.

---

## Step 1: Create Free PostgreSQL Database (Neon)

1. Sign in at <https://neon.tech> with GitHub (no credit card required).
2. Create a project named `grievance360`.
3. Copy the pooled connection string (`postgresql://...`).
   *Note:* [`backend/app/database.py`](backend/app/database.py) automatically converts `postgres://` and `postgresql://` URLs to `postgresql+psycopg2://` for SQLAlchemy 2.0.
4. Keep your existing local PostgreSQL database untouched. (Optional: if you want to copy existing local records later, use `pg_dump` / `psql` manually.)

---

## Step 2: Deploy FastAPI Backend (Render Free Web Service)

1. Sign in at <https://render.com> with GitHub.
2. Click **New → Blueprint** and select `myogeswar65-cmd/GRIEVANCE360_AI` — Render reads [`render.yaml`](render.yaml).
   *(Or manually create a **Web Service** with Root Directory `backend`, Runtime `Docker`, Health Check Path `/api/v1/health`, Plan `Free`.)*
3. Enter these environment variables in the Render Dashboard (**never commit real values to GitHub**):

| Variable | Value |
|---|---|
| `DATABASE_URL` | Your Neon PostgreSQL connection string |
| `ALLOWED_ORIGINS` | `https://<your-frontend-url>,http://localhost:5173` (update after Step 3) |
| `PUBLIC_API_BASE_URL` | `https://<your-backend-url>.onrender.com/api/v1` |
| `ADMIN_API_TOKEN` | Optional strong random secret (leave blank if not enforcing token header) |
| `EMAIL_ENABLED` | `true` (only after setting Gmail SMTP variables below) |
| `SMTP_HOST` | `smtp.gmail.com` |
| `SMTP_PORT` | `587` |
| `SMTP_USE_TLS` | `true` |
| `SMTP_USERNAME` | Your Gmail address |
| `SMTP_PASSWORD` | Your **Gmail App Password** (16-char Google App Password, not account password) |
| `SMTP_FROM_EMAIL` | Your Gmail address |
| `N8N_WEBHOOK_URL` | Your public n8n Production Webhook URL (leave blank if n8n is local only) |
| `N8N_WEBHOOK_SECRET` | Matching HMAC secret configured in n8n |
| `WHISPER_MODEL_SIZE` | `tiny` (Render 512 MB free) or `small` (Hugging Face Spaces 16 GB free) |

4. Deploy and verify:
   - `https://<your-backend-url>/` → `{"status": "ok", ...}`
   - `https://<your-backend-url>/api/v1/health` → `{"status": "ok", "database_mode": "postgresql", ...}`
   - `https://<your-backend-url>/docs` → Swagger UI

---

## Step 3: Deploy React Frontend (Vercel Free Tier)

1. Sign in at <https://vercel.com> with GitHub.
2. Click **Add New → Project** → import `myogeswar65-cmd/GRIEVANCE360_AI`.
3. Configure:
   - **Root Directory:** `frontend`
   - **Framework Preset:** `Vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
4. Add Environment Variable:
   - `VITE_API_BASE_URL` = `https://<your-backend-url>/api/v1`
   - `VITE_ADMIN_API_TOKEN` = *(match backend `ADMIN_API_TOKEN`, or leave blank)*
5. Deploy! Vercel serves the app over HTTPS with SPA routing via [`frontend/vercel.json`](frontend/vercel.json).
6. Go back to Render and set `ALLOWED_ORIGINS` to your exact Vercel HTTPS URL (e.g., `https://grievance360-ai.vercel.app`) — then redeploy/restart the backend so CORS permits browser requests.

---

## Step 4: Connect Existing n8n & Power BI (When Ready)

- **n8n:** Your workflow [`n8n/grievance360_approval_workflow.json`](n8n/grievance360_approval_workflow.json) is preserved untouched. Update the acknowledgement callback base via backend `PUBLIC_API_BASE_URL` (`https://<your-backend-url>/api/v1`), and point backend `N8N_WEBHOOK_URL` to your publicly reachable n8n webhook URL. *(A cloud backend cannot reach `http://localhost:5678`.)*
- **Power BI:** In [`powerbi/grievance360_powerbi_query.pq`](powerbi/grievance360_powerbi_query.pq), replace `BaseUrl` with `https://<your-backend-url>/api/v1/export` to pull live cloud grievance data.

---

## Post-Deployment Verification Checklist

- [ ] `GET https://<backend>/api/v1/health` returns `status: "ok"` and `database_mode: "postgresql"`
- [ ] Frontend loads cleanly over HTTPS with zero CORS errors in browser DevTools
- [ ] Citizen complaint submission creates a tracking ID and persists across refresh
- [ ] Admin Routing approval/override works and records audit history
- [ ] `EMAIL_ENABLED=true` reports `email_notifications_configured: true` on `/api/v1/health`
- [ ] `N8N_WEBHOOK_URL` (if public) reports `n8n_webhook_configured: true` on `/api/v1/health`
