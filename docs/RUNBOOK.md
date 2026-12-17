# Healthcare Care Copilot — Runbook (new machine)

Step-by-step guide to run the application on a **fresh laptop or workstation**.  
Choose **Path A** (recommended for development), **Path B** (everything in Docker), or **Path C** (Python only, no Docker).

**Project directory (after clone):**

```text
hitain_repo/healthcare-care-copilot/
```

Related: [DATA_AND_SERVERS.md](./DATA_AND_SERVERS.md) | [IMPLEMENTATION_STATUS.md](./IMPLEMENTATION_STATUS.md) | [DOCUMENT_PIPELINE.md](./DOCUMENT_PIPELINE.md) | [USE_CASES_AND_SCENARIOS.md](./USE_CASES_AND_SCENARIOS.md)

---

## 0. Prerequisites

| Tool | Version | Required for |
|------|---------|--------------|
| **Python** | **3.11+** (`python3 --version`) | Paths A, B, C |
| **pip** | Latest | Installing the package |
| **Git** | Any | Clone repo |
| **Docker Desktop** (or Docker Engine + Compose v2) | Current | Paths A, B (Postgres, Redis, Ollama, optional MinIO) |
| **curl** or browser | — | Smoke tests |

**Optional**

| Tool | Purpose |
|------|---------|
| **jq** | Pretty JSON in terminal |
| **Ollama** on host | Path C only if you want LLM text without Docker |
| **Tesseract OCR** | Path A/C image OCR (`brew install tesseract` / `apt install tesseract-ocr`) |
| **MinIO** (via Docker) | Object storage for documents; included in Path B compose |

**macOS notes**

```bash
# Install Python 3.11+ (if missing): Homebrew
brew install python@3.11
# Docker: install Docker Desktop from docker.com
```

**Linux notes**

```bash
sudo apt update && sudo apt install -y python3.11 python3.11-venv docker.io docker-compose-plugin
```

---

## 1. Get the code

```bash
cd /path/to/your/workspace
git clone <your-repo-url> hitain_repo
cd hitain_repo/healthcare-care-copilot
```

If you already have the monorepo, only:

```bash
cd /path/to/hitain_repo/healthcare-care-copilot
```

---

## 2. Python virtual environment (Paths A & C — local API)

Run these from **`healthcare-care-copilot/`** (project root).

### 2.1 Create and activate venv

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

You should see `(.venv)` in your shell prompt.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2.2 Upgrade pip

```bash
python -m pip install --upgrade pip
```

### 2.3 Install the application

**Path A — local API + Docker Postgres (recommended)**

```bash
pip install -e ".[db,ui,dev,ocr]"
```

**Path C — local only, SQLite (minimal)**

```bash
pip install -e ".[dev,ocr]"
```

**Optional: Hugging Face models (heavy download)**

```bash
pip install -e ".[db,ui,dev,ml,ocr]"
# Then set enable_hf: true in configs/models.yaml
```

**Optional: async documents + MinIO (local API)**

```bash
pip install -e ".[db,ui,dev,ocr,worker,storage]"
# Start redis (+ optional minio) via docker compose; set S3_* and USE_ASYNC_DOCUMENTS in .env
```

### 2.4 Verify import

```bash
python -c "from healthcare_care_copilot.main import app; print('OK', app.title)"
```

---

## 3. Choose a run path

| Path | Python venv | Docker | Database | Best for |
|------|-------------|--------|----------|----------|
| **A** | Yes (API + UI on host) | Postgres, Redis, Ollama (optional MinIO) | PostgreSQL | Day-to-day development |
| **B** | No (API in container) | Full stack (+ MinIO, Celery worker) | PostgreSQL | Demo / prod-like + OCR async |
| **C** | Yes | None | SQLite file | Quick try, sync OCR to disk |

---

# Path A — Local Python app + Docker data services (recommended)

## A.1 Start infrastructure containers

From project root:

