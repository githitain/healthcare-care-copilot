# Document pipeline (OSS OCR / PDF)

Production-oriented **open-source** intake for referrals: **PDF** (digital) and **images** (scanned referrals), with optional **MinIO**, **Celery**, and **HITL** review before match.

**Scenarios:** [USE_CASES_AND_SCENARIOS.md](./USE_CASES_AND_SCENARIOS.md) (DOC-01 … DOC-11)  
**Run:** [RUNBOOK.md](./RUNBOOK.md) | **Services:** [DATA_AND_SERVERS.md](./DATA_AND_SERVERS.md)

---

## Architecture

```text
POST /v1/documents
        │
        ▼
┌───────────────┐     ┌─────────────────────────────────────┐
│ BlobStore     │     │ document_jobs (Postgres / SQLite)    │
│ MinIO or disk │────▶│ pending → processing → completed/…   │
└───────┬───────┘     └─────────────────────────────────────┘
        │
        ▼
┌───────────────────────────────────────────────────────────┐
│ documents.pipeline (sync or Celery: workers.tasks)         │
│  classify → pdf_digital | ocr/tesseract → pii → NER        │
│  validate/extraction_rules → hitl thresholds               │
└───────────────────────────┬───────────────────────────────┘
                            ▼
              POST /review (optional) → submit-care-request
                            ▼
              LangGraph + MatchPipeline (existing core)
```

---

## Processing steps

| Step | Module | Technology |
|------|--------|------------|
| 1. Upload validate | `api/v1/documents.py` | `configs/documents.yaml` (MIME, max size) |
| 2. Store raw bytes | `storage/blob_store.py` | MinIO (`boto3`) or `data/processed/uploads/` |
| 3. Dispatch | `workers/dispatch.py` | Sync default; Celery if Redis + `USE_ASYNC_DOCUMENTS` |
| 4. Classify | `documents/classify.py` | PDF vs image |
| 5. Extract text | `documents/pdf_digital.py`, `documents/ocr/tesseract.py` | pdfplumber, Tesseract |
| 6. Redact PII | `hf/pii_detector.py` | Regex / rules (Presidio optional later) |
| 7. NER hints | `hf/referral_ner.py` | Rule patterns → `entities` |
| 8. Score + HITL | `validate/extraction_rules.py` | `configs/hitl.yaml`, `configs/ocr.yaml` |
| 9. Merge intake | `documents/merge_to_request.py` | Into complaint for match |
| 10. Persist | `persistence/document_jobs.py` | `DocumentJobModel` |

---

## API reference

| Method | Path | Description |
|--------|------|-------------|
| POST | `/v1/documents` | Multipart `file`; form `async_process` (optional) |
| GET | `/v1/documents/{job_id}` | Status, `extracted_text`, `extraction` JSON |
| POST | `/v1/documents/{job_id}/process` | Re-run pipeline |
| POST | `/v1/documents/{job_id}/review` | `corrected_text`, `approve` — HITL field fix |
| POST | `/v1/documents/{job_id}/submit-care-request` | Form: complaint, pincode, budget, … → match graph |

**Legacy (still supported):** `POST /v1/care-requests` with `referral_pdf` — inline pdfplumber only (no job record).

---

## Configuration

| File | Keys | Purpose |
|------|------|---------|
| `configs/documents.yaml` | `allowed_content_types`, `max_upload_bytes`, `default_bucket` | Upload policy |
| `configs/ocr.yaml` | `tesseract_langs`, `min_text_chars_for_success` | OCR quality |
| `configs/hitl.yaml` | `overall_confidence_threshold` | **needs_review** gate |

**Environment** (see [DATA_AND_SERVERS.md](./DATA_AND_SERVERS.md)):

| Variable | Effect |
|----------|--------|
| `S3_ENDPOINT`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` | MinIO / S3 storage |
| `USE_ASYNC_DOCUMENTS` | Prefer Celery when Redis available |
| `REDIS_URL` | Celery broker (and health check) |

---

## Install profiles

```bash
# Minimum OCR on host
pip install -e ".[db,dev,ocr]"
# macOS: brew install tesseract

# Async + object storage (Docker Path B)
pip install -e ".[db,ui,dev,ocr,worker,storage]"
```

---

## Docker (full stack)

Services: **postgres**, **redis**, **minio**, **ollama**, **api**, **ui**, **celery-worker**.

```bash
docker compose up --build
```

| URL | Service |
|-----|---------|
| http://localhost:8000/docs | API |
| http://localhost:8501 | Streamlit (tab **Document OCR**) |
| http://localhost:9001 | MinIO console (`minioadmin` / `minioadmin`) |

---

## Local sync (no MinIO)

```bash
uvicorn healthcare_care_copilot.main:app --reload
```

Uploads land under `data/processed/uploads/` (keys mapped to safe filenames).

**Smoke test:**

```bash
curl -s -X POST http://127.0.0.1:8000/v1/documents \
  -F "file=@/path/to/referral.pdf" \
  -F "async_process=false" | python -m json.tool
```

---

## UI

Streamlit **Document OCR** tab: upload → job JSON → refresh by `job_id`.  
Full match from document: use API `submit-care-request` or extend UI (curl examples in [RUNBOOK.md](./RUNBOOK.md)).

---

## Database

Table **`document_jobs`**: `job_id`, `status`, `filename`, `content_type`, `storage_key`, `storage_uri`, `extracted_text`, `extraction_json`, `care_request_id`, `error_message`.

Created automatically via SQLAlchemy `init_db()` on API startup.

---

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| Image upload **failed** | Install tesseract; `pip install -e ".[ocr]"` |
| Stuck **pending** | Start `celery-worker`; check Redis |
| MinIO errors | Set `S3_*` or unset endpoint for local disk |
| **needs_review** always | Short OCR text — correct via `/review` or lower threshold in `hitl.yaml` (dev only) |

---

## Roadmap (not yet implemented)

PaddleOCR, LayoutLM/Donut, unstructured partitioner, Presidio analyzer, LangGraph `interrupt` on document node, Label Studio export — see [ENHANCEMENT_ROADMAP_OPEN_SOURCE.md](./ENHANCEMENT_ROADMAP_OPEN_SOURCE.md).

---

*Last updated: 2025-11-24 — Sprint 8.*