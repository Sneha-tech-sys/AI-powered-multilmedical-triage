# MediCare AI — Hospital Management System

A full-stack Hospital Management System & Multilingual AI Medical Triage web application built with **React (Vite + TailwindCSS)**, **FastAPI**, **PostgreSQL (SQLAlchemy + Alembic)**, **JWT authentication**, and an **OpenAI-compatible LLM** integration.

## Screenshots

| AI landing | Symptom chat → specialist + nearby care |
| --- | --- |
| ![AI landing](docs/screenshots/home.jpg) | ![AI chat](docs/screenshots/chat.jpg) |
| **Doctors near me** (verified + OpenStreetMap clinics) | **Patient dashboard** (lab report analysis) |
| ![Nearby](docs/screenshots/nearby.jpg) | ![Dashboard](docs/screenshots/dashboard.jpg) |

## Live demo

- **App:** https://medicareai.agastayanadi.com
- **API docs:** https://medicareai.agastayanadi.com/api/health (health check)

Demo accounts (created by `python seed_data.py`, demo data only):

| Role | Email | Password |
| --- | --- | --- |
| Patient | patient@medicare.local | Patient@123 |
| Doctor | doctor1@medicare.local | Doctor@123 |
| Admin | admin@medicare.local | Admin@123 |

Payments use Razorpay **test mode**, so no real money moves.

Lab reports can be explained in **English, हिंदी or Hinglish**. With an LLM key the AI writes the explanation; without one,
a rule-based explainer still explains every recognised lab value (what it measures, high/low, critical alerts and
the suggested specialist) and tells the user when an upload is not a medical document.

## Features

- **AI Landing & Nearby Care (`/`, `/nearby`)**: Animated AI assistant in the centre of the home page asks "how can I help?" with starter questions; a question goes straight into the triage chat. Once the AI suggests a specialist, one tap shares location and shows (1) **verified MediCare doctors** sorted by distance, with slot booking, payment and video consult, and (2) **real nearby clinics & hospitals from OpenStreetMap** (Geoapify when `GEOAPIFY_API_KEY` is set, public Overpass mirrors otherwise) with call and directions. Only a ~100 m-rounded position is sent to the map provider; results are cached for 15 min.
- **Medical Report Analysis (`/dashboard` → My Reports)**: Upload a lab report PDF/photo; the LLM explains it in plain English/Hindi/Hinglish, and a deterministic parser (~28 tests, Indian number formats, printed reference ranges) classifies values as normal/low/high/critical, flags LLM values that do not appear in the source document (hallucination guard), recommends a specialist, and plots per-test trends across reports.
- **AI Evaluation Suite (`backend/evals/`)**: Labelled datasets for triage (EN/HI/Hinglish), prompt injection, PII and lab reports; `python -m evals.run_evals` reports specialty accuracy, emergency recall/precision, guardrail block and false-block rates, PII leaks and lab extraction/hallucination-detection scores (`--llm` also scores the live model). Runs in CI as a quality gate.
- **Home Page & Interactive Human Body Map**: Stroke-based anatomical SVG silhouette with 11 interactive regions (`Head`, `Eyes`, `Throat`, `Chest`, `Heart`, `Stomach`, `Back`, `Left Arm`, `Right Arm`, `Left Leg`, `Right Leg`), 200ms fade tooltips with common conditions, rose `#E11D6C` highlight, keyboard navigation, and click-to-triage chat prefill.
- **LangGraph Triage Agent, RAG & Guardrails (`/chat` + floating AI Girl widget)**:
  - Stateful **LangGraph** `StateGraph` (`classify_symptom → ask_clarification → suggest_specialty → fetch_doctors → final_response`) with session memory (last 6 turns) and 4 LangChain tools (`search_doctors`, `check_doctor_availability`, `get_consultation_fee`, `detect_emergency`).
  - **Medical RAG (`rag_service.py` + `scripts/load_knowledge.py`)**: 525+ chunked MedlinePlus & WHO clinical knowledge snippets embedded with `text-embedding-3-small` (`pgvector` `ivfflat` cosine search, with automatic `JSONB` + NumPy cosine fallback locally). Returns `sources[]` displayed in a collapsible `📚 Sources (N)` panel.
  - **Safety & PII Pipeline (`chat_pipeline.py`)**: Presidio/regex PII masking (`[PHONE]`, `[EMAIL]`, `[AADHAAR]`, `[PAN]`, `[CARD]`), prompt-injection rejection, EN/HI/Hinglish emergency detection (`⚠️ This may be an emergency. Please call 108 immediately.`), prescription/dosage content filtering, and safety metrics tracking.
  - Supports `Auto` (any language), `English`, `Hindi (हिंदी)`, and `Hinglish`.
