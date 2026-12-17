# Healthcare Care Copilot — Application Overview

Single reference for **what the app is**, **business purpose**, **users**, **revenue model**, **functional & technical flows**, **all scenarios**, and **tech stack** — including **every place Hugging Face (HF) is used**.

**Related docs:** [Functional spec](../healthcare-care-copilot-functional-document.md) | [Technical design](../healthcare-care-copilot-technical-design-document.md) | [RUNBOOK](./RUNBOOK.md) | [DATA_AND_SERVERS](./DATA_AND_SERVERS.md) | [DOCUMENT_PIPELINE](./DOCUMENT_PIPELINE.md) | [USE_CASES_AND_SCENARIOS](./USE_CASES_AND_SCENARIOS.md)

---

## 1. What is Healthcare Care Copilot?

**Healthcare Care Copilot** (`healthcare-care-copilot`) is an **open-source, Python-based care navigation platform**. It helps a patient (or staff acting on their behalf) find the **right healthcare provider and facility** using:

- Plain-language complaint, **referral PDF**, or **scanned referral image** (OCR pipeline)
- **Location** (pincode + maximum travel radius in km)
- **Budget** (consult fee and optional procedure/package ceiling)
- **Insurance network** (cashless / in-network filtering)

The system ingests trusted directory data (CSV/DB), validates it, classifies the care path, semantically ranks matches, builds a **draft care proposal** (Markdown + PDF), and routes results through **human-in-the-loop (HITL)** approval before sharing with the patient.

**It is not a diagnostic device.** It does **not** diagnose disease or prescribe treatment. It **matches, routes, explains, and proposes** navigation options grounded in your data.

---

## 2. Business purpose (problems solved)

| Business problem | How the app addresses it |
|------------------|---------------------------|
| Patients choose wrong specialty or facility | Specialty routing + semantic provider/facility match |
| Long search / phone tag for coordinators | Automated shortlist + draft proposal in seconds |
| Surprise bills / out-of-network visits | Budget filters + insurer network join before ranking |
| Poor experience far from home | Geo filter and distance-weighted ranking |
| Inconsistent referral handling | Document pipeline: PDF + OCR → PII redact → NER → HITL review → match |
| No audit trail for “why this match?” | Citations (`provider_id`, `facility_id`, tariff version), Postgres/SQLite audit |
| Multilingual intake | HF multilingual embeddings + zero-shot specialty (when enabled) |
| Unsafe self-triage for emergencies | Safety gate blocks ranking; directs to emergency/crisis messaging |

**Value proposition (one line):** Faster, explainable, constraint-aware **provider–facility matching** that reduces wasted visits and coordinator load.

---

## 3. Users and clients

### Users (people who interact with the app)

| Persona | Role | Typical interface |
|---------|------|-------------------|
| **Patient / caregiver** | Describes need, budget, location; receives proposal | Streamlit / future WhatsApp |
| **Hospital front desk** | Walk-in navigation; internal network mode | Streamlit coordinator view |
| **Referral coordinator** | Uploads PDF/image; reviews OCR; approves match | Streamlit **Document OCR** + HITL tab + `/v1/documents` API |
| **Care navigator / nurse** | Reviews and approves proposals; handles edge cases | HITL approve API |
| **Hospital ops / data steward** | Refreshes provider/facility/network CSV | Admin reindex API + Prefect stub |
| **Insurance / TPA liaison** | Confirms in-network suggestions (read-only) | Reports / API (future) |

### Clients (organizations that buy or operate it)

| Client type | Why they adopt |
|-------------|----------------|
| **Hospital / clinic networks** | Keep referrals in-network; speed up booking |
| **TPA / insurer (B2B)** | Network-aware finder; fewer denials |
| **Health tech startup** | White-label care navigation API |
| **NGO / government health programs** | Budget + radius + language for underserved areas |

---

## 4. Who develops this application?

| Aspect | Detail |
|--------|--------|
| **Product / spec owner** | Your organization / product team (care navigation use case) |
| **Implementation** | Python engineering team (FastAPI, ML, data, DevOps) |
| **This repository** | Open-source style monorepo under `healthcare-care-copilot/` |
| **Operations** | Runs on your infra (Docker Compose locally; Kubernetes optional in TDD) |
| **HF / models** | Configured in `configs/models.yaml`; **local inference only** by default (no PHI sent to HF cloud APIs) |

