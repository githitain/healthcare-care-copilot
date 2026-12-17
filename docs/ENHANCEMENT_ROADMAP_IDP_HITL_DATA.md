# Enhancement Roadmap — Document AI, HITL, Multimodal AI, Payer Data Pipelines

> **OSS track implemented (2025-11-24):** Phase 1 document intake is live without Azure — PDF + Tesseract OCR, MinIO, Celery, HITL review APIs. Details: [DOCUMENT_PIPELINE.md](./DOCUMENT_PIPELINE.md) | [USE_CASES_AND_SCENARIOS.md](./USE_CASES_AND_SCENARIOS.md).  
> For Azure/managed DI, continue with this document; for self-hosted only, prefer [ENHANCEMENT_ROADMAP_OPEN_SOURCE.md](./ENHANCEMENT_ROADMAP_OPEN_SOURCE.md).

Plan to extend **Healthcare Care Copilot** with:

1. Document processing (OCR, **Azure Document Intelligence**, validation)
2. Human-in-the-loop (HITL) review, feedback, audit
3. Language, vision, speech, translation, moderation, analytics
4. Secure healthcare / payer pipelines, migrations, DQ, monitoring, bulk + near-real-time claims

**Aligned with today’s stack:** FastAPI, LangGraph, Postgres, HF (local), Ollama, Pandas, FAISS — see [APPLICATION_OVERVIEW.md](./APPLICATION_OVERVIEW.md).

---

## Executive summary

| Pillar | Outcome | Primary phase |
|--------|---------|----------------|
| **IDP** | Referrals, IDs, EOBs, claims PDFs → structured JSON + confidence | Phase 1–2 |
| **HITL** | Coordinator queue, field-level approve, feedback → model/rules tuning | Phase 2–3 |
| **Multimodal AI** | Vision (cards), speech (IVR), translate, moderate user text | Phase 3–4 |
| **Data platform** | Payer feeds, bulk ingest, streaming claims, DQ gates, observability | Phase 1–4 |

**Estimated timeline (1 squad):** 16–24 weeks for MVP of all four pillars; **8 weeks** for IDP + HITL + basic payer CSV pipeline.

---

## Target architecture (after enhancements)

```
                    ┌─────────────────────────────────────────────┐
                    │  Ingestion layer                             │
                    │  API upload │ SFTP/S3 │ Event bus (claims)  │
                    └────────────────────┬────────────────────────┘
                                         │
          ┌──────────────────────────────┼──────────────────────────────┐
          ▼                              ▼                              ▼
┌──────────────────┐         ┌────────────────────┐         ┌────────────────────┐
│ Document AI      │         │ Payer / clinical   │         │ User content       │
│ OCR / Azure DI   │         │ bulk + streaming   │         │ chat, audio, image │
│ HF layout/NER    │         │ pipelines          │         │ moderation         │
└────────┬─────────┘         └─────────┬──────────┘         └─────────┬──────────┘
         │                             │                              │
         └─────────────────────────────┼──────────────────────────────┘
                                       ▼
                         ┌─────────────────────────────┐
                         │ Validation & golden record   │
                         │ Pandera/GE, Pydantic, PHI     │
                         └─────────────┬───────────────┘
                                       ▼
                         ┌─────────────────────────────┐
                         │ RAG / vectors / match       │
                         │ (existing copilot core)     │
                         └─────────────┬───────────────┘
                                       ▼
                         ┌─────────────────────────────┐
                         │ HITL workbench (LangGraph)  │
                         │ review, feedback, audit     │
                         └─────────────┬───────────────┘
                                       ▼
                         ┌─────────────────────────────┐
                         │ Publish + analytics         │
                         │ proposals, claims routing   │
                         └─────────────────────────────┘
```

---

## Phase plan (what to build, when)

### Phase 0 — Foundations (weeks 1–2)

| Task | Deliverable |
|------|-------------|
| Secrets & config | Azure Key Vault / `.env` + `pydantic-settings`; no keys in repo |
| Object storage | Azure Blob or MinIO (S3-compatible) for raw PDFs/images |
| Event backbone stub | Redis Streams or Azure Service Bus (claims events) |
| Schema registry | `docs/DATA_DICTIONARY.md` + Alembic migrations |
| Observability baseline | OpenTelemetry, structured logs, Prometheus metrics |

**No user-visible IDP yet** — only plumbing.

---

### Phase 1 — Document processing MVP (weeks 3–6)

**Scope:** Referral letter, insurance card, hospital bill / estimate — extract fields, classify doc type, validate, map to match intake.

