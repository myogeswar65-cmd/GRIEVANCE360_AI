# GRIEVANCE360 AI — Main Application

An AI-powered citizen grievance classification, explainable smart routing, CivicPulse geo-intelligence, and governance accountability platform.

> **Scope Notice:** This repository contains **only the main application**. External automation (`n8n`) and BI dashboards (`Power BI`) are intentionally **not** built inside this application — integration hooks (authenticated HMAC-SHA256 webhook dispatch and read-only export REST APIs) are exposed cleanly for later external connection.

---

## Architecture (Modular Monolith)

| Layer | Technology | Purpose |
| --- | --- | --- |
| **Frontend** | React + TypeScript + Vite + Tailwind CSS + Lucide Icons | 7 responsive civic-tech screens with separated Citizen & Admin experiences |
| **Backend** | Python FastAPI (REST APIs) | Modular API routers, validation, webhook dispatcher, OpenAPI docs (`/docs`) |
| **ORM & Database** | SQLAlchemy + **PostgreSQL** (`schema.sql` & `docker-compose.yml`) | Grievances, AI analyses, routing decisions, resolutions, citizen feedback, audit trail, webhook logs |
| **AI Intelligence (MVP)** | Deterministic multilingual heuristic + cross-lingual lexical/concept-vector engine | Honest MVP engine (explicitly flagged `is_simulated_mvp = true`; pluggable for a deployed LLM later) |

---

## Seven Application Screens

1. **Overview Dashboard** — Platform snapshot, KPIs, recent grievance activity, routing acceptance/override bars, and top CivicPulse signals.
2. **Citizen Complaint Submission** — Telugu, Hindi, and English intake form, optional browser voice input, locality details, one-click Telugu demo loader, tracking receipt, status lookup, and resolution feedback (reopen/escalate).
3. **AI Grievance Intelligence** — Language identification, multilingual English summary, 8-category score distribution, explanation of matched terms, and cross-lingual similar complaints (never auto-merged).
4. **Smart Department Routing** — Configurable safety/duration/recurrence priority weights, **Priority separated from AI Confidence**, primary and alternative department recommendations, administrator approval or override (mandatory reason), and webhook dispatch status.
5. **CivicPulse Geo-Intelligence** — Interactive municipal complaint coordinate map (works offline with zero API key dependency), category filters, locality breakdown, and spatial+semantic hotspot investigation signals (*not proof of infrastructure failure*).
6. **Admin Review & Resolution Management** — Search/filter table, official resolution form with supporting evidence summary/reference, escalation action, and full audit drawer.
7. **Governance Performance** — KPI matrix, department-wise active/resolved/overdue distribution, repeated unresolved issues, intake language mix, n8n webhook readiness status, and Power BI-ready read API links.

---

## Required Demonstration Scenario (Telugu Water Supply)

1. Go to **Citizen Submission** (or switch to *Citizen Portal*).
2. Click **Load Telugu Demo Complaint** (loads `"మా ప్రాంతంలో మూడు రోజులుగా నీటి సరఫరా లేదు."` in `Kukatpally`, `72` hours).
3. Click **Submit Grievance**. The backend:
   - Identifies the language as **Telugu (`te`)**.
   - Summarizes the complaint in English and extracts the 3-day duration.
   - Classifies it as **Water Supply** (`water_supply`).
   - Finds related water supply complaints in Kukatpally **without automatically merging them**.
   - Computes rule-based **Priority** separately from **AI Confidence** and explains safety, duration, and recurrence contributions.
   - Recommends **Municipal Water Supply Department** plus alternative departments.
4. Go to **Smart Routing**, inspect the recommendation, and click **Approve AI Route** (or **Override Dept.** with a mandatory reason).
5. The decision, assigned department, status (`ASSIGNED`), immutable audit trail, and webhook delivery log (`SKIPPED_NOT_CONFIGURED` until `N8N_WEBHOOK_URL` is configured) are saved to the database.

---

## Project Structure

```text
GRIEVANCE360_AI/
├── backend/
│   ├── app/
│   │   ├── api/                 # REST routers (grievances, intelligence, routing, resolution, civic_pulse, governance)
│   │   ├── models/              # SQLAlchemy models
│   │   ├── schemas/             # Pydantic v2 request/response schemas
│   │   ├── services/            # AI engine, routing engine, CivicPulse, webhook emitter, demo seed
│   │   ├── config.py            # Environment settings
│   │   ├── database.py          # SQLAlchemy engine & session
│   │   └── main.py              # FastAPI entrypoint
│   ├── tests/
│   │   └── test_grievance_lifecycle.py
│   ├── schema.sql               # PostgreSQL DDL schema
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── api/client.ts        # Typed REST client
│   │   ├── components/          # Layout, StatusBadge, PriorityVsConfidence, CivicMap, GrievanceDrawer
│   │   ├── pages/               # All 7 application screens
│   │   └── types/grievance.ts
│   └── package.json
├── docker-compose.yml           # PostgreSQL 16 service
└── .env.example
```