*For resume/portfolio:* “Developer builds and extends the copilot; hospital IT operates data feeds and HITL staffing.”

---

## 5. How does this app generate income when used?

The codebase is **open-source**; revenue comes from **how you productize it**, not from the repo itself.

| Revenue model | Description |
|---------------|-------------|
| **B2B SaaS** | Per-hospital monthly fee for API + coordinator seats |
| **Per-match / per-proposal** | Usage billing for navigated referrals that convert to bookings |
| **TPA / insurer licensing** | Network-aware finder embedded in member app |
| **Implementation & integration** | Paid setup: HMS/CRM, SSO, real provider feeds, SLA |
| **Managed operations** | You run Docker/K8s, ingest, model updates, HITL staffing |
| **Premium tier** | HF on-prem GPU, custom fine-tunes, analytics dashboards |
| **Outcome-adjacent (careful)** | Reduced call-center cost / referral leakage (KPI-based sales, not diagnosis outcomes) |

**Free tier / demo:** Sample CSV data, SQLite, Path C in [RUNBOOK](./RUNBOOK.md).

---

## 6. Functional flow (business view)

```
Patient / coordinator
        │
        ├──────────────────────┐
        ▼                      ▼
┌───────────────────┐   ┌────────────────────┐
│ Intake (text)     │   │ Document intake    │  PDF / image → OCR → review (optional)
│ POST /care-requests│   │ POST /v1/documents │
└─────────┬─────────┘   └──────────┬─────────┘
          │                        │
          └────────────┬───────────┘
                       ▼
┌───────────────────┐
│ Intake merge      │  Complaint + extracted referral text
└─────────┬─────────┘
          ▼
┌───────────────────┐
│ Safety check      │  Emergency/crisis → stop, safety message (no match list)
└─────────┬─────────┘
          ▼
┌───────────────────┐
│ Classify care     │  Specialty / facility type hints  [HF optional]
│ path              │
└─────────┬─────────┘
          ▼
┌───────────────────┐
│ Apply constraints │  Distance ≤ radius; fee ≤ budget; in-network filter
└─────────┬─────────┘
          ▼
┌───────────────────┐
│ Find & rank       │  Semantic search + rerank top providers/facilities [HF optional]
│ matches           │
└─────────┬─────────┘
          ▼
┌───────────────────┐
│ Explain & propose │  Draft proposal (fees, km, why, docs, disclaimer)
│                   │  Summary text [HF optional] + Ollama optional
└─────────┬─────────┘
          ▼
┌───────────────────┐
│ Human review      │  Coordinator approves or rejects proposal (HITL)
└─────────┬─────────┘
          ▼
┌───────────────────┐
│ Publish           │  Patient receives PDF/MD; audit logged; feedback for tuning
└───────────────────┘
```

**Relax path:** If no providers match and patient consented, budget/radius can widen once (UC-13).

---

## 7. Technical flow (system view)

```
┌─────────────┐     ┌──────────────┐     ┌─────────────────────────────────┐
│ Streamlit   │────▶│ FastAPI      │────▶│ LangGraph (optional wrapper)    │
│ UI :8501    │     │ API :8000    │     │ intake→safety→classify→match    │
└─────────────┘     └──────┬───────┘     └─────────────────┬───────────────┘
                           │                                │
                           ▼                                ▼
                  ┌────────────────┐              ┌──────────────────┐
                  │ MatchService   │              │ MatchPipeline    │
                  └────────┬───────┘              └────────┬─────────┘
                           │                                │
     ┌─────────────────────┼────────────────────────────────┼─────────────────────┐
     ▼                     ▼                                ▼                     ▼
┌─────────┐    ┌──────────────────┐    ┌────────────────┐    ┌──────────────┐    ┌─────────┐
│ Golden  │    │ HF modules       │    │ Vector index   │    │ Rule ranker  │    │Proposal │
│ Record  │    │ (if enable_hf)   │    │ FAISS/TF-IDF   │    │ geo/price/   │    │composer │
│ (CSV→   │    │ zero-shot,cross  │    │ data/indices   │    │ network      │    │+ PDF   │
│ Pandas) │    │ embed, summarize │    │                │    │              │    │         │
└─────────┘    └──────────────────┘    └────────────────┘    └──────────────┘    └─────────┘
     │                     │                     │                     │              │
     └─────────────────────┴─────────────────────┴─────────────────────┴──────────────┘
                                           │
                                           ▼
                              ┌────────────────────────┐
                              │ PostgreSQL or SQLite  │
                              │ care_requests, matches│
                              │ document_jobs         │
                              │ proposals, audit      │
                              └────────────────────────┘

Infrastructure (Docker): postgres, redis, ollama, **minio**, **celery-worker** — see [DATA_AND_SERVERS.md](./DATA_AND_SERVERS.md)
```