| Step | Implementation |
|------|----------------|
| Classify document | Azure DI `prebuilt-document` / custom classifier **or** HF zero-shot + rules |
| Extract | Azure DI prebuilt: **health insurance card**, **invoice**, **layout**; fallback `pdfplumber` + HF NER |
| Validate | Pydantic models per doc type; Pandera on tabular exports |
| Transform | Normalize to `CareRequest` + `ReferralExtract` domain objects |
| Store | Blob path + JSON artifact + Postgres `document_jobs` table |
| Queue | Celery/Prefect task `process_document_job` |

**Human-in-the-loop (minimal):** Low-confidence fields → `hitl_required` flag; Streamlit “Document review” tab.

---

### Phase 2 — Full HITL workbench (weeks 7–10)

| Step | Implementation |
|------|----------------|
| LangGraph interrupts | Nodes: `extract` → `validate` → **interrupt** → `match` → **interrupt** → `publish` |
| Field-level UI | Streamlit/React: side-by-side PDF + editable fields |
| Feedback API | Extend `POST /v1/feedback` → label spans, doc type, specialty |
| Audit | Immutable `audit_events` + optional event store table |
| Explainability | Show model source: `azure_di`, `hf_ner`, `rule`, confidence per field |
| Retraining loop | Export feedback JSONL → HF fine-tune / Azure custom model retrain |

---

### Phase 3 — Multimodal & language AI (weeks 11–14)

| Capability | Use in healthcare app | Tech |
|------------|------------------------|------|
| **Language understanding** | Intent, specialty, urgency (existing + LUIS/Azure Text Analytics Health optional) | HF + optional **Azure AI Language** (health NER) |
| **Vision** | Photo of insurance card, prescription | **Azure AI Vision** Read / DI; fallback `paddleocr` / `tesseract` |
| **Speech** | Call-center / IVR intake | **Azure Speech** STT → same intake pipeline |
| **Translation** | Hindi/regional → English for coordinators | **Azure Translator** or HF Marian/opus-mt local |
| **Content moderation** | Block toxic / PHI leakage in chat | **Azure AI Content Safety** + HF toxicity + Presidio |
| **Analytics** | Match acceptance rate, field accuracy, SLA | **Power BI / Metabase** or pandas → Postgres views |

---

### Phase 4 — Payer data platform & claims velocity (weeks 15–24)

| Pattern | Purpose | Tech |
|---------|---------|------|
| **Bulk ingest** | Nightly provider/network/fee/claims history | Prefect / **Azure Data Factory** or Airflow; Pandas/Polars |
| **Near-real-time claims** | Eligibility / claim status for match | **Kafka** / Service Bus + FastAPI consumer; idempotent handlers |
| **Schema migration** | Payer format changes | **Alembic** + versioned staging tables |
| **Data quality** | Block bad RAG/match | **Great Expectations** or **Soda** + Pandera contracts |
| **Monitoring** | Pipeline SLA, DQ failures | **Azure Monitor** / Grafana + alerts |
| **Secure PHI** | Encryption, RBAC, audit | TLS, Blob encryption, Postgres TDE, **Azure AD** JWT on API |

---

## 1) Document processing — tech & libraries

### Azure (recommended when cloud + compliance budget exists)

| Service | Purpose |
|---------|---------|
| **Azure AI Document Intelligence** (formerly Form Recognizer) | Layout, tables, key-value, prebuilt health/insurance models, custom neural models |
| **Azure Blob Storage** | Raw PDF/images, processed JSON |
| **Azure Key Vault** | API keys, connection strings |
| **Managed Identity** | API → Blob/DI without embedded secrets |

**Python SDK**

```text
azure-ai-documentintelligence  # document analysis client
azure-storage-blob
azure-identity
```

### Open-source / on-prem (align with current repo)

| Library | Purpose |
|---------|---------|
| **pdfplumber**, **pypdf**, **unstructured** | Digital PDF text |
| **paddleocr** / **pytesseract** | Scanned PDF/image OCR |
| **transformers** + **layoutlmv3** / **donut** (HF) | Document VQA, field extract |
| **spacy** + **hf/referral_ner.py** | Spans, specialty hints |
| **presidio** | PHI detect/redact before logs/index |
| **pydantic**, **jsonschema** | Output contracts |
| **great-expectations** / **pandera** | Post-extract DQ |

### New packages to add (`pyproject.toml`)

```text
# Azure (optional extra: pip install -e ".[azure]")
azure-ai-documentintelligence>=1.0.0
azure-storage-blob>=12.19.0
azure-identity>=1.15.0

# OCR
paddleocr>=2.7.0   # or pytesseract + tesseract system pkg
unstructured[pdf]>=0.16.0

# Jobs
celery>=5.4.0
redis>=5.2.0
prefect>=3.0.0

# Data platform
alembic>=1.14.0
polars>=1.0.0          # optional large bulk
great-expectations>=1.0.0
```