---

## Setup & Run Instructions

### 1. Environment Configuration
Copy the example environment files and replace placeholder credentials:
```powershell
Copy-Item .env.example .env
Copy-Item backend\.env.example backend\.env
```

### 2. Start PostgreSQL (Approved Primary Database)
Using Docker:
```powershell
docker compose up -d postgres
```
Or point `DATABASE_URL` in `backend/.env` to your local PostgreSQL instance and run `backend/schema.sql`.

*(Optional quick local smoke-test override if PostgreSQL is not installed on your machine: set `DATABASE_URL=sqlite:///./dev_grievance360.db` in `backend/.env` — the UI clearly labels whether it is connected to PostgreSQL or SQLite dev override.)*

### 3. Run the FastAPI Backend
```powershell
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
- Interactive OpenAPI documentation: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/api/v1/health`
- Voice STT engine status: `http://127.0.0.1:8000/api/v1/voice/status`

### 3b. Local Multilingual Voice Recognition (`faster-whisper`)
Citizens **do not** select a language before speaking or typing. The frontend records raw microphone audio via `MediaRecorder` and posts it to `POST /api/v1/voice/transcribe`, where `faster-whisper` runs with `language=None` (automatic spoken language detection) and `task="transcribe"` (preserves original language verbatim — never silently translates).

No system `ffmpeg` binary is required because `faster-whisper` bundles PyAV (`av`). Zero paid APIs are used.

| Model Size (`WHISPER_MODEL_SIZE`) | Approx. Disk Size | Approx. CPU RAM | Notes |
| --- | --- | --- | --- |
| `tiny` | ~75 MB | ~1 GB | Fast, weak on Indic languages (not recommended) |
| `base` | ~145 MB | ~1.5–2 GB | Fast baseline for quick testing |
| `small` *(default)* | ~466 MB | ~2–3 GB | Recommended MVP balance for Indic languages on CPU (`int8`) |
| `medium` | ~1.5 GB | ~5 GB | Higher Indic accuracy, slower on CPU |

The first audio transcription automatically downloads the configured model into the local Hugging Face cache.
- **Supported spoken auto-detection**: English, Telugu, Hindi, Tamil, Kannada, Malayalam, Marathi, Bengali, Gujarati, Punjabi, Urdu, and Assamese.
- **Known limitation**: **Odia (`or`)** is not included in standard Whisper's vocabulary; typed input is recommended for Odia complaints.
- **Unclear audio abstention**: Silent/noisy/low-confidence audio triggers `UNCLEAR_AUDIO` or `LOW_CONFIDENCE_ABSTAIN` instead of fabricating a transcript.

### 4. Run the React Frontend
```powershell
cd frontend
npm install
npm run dev
```
- Application UI: `http://localhost:5173` (Vite proxies `/api` to `http://127.0.0.1:8000`).

### 5. Run Automated Lifecycle Tests
```powershell
python -m pytest backend/tests/test_grievance_lifecycle.py -v
```

---

## Future External Integration Readiness

### n8n Webhook Emission (Routing Approval)
Configure these variables in `backend/.env`:
```env
N8N_WEBHOOK_URL=https://your-n8n-instance/webhook/grievance-routing
N8N_WEBHOOK_SECRET=your_shared_hmac_secret
```
When an administrator approves or overrides a routing decision, the backend sends an HTTP `POST` with header `X-Grievance360-Signature: sha256=<hmac>`. Until configured, deliveries are honestly logged as `SKIPPED_NOT_CONFIGURED`.

### Power BI Read-Only REST APIs
- `GET /api/v1/export/grievances`
- `GET /api/v1/export/resolutions`
- `GET /api/v1/export/summary`

---

## Design Palette

| Token | Hex | Usage |
| --- | --- | --- |
| Navy | `#142B4A` | Primary navigation, headings, authority surfaces |
| Deep Blue | `#1D416B` | Secondary controls, active nav, labels |
| Accent Blue | `#3976B9` | Interactive highlights, confidence bars, focus rings |
| Warm Cream | `#F7F3E9` | Application canvas background |
| Soft Cream Card | `#FFFDF7` | Primary card surfaces |
| Light Blue | `#EAF1F8` | Informational panels, AI summary callouts, subtle highlights |