```bash
docker compose up -d postgres redis ollama
```

Wait until healthy (about 10–30 seconds):

```bash
docker compose ps
```

Expected: `postgres`, `redis`, `ollama` **running**.

## A.2 Configure environment for local API

```bash
cp .env.local.example .env
```

`.env` should contain (defaults in the example file):

```text
DATA_DIR=./data/sample
DATABASE_URL=postgresql+psycopg://copilot:copilot@localhost:5432/care_copilot
REDIS_URL=redis://localhost:6379/0
OLLAMA_BASE_URL=http://localhost:11434
HF_HOME=./models/hf/hf_cache
```

**Document OCR (Path A, sync):** leave `S3_ENDPOINT` unset — files go to `data/processed/uploads/`.

**Optional async + MinIO (Path A):**

```bash
docker compose up -d postgres redis ollama minio
```

Add to `.env`:

```text
S3_ENDPOINT=http://localhost:9000
S3_ACCESS_KEY=minioadmin
S3_SECRET_KEY=minioadmin
USE_ASYNC_DOCUMENTS=true
```

Run Celery in **Terminal 3**:

```bash
celery -A healthcare_care_copilot.workers.tasks:celery worker -Q documents -l info
```

## A.3 (Optional) Pull Ollama model

```bash
docker exec -it care-copilot-ollama ollama pull llama3.2
```

Without this, the API still works; LLM explanations use templates.

## A.4 Build vector index (first run)

With venv activated:

```bash
python scripts/seed_sample_data.py
python scripts/build_vector_index.py
```

## A.5 Start the API

**Terminal 1** (venv active):

```bash
cd /path/to/healthcare-care-copilot
source .venv/bin/activate
uvicorn healthcare_care_copilot.main:app --reload --host 0.0.0.0 --port 8000
```

Or:

```bash
make run
```

**Verify**

```bash
curl -s http://127.0.0.1:8000/health | python -m json.tool
```

Check: `"status": "ok"`, `database.ok: true`, `data.ready_data: true`.

API docs: http://127.0.0.1:8000/docs

## A.6 Start Streamlit UI

**Terminal 2** (venv active):

```bash
cd /path/to/healthcare-care-copilot
source .venv/bin/activate
streamlit run ui/streamlit/app.py
```

Open: http://localhost:8501  
Sidebar **API URL**: `http://127.0.0.1:8000`

Tabs: **Patient intake** | **Document OCR** | **Match JSON** | **HITL approve**

Or:

```bash
make ui
```

## A.7 Sample match (curl)

```bash
curl -s -X POST http://127.0.0.1:8000/v1/match \
  -H "Content-Type: application/json" \
  -d '{
    "complaint_text": "Knee pain sports injury need orthopedist",
    "pincode": "411057",
    "max_radius_km": 15,
    "budget_consult_min_inr": 300,
    "budget_consult_max_inr": 800,
    "insurer_code": "STAR",
    "preference": "balanced"
  }' | python -m json.tool
```

## A.7b Document OCR (curl)

Upload a referral PDF (sync):

```bash
curl -s -X POST http://127.0.0.1:8000/v1/documents \
  -F "file=@/path/to/referral.pdf" \
  -F "async_process=false" | python -m json.tool
```

Poll job (replace `JOB_ID`):

```bash
curl -s http://127.0.0.1:8000/v1/documents/JOB_ID | python -m json.tool
```

Submit care request from document:

```bash
curl -s -X POST "http://127.0.0.1:8000/v1/documents/JOB_ID/submit-care-request" \
  -F "complaint_text=Knee pain need orthopedist" \
  -F "pincode=411057" \
  -F "max_radius_km=15" \
  -F "budget_consult_min_inr=300" \
  -F "budget_consult_max_inr=800" \
  -F "insurer_code=STAR" \
  -F "preference=balanced" \
  -F "relax_consent=false" | python -m json.tool
```

