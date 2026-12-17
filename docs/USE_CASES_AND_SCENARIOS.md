# Use cases and scenarios — including document OCR

Functional scenarios for **Healthcare Care Copilot**, with **document / OCR intake** aligned to the implemented OSS pipeline ([DOCUMENT_PIPELINE.md](./DOCUMENT_PIPELINE.md)).

**Related:** [APPLICATION_OVERVIEW.md](./APPLICATION_OVERVIEW.md) | [RUNBOOK.md](./RUNBOOK.md) | [IMPLEMENTATION_STATUS.md](./IMPLEMENTATION_STATUS.md)

---

## Personas

| Persona | Goal with documents |
|---------|---------------------|
| **Referral coordinator** | Upload referral PDF or phone photo → review extraction → submit care request |
| **Patient / caregiver** | Optional: same via UI “Document OCR” tab |
| **Data steward** | Monitor failed/low-confidence jobs; tune `configs/hitl.yaml` |

---

## Document / OCR scenarios (implemented)

| ID | Scenario | Trigger | Steps | Expected outcome | API / UI |
|----|----------|---------|-------|------------------|----------|
| **DOC-01** | Digital referral PDF | Coordinator uploads searchable PDF | Upload → sync extract → NER → match | `status: completed` or `needs_review`; text in `extraction` | `POST /v1/documents`; Streamlit **Document OCR** |
| **DOC-02** | Scanned referral (photo) | Upload PNG/JPEG of referral | Tesseract OCR → PII redact → NER | Specialty hints in `entities`; low text → **needs_review** | Same; requires `pip install -e ".[ocr]"` + **tesseract** binary |
| **DOC-03** | Async heavy batch | `async_process=true` or `USE_ASYNC_DOCUMENTS=true` | Upload returns `pending`; Celery worker processes | Poll `GET /v1/documents/{id}` until `completed` | Docker: `celery-worker` + Redis |
| **DOC-04** | Low-confidence HITL | OCR noise / short text | Job stays **needs_review** | Coordinator calls **review** then **submit-care-request** | `POST .../review`, `POST .../submit-care-request` |
| **DOC-05** | Reprocess after fix | Bad first pass | `POST .../process` | Updated `extraction` and status | Admin / coordinator |
| **DOC-06** | MinIO object storage | `S3_ENDPOINT` set (Docker) | Raw blob in bucket `care-documents` | Audit via `storage_uri` on job row | Path B full compose |
| **DOC-07** | Local disk storage | No `S3_ENDPOINT` | File under `data/processed/uploads/` | Same job API; no MinIO required | Path A/C default |
| **DOC-08** | Document → full match | After extract (+ optional review) | `submit-care-request` merges text → LangGraph → match | `care_request_id`, `graph` in response | Multipart form on submit endpoint |
| **DOC-09** | Legacy quick PDF on intake | Patient tab with PDF only | `POST /v1/care-requests` still uses **pdfplumber** inline | Single call; no `document_job` row | Streamlit **Patient intake** |
| **DOC-10** | Unsupported file type | e.g. `.docx` | `415` Unsupported content type | User must convert to PDF/image | `configs/documents.yaml` allowlist |
| **DOC-11** | Oversized upload | File > `max_upload_bytes` | `413` File too large | Reduce size or raise config (ops) | `configs/documents.yaml` |

### Document job statuses

| Status | Meaning | Coordinator action |
|--------|---------|---------------------|
| `pending` | Queued (async only) | Wait; poll GET |
| `processing` | Worker running | Wait |
| `completed` | Confidence OK | Submit care request or proceed to match |
| `needs_review` | Low confidence or short text | Review tab / `POST .../review` |
| `failed` | OCR/extract error | Re-upload or reprocess; check logs |

---

## Core match scenarios (unchanged; document-enriched)

| ID | Scenario | Document link |
|----|----------|----------------|
| **UC-01** | Self-serve match (text intake) | Optional: merge referral via DOC-08 |
| **UC-02** | Referral PDF upload | **Prefer DOC-01/DOC-02** via `/v1/documents`; UC-02 legacy via `/v1/care-requests` |
| **UC-03** | Facility capability match | Complaint may include OCR specialty hints |
| **UC-04** | Insurance-aware match | Same |
| **UC-05** | Multilingual intake | OCR English-first; translation roadmap |
| **UC-10** | Emergency safety block | Runs after merged complaint on submit-care-request |
| **UC-13** | Relax budget/radius | Applies on submit-care-request form fields |
| **UC-14** | HITL proposal approve | Separate from document review (`/v1/proposals/{id}/approve`) |

---

## End-to-end flows

### Flow A — Coordinator (recommended): document then match

```text
Upload PDF/image → POST /v1/documents
       ↓
GET /v1/documents/{job_id}  (status + extraction)
       ↓
[if needs_review] POST /v1/documents/{job_id}/review
       ↓
POST /v1/documents/{job_id}/submit-care-request
       ↓
Match + proposal + optional POST /v1/proposals/{id}/approve
```

### Flow B — Quick demo: single multipart call

```text
POST /v1/care-requests  (complaint + optional referral_pdf)
       ↓
LangGraph → match (no document_jobs table)
```

### Flow C — Streamlit

| Tab | Flow |
|-----|------|
| **Patient intake** | Flow B |
| **Document OCR** | Upload → job id → refresh → (API) submit-care-request |
| **HITL approve** | Proposal approval only |

---

## Acceptance criteria (OCR MVP)

1. **DOC-01:** Sample PDF with “orthopedics” / “knee” returns non-empty `extracted_text` and specialty entity when present.
2. **DOC-02:** Sample PNG with legible text returns text or **needs_review** (not silent success on empty).
3. **DOC-04:** Confidence below `configs/hitl.yaml` sets **needs_review** until review approves.
4. **DOC-08:** `submit-care-request` returns `care_request_id` and match `graph` with same pincode/budget rules as UC-01.
5. **DOC-03:** With Redis + worker, upload returns `async_mode: true` and job eventually completes.

---

## Future scenarios (roadmap; not in repo yet)

| ID | Scenario | See |
|----|----------|-----|
| **DOC-R1** | PaddleOCR / layout models for forms | [ENHANCEMENT_ROADMAP_OPEN_SOURCE.md](./ENHANCEMENT_ROADMAP_OPEN_SOURCE.md) |
| **DOC-R2** | Label Studio → fine-tune `referral_ner` | OSS roadmap Phase 4 |
| **DOC-R3** | Insurance card photo vision | Multimodal phase |
| **DOC-R4** | Voice referral → whisper → same pipeline | Speech extra |

---

*Last updated: 2025-11-24 — Sprint 8 document OCR.*