- **Doctors Directory, Hybrid Semantic Search & Profile (`/doctors`, `/doctors/:id`)**: Natural-language symptom search (`POST /api/doctors/search`) combining 1536-dim vector similarity + `rank_bm25` keyword ranking via Reciprocal Rank Fusion (RRF) with `"Why matched"` explanations, alongside multi-criteria filtering, 9-per-page pagination, weekly slot calendar sidebar, and patient reviews.
- **Strict Booking, Redis Lock, Idempotency & Sandbox Payment Flow**:
  - `Register / Login` -> `Select Doctor` -> `Select 14-day Slot` -> `Patient Details` -> `Sandbox Payment (Luhn validated)` -> `Confirmed Appointment`.
  - Double-booking prevented via `booking_service.py`: Redis distributed lock (`lock:slot:{doctor_id}:{date}:{time}`, with local mutex fallback when Redis is offline), `SERIALIZABLE` transaction isolation + `SELECT ... FOR UPDATE`, `X-Idempotency-Key` 24h response caching, and a partial `UNIQUE` index on `(doctor_id, appointment_date, slot_time)` for non-cancelled bookings, so a cancelled slot can be booked again (`locustfile.py` + `locust_test_results.md` verified: 1 `201`, 499 `409`).
- **Patient Emails**: the patient gets an email (HTML + plain text + `.ics` calendar invite) when a booking is confirmed by payment, rescheduled, or cancelled by the patient or the doctor: booking ID, doctor, specialty, hospital, date and time, video link, reason, amount paid and payment reference. Sent after the response from a background task with retries, so a mail-server problem never blocks a booking; emails are logged instead of sent when `SMTP_HOST` is empty.
- **Appointment Reminders (against no-shows)**: email + SMS 24 hours and 2 hours before every confirmed visit (`reminder_service.py`). Reminders carry a one-tap "can't come? reschedule or cancel" link so the slot goes back to other patients, and cancelling stays possible until the visit (late cancellations are not refunded). The day-before reminder never goes out at night (moved to 20:00 the evening before); nothing is sent for bookings made after a reminder was due; after downtime only the still-useful reminder is sent; cancelled or rescheduled visits are re-checked just before sending. Every reminder is a row in `appointment_reminders` with a unique key and is claimed with `FOR UPDATE SKIP LOCKED`, so several workers or servers never send it twice; failed sends retry with backoff (3 attempts). SMS never includes the reason for the visit or the specialty, and patients can turn SMS off in My Profile.
- **Security**: per-account and per-IP rate limits on login, register, refresh and chat; constant-time login (no account enumeration); chat sessions bound to their owner, with an HMAC token for guest sessions; explicit CORS origins only; security headers and `Cache-Control: no-store` on API responses; generic 500 messages (details only in logs); prescription uploads checked by file signature and size; startup refuses default secrets in production.
- **Patient Dashboard (`/dashboard`)**: Stats overview (`Total Appointments`, `Upcoming`, `Total Spent`) and 4 tabs (`My Appointments`, `My Profile`, `Payment History`, `Chat History`).
- **Docker Compose Local Stack (`docker-compose.yml`)**: One-command local startup (`docker-compose up --build`) running `pgvector/pgvector:pg16`, `redis:7-alpine`, FastAPI backend, Nginx-served React frontend, Prometheus, and Grafana.
- **Monitoring & Observability (`/metrics`, Prometheus, Grafana, optional Sentry)**: `prometheus-fastapi-instrumentator` + custom metrics (`ai_chat_requests_total`, `llm_response_latency_seconds`, `bookings_total`, `emergency_flags_total`, `pii_redactions_total`, `active_chat_sessions`), pre-provisioned Grafana dashboard, and optional `SENTRY_DSN`.
- **Admin Analytics Dashboard (`/admin`)**: Role-protected (`role === 'admin'`) operations dashboard with KPI cards, Recharts 30-day bookings line chart, specialty pie chart, language bar chart, paginated users table, and status-filtered bookings table.
- **Doctor Portal (`/doctor/dashboard`)**: Role-protected (`role === 'doctor'`) portal with appointment approval/rejection/completion, prescription text & PDF upload (`./uploads/`), and interactive weekly slot availability toggles.
- **CI & Automated Tests**: GitHub Actions workflow (`.github/workflows/ci.yml`), `pytest` + `httpx.AsyncClient` suite (`backend/tests/`), `Makefile`, and `locustfile.py`.

---

## Prerequisites

