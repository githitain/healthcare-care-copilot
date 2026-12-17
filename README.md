# Healthcare Care Copilot

Open-source Python care navigation: match **providers** and **facilities** by specialty, **distance**, **budget**, and **insurance network**, with draft **patient proposals**.

## Docs

- Functional: [../ai-ml-python/healthcare-care-copilot-functional-document.md](../ai-ml-python/healthcare-care-copilot-functional-document.md)
- Technical: [../ai-ml-python/healthcare-care-copilot-technical-design-document.md](../ai-ml-python/healthcare-care-copilot-technical-design-document.md)
- **Application overview (business + tech + HF map):** [docs/APPLICATION_OVERVIEW.md](docs/APPLICATION_OVERVIEW.md)
- **IDP, HITL, payer pipelines (enhancement plan):** [docs/ENHANCEMENT_ROADMAP_IDP_HITL_DATA.md](docs/ENHANCEMENT_ROADMAP_IDP_HITL_DATA.md)
- **Same enhancements — open source only:** [docs/ENHANCEMENT_ROADMAP_OPEN_SOURCE.md](docs/ENHANCEMENT_ROADMAP_OPEN_SOURCE.md)
- **Runbook (new machine):** [docs/RUNBOOK.md](docs/RUNBOOK.md)
- **Data & servers:** [docs/DATA_AND_SERVERS.md](docs/DATA_AND_SERVERS.md)
- **Document OCR pipeline (implemented):** [docs/DOCUMENT_PIPELINE.md](docs/DOCUMENT_PIPELINE.md)
- **Use cases & scenarios (incl. OCR):** [docs/USE_CASES_AND_SCENARIOS.md](docs/USE_CASES_AND_SCENARIOS.md)

## Run modes

### 1) Full stack in Docker (Postgres, Redis, Ollama, API, UI)

```bash
docker compose up --build
# API http://localhost:8000  |  UI http://localhost:8501
```

### 2) Local app + data services in Docker (recommended)

```bash
make docker-infra          # or: docker compose up -d postgres redis ollama
cp .env.local.example .env
make install
make run                   # terminal 1
make ui                    # terminal 2 — set API URL http://127.0.0.1:8000
```

### 3) Fully local (SQLite, no Docker)

```bash
pip install -e ".[dev]"
# do not set DATABASE_URL — uses data/processed/copilot.db
uvicorn healthcare_care_copilot.main:app --reload
```

## Features

- Geo + price + network match; TF-IDF/FAISS vectors under `data/indices/`
- PostgreSQL when `DATABASE_URL` set (Docker or local); else SQLite
- LangGraph workflow, proposals (MD/PDF), referral PDF intake, HITL approve

## Health check

`GET /health` reports database, Redis, Ollama, and data paths.

## Tests

```bash
pip install -e ".[db,dev]"
pytest
```

## Optional Hugging Face

`configs/models.yaml` → `enable_hf: true`, then `pip install -e ".[ml]"`.