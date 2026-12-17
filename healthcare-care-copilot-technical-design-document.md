# Healthcare Care Copilot — Technical Design Document (TDD)

| Field | Value |
|-------|--------|
| **Product** | `healthcare-care-copilot` |
| **Related** | [Functional Document](./healthcare-care-copilot-functional-document.md) |
| **Version** | 1.0 |
| **Status** | Draft for implementation |
| **Last updated** | 2025-11-22 |
| **Authors** | Project team |
| **Runtime** | Python 3.11+ |

**Scope:** This technical design covers **Healthcare Care Copilot** only: care navigation, provider/facility match, geo/price constraints, and patient proposals.

---

## Table of contents

1. [Purpose of this document](#1-purpose-of-this-document)
2. [Goals and non-goals](#2-goals-and-non-goals)
3. [System context](#3-system-context)
4. [Architecture overview](#4-architecture-overview)
5. [Component design](#5-component-design)
6. [Data design](#6-data-design)
7. [Match pipeline (algorithm)](#7-match-pipeline-algorithm)
8. [Hugging Face inference design](#8-hugging-face-inference-design)
9. [LangGraph agent design](#9-langgraph-agent-design)
10. [API design](#10-api-design)
11. [UI design](#11-ui-design)
12. [Security, privacy, and compliance](#12-security-privacy-and-compliance)
13. [Deployment and infrastructure](#13-deployment-and-infrastructure)
14. [Performance and scalability](#14-performance-and-scalability)
15. [Reliability and error handling](#15-reliability-and-error-handling)
16. [Observability](#16-observability)
17. [Testing strategy](#17-testing-strategy)
18. [CI/CD and release](#18-cicd-and-release)
19. [Configuration management](#19-configuration-management)
20. [Versioning and migrations](#20-versioning-and-migrations)
21. [Risks and mitigations](#21-risks-and-mitigations)
22. [Implementation phasing](#22-implementation-phasing)
23. [Appendices](#23-appendices)

---

## 1. Purpose of this document

This TDD defines **how** to build **Healthcare Care Copilot**: architecture, components, data models, algorithms, APIs, HF inference boundaries, agent graphs, deployment, and quality attributes. It is the implementation companion to the functional spec.

**Readers:** backend/ML engineers, DevOps, security reviewers, interview/portfolio evaluators.

---

## 2. Goals and non-goals

### 2.1 Goals

| ID | Technical goal | Measurable target (MVP) |
|----|----------------|-------------------------|
| G1 | Synchronous match API with geo + price hard constraints | 100% golden cases respect radius/budget in strict mode |
| G2 | Semantic match + HF rerank | Specialty@3 ≥ 80% on labeled set (n≥50) |
| G3 | Grounded proposal generation | 0 hallucinated fees in automated tests |
| G4 | Local PHI-safe inference | No outbound PHI to cloud LLM/HF Inference API |
| G5 | Auditable decisions | Every match/proposal row + graph checkpoint in Postgres |
| G6 | Reproducible data pipeline | Nightly ingest + FAISS rebuild with version pins |

### 2.2 Non-goals (MVP)

- Clinical diagnosis, prescription, or triage replacement
- Real-time HMS/FHIR write-back (stubs only)
- Multi-tenant SSO/RBAC (Phase 2)
- Mobile native apps
- Guaranteed insurance approval / legal advice
- Training on real PHI in shared git repositories

---

## 3. System context

### 3.1 Context diagram

```
                    ┌─────────────────────┐
                    │  Patient / Staff    │
                    └──────────┬──────────┘
                               │ HTTPS
                    ┌──────────▼──────────┐
                    │  Streamlit UI       │
                    └──────────┬──────────┘
                               │ REST
┌──────────────┐     ┌─────────▼─────────┐     ┌──────────────┐
│ Admin CSV    │────►│  FastAPI API      │────►│  PostgreSQL  │
│ S3 / SFTP    │     │  + Match Service  │     │  (audit)     │
└──────────────┘     └─────────┬─────────┘     └──────────────┘
                               │
              ┌────────────────┼────────────────┐
              │                │                │
     ┌────────▼────────┐ ┌─────▼─────┐ ┌───────▼────────┐
     │ FAISS / Chroma  │ │ HF local  │ │ Ollama (LLM)   │
     │ on disk         │ │ torch CPU │ │ localhost      │
     └─────────────────┘ └───────────┘ └────────────────┘
                               │
                    ┌──────────▼──────────┐
                    │ Celery / Prefect    │
                    │ (ingest, reindex)   │
                    └─────────────────────┘
```

### 3.2 External integrations (optional / future)

| System | Direction | Protocol | MVP |
|--------|-----------|----------|-----|
| Hospital CRM | Outbound webhook | HTTPS JSON | Stub |
| HMS appointment | Outbound | REST | Stub |
| Geocoder (Nominatim) | Outbound | HTTP | Optional; prefer pincode CSV |
| LangSmith | Outbound traces | HTTPS | Optional |
| WhatsApp Business | Inbound/outbound | Webhook | Future |

---

## 4. Architecture overview

### 4.1 Architectural style

- **Modular monolith** in one Python package (`healthcare_care_copilot`) with clear layer boundaries.
- **Sync path:** HTTP → `MatchService` → `match/pipeline.py` (deterministic, testable).
- **Async path:** LangGraph orchestrates same services + HITL; persists state to Postgres.
- **Batch path:** Prefect flows for ingest and index rebuild.

### 4.2 Layering rules

| Layer | Responsibility | May depend on |
|-------|----------------|---------------|
| `api/` | HTTP, auth hooks, DTO validation | `services/`, `schemas/` |
| `services/` | Use cases, transactions | `match/`, `agents/`, `proposals/`, `persistence/` |
| `match/`, `hf/`, `rank/` | Domain logic | `domain/`, `transform/`, `vectorstore/` |
| `domain/` | Pure models, no I/O | stdlib only |
| `persistence/` | SQLAlchemy | `domain/` |
| `agents/` | LangGraph only; calls services | `services/`, `hf/` |

**Forbidden:** `api/` → direct `hf/` load without service; LLM prompts inventing DB fields.

### 4.3 Deployment units

| Unit | Artifact | Scale |
|------|----------|-------|
| `api` | Docker image | Horizontal (stateless) |
| `ui` | Docker image | 1–2 replicas |
| `worker` | Same image, Celery entrypoint | By queue depth |
| `prefect-worker` | Flow runner | 1 |
| `postgres` | Managed or container | Vertical + backup |
| `ollama` | Sidecar or dedicated GPU node | 1 per env |
| Volume `indices/` | FAISS files | Shared RO mount across API replicas |

---

## 5. Component design

### 5.1 Component map

```
┌─────────────────────────────────────────────────────────────┐
│ API Layer (FastAPI)                                         │
│  intake · match · proposals · feedback · admin · health     │
└───────────────────────────┬─────────────────────────────────┘
                            │
┌───────────────────────────▼─────────────────────────────────┐
│ Service Layer                                               │
│  IntakeService · MatchService · ProposalService · HitlService│
└───────────────────────────┬─────────────────────────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        ▼                   ▼                   ▼
┌───────────────┐   ┌───────────────┐   ┌───────────────┐
│ MatchPipeline │   │ LangGraph     │   │ IngestService │
│ (sync core)   │   │ CareGraph     │   │ + Prefect     │
└───────┬───────┘   └───────┬───────┘   └───────────────┘
        │                   │
        ▼                   ▼
┌───────────────────────────────────────────────────────────┐
│ Subsystems: geo · pricing · nlp · hf · vectorstore · rank │
│            rag · proposals · persistence                 │
└───────────────────────────────────────────────────────────┘
```

### 5.2 `MatchPipeline` (core orchestrator)

**Class:** `match.pipeline.MatchPipeline`

**Inputs:** `CareRequest` (Pydantic domain model)

**Steps (ordered):**

1. `SafetyGate.evaluate()` → short-circuit if `EMERGENCY`
2. `SpecialtyPredictor.predict()` → HF zero-shot or fine-tuned
3. `GoldenRecordStore` → load in-memory DataFrames or DB snapshot (versioned)
4. `GeoFilter.apply()` → pincode → lat/lon; filter `distance_km <= max_radius_km`
5. `PriceFilter.apply()` → consult + optional procedure budget
6. `NetworkFilter.apply()` if `insurer_code` set
7. `SemanticRetriever.retrieve()` → FAISS top-K per entity type
8. `CrossEncoderReranker.rerank()` → top 50 → top 5
9. `RuleRanker.combine_scores()` → weighted sum from `rank_weights.yaml`
10. `ProposalComposer.build()` → structured proposal (no LLM required for MVP)
11. Optional `ExplanationService.enrich()` → HF BART + Ollama RAG

**Output:** `MatchResult` + `ProposalDraft`

**Idempotency:** `POST /v1/match` keyed by client `idempotency_key` optional; duplicate returns same `match_id` if within TTL.

### 5.3 `GoldenRecordStore`

- **MVP:** Pandas DataFrames loaded at API startup from validated CSVs; hot-reload on admin signal or periodic Prefect publish.
- **Prod:** Postgres materialized tables `providers`, `facilities`, `provider_fees`, `facility_packages`, `network_edges`, refreshed by ingest job.
- **Version field:** `data_snapshot_id` on every match for reproducibility.

### 5.4 `HFModelRegistry`

**Singleton lazy loader** (`hf/model_registry.py`):

- Reads `configs/models.yaml`
- Loads models on first use; thread-safe lock
- Device: `cpu` default; `cuda` if `settings.torch_device`
- Env: `HF_HOME`, `TRANSFORMERS_OFFLINE=1` in production images
- **No** runtime download in prod after image build

| Model role | Interface method | Batch size |
|------------|------------------|------------|
| Zero-shot specialty | `predict_specialty(text) -> SpecialtyPrediction` | 1 |
| Embeddings | `encode(texts) -> ndarray` | 32–64 |
| Cross-encoder | `score_pairs(pairs) -> ndarray` | 16 |
| Safety | `predict_safety(text) -> SafetyLabel` | 1 |
| NER | `extract_spans(text) -> list[EntitySpan]` | 1 |
| PII | `detect_pii(text) -> list[Span]` | 1 |
| Summarize | `summarize_facts(json) -> str` | 1 |

### 5.5 `VectorIndexManager`

- Builds FAISS `IndexFlatIP` or `IndexHNSW` on **normalized** embeddings
- Metadata sidecar: `pandas` parquet or SQLite with `id`, `entity_type`, filters (specialty, city, network)
- **Rebuild:** atomic swap `indices/faiss/current` → `indices/faiss/staging`
- **Query:** pre-filter IDs in pandas → FAISS search on subset (IDSelector)

### 5.6 `ProposalComposer`

- **Template-driven** (`jinja2`); LLM only fills **allowed slots** passed as JSON
- Validates post-render: every fee in template must appear in input JSON (regex audit in tests)
- PDF via `weasyprint` (HTML) or `reportlab` (programmatic)

### 5.7 Background jobs

| Job | Scheduler | Actions |
|-----|-----------|---------|
| `nightly_ingest` | Prefect | raw → validate → golden → publish snapshot |
| `rebuild_embeddings` | Prefect | ST encode all docs |
| `rebuild_faiss` | Prefect | new index + atomic swap |
| `parse_referral_pdf` | Celery | extract text → update care_request |
| `download_hf_models` | CI / Docker build only | cache weights |

---

## 6. Data design

### 6.1 Master data (CSV / Postgres)

#### `providers`

| Column | Type | Notes |
|--------|------|-------|
| `provider_id` | string PK | Stable |
| `full_name` | string | |
| `specialty_primary` | string | Taxonomy code |
| `specialties` | string[] / JSON | |
| `bio_text` | text | For embedding |
| `languages` | string[] | |
| `facility_ids` | string[] | FK list |
| `lat`, `lon` | float | Practice primary site |
| `active` | bool | |

#### `facilities`

| Column | Type | Notes |
|--------|------|-------|
| `facility_id` | string PK | |
| `name` | string | |
| `facility_type` | enum | clinic, daycare, hospital |
| `capabilities` | JSON | chemo, ot, icu, mri, … |
| `lat`, `lon` | float | |
| `tariff_tier` | string | economy / standard / premium |

#### `provider_fees`

| `provider_id`, `consult_fee_inr`, `followup_fee_inr`, `effective_date`, `tariff_version`

#### `facility_packages`

| `facility_id`, `procedure_category`, `package_min_inr`, `package_max_inr`, `tariff_version`

#### `insurer_network`

| `insurer_code`, `provider_id`, `facility_id`, `plan_tier`, `cashless`

#### `pincode_centroids`

| `pincode`, `lat`, `lon`, `city`, `state`

### 6.2 Transactional (Postgres)

#### `care_requests`

```sql
care_request_id UUID PK,
created_at TIMESTAMPTZ,
status VARCHAR,  -- draft, matching, hitl_pending, published, emergency_blocked
complaint_text TEXT,
pincode VARCHAR,
patient_lat FLOAT,
patient_lon FLOAT,
max_radius_km FLOAT,
budget_consult_min_inr NUMERIC,
budget_consult_max_inr NUMERIC,
procedure_budget_max_inr NUMERIC,
insurer_code VARCHAR,
preference VARCHAR,  -- balanced, cheapest, nearest
referral_file_ref VARCHAR NULL,
data_snapshot_id VARCHAR,
safety_label VARCHAR,
predicted_specialty VARCHAR,
specialty_confidence FLOAT
```

#### `match_results`

```sql
match_id UUID PK,
care_request_id UUID FK,
created_at TIMESTAMPTZ,
providers_json JSONB,  -- ranked list with scores
facilities_json JSONB,
rank_weights_version VARCHAR,
faiss_index_version VARCHAR
```

#### `proposals`

```sql
proposal_id UUID PK,
match_id UUID FK,
version INT,
status VARCHAR,  -- draft, approved, sent
markdown_path VARCHAR,
pdf_path VARCHAR,
approved_by VARCHAR NULL,
approved_at TIMESTAMPTZ NULL
```

#### `audit_events`

```sql
event_id UUID PK,
entity_type VARCHAR,
entity_id UUID,
event_type VARCHAR,
payload_json JSONB,
created_at TIMESTAMPTZ
```

#### `feedback`

```sql
feedback_id UUID PK,
match_id UUID FK,
accepted_rank INT,
override_provider_id VARCHAR NULL,
comment TEXT
```

### 6.3 Vector metadata

**File:** `data/indices/faiss/metadata.parquet`

| Column | Purpose |
|--------|---------|
| `vector_id` | FAISS row id |
| `entity_id` | provider_id / facility_id / doc_id |
| `entity_type` | provider, facility, sop, referral_case |
| `specialty` | filter |
| `city` | filter |
| `text_hash` | change detection |

### 6.4 LangGraph checkpoint store

- **MVP:** `langgraph` checkpoint via Postgres saver (or SQLite dev)
- **State blob:** `CareGraphState` serialized JSON; exclude raw PDF bytes (store object storage ref)

---

## 7. Match pipeline (algorithm)

### 7.1 Scoring function

```
clinical_fit  = cosine(query_embed, provider_embed)   # [0,1]
distance_score = 1 - min(1, distance_km / max_radius_km)
price_fit     = piecewise(budget, fee)                  # see functional doc
network_score = 1.0 if in_network else 0.0
cross_score   = sigmoid(cross_encoder_logit)          # normalized per query

final = w_fit * clinical_fit
      + w_cross * cross_score
      + w_dist * distance_score
      + w_price * price_fit
      + w_net * network_score
```

Weights from `configs/rank_weights.yaml` per `preference` profile.

### 7.2 Hard filters (strict mode)

- Drop if `distance_km > max_radius_km`
- Drop if `consult_fee_inr > budget_consult_max_inr` (provider path)
- Drop if `package_min_inr > procedure_budget_max_inr` when procedure budget set
- Drop if `insurer_code` set and not in `insurer_network`

### 7.3 Relax mode (UC-13)

LangGraph node `relax_policy`:

1. If empty shortlist → offer `budget_mult=1.1` OR `radius_add_km=5`
2. Requires `user_consent=true` in state
3. Log `audit_events` with original vs relaxed constraints

### 7.4 Safety short-circuit

If `safety_label in (EMERGENCY, CRISIS)`:

- Skip steps 4–10 ranking
- Return fixed `EmergencyResponse` template
- Status `emergency_blocked`

---

## 8. Hugging Face inference design

### 8.1 Model catalog (from `configs/models.yaml`)

| Role | Hub ID | Inference |
|------|--------|-----------|
| Embeddings | `paraphrase-multilingual-MiniLM-L12-v2` | sentence-transformers |
| Zero-shot | `MoritzLaurer/deberta-v3-base-zeroshot-v1.1` | transformers pipeline |
| Cross-encoder | `cross-encoder/ms-marco-MiniLM-L-6-v2` | CrossEncoder.predict |
| NER base | `dslim/bert-base-NER` | token classification |
| Summarization | `facebook/bart-large-cnn` | summarization pipeline |
| PII | `iiiorg/piiranha-v1-detect-personal-information` | text classification |
| FAQ QA | `deepset/deberta-v3-base-squad2` | QA pipeline |

### 8.2 Fine-tuned artifacts (local)

| Artifact | Path | Produced by |
|----------|------|-------------|
| `specialty-distilbert-v1` | `models/hf/specialty-distilbert-v1/` | `training/specialty/train_distilbert.py` |
| `referral-ner-v1` | `models/hf/referral-ner-v1/` | `training/referral_ner/` |
| `emergency-distilbert-v1` | `models/hf/emergency-distilbert-v1/` | `training/safety/` |

### 8.3 Training pipeline (offline)

1. Synthetic/sanitized data in `data/training/` only
2. `datasets` load → tokenize → `Trainer` with `evaluate`
3. Export to `models/hf/`; bump `configs/models.yaml` version
4. CI: F1 threshold gate before promoting artifact into Docker image

### 8.4 Resource budgets (CPU MVP)

| Model | Approx RAM | p95 latency (single query) |
|-------|------------|----------------------------|
| MiniLM embed | ~500 MB | 50–150 ms (batch 1) |
| Cross-encoder 50 pairs | ~400 MB | 200–800 ms |
| DeBERTa zero-shot | ~300 MB | 100–300 ms |
| BART summarization | ~1 GB | 500–1500 ms |

**Recommendation:** run cross-encoder only on filtered top-50; cache specialty prediction per `care_request_id`.

---

## 9. LangGraph agent design

### 9.1 State: `CareGraphState`

```python
class CareGraphState(TypedDict):
    care_request_id: str
    intake: dict
  # constraints
    max_radius_km: float
    budget_min: float
    budget_max: float
    relax_consent: bool | None
  # nlp / hf
    safety_label: str
    specialty: str
    specialty_confidence: float
    referral_entities: list[dict]
  # match
    provider_candidates: list[dict]
    facility_candidates: list[dict]
    match_result: dict | None
  # proposal
    proposal_draft: dict | None
    proposal_id: str | None
  # hitl
    hitl_status: str  # pending, approved, rejected
    coordinator_notes: str | None
    errors: list[str]
```

### 9.2 Graph edges

```
START → intake_node → safety_node
safety_node → emergency_end [EMERGENCY]
safety_node → classify_node [ROUTINE]
classify_node → location_node → price_node
price_node → provider_match_node → facility_match_node
facility_match_node → rerank_node → similar_case_node → kb_node
kb_node → explain_node → proposal_node
proposal_node → hitl_node
hitl_node → publish_node [approved]
hitl_node → proposal_node [rejected with edits]
price_node → relax_offer_node [empty shortlist]
relax_offer_node → location_node [consent]
```

### 9.3 Tools (LangChain)

| Tool | Backend |
|------|---------|
| `lookup_provider(provider_id)` | GoldenRecordStore |
| `search_providers(query, filters)` | MatchPipeline partial |
| `get_sop_chunks(query)` | FAISS + metadata |
| `compute_distance(pincode, facility_id)` | geo module |

---

## 10. API design

**Base URL:** `/v1`  
**Format:** JSON  
**Errors:** RFC 7807-style `{"type","title","detail","status"}`

### 10.1 Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Liveness + `data_snapshot_id`, index version |
| GET | `/ready` | HF models loaded, DB up, index present |
| POST | `/care-requests` | Create intake (optional multipart PDF) |
| GET | `/care-requests/{id}` | Status |
| POST | `/match` | Sync match (body or `care_request_id`) |
| GET | `/match/{match_id}` | Result |
| GET | `/proposals/{id}` | Proposal JSON |
| GET | `/proposals/{id}/pdf` | `application/pdf` |
| GET | `/proposals/{id}.md` | Markdown |
| POST | `/proposals/{id}/approve` | HITL approve |
| POST | `/proposals/{id}/reject` | HITL reject + notes |
| POST | `/feedback` | Match feedback |
| POST | `/admin/ingest/trigger` | Prefect trigger (auth) |
| POST | `/admin/reindex` | Rebuild FAISS (auth) |

### 10.2 `POST /v1/match` request

```json
{
  "complaint_text": "string",
  "pincode": "411057",
  "max_radius_km": 15.0,
  "budget_consult_min_inr": 300,
  "budget_consult_max_inr": 800,
  "procedure_budget_max_inr": null,
  "insurer_code": "STAR",
  "preference": "balanced",
  "mode": "strict",
  "hospital_group_id": null,
  "idempotency_key": null
}
```

### 10.3 `POST /v1/match` response (abbreviated)

```json
{
  "match_id": "uuid",
  "care_request_id": "uuid",
  "status": "hitl_pending",
  "safety_label": "ROUTINE",
  "predicted_specialty": "Orthopedics",
  "constraints": { "max_radius_km": 15, "budget_max_inr": 800 },
  "providers": [
    {
      "rank": 1,
      "provider_id": "PRV-044",
      "consult_fee_inr": 600,
      "distance_km": 6.2,
      "in_network": true,
      "scores": { "final": 0.82, "cross": 0.71, "price_fit": 1.0 },
      "citations": ["provider_id:PRV-044", "tariff_version:2025-11"]
    }
  ],
  "facilities": [],
  "proposal_id": "uuid",
  "proposal_urls": {
    "pdf": "/v1/proposals/{id}/pdf"
  }
}
```

### 10.4 Authentication (phasing)

| Phase | Mechanism |
|-------|-----------|
| MVP | API key header `X-API-Key` for admin; open match in dev |
| Phase 2 | JWT + roles: patient, coordinator, admin |

---

## 11. UI design

### 11.1 Streamlit pages

| Page | Calls | Notes |
|------|-------|-------|
| Intake | `POST /care-requests` | Budget sliders, radius, insurer |
| Results | `POST /match` | Table: fee, km, scores |
| Proposal | `GET .../pdf` | iframe or download |
| Coordinator HITL | `approve` / `reject` | Role gate later |

### 11.2 Session state

- Store `care_request_id`, `match_id`, `proposal_id` in Streamlit session; no PHI in browser localStorage for MVP.

---

## 12. Security, privacy, and compliance

### 12.1 PHI handling

| Data | At rest | In transit | Logs |
|------|---------|------------|------|
| Complaint text | Postgres encrypted volume | TLS | Presidio redact |
| PDF | Object store / disk encrypted | TLS | Store path only |
| Proposals | Filesystem + Postgres meta | TLS | No full body in logs |

### 12.2 Inference boundary

- **Allowed:** local torch/onnx, Ollama on private network
- **Forbidden:** sending complaint/referral text to public HF Inference, OpenAI, etc. in prod config

### 12.3 Threat mitigations

| Threat | Mitigation |
|--------|------------|
| Prompt injection in complaint | Safety gate; LLM only sees structured JSON in proposal step |
| IDOR on proposals | AuthZ on `proposal_id` + tenant (Phase 2) |
| Model supply chain | Pin versions; `TRANSFORMERS_OFFLINE`; image digest |
| Admin ingest path traversal | Validate filenames; chroot `data/raw` |

### 12.4 Regulatory positioning

- Document as **care navigation / administrative decision support**, not SaMD diagnosis (jurisdiction-specific legal review out of scope for TDD).

---

## 13. Deployment and infrastructure

### 13.1 docker-compose (dev reference)

```yaml
services:
  api:
    build: .
    ports: ["8000:8000"]
    environment:
      DATABASE_URL: postgresql+psycopg://...
      HF_HOME: /app/models/hf/hf_cache
      TRANSFORMERS_OFFLINE: "1"
      OLLAMA_BASE_URL: http://ollama:11434
    volumes:
      - ./data/indices:/app/data/indices
      - ./models/hf:/app/models/hf
    depends_on: [postgres, ollama]

  ui:
    build: .
    command: streamlit run ui/streamlit/app.py
    ports: ["8501:8501"]
    environment:
      API_BASE_URL: http://api:8000

  postgres:
    image: postgres:16
    volumes: [postgres_data:/var/lib/postgresql/data]

  redis:
    image: redis:7

  ollama:
    image: ollama/ollama
    ports: ["11434:11434"]
    volumes: [ollama_data:/root/.ollama]

  worker:
    build: .
    command: celery -A flows.celery.app worker -l info
    depends_on: [redis, api]
```

### 13.2 Dockerfile stages

1. **builder:** `pip install`, download HF models into `/app/models/hf/hf_cache`
2. **runtime:** slim image, copy site-packages + models + non-root user
3. **Healthcheck:** `curl -f http://localhost:8000/health`

### 13.3 Kubernetes notes (optional)

- API Deployment with HPA on CPU/latency
- ReadWriteMany PVC for `indices/` OR init container sync from S3
- Ollama on GPU node pool
- Secrets: DB URL, API keys via K8s Secrets

---

## 14. Performance and scalability

### 14.1 SLO targets (MVP)

| Endpoint | p95 latency | Throughput |
|----------|-------------|------------|
| `POST /match` (no BART) | < 3 s CPU | 5–10 RPS per replica |
| `POST /match` (+ BART + Ollama) | < 8 s | 1–2 RPS |
| `GET /proposals/.../pdf` | < 1 s | Cached render |

### 14.2 Optimization tactics

- Batch embeddings at index build time only
- Cross-encoder on ≤50 candidates
- Optional ONNX via `optimum` for embedder
- Memoize `SpecialtyPrediction` per request id
- API replicas share FAISS index via volume; reload on `SIGHUP` or polling `index_version`

### 14.3 Bottlenecks

| Bottleneck | Mitigation |
|------------|------------|
| HF model load time | Preload on startup in `ready` probe |
| FAISS rebuild lock | Blue/green index swap |
| Large PDFs | Celery async parse |

---

## 15. Reliability and error handling

### 15.1 Error taxonomy

| Code | HTTP | Retry |
|------|------|-------|
| `VALIDATION_ERROR` | 400 | No |
| `SAFETY_BLOCKED` | 200 + emergency payload | No |
| `NO_CANDIDATES` | 200 + relax offer | No |
| `INDEX_NOT_READY` | 503 | Yes |
| `HF_INFERENCE_ERROR` | 500 | Yes with backoff |
| `DB_UNAVAILABLE` | 503 | Yes |

### 15.2 Fallbacks

| Component | Fallback |
|-----------|----------|
| HF zero-shot | Keyword specialty map |
| FAISS | SQL filter-only rank |
| Ollama down | Template-only proposal (no narrative) |
| Geocode miss | City-level centroid from pincode table |

### 15.3 Idempotency and transactions

- `MatchService.create_match`: DB transaction wraps `care_requests` + `match_results` + `proposals` draft row
- HITL approve: optimistic lock on `proposal.version`

---

## 16. Observability

### 16.1 Logging (structlog)

Fields: `request_id`, `care_request_id`, `match_id`, `data_snapshot_id`, `latency_ms`, `safety_label` (no raw complaint in prod INFO).

### 16.2 Metrics (Prometheus)

- `match_requests_total{status}`
- `match_latency_seconds` histogram
- `hf_inference_seconds{model_role}`
- `faiss_query_seconds`
- `hitl_pending_gauge`

### 16.3 Tracing

- LangSmith optional: graph node spans
- OpenTelemetry hooks on FastAPI middleware (Phase 2)

### 16.4 Audit

- All HITL actions → `audit_events`
- Model versions in `match_results.rank_weights_version`

---

## 17. Testing strategy

### 17.1 Pyramid

| Level | Scope | Tools |
|-------|-------|-------|
| Unit | geo, price, rank math, safety keywords | pytest |
| Unit HF | mocked `torch` or small fixtures | pytest |
| Integration | pipeline on `data/sample/` | pytest |
| Contract | OpenAPI schema | schemathesis optional |
| Eval | golden_cases specialty@3, violations | `eval/match_metrics.py` |
| RAG | faithfulness sample | ragas |
| E2E | Streamlit smoke | manual / playwright later |

### 17.2 Golden cases format (`eval/golden_cases/match_cases.jsonl`)

```json
{
  "case_id": "GC-001",
  "input": { "complaint_text": "...", "pincode": "411057", "max_radius_km": 15, "budget_consult_max_inr": 800 },
  "expect": { "specialty_in": ["Orthopedics"], "top3_provider_ids_contains": ["PRV-044"], "max_fee_inr": 800, "max_distance_km": 15 }
}
```

### 17.3 CI gates

- `ruff check`
- `pytest -q`
- `python eval/match_metrics.py --min-specialty-at-3 0.8 --max-budget-violations 0`

---

## 18. CI/CD and release

```
PR → lint + unit + integration + eval
main → build Docker image → tag data_snapshot + index version
release → promote image + migration alembic upgrade
```

- **Artifacts:** Docker image digest, SBOM optional, `models.yaml` version manifest
- **DB:** Alembic forward-only in deploy job

---

## 19. Configuration management

| Source | Contents |
|--------|----------|
| `configs/app.yaml` | Feature flags, default radius |
| `configs/rank_weights.yaml` | Per-preference weights |
| `configs/models.yaml` | HF hub IDs + local paths |
| `configs/safety_keywords.yaml` | Rule backup |
| Environment | `DATABASE_URL`, `REDIS_URL`, `OLLAMA_BASE_URL`, `HF_HOME` |

**Precedence:** env > environment yaml > defaults.

---

## 20. Versioning and migrations

| Artifact | Version field |
|----------|---------------|
| API | `/v1` path prefix |
| Master data | `data_snapshot_id` |
| FAISS | `faiss_index_version` |
| Tariffs | `tariff_version` in CSV |
| HF fine-tunes | `models/hf/*/config.json` + registry |
| Proposals | `proposals.version` integer |

---

## 21. Risks and mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Stale provider data | Wrong match | Nightly ingest + validation alerts |
| HF model drift on upgrade | Rank regression | Pin versions; eval CI |
| Hallucinated fees in LLM text | Trust / legal | Template-first proposal; automated fee audit tests |
| CPU latency | Poor UX | Cross-encoder limit; async jobs for PDF |
| Over-broad emergency gate | False positives | Tune classifier; coordinator override path |
| PHI in logs | Compliance | Presidio + log review checklist |

---

## 22. Implementation phasing

Aligned with functional doc sprints:

| Sprint | Technical deliverables |
|--------|------------------------|
| 0 | Repo, Docker, settings, health/ready, sample CSV, HF cache in image |
| 1 | GoldenRecordStore, GeoFilter, PriceFilter, MatchPipeline v1, `/match` |
| 2 | FAISS, HF embed, zero-shot, cross-encoder, index build script |
| 3 | ProposalComposer, PDF, Streamlit intake/results |
| 4 | PDF upload, safety, NER, PII scrub |
| 5 | Ollama RAG, BART summaries, FAQ QA |
| 6 | LangGraph, Postgres, HITL APIs |
| 7 | Prefect, Celery, eval CI, training jobs |

**MVP shippable:** end of Sprint 3 (deterministic + HF rank + proposal).

---

## 23. Appendices

### Appendix A — Sequence: synchronous match

```
Client → API → MatchService → SafetyGate
  → SpecialtyPredictor (HF)
  → GeoFilter → PriceFilter → NetworkFilter
  → SemanticRetriever (FAISS)
  → CrossEncoderReranker (HF)
  → RuleRanker
  → ProposalService → ProposalComposer → PDF (optional)
  → Postgres persist
  → Response JSON
```

### Appendix B — Package dependency groups (pyproject optional extras)

```toml
[project.optional-dependencies]
api = ["fastapi", "uvicorn", "sqlalchemy", "psycopg"]
ml = ["torch", "transformers", "sentence-transformers", "faiss-cpu"]
agents = ["langchain", "langgraph"]
ui = ["streamlit"]
worker = ["celery", "redis", "prefect"]
pdf = ["pdfplumber", "weasyprint"]
train = ["datasets", "evaluate", "accelerate", "setfit"]
```

### Appendix C — File references

| Document | Path |
|----------|------|
| Functional spec | `ai-ml-python/healthcare-care-copilot-functional-document.md` |
| This TDD | `ai-ml-python/healthcare-care-copilot-technical-design-document.md` |
| Implementation | `healthcare-care-copilot/` + `docs/IMPLEMENTATION_STATUS.md` |
| Future API detail | `healthcare-care-copilot/docs/API.md` |
| Data dictionary | `healthcare-care-copilot/docs/DATA_DICTIONARY.md` |

### Appendix D — Open questions

| # | Question | Owner | Decision by |
|---|----------|-------|-------------|
| 1 | India-only pincode table vs external geocoder? | Eng | Sprint 1 |
| 2 | HITL required for all self-serve or only high-risk? | Product | Sprint 3 |
| 3 | weasyprint vs reportlab for PDF? | Eng | Sprint 3 |
| 4 | Chroma vs FAISS-only? | Eng | Sprint 2 |

---

*End of Technical Design Document v1.0*