- **Python**: 3.11+ (tested on 3.13)
- **Node.js**: 18+ & npm
- **PostgreSQL**: 15+ (running locally or via Docker)
- **Redis**: 7+ (optional locally; used for distributed booking locks & idempotency cache, with automatic in-process fallback when offline)
- **LLM API Key**: OpenAI or OpenRouter (`LLM_API_KEY`)

---

## Setup & Installation

### 1. Database Setup (PostgreSQL)

Create a database named `medicare_ai`:

```sql
CREATE DATABASE medicare_ai;
```

### 2. Backend Setup

```bash
cd backend
python -m venv venv
# Windows:
.\venv\Scripts\activate
# macOS / Linux:
# source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` and set your PostgreSQL credentials (`DATABASE_URL`) and `LLM_API_KEY`:

```env
DATABASE_URL=postgresql://postgres:YOUR_PASSWORD@localhost:5432/medicare_ai
LLM_API_KEY=your-key-here
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_MODEL=google/gemini-2.5-flash
```

Run Alembic migrations and seed 20 doctors + 14 days of slots:

```bash
alembic upgrade head
python seed_data.py
python scripts/load_knowledge.py
python scripts/embed_doctors.py
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Frontend runs at `http://localhost:5173` and FastAPI Swagger docs at `http://localhost:8000/docs`.

### 4. One-Command Docker Compose Setup (PostgreSQL + pgvector + Redis + Monitoring)

```bash
docker-compose up --build
```

Services started:
- **Frontend:** `http://localhost:5173`
- **Backend API & Docs:** `http://localhost:8000/docs`
- **Prometheus Metrics:** `http://localhost:8000/metrics` and Prometheus UI at `http://localhost:9090`
- **Grafana Dashboard:** `http://localhost:3000` (login: `admin` / `admin`) — auto-provisioned **MediCare AI — FastAPI & AI Triage Metrics** dashboard (`monitoring/grafana/dashboards/medicare_fastapi_dashboard.json`)

### 5. Testing & Load Testing (`Makefile` shortcuts)

```bash
make test       # Runs backend pytest suite + frontend lint & build
make seed       # Runs alembic upgrade head, seed_data.py, load_knowledge.py, embed_doctors.py
make load-test  # Runs 500-user Locust race test (results saved in locust_test_results.md)
```

---

## Environment Variables

### Backend (`backend/.env`)

| Variable | Description | Default |
|---|---|---|
| `DATABASE_URL` | PostgreSQL connection URI | `postgresql://postgres:postgres@localhost:5432/medicare_ai` |
| `REDIS_URL` | Redis connection URI for booking locks & idempotency | `redis://localhost:6379/0` |
| `JWT_SECRET_KEY` | Secret key for signing access JWTs | — |
| `JWT_REFRESH_SECRET_KEY` | Secret key for signing refresh JWTs | — |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access token TTL in minutes | `30` |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh token TTL in days | `7` |
| `LLM_API_KEY` | OpenAI-compatible API key | — |
| `LLM_BASE_URL` | OpenAI-compatible API base URL | `https://openrouter.ai/api/v1` |
| `LLM_MODEL` | Model identifier | `google/gemini-4-argon` |
| `EMBEDDING_MODEL` | Embedding model for RAG & doctor search | `text-embedding-3-small` |
| `SENTRY_DSN` | Optional Sentry DSN (disabled when empty) | — |
| `FRONTEND_URL` | Allowed CORS origin(s), comma-separated; the first is used for links in emails | `http://localhost:5173` |
| `CORS_ALLOW_ORIGIN_REGEX` | Optional extra origin pattern, e.g. `https://medicare-ai-.*\.vercel\.app`. Keep it narrow: any matching site can call the API as a logged-in user | — |
| `PROXY_HOPS` | Reverse proxies that append to `X-Forwarded-For` (for per-IP rate limits). `1` on Render; `0` when uvicorn runs with `--proxy-headers` | `0` |
| `CLIENT_IP_HEADER` | Real-client-IP header from a CDN, e.g. `CF-Connecting-IP` behind Cloudflare (the AWS compose file sets this) | — |
| `RATE_LIMIT_ENABLED` | Login / register / chat / upload rate limits | `true` |
| `MAX_CONCURRENT_CHATS` | LLM chats processed at once per worker; extra requests get `503` instead of stalling the app | `16` |
| `RAG_MIN_SIMILARITY` | Knowledge snippets below this cosine similarity are not given to the model | `0.35` |
| `SMTP_HOST` / `SMTP_PORT` | Mail server for patient emails. Empty host = emails are logged, not sent | — / `587` |
| `SMTP_USERNAME` / `SMTP_PASSWORD` | SMTP login (for Gmail, an App Password) | — |
| `SMTP_USE_SSL` | `true` for port 465; otherwise STARTTLS is used | `false` |
| `EMAIL_FROM` / `EMAIL_FROM_NAME` | Sender address and name | `no-reply@medicare.local` / `MediCare AI` |
| `SUPPORT_PHONE` | Optional help number printed in emails | — |
| `CLINIC_TIMEZONE` | Timezone of slot times, for emails, reminders and the 24h cancellation rule | `Asia/Kolkata` |
| `REMINDERS_ENABLED` | Run the 24h / 2h reminder worker inside the API process | `true` |
| `REMINDER_POLL_SECONDS` | How often the worker looks for due reminders | `60` |
| `REMINDER_QUIET_START_HOUR` / `REMINDER_QUIET_END_HOUR` | No day-before reminders in these local hours | `21` / `8` |
| `SMS_PROVIDER` | `twilio`, or empty to only log SMS. Indian carriers deliver only DLT-registered sender IDs and templates | — |
| `TWILIO_ACCOUNT_SID` / `TWILIO_AUTH_TOKEN` / `SMS_FROM` | Twilio credentials and sender | — |