### Request path (`POST /v1/match`)

1. **API** validates `MatchRequest` (Pydantic).
2. **Safety** — `nlp/safety_gate.py` (keywords); can extend with HF classifier.
3. **Specialty** — `nlp/specialty_classifier.py` → keywords **or** `hf/zero_shot.py`.
4. **Geo** — `geo/distance.py` pincode → lat/lon; filter `distance_km`.
5. **Price** — `pricing/filters.py` consult budget; optional procedure packages.
6. **Network** — join `insurer_network.csv`.
7. **Semantic fit** — `vectorstore/faiss_store.py` + `embeddings/encoder.py`.
8. **Cross-rerank** — `hf/cross_encoder.py` (if HF on).
9. **Combine scores** — `rank/rule_ranker.py` + `configs/rank_weights.yaml`.
10. **Proposal** — `proposals/composer.py` + `hf/summarizer.py` + optional `rag/llm.py` (Ollama).
11. **Persist** — `persistence/repositories.py`.

### Care request path (`POST /v1/care-requests`)

Optional PDF → `connectors/referral_upload.py` (pdfplumber) → PII redact → **LangGraph** `agents/graph_care_match.py` → match pipeline. *No `document_jobs` row.*

### Document path (`POST /v1/documents`) — **recommended for referrals**

1. **API** stores file → `storage/blob_store.py` (MinIO or `data/processed/uploads/`).
2. **Worker / sync** → `documents/pipeline.py`: classify → pdfplumber or Tesseract → `hf/pii_detector.py` → `hf/referral_ner.py`.
3. **HITL** → `validate/extraction_rules.py` + `configs/hitl.yaml` → `completed` or `needs_review`.
4. **Review** → `POST /v1/documents/{id}/review`.
5. **Match** → `POST /v1/documents/{id}/submit-care-request` → LangGraph + `MatchPipeline`.
6. **Persist** → `document_jobs` + `care_requests`.

Full scenario list: [USE_CASES_AND_SCENARIOS.md](./USE_CASES_AND_SCENARIOS.md).

---

## 8. All functional scenarios

| ID | Scenario | Trigger | Outcome | HF involvement |
|----|----------|---------|---------|----------------|
| **UC-01** | Self-serve match (price + radius) | Patient fills intake | Ranked providers/facilities + proposal | Specialty: HF zero-shot **or** keywords; semantic: ST **or** TF-IDF; rerank: cross-encoder |
| **UC-02** | Referral PDF upload | Coordinator uploads PDF | Enriched match from referral text | **Primary:** `POST /v1/documents` (DOC-01); legacy: inline pdf on `/care-requests`; NER rules; HF NER when trained |
| **UC-03** | Facility capability match | Procedure type (e.g. chemo day-care) | Facilities with capability + package band | Semantic facility docs in index (ST/TF-IDF) |
| **UC-04** | Insurance / cashless-aware | Insurer code on intake | In-network-first ranking | None (data join); FAQ QA HF optional (TDD) |
| **UC-05** | Multilingual intake | Hindi/Hinglish text | Match + coordinator summary | **HF:** `paraphrase-multilingual-MiniLM` embeddings when `enable_hf` |
| **UC-06** | Internal hospital mode | `hospital_group_id` (future flag) | Only network providers | None |
| **UC-07** | Similar past referrals | Coordinator wants precedent | Similar cases from index | Bi-encoder index (ST/TF-IDF) |
| **UC-08** | Golden record refresh | Nightly CSV / admin reindex | Fresh vectors + validated CSV | Re-embed with ST when HF on |
| **UC-09** | Feedback loop | Thumbs down / override | Logs for future reranker / fine-tune | Training: DistilBERT specialty (HF-S12) |
| **UC-10** | Safety routing | Chest pain, crisis keywords | No ranking; emergency message | **HF optional:** emergency DistilBERT (config) |
| **UC-11** | Cheapest within radius | `preference=cheapest` | Maximize price score | Same as UC-01 |
| **UC-12** | Nearest within budget | `preference=nearest` | Maximize distance score | Same as UC-01 |
| **UC-13** | Relax budget/radius | No candidates + `relax_consent` | Re-run with +10% budget, +5 km | None |
| **UC-14** | Coordinator edits proposal | HITL reject → edit | `proposal_v2` | Regenerate summary: **HF BART** optional |
| **HF-UC1–12** | See functional doc HF table | ML enhancements | Better rank/classify/summarize | Full HF catalog in Section 9 |