### Suggested repo modules

```text
src/healthcare_care_copilot/
  documents/
    classifier.py          # doc type: referral, card, eob, claim
    azure_di_client.py     # wrap Document Intelligence
    ocr_fallback.py        # paddle/tesseract
    extract_schemas.py     # Pydantic: ReferralExtract, InsuranceCard, ...
    pipeline.py            # classify → extract → validate → store
  hitl/
    tasks.py               # queue, assign, approve
    field_review.py        # confidence thresholds
  pipelines/
    payer_ingest.py        # bulk CSV/837/JSON (product-specific)
    claims_consumer.py     # Service Bus / Kafka worker
```

---

## 2) HITL — tech & libraries

| Component | Technology | Purpose |
|-----------|------------|---------|
| Workflow engine | **LangGraph** `interrupt()` | Pause before publish; resume after coordinator action |
| State store | **Postgres** + LangGraph checkpointer | Durable graph state |
| Task queue | **Celery** + **Redis** or **Azure Queue** | Async doc processing |
| UI | **Streamlit** (now) → **React** (scale) | Field edit, PDF viewer |
| AuthZ | **Azure AD** / **Keycloak** + JWT | Role: coordinator, admin |
| Audit | Postgres `audit_events` + append-only log | Explainability |
| Feedback → ML | JSONL export + **HF Trainer** / Azure custom DI | Continuous improvement |

**Confidence policy (example)**

```yaml
# configs/hitl.yaml
field_thresholds:
  provider_name: 0.85
  specialty: 0.75
  policy_number: 0.90
below_threshold: require_human_review
```

**Libraries:** existing `langgraph`, `sqlalchemy`, `pydantic`, optional `celery`, `redis`.

---

## 3) Multimodal AI integration map

| Product feature | Azure service | OSS / HF fallback | Integration point |
|-----------------|---------------|-------------------|-------------------|
| Referral understanding | Document Intelligence + Language | HF NER, zero-shot | `documents/pipeline.py` |
| Insurance card scan | DI prebuilt / Vision Read | PaddleOCR + regex | `POST /v1/documents/upload` |
| Voice intake | **Azure Speech** STT | `openai-whisper` local | New `speech/` → text → `care-requests` |
| Translation | **Azure Translator** | HF `Helsinki-NLP/opus-mt` | Preprocess `complaint_text` |
| Moderation | **Content Safety** | HF `unitary/toxic-bert`, Presidio | Before match + before LLM |
| Analytics | **Application Insights** | Prometheus + Grafana | Match/HITL metrics |
| Summaries | Azure OpenAI (optional) | **Ollama** + HF BART | Existing `rag/llm.py`, `hf/summarizer.py` |

**New optional extra in pyproject:** `azure-cognitiveservices-speech`, `azure-ai-translation-text`, `azure-ai-contentsafety`.

---

## 4) Healthcare / payer data pipelines

### Data domains

| Domain | Examples | Refresh |
|--------|----------|---------|
| Provider / facility | Rosters, fees, capabilities | Daily bulk |
| Network | TPA in-network lists | Daily bulk |
| Member / eligibility | Plan, tier (de-identified IDs) | Near-real-time API |
| Claims / EOB | Historical for similarity (de-ID) | Bulk + stream |
| Documents | Referrals, authorizations | Event per upload |

### Pipeline stages (every feed)

```
LAND (blob/raw) → BRONZE (unchanged copy) → SILVER (typed, PHI-scoped)
  → VALIDATE (GE/Pandera) → GOLD (golden_record) → INDEX (FAISS) + API cache
```

### Tech stack

| Layer | Tools |
|-------|--------|
| Orchestration | **Prefect 3**, **Azure Data Factory**, or Airflow |
| Streaming | **Azure Service Bus**, **Kafka** (`confluent-kafka`), Redis Streams (light) |
| Warehouse (optional) | Postgres schemas; or **Snowflake** / **Azure Synapse** for analytics |
| Migrations | **Alembic** |
| Validation | **Great Expectations**, **Pandera**, custom **Pydantic** row models |
| PHI | **Presidio**, field-level encryption (`cryptography`), column masking in non-prod |
| Monitoring | OpenTelemetry → Azure Monitor / **Datadog**; DQ alert webhooks |
| Bulk | **Pandas** / **Polars**; chunked reads |
| Claims (if 837/JSON) | Product-specific parser; store normalized `claims_staging` |

### Near-real-time claims (when product requires)

| Step | Design |
|------|--------|
| Ingest | Webhook or Service Bus topic `claims.submitted` |
| Worker | `claims_consumer.py` — idempotent by `claim_id` |
| Enrich | Join provider/facility gold; update eligibility flags |
| Expose | Internal API for “claim-aware” match (e.g. prior auth required) |
| HITL | High-value claim mismatch → coordinator queue |