See scenarios **DOC-01 … DOC-11** in [USE_CASES_AND_SCENARIOS.md](./USE_CASES_AND_SCENARIOS.md).

## A.8 Run tests

```bash
pytest -q
python eval/match_metrics.py
```

## A.9 Stop

```bash
# Ctrl+C in API and Streamlit terminals
docker compose stop postgres redis ollama
# Or: docker compose down   (keeps volumes)
```

---

# Path B — Full stack in Docker (no local venv required)

## B.1 Start everything

```bash
cd /path/to/healthcare-care-copilot
docker compose up --build
```

First build may take several minutes.

## B.2 URLs

| Service | URL |
|---------|-----|
| API | http://localhost:8000 |
| API docs | http://localhost:8000/docs |
| Streamlit | http://localhost:8501 |
| MinIO console | http://localhost:9001 (`minioadmin` / `minioadmin`) |
| Postgres | `localhost:5432` (user `copilot`, password `copilot`, db `care_copilot`) |

## B.3 Ollama model (first time)

In another terminal:

```bash
docker exec -it care-copilot-ollama ollama pull llama3.2
```

## B.4 Health check

```bash
curl -s http://127.0.0.1:8000/health
```

## B.5 Build index inside API container (if empty results)

```bash
docker exec -it care-copilot-api python scripts/build_vector_index.py
```

## B.5b Verify document worker

```bash
docker compose ps    # expect celery-worker running
docker compose logs celery-worker --tail 30
```

Upload via UI **Document OCR** tab or curl (section A.7b).

## B.6 Stop

```bash
docker compose down
# Add -v only if you want to delete DB volumes: docker compose down -v
```

---

# Path C — Fully local (SQLite, no Docker)

## C.1 Venv and install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## C.2 Do not set DATABASE_URL

Either skip `.env` or ensure `DATABASE_URL` is **not** set.  
The app uses:

```text
data/processed/copilot.db
```

## C.3 Build index and run API

```bash
python scripts/build_vector_index.py
uvicorn healthcare_care_copilot.main:app --reload
```

## C.4 UI (optional)

```bash
pip install streamlit
streamlit run ui/streamlit/app.py
```

Redis/Ollama checks in `/health` may show not configured; matching still works.

---

## 4. Makefile shortcuts

From project root (venv active for `run` / `ui`):

| Command | Action |
|---------|--------|
| `make install` | `pip install -e ".[db,ui,dev]"` |
| `make docker-infra` | Start postgres + redis + ollama only (add `minio` manually if needed) |
| `make docker-up` | Full stack detached |
| `make docker-down` | `docker compose down` |
| `make run` | Uvicorn with reload |
| `make ui` | Streamlit |
| `make test` | `pytest -q` |

---

## 5. Environment variables reference

| Variable | Path A example | Path B (in compose) | Path C |
|----------|----------------|---------------------|--------|
| `DATA_DIR` | `./data/sample` | `/app/data/sample` | default |
| `DATABASE_URL` | `postgresql+psycopg://copilot:copilot@localhost:5432/care_copilot` | `...@postgres:5432/...` | unset → SQLite |
| `REDIS_URL` | `redis://localhost:6379/0` | `redis://redis:6379/0` | unset |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | `http://ollama:11434` | optional |
| `HF_HOME` | `./models/hf/hf_cache` | `/app/models/hf/hf_cache` | default |
| `S3_ENDPOINT` | unset (local disk) | `http://minio:9000` | unset → `data/processed/uploads/` |
| `S3_ACCESS_KEY` / `S3_SECRET_KEY` | — | `minioadmin` | — |
| `USE_ASYNC_DOCUMENTS` | `false` (typical Path A) | `true` | `false` |

---

## 6. Data files on disk (new machine checklist)

After first successful run, these should exist:

```text
healthcare-care-copilot/
  data/
    sample/*.csv          # committed sample master data
    indices/faiss/      # created by build_vector_index
    processed/
      copilot.db        # SQLite (Path C) OR proposals + optional sqlite
      proposals/        # *.md, *.pdf
      uploads/          # document OCR when S3_ENDPOINT unset
  models/hf/hf_cache/     # HF downloads (optional)
```

