# Implementation status

| Sprint | Status | Deliverable |
|--------|--------|-------------|
| 0 — Bootstrap | **Done** | Repo, configs, sample data, Docker, Makefile |
| 1 — Geo/price match | **Done** | `MatchPipeline`, rank weights, relax policy |
| 2 — Vectors | **Done** | TF-IDF / optional ST + FAISS fallback, `/admin/reindex` |
| 3 — Proposal + UI | **Done** | Markdown + ReportLab PDF, Streamlit (4 tabs incl. Document OCR) |
| 4 — PDF/safety/NER | **Done** | Referral upload, keyword safety, rule NER, PII redact |
| 5 — RAG/Ollama | **Done** | `rag/llm.py` grounded explanation (Ollama optional) |
| 6 — LangGraph/DB | **Done** | SQLite/Postgres persist, HITL approve API, LangGraph graph |
| 7 — Eval/ops | **Done** | `eval/match_metrics.py`, Prefect stub, pytest integration |
| 8 — Document OCR | **Done** | MinIO/local blob store, `/v1/documents`, Celery worker, Tesseract + PDF |

**Scenarios:** [USE_CASES_AND_SCENARIOS.md](./USE_CASES_AND_SCENARIOS.md)  
**Pipeline detail:** [DOCUMENT_PIPELINE.md](./DOCUMENT_PIPELINE.md)

---

## API surface

| Method | Path |
|--------|------|
| GET | `/health`, `/ready` |
| POST | `/v1/match` |
| POST | `/v1/care-requests` (multipart + optional PDF — legacy inline extract) |
| POST | `/v1/documents` (PDF/image → OCR pipeline) |
| GET | `/v1/documents/{job_id}` |
| POST | `/v1/documents/{job_id}/process` |
| POST | `/v1/documents/{job_id}/review` |
| POST | `/v1/documents/{job_id}/submit-care-request` |
| GET | `/v1/proposals/{id}/markdown`, `/pdf` |
| POST | `/v1/proposals/{id}/approve` |
| POST | `/v1/feedback` |
| POST | `/v1/admin/reindex` |

---

## Document OCR — code map

| Area | Path |
|------|------|
| API | `src/healthcare_care_copilot/api/v1/documents.py` |
| Pipeline | `src/healthcare_care_copilot/documents/` |
| Storage | `src/healthcare_care_copilot/storage/` |
| Workers | `src/healthcare_care_copilot/workers/` |
| Jobs DB | `persistence/models.py` → `DocumentJobModel`, `persistence/document_jobs.py` |
| Config | `configs/documents.yaml`, `ocr.yaml`, `hitl.yaml` |
| UI | `ui/streamlit/app.py` — **Document OCR** tab |
| Tests | `tests/unit/test_document_pipeline.py`, `tests/integration/test_document_api.py` |

---

## Streamlit tabs

| Tab | Function |
|-----|----------|
| Patient intake | `POST /v1/care-requests` |
| Document OCR | `POST /v1/documents`, poll job |
| Match JSON | `POST /v1/match` |
| HITL approve | `POST /v1/proposals/{id}/approve` |

---

## Docker services (Path B)

| Service | Port |
|---------|------|
| api | 8000 |
| ui | 8501 |
| postgres | 5432 |
| redis | 6379 |
| ollama | 11434 |
| minio | 9000 (API), 9001 (console) |
| celery-worker | — (consumes `documents` queue) |

---

## Optional HF

Set `enable_hf: true` in `configs/models.yaml` and `pip install -e ".[ml]"`.

---

## Optional OCR / async

```bash
pip install -e ".[ocr,worker,storage]"
```

---

## Run

## Documentation index (`docs/`)

| File | Contents |
|------|----------|
| [APPLICATION_OVERVIEW.md](./APPLICATION_OVERVIEW.md) | Business + technical overview |
| [USE_CASES_AND_SCENARIOS.md](./USE_CASES_AND_SCENARIOS.md) | UC + DOC scenarios |
| [DOCUMENT_PIPELINE.md](./DOCUMENT_PIPELINE.md) | OCR architecture & API |
| [RUNBOOK.md](./RUNBOOK.md) | Setup paths A/B/C |
| [DATA_AND_SERVERS.md](./DATA_AND_SERVERS.md) | Docker vs local |
| [ENHANCEMENT_ROADMAP_OPEN_SOURCE.md](./ENHANCEMENT_ROADMAP_OPEN_SOURCE.md) | Future OSS phases |
| [ENHANCEMENT_ROADMAP_IDP_HITL_DATA.md](./ENHANCEMENT_ROADMAP_IDP_HITL_DATA.md) | Azure / enterprise track |

## Run

See [RUNBOOK.md](./RUNBOOK.md) and [DATA_AND_SERVERS.md](./DATA_AND_SERVERS.md):

- `docker compose up --build` — full stack including MinIO + worker  
- `docker compose up -d postgres redis ollama` + local API — sync OCR to disk  
- No `DATABASE_URL` — SQLite under `data/processed/copilot.db`

Specs: `healthcare-care-copilot-functional-document.md`, `healthcare-care-copilot-technical-design-document.md` (repo root).

---

*Last updated: 2025-11-24.*