**Libraries:** `azure-servicebus`, or `aiokafka`, `sqlalchemy`, `tenacity` (retries).

---

## Hugging Face vs Azure — decision guide

| Task | Prefer Azure | Prefer HF / local |
|------|--------------|-------------------|
| Scanned forms, tables, insurance card | **Document Intelligence** | PaddleOCR + layout model |
| PHI must stay in VNet | Azure with private endpoint | On-prem torch, no cloud API |
| Specialty / semantic match | Optional Language API | **Already in copilot** (embeddings, cross-encoder) |
| Custom low-data specialty | HF SetFit / DistilBERT | Cheaper at scale |
| Content moderation | Content Safety | HF classifiers |
| Cost / offline demo | — | Current Path C stack |

**Recommended hybrid:** **Azure DI for ingestion accuracy**; **HF + FAISS for match/rank**; **LangGraph HITL** in your app.

---

## Security & compliance checklist (healthcare / payer)

- [ ] BAA with Azure (if PHI in cloud)
- [ ] Encrypt at rest: Blob, Postgres; TLS in transit
- [ ] No PHI to public LLM/HF Hub APIs
- [ ] RBAC: patient vs coordinator vs admin
- [ ] Audit log for every field change in HITL
- [ ] Data retention policy on raw documents
- [ ] De-identification for analytics/training sets
- [ ] Separate dev/stage/prod Key Vaults

---

## Matrix: enhancement → scenarios → tech

| Enhancement area | Copilot scenarios | Key libraries / services |
|------------------|-------------------|---------------------------|
| OCR + Azure DI | UC-02 referral; new: insurance card, EOB | `azure-ai-documentintelligence`, paddleocr, unstructured |
| Classify + validate | All uploads | pydantic, pandera, GE |
| HITL | UC-14; new field review | langgraph, streamlit, postgres |
| Feedback loop | UC-09 | feedback API, datasets, HF train |
| Translation | UC-05 multilingual | Azure Translator / HF opus |
| Vision | Card photo intake | Azure Vision, paddleocr |
| Speech | Call center | Azure Speech, whisper |
| Moderation | Patient chat | content safety, presidio |
| Bulk payer ingest | UC-08 golden record | prefect, pandas, alembic |
| Streaming claims | New payer products | service bus, kafka, celery |
| Monitoring | Ops | prometheus, OTEL, azure monitor |

---

## Implementation order (recommended)

| Order | Epic | Weeks |
|-------|------|-------|
| 1 | Blob storage + `document_jobs` table + upload API | 1–2 |
| 2 | Azure DI client + Pydantic schemas + Celery worker | 2–3 |
| 3 | HITL interrupt on low confidence + Streamlit review | 2 |
| 4 | Feedback export + eval metrics for extract F1 | 1 |
| 5 | Pandera/GE on payer CSV ingest (existing paths) | 1–2 |
| 6 | Alembic migrations for payer staging tables | 1 |
| 7 | Optional: Speech, Translation, Moderation endpoints | 2–3 |
| 8 | Service Bus claims consumer (if required) | 3–4 |

---

## Next steps for your repo

1. Add `pyproject` optional deps: `[azure]`, `[ocr]`, `[worker]`.
2. Create `src/healthcare_care_copilot/documents/` per structure above.
3. Add `configs/azure.yaml` + `configs/hitl.yaml` (no secrets).
4. Extend `docker-compose` with **Azurite** (Blob emulator) + worker service.
5. Update [APPLICATION_OVERVIEW.md](./APPLICATION_OVERVIEW.md) §8 with new UC doc types.

---

## Quick reference — install groups

```bash
# Core copilot (existing)
pip install -e ".[db,ui,dev,ml]"

# Document AI enhancement
pip install -e ".[db,ui,dev,ml,azure,ocr,worker]"
```

Define in `pyproject.toml`:

```toml
[project.optional-dependencies]
azure = [
  "azure-ai-documentintelligence>=1.0.0",
  "azure-storage-blob>=12.19.0",
  "azure-identity>=1.15.0",
  "azure-ai-translation-text>=1.0.0",
  "azure-ai-contentsafety>=1.0.0",
]
ocr = ["paddleocr>=2.7.0", "unstructured[pdf]>=0.16.0"]
worker = ["celery>=5.4.0", "redis>=5.2.0", "prefect>=3.0.0"]
dq = ["great-expectations>=1.0.0", "polars>=1.0.0"]
streaming = ["azure-servicebus>=7.12.0"]  # or confluent-kafka
```

---

*This roadmap is additive to the current **healthcare-care-copilot** MVP; implement phase-by-phase without breaking existing `POST /v1/match`.*