### Document OCR scenarios (detail)

See **[USE_CASES_AND_SCENARIOS.md](./USE_CASES_AND_SCENARIOS.md)** — **DOC-01** (digital PDF) through **DOC-11** (oversized upload), plus acceptance criteria.

**API mapping**

| Scenario | Endpoint |
|----------|----------|
| UC-01, 11–13 | `POST /v1/match` |
| UC-02, DOC-01–08 | `POST /v1/documents`, `GET/POST /v1/documents/{id}/*` |
| UC-02 legacy, 05, 10, graph | `POST /v1/care-requests` |
| UC-14 | `POST /v1/proposals/{id}/approve` |
| DOC-04 | `POST /v1/documents/{id}/review` |
| UC-09 | `POST /v1/feedback` |
| UC-08 | `POST /v1/admin/reindex` |

---

## 9. Tech stack and services (with purpose)

### 9.1 Runtime and application

| Technology | Purpose |
|------------|---------|
| **Python 3.11+** | Single language for API, ML, agents, ETL |
| **FastAPI** | REST API (`/v1/match`, intake, proposals, admin) |
| **Uvicorn** | ASGI server |
| **Pydantic / pydantic-settings** | Request validation; `.env` config |
| **Streamlit** | Patient/coordinator UI |
| **LangGraph / LangChain** | Stateful workflow: intake → safety → match → HITL |
| **SQLAlchemy** | ORM for care requests, matches, proposals, audit |
| **PostgreSQL** (Docker) | Production-like transactional DB |
| **SQLite** | Fallback DB when `DATABASE_URL` unset |
| **Docker Compose** | Postgres, Redis, Ollama, MinIO, Celery worker, API, UI |
| **MinIO + boto3** | S3-compatible raw document storage (`[storage]` extra) |
| **Celery** | Async document jobs (`[worker]` extra) |
| **Tesseract + pytesseract** | Image OCR (`[ocr]` extra) |

### 9.2 Data and search (non-HF)

| Technology | Purpose |
|------------|---------|
| **Pandas / NumPy** | Golden record, joins, rank features |
| **Pandera** | CSV schema validation |
| **geopy / haversine** | Pincode → coordinates; distance km |
| **scikit-learn** | TF-IDF fallback embeddings; future reranker |
| **FAISS** (optional package) | Fast similarity search on provider/facility vectors |
| **File index** | `data/indices/faiss/*.json`, `vectors.npy`, `tfidf.pkl` |
| **jinja2** | Proposal Markdown templates |
| **reportlab** | Proposal PDF generation |
| **pdfplumber** | Digital referral PDF text (`documents/pdf_digital.py`) |
| **pytesseract** | Scanned referral OCR (`documents/ocr/`) |
| **Presidio** | PII redaction (optional; rules in `hf/pii_detector.py` today) |
| **Redis** | Celery broker; health check |
| **Ollama** | Optional local LLM for grounded explanation (`rag/llm.py`) |
| **httpx** | Ollama + UI → API calls |
| **Prefect stub** | Nightly ingest / reindex job pattern |
| **pytest** | Unit and integration tests |

### 9.3 Hugging Face — where it is used (complete map)

**Master switch:** `configs/models.yaml` → `enable_hf: true`  
**Install:** `pip install -e ".[ml]"`  
**Cache:** `HF_HOME` / `models/hf/hf_cache` (Docker volume `./models/hf`)