---

## 7. Troubleshooting

### `ModuleNotFoundError: healthcare_care_copilot`

```bash
source .venv/bin/activate
pip install -e ".[db,ui,dev]"
export PYTHONPATH=src   # only if not using editable install
```

### API cannot connect to Postgres (`connection refused`)

1. `docker compose ps` — is `postgres` healthy?  
2. Path A: `DATABASE_URL` must use **`localhost`**, not `postgres`.  
3. Path B: API must use hostname **`postgres`** (set in compose; do not override with `.env.local` inside container).

### `pip install` SSL certificate errors

Corporate proxy / custom CA: configure pip trust or use a trusted network.  
Try:

```bash
pip install --trusted-host pypi.org --trusted-host files.pythonhosted.org -e ".[db,ui,dev]"
```

### Port already in use (8000 / 8501 / 5432)

```bash
lsof -i :8000    # macOS/Linux
```

Change uvicorn port: `uvicorn ... --port 8001`

### Empty provider list / no match

```bash
python scripts/build_vector_index.py
curl -X POST http://127.0.0.1:8000/v1/admin/reindex
```

### Ollama `ok: false` in `/health`

Optional for core matching. Pull model (Path A/B steps above) or ignore.

### Emergency safety test

```bash
curl -s -X POST http://127.0.0.1:8000/v1/match \
  -H "Content-Type: application/json" \
  -d '{"complaint_text":"severe chest pain","pincode":"411057","max_radius_km":15,"budget_consult_min_inr":0,"budget_consult_max_inr":1000}' 
```

Expect `emergency_blocked` and no providers.

### Document OCR: `failed` or empty text on images

1. Install **Tesseract**: `brew install tesseract` or `apt install tesseract-ocr`.  
2. `pip install -e ".[ocr]"`.  
3. Docker API image already includes `tesseract-ocr`.

### Document job stuck `pending`

1. `USE_ASYNC_DOCUMENTS=true` requires **Redis** and **celery-worker**.  
2. Path A: run Celery worker (section A.2). Path B: `docker compose ps celery-worker`.

### MinIO connection errors

1. Path A: `S3_ENDPOINT=http://localhost:9000` (not `minio` hostname).  
2. Path B: use compose defaults; do not override with host `.env` inside container.

---

## 8. Daily developer workflow (Path A)

```bash
cd healthcare-care-copilot
source .venv/bin/activate
docker compose up -d postgres redis ollama
uvicorn healthcare_care_copilot.main:app --reload
# new terminal
source .venv/bin/activate
streamlit run ui/streamlit/app.py
```

---

## 9. Documentation map

| Doc | Location |
|-----|----------|
| Functional spec | `../ai-ml-python/healthcare-care-copilot-functional-document.md` or copy in repo |
| Technical design | `../ai-ml-python/healthcare-care-copilot-technical-design-document.md` |
| Data / Docker layout | [DATA_AND_SERVERS.md](./DATA_AND_SERVERS.md) |
| Document OCR pipeline | [DOCUMENT_PIPELINE.md](./DOCUMENT_PIPELINE.md) |
| Use cases & scenarios | [USE_CASES_AND_SCENARIOS.md](./USE_CASES_AND_SCENARIOS.md) |
| This runbook | [RUNBOOK.md](./RUNBOOK.md) |

---

## 10. Quick reference — one-page commands (Path A)

```bash
cd healthcare-care-copilot
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[db,ui,dev,ocr]"
docker compose up -d postgres redis ollama
cp .env.local.example .env
python scripts/build_vector_index.py
uvicorn healthcare_care_copilot.main:app --reload
# separate terminal: streamlit run ui/streamlit/app.py
```

**Done.** API: http://127.0.0.1:8000/docs | UI: http://localhost:8501