Hosts that put idle apps to sleep (for example Render's free plan) also pause the reminder worker. There,
run `python -m app.services.reminder_service` every 5 minutes from a cron job instead.

With `ENVIRONMENT=production` the API refuses to start if the JWT secrets are the public defaults or shorter than
32 characters, or if `COOKIE_SECURE` is not `true`.

### Frontend (`frontend/.env`)

| Variable | Description | Default |
|---|---|---|
| `VITE_API_BASE_URL` | Backend API base URL | `http://localhost:8000` |

---

## API Endpoints Summary

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/auth/register` | Register account & issue JWT + httpOnly cookies |
| `POST` | `/api/auth/login` | Login & issue JWT + httpOnly cookies |
| `POST` | `/api/auth/refresh` | Refresh access token |
| `POST` | `/api/auth/logout` | Clear auth cookies |
| `GET` / `PUT` | `/api/auth/me` | View or update current user profile |
| `GET` | `/api/doctors` | Filter, search & paginate doctors |
| `POST` | `/api/doctors/search` | Hybrid semantic + BM25 RRF doctor search |
| `GET` | `/api/doctors/{id}` | Get doctor details & reviews |
| `GET` | `/api/doctors/{id}/slots` | Get doctor slots (`?date=YYYY-MM-DD`) |
| `GET` / `POST` | `/api/appointments` | List or book appointments (supports `X-Idempotency-Key`) |
| `PATCH` | `/api/appointments/{id}/cancel` | Cancel appointment (>24h notice) |
| `PATCH` | `/api/appointments/{id}/reschedule` | Reschedule appointment to another slot |
| `GET` | `/api/payments` | List user payment transactions |
| `POST` | `/api/payments/create` | Initialize sandbox payment |
| `POST` | `/api/payments/verify` | Verify sandbox payment & confirm appointment |
| `POST` | `/api/chat/message` | Guarded LangGraph AI triage message + doctor matches + sources |
| `GET` | `/api/chat/sessions` | List user's past triage sessions |
| `GET` | `/api/chat/sessions/{id}` | Get messages for a chat session |
| `GET` | `/api/chat/safety-metrics` | View safety guardrail counters (PII redactions, emergency flags) |
| `GET` | `/api/admin/stats` | Admin KPIs & chart series (`role=admin`) |
| `GET` | `/api/admin/users` | Paginated users list (`role=admin`) |
| `GET` | `/api/admin/bookings` | Filterable bookings list (`role=admin`) |
| `GET` | `/api/doctor/appointments` | Doctor's appointments (`role=doctor`) |
| `PATCH` | `/api/doctor/appointments/{id}` | Approve/reject/complete appointment (`role=doctor`) |
| `POST` | `/api/doctor/appointments/{id}/prescription` | Save prescription text/PDF (`role=doctor`) |
| `GET` / `PATCH` | `/api/doctor/schedule`, `/api/doctor/slots/{id}` | View & toggle slot availability (`role=doctor`) |
| `GET` | `/metrics` | Prometheus metrics endpoint |

### Seeded RBAC Demo Accounts (`python seed_data.py`)
- **Admin:** `admin@medicare.local` / `Admin@123`
- **Doctors:** `doctor1@medicare.local`, `doctor2@medicare.local`, `doctor3@medicare.local` / `Doctor@123`

## Image credits

- Photos: [Pexels](https://www.pexels.com/) (Pexels License, free for commercial use, no attribution required).
- AI assistant animation: "Wave Waving Hello Lady" by videoplasty on [Pixabay](https://pixabay.com/gifs/wave-waving-hello-lady-92/)
  (Pixabay Content License).