| # | Capability | HF library / Hub model | Code location | When it runs |
|---|------------|------------------------|---------------|--------------|
| 1 | **Multilingual / semantic embeddings** | `sentence-transformers` — `paraphrase-multilingual-MiniLM-L12-v2` | `embeddings/encoder.py` | Building & querying FAISS index |
| 2 | **Zero-shot specialty** | `transformers` pipeline — `MoritzLaurer/deberta-v3-base-zeroshot-v1.1` | `hf/zero_shot.py` via `nlp/specialty_classifier.py` | Every match if HF on |
| 3 | **Cross-encoder rerank** | `sentence-transformers` CrossEncoder — `cross-encoder/ms-marco-MiniLM-L-6-v2` | `hf/cross_encoder.py` | After filters; re-scores top provider bios |
| 4 | **Proposal summarization** | `transformers` — `facebook/bart-large-cnn` | `hf/summarizer.py` | After match in `MatchService` |
| 5 | **Referral NER (planned / partial)** | `transformers` — `dslim/bert-base-NER` | `hf/referral_ner.py` (rules fallback today) | `documents/pipeline.py` + legacy `/care-requests` |
| 6 | **PII detection (optional)** | `transformers` — `iiiorg/piiranha-v1-detect-personal-information` | `hf/pii_detector.py` (regex + presidio today) | Intake graph `agents/graph_care_match.py` |
| 7 | **Fine-tune specialty (offline)** | `transformers` + `datasets` + `Trainer` — `distilbert-base-uncased` | `training/specialty/train_distilbert.py` | Training job, not online API |
| 8 | **Few-shot specialty (offline)** | **SetFit** + MiniLM | `training/specialty/` (stub path in TDD) | Low-label training |
| 9 | **FAQ extractive QA (TDD)** | `deepset/deberta-v3-base-squad2` | Planned in `hf/extractive_qa.py` | Insurer FAQ chunks |
| 10 | **Safety classifier (TDD)** | Custom / zero-shot on `models/hf/emergency-distilbert-v1` | Config in `models.yaml`; extend `nlp/safety_gate.py` | Before match |

**When HF is OFF (`enable_hf: false`, default):**

| Capability | Fallback |
|------------|----------|
| Specialty | Keyword maps in `nlp/specialty_classifier.py` |
| Embeddings | TF-IDF in `embeddings/encoder.py` |
| Rerank | Neutral cross score `0.5` in `hf/cross_encoder.py` |
| Summary | Template strings in `hf/summarizer.py` |
| NER | Regex rules in `hf/referral_ner.py` |

**Policy:** Do **not** send PHI to **Hugging Face Inference API** in production; download weights to `models/hf/hf_cache` and run **local** `torch` inference.

### 9.4 Hugging Face package list

| Package | Purpose |
|---------|---------|
| `torch` | HF model runtime |
| `transformers` | Pipelines: zero-shot, summarization, NER, QA |
| `sentence-transformers` | Bi-encoder embeddings + cross-encoder |
| `huggingface_hub` | Download/cache models (build time / first run) |
| `tokenizers` | Fast tokenization |
| `datasets` | Training data for fine-tunes |
| `evaluate` | F1 / accuracy for training |
| `accelerate` | Training on GPU |
| `setfit` | Few-shot specialty (optional) |
| `faiss-cpu` | Vector index (often used with HF embeddings, not HF-owned) |

---

## Quick links

| Task | Document |
|------|----------|
| Run on new machine | [RUNBOOK.md](./RUNBOOK.md) |
| Where DB/redis/Ollama/MinIO run | [DATA_AND_SERVERS.md](./DATA_AND_SERVERS.md) |
| Document OCR | [DOCUMENT_PIPELINE.md](./DOCUMENT_PIPELINE.md) |
| Use cases & scenarios | [USE_CASES_AND_SCENARIOS.md](./USE_CASES_AND_SCENARIOS.md) |
| Implementation status | [IMPLEMENTATION_STATUS.md](./IMPLEMENTATION_STATUS.md) |

---

*Last updated: 2025-11-24 — Sprint 8 document OCR; aligned with repository `healthcare-care-copilot/`.*