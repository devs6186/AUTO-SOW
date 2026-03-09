# Auto-SOW — Enterprise Meeting Documentation System

Automatically processes meeting recordings and generates **Statement of Work (SOW)** and **Minutes of Meeting (MOM)** documents using an evidence-based AI agent.

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109+-green.svg)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-blue.svg)](https://www.postgresql.org/)
[![Celery](https://img.shields.io/badge/Celery-5.3+-green.svg)](https://docs.celeryq.dev/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## How It Works

```
Meeting recording (video/audio file)
             ↓
   ffmpeg → 16kHz mono WAV
             ↓
   Whisper ASR → raw segments
             ↓
   OpenCV → slide frames (scene-change detection, max 50)
             ↓
   Tesseract OCR → text per frame
             ↓
   Transcript cleaning (speaker merge, artifact removal)
             ↓
   LLM agent (Gemini / GPT-4o)
             ↓
   BLOCK 1: SOW   BLOCK 2: MOM   BLOCK 3: Reviewer Questions   BLOCK 4: Evidence Map
             ↓
   .docx template rendering → final documents
             ↓
   Stored in PostgreSQL + file storage
```

---

## Project Structure

```
Auto-SOW/
├── app/
│   │
│   │  ── Phase-1 (core agent) ──────────────────────────────────────────
│   ├── agent.py               LLM orchestration, response parsing
│   ├── models.py              Pydantic: MeetingInput, GenerationResult, EvidenceMapEntry
│   ├── prompts.py             System rule loader + user prompt builder
│   ├── logging_config.py      Structured logging setup
│   ├── api.py                 FastAPI app (mounts all routers)
│   │
│   │  ── Phase-2 modules ─────────────────────────────────────────────
│   ├── routers/
│   │   ├── auth.py            Register, login, /auth/me
│   │   ├── providers.py       OAuth connect, OAuth callback, webhook receiver
│   │   ├── meetings.py        CRUD + trigger generation
│   │   ├── templates.py       Upload .docx templates, list, get
│   │   └── documents.py       Retrieve and download generated files
│   │
│   ├── database/
│   │   ├── connection.py      Async SQLAlchemy engine + session factory
│   │   └── models.py          ORM models (see Database Schema below)
│   │
│   ├── providers/
│   │   ├── base_provider.py   Abstract interface (OAuth, webhooks, recording, transcript)
│   │   ├── zoom_provider.py   Zoom OAuth + webhook parsing + VTT transcript parser
│   │   ├── teams_provider.py  Teams Graph API OAuth + webhook + transcript
│   │   └── google_meet_provider.py  Google OAuth + Workspace Events + Drive recordings
│   │
│   ├── pipeline/
│   │   ├── orchestrator.py        Drives the full recording → transcript + OCR flow
│   │   ├── recording_ingest.py    Download URL → storage backend
│   │   ├── audio_extraction.py    ffmpeg subprocess wrapper → WAV
│   │   ├── asr_transcription.py   Whisper local model or OpenAI Whisper API
│   │   ├── slide_detection.py     OpenCV histogram-diff scene change detection
│   │   ├── frame_extraction.py    Uniform frame sampling fallback
│   │   ├── ocr_processing.py      pytesseract image_to_string per frame
│   │   └── transcript_cleaning.py Speaker merging, artifact removal
│   │
│   ├── templates/
│   │   ├── template_parser.py     Regex scan of .docx for {{FIELD}} placeholders
│   │   └── template_renderer.py   Fill placeholders in runs, export DOCX or PDF
│   │
│   ├── services/
│   │   ├── meeting_service.py     Meeting CRUD (create, get, list, status updates)
│   │   ├── document_service.py    Calls agent, persists output, optional DOCX render
│   │   └── provider_service.py    OAuth token exchange + refresh + connection lookup
│   │
│   ├── workers/
│   │   ├── celery_app.py          Celery factory, queue routing config
│   │   └── tasks.py               download_recording, process_recording, generate_documents
│   │
│   ├── storage/
│   │   ├── base.py                StorageBackend abstract class
│   │   ├── local_storage.py       Filesystem backend (path-traversal protected)
│   │   └── s3_storage.py          AWS S3 backend (boto3)
│   │
│   └── utils/
│       ├── security.py            JWT create/decode, bcrypt hashing, RBAC dependency factory
│       └── metrics.py             Thread-safe counters + latency percentile tracking
│
├── alembic/
│   ├── env.py                     Async Alembic runner
│   └── versions/
│       └── 001_initial_schema.py  Full initial migration (all 6 tables + enums)
│
├── tests/
│   ├── test_agent.py              Agent parsing tests
│   ├── test_api.py                API endpoint tests
│   ├── test_models.py             Pydantic model validation tests
│   ├── test_prompts.py            Prompt building tests
│   ├── test_pipeline.py           Pipeline module unit tests (with mocks)
│   ├── test_providers.py          Provider webhook parsing + VTT parsing tests
│   ├── test_security.py           JWT encode/decode, password hashing, metrics tests
│   ├── test_storage.py            Local storage save/load/delete/traversal tests
│   └── fixtures/                  Sample transcript, SOW template, MOM template
│
├── .cursor/rules/
│   └── enterprise-meeting-documentation-agent.mdc   Agent behaviour rules
│
├── config.py                      Pydantic Settings — all env vars with defaults
├── main.py                        Uvicorn entry point
├── Dockerfile                     Multi-stage build (includes ffmpeg + tesseract)
├── docker-compose.yml             postgres + redis + api + worker-pipeline + worker-generation + flower + migrate
├── alembic.ini
├── requirements.txt
├── pytest.ini
├── .env                           Runtime config (gitignored)
└── .env.example                   Config reference
```

---

## API Endpoints

### Phase-1 (no auth)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Returns `{"status": "ok", "version": "2.0.0"}` |
| `POST` | `/generate` | Generate SOW + MOM — plain text response |
| `POST` | `/generate/json` | Generate SOW + MOM — JSON response |
| `GET` | `/metrics` | Counter + latency snapshot |
| `GET` | `/docs` | Swagger UI |
| `GET` | `/redoc` | ReDoc UI |

### Auth

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/auth/register` | Create organisation + first admin user |
| `POST` | `/auth/token` | Login with email + password → JWT |
| `GET` | `/auth/me` | Current user profile |

### Providers

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/providers/connect/{type}` | Returns OAuth URL for `zoom` / `teams` / `google_meet` |
| `GET` | `/providers/{type}/callback` | Exchanges OAuth code for tokens |
| `POST` | `/providers/webhook/{type}` | Receives provider webhooks; enqueues download task |

### Meetings

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/meetings` | Create a meeting record |
| `GET` | `/meetings` | List meetings for your organisation |
| `GET` | `/meetings/{id}` | Get meeting + status |
| `POST` | `/meetings/{id}/generate` | Enqueue pipeline or generation job |

### Templates

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/templates` | Upload SOW + MOM `.docx` files |
| `GET` | `/templates` | List template sets |
| `GET` | `/templates/{id}` | Get template + detected field list |

### Documents

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/documents/{id}` | Document metadata + storage URL |
| `GET` | `/documents/{id}/download` | Stream raw file |
| `GET` | `/documents/meeting/{id}` | All documents for a meeting |

---

## Database Schema

Six tables, created by `alembic/versions/001_initial_schema.py`:

```
organizations        id, name, slug, timestamps
users                id, org_id, email, hashed_password, role, is_active
template_sets        id, org_id, name, sow_template_path, mom_template_path, sow_fields[], mom_fields[]
meetings             id, org_id, template_set_id, provider_type, provider_meeting_id,
                     status, recording_path, asr_transcript, ocr_results[], error_message, timestamps
processed_meetings   id, meeting_id, asr_latency_ms, ocr_latency_ms, llm_latency_ms, frames_extracted
generated_documents  id, meeting_id, document_type, format, file_path, status_header
provider_connections id, user_id, provider_type, access_token, refresh_token, token_expires_at
```

**Meeting status values:** `scheduled → in_progress → capturing → processing → ready` (or `failed`)

**Document types:** `sow`, `mom`, `reviewer_questions`, `evidence_map`

**Document formats:** `docx`, `pdf`, `json`, `txt`

**User roles:** `admin`, `project_manager`, `legal_reviewer`

---

## Celery Task Queue

Three task functions in `app/workers/tasks.py`:

| Task name | Queue | What it does |
|-----------|-------|--------------|
| `download_recording` | `download` | HTTP stream download → storage; sets `recording_path`; enqueues `process_recording` |
| `process_recording` | `pipeline` | Loads recording from storage; runs `PipelineOrchestrator`; saves transcript + OCR; enqueues `generate_documents` |
| `generate_documents` | `generation` | Builds `MeetingInput`; calls `agent.generate()`; persists `GeneratedDocument` records |

All tasks retry up to 3 times on failure and write error state back to the meeting record.

---

## Agent Output (Phase-1 core)

Every `/generate` call returns exactly four blocks:

```
STATUS: INTERNAL REVIEW REQUIRED — DO NOT SEND

BLOCK 1 — SOW Document
[template fields filled from transcript evidence]

BLOCK 2 — MOM Document
[template fields filled from transcript evidence]

BLOCK 3 — Reviewer Question List
[one question per field marked "Needs Confirmation"]

BLOCK 4 — Internal Evidence Map
[JSON array: field_name, extracted_value, transcript_quote, confidence]
```

Fields with no evidence receive `"Needs Confirmation — Not Found in Meeting Evidence"` — never fabricated values.

If the transcript is too short or empty, the only response is:
```
Insufficient verifiable meeting evidence to generate compliant SOW/MOM.
```

---

## Setup

### Docker (recommended)

```bash
cp .env.example .env
docker-compose up --build -d
docker-compose run migrate        # first time only
```

Services started: `postgres`, `redis`, `api` (port 8000), `worker-pipeline`, `worker-generation`, `flower` (port 5555), `migrate`.

### Local

**System requirements:** Python 3.11+, PostgreSQL, Redis, `ffmpeg`, `tesseract`

```bash
pip install -r requirements.txt
cp .env.example .env              # edit with your DB / Redis / API key
alembic upgrade head
python main.py                    # API on port 8000

# separate terminal
celery -A app.workers.celery_app worker -Q pipeline,download,generation -c 2 -l info
```

---

## Environment Variables

Key variables (full list in `.env.example`):

```bash
# LLM — currently configured for Google Gemini
OPENAI_API_KEY=your-key
OPENAI_API_BASE=https://generativelanguage.googleapis.com/v1beta/openai/
OPENAI_MODEL=gemini-2.0-flash

# Database
DATABASE_URL=postgresql+asyncpg://autosow:autosow@localhost:5432/autosow
DATABASE_URL_SYNC=postgresql://autosow:autosow@localhost:5432/autosow

# Redis
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/0

# Auth
SECRET_KEY=change-me-32-chars-minimum

# Storage  (local = filesystem; s3 = AWS S3)
STORAGE_BACKEND=local
STORAGE_BASE_PATH=./data/storage

# ASR  (false = local Whisper model; true = OpenAI Whisper API)
WHISPER_MODEL=base
USE_OPENAI_WHISPER_API=false

# Pipeline
MAX_FRAMES_PER_RECORDING=50
```

---

## Running Tests

```bash
pytest tests/ -v                               # all tests
pytest tests/test_agent.py -v                  # core agent
pytest tests/test_pipeline.py -v               # pipeline (mocked)
pytest tests/test_providers.py -v              # provider parsing
pytest tests/test_security.py -v               # JWT + metrics
pytest tests/test_storage.py -v                # storage backends
pytest tests/ -v --cov=app --cov-report=html   # with coverage
```

---

## External Dependencies Required at Runtime

| Dependency | Used by | Install |
|-----------|---------|---------|
| `ffmpeg` | `audio_extraction.py` | `apt install ffmpeg` / `brew install ffmpeg` / `choco install ffmpeg` |
| `tesseract` | `ocr_processing.py` | `apt install tesseract-ocr` / `brew install tesseract` |
| `openai-whisper` | `asr_transcription.py` (local mode) | `pip install openai-whisper` |
| PostgreSQL | database | docker-compose or system install |
| Redis | Celery broker | docker-compose or system install |

All other Python dependencies are in `requirements.txt`.

---

## License

MIT — see [LICENSE](LICENSE)
