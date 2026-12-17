# Data sources and servers — Docker vs local

Includes **document OCR** services: **MinIO** (optional), **Celery worker**, local upload directory.

**Related:** [RUNBOOK.md](./RUNBOOK.md) | [DOCUMENT_PIPELINE.md](./DOCUMENT_PIPELINE.md)

---

## What runs where

| Component | Role | Full Docker (`docker compose up`) | Local app + Docker infra |
|-----------|------|-----------------------------------|---------------------------|
| **PostgreSQL** | Care requests, matches, proposals, **document_jobs**, audit | Container `postgres` :5432 | Same; app uses `localhost:5432` |
| **Redis** | Celery broker; health check | Container `redis` :6379 | `localhost:6379` |
| **MinIO** | S3-compatible raw document blobs | Container `minio` :9000 / :9001 | Optional: `localhost:9000` when container up |
| **Celery worker** | Async `documents` queue | Container `celery-worker` | Host: `celery -A healthcare_care_copilot.workers.tasks:celery worker -Q documents` |
| **Ollama** | Local LLM explanations | Container `ollama` :11434 | `localhost:11434` |
| **FastAPI** | REST API | Container `api` :8000 | Host: `uvicorn healthcare_care_copilot.main:app` |
| **Streamlit** | UI (incl. Document OCR tab) | Container `ui` :8501 | Host: `streamlit run ui/streamlit/app.py` |
| **Master CSV data** | Providers, fees, network | Volume `./data` → `/app/data` | `./data/sample/*.csv` on host |
| **FAISS / vectors** | Semantic index files | `./data/indices/faiss` on volume | Same path on host |
| **Proposals** | `.md` / `.pdf` | `./data/processed/proposals` | Same |
| **Document uploads (local mode)** | Raw files when `S3_ENDPOINT` unset | `./data/processed/uploads` on volume | Same on host |
| **HF cache** | Model weights | Volume `./models/hf` | `./models/hf/hf_cache` |
| **Golden record** | In-memory Pandas | Inside `api` process | Inside local Python process |

**Fallback:** If `DATABASE_URL` is unset, the app uses **SQLite** at `data/processed/copilot.db` (includes `document_jobs` table).

---

## Document storage modes

| Mode | When | Where files live |
|------|------|------------------|
| **Local disk** | `S3_ENDPOINT` empty | `data/processed/uploads/` (keys sanitized in filenames) |
| **MinIO** | `S3_ENDPOINT` set (Docker `.env.docker`) | Bucket `care-documents` (see `configs/documents.yaml`) |

---

## Processing modes

| Mode | When | Behavior |
|------|------|----------|
| **Sync** | Default; `USE_ASYNC_DOCUMENTS=false` | `POST /v1/documents` blocks until extract finishes |
| **Async** | `USE_ASYNC_DOCUMENTS=true` + Redis + worker running | Returns `pending`; worker updates job row |

---

## Mode A — Everything in Docker

```bash
cd healthcare-care-copilot
docker compose up --build
```

| Service | URL |
|---------|-----|
| API | http://localhost:8000 |
| UI | http://localhost:8501 |
| MinIO console | http://localhost:9001 (`minioadmin` / `minioadmin`) |
| Postgres | `localhost:5432` (user/db: `copilot` / `care_copilot`) |

Env for API/worker: compose + `.env.docker` (`S3_*`, `USE_ASYNC_DOCUMENTS=true`).

---

## Mode B — Local application, data services in Docker (recommended dev)

**Match + sync OCR (no MinIO):**

```bash
docker compose up -d postgres redis ollama
cp .env.local.example .env
pip install -e ".[db,ui,dev,ocr]"
# macOS: brew install tesseract
uvicorn healthcare_care_copilot.main:app --reload
streamlit run ui/streamlit/app.py
```

**Optional MinIO + async on host API:**

```bash
docker compose up -d postgres redis ollama minio
# In .env:
# S3_ENDPOINT=http://localhost:9000
# S3_ACCESS_KEY=minioadmin
# S3_SECRET_KEY=minioadmin
# USE_ASYNC_DOCUMENTS=true
pip install -e ".[db,ui,dev,ocr,worker,storage]"
celery -A healthcare_care_copilot.workers.tasks:celery worker -Q documents -l info
```

---

## Mode C — Fully local (no Docker)

```bash
pip install -e ".[dev,ocr]"
# No DATABASE_URL → SQLite; uploads → data/processed/uploads/
uvicorn healthcare_care_copilot.main:app --reload
```

Redis/Ollama/MinIO checks in `/health` may show not configured; **sync document OCR** still works on local disk.

---

## Persistent volumes (Docker named volumes)

| Volume | Stores |
|--------|--------|
| `postgres_data` | PostgreSQL files (incl. `document_jobs`) |
| `redis_data` | Redis AOF/RDB |
| `ollama_data` | Downloaded models |
| `minio_data` | Raw PDF/image objects |

Bind mounts (`./data`, `./models/hf`, `./configs`) stay on your project folder and are shared between host and containers.

---

## Environment variables (document-related)

| Variable | Example | Purpose |
|----------|---------|---------|
| `S3_ENDPOINT` | `http://localhost:9000` or `http://minio:9000` | MinIO API |
| `S3_ACCESS_KEY` | `minioadmin` | MinIO user |
| `S3_SECRET_KEY` | `minioadmin` | MinIO password |
| `S3_REGION` | `us-east-1` | boto3 region (MinIO accepts default) |
| `USE_ASYNC_DOCUMENTS` | `true` | Prefer Celery when Redis available |
| `REDIS_URL` | `redis://localhost:6379/0` | Broker for async jobs |

---

## Pull Ollama model (first time)

```bash
docker exec -it care-copilot-ollama ollama pull llama3.2
```

---

## Initialize MinIO bucket (optional script)

With `S3_*` set:

```bash
python scripts/init_minio_buckets.py
```

---

*Last updated: 2025-11-24 — Sprint 8 document OCR.*