# Enhancement Roadmap — 100% Open Source (IDP, HITL, Data, Multimodal)

Open-source alternatives to cloud-only document AI and payer pipelines for **Healthcare Care Copilot**.  
Use this with [ENHANCEMENT_ROADMAP_IDP_HITL_DATA.md](./ENHANCEMENT_ROADMAP_IDP_HITL_DATA.md) (same phases; swap Azure components below).

**Implemented today (Sprint 8):** see [DOCUMENT_PIPELINE.md](./DOCUMENT_PIPELINE.md) and [IMPLEMENTATION_STATUS.md](./IMPLEMENTATION_STATUS.md).

| Roadmap item | Status in repo |
|--------------|----------------|
| Upload API + `document_jobs` table | **Done** — `/v1/documents`, SQLAlchemy model |
| MinIO or local blob store | **Done** — `storage/blob_store.py` |
| Digital PDF extract | **Done** — pdfplumber |
| Scan/image OCR | **Done** — Tesseract (`[ocr]` extra) |
| PII redact + referral NER | **Done** — rules + existing `hf/*` |
| Confidence + `needs_review` | **Done** — `configs/hitl.yaml` |
| Coordinator review API | **Done** — `/review`, `/submit-care-request` |
| Celery async worker | **Done** — Docker `celery-worker` |
| Streamlit document tab | **Done** |
| PaddleOCR / LayoutLM / unstructured | **Planned** — below |
| Label Studio fine-tune | **Planned** |
| Payer Kafka / GE medallion | **Planned** |

---

## OSS stack at a glance

| Pillar | Open-source choice | License (typical) |
|--------|---------------------|-------------------|
| **Document / OCR** | Tesseract, PaddleOCR, Unstructured, pdfplumber | Apache / MIT |
| **Layout + fields** | Unstructured, LayoutParser, HF LayoutLMv3 / Donut | Apache |
| **Classification / NER** | Hugging Face `transformers`, spaCy | Apache |
| **Embeddings / RAG** | sentence-transformers, FAISS, Chroma | Apache |
| **LLM** | Ollama (Llama, Mistral, Phi) | Model-specific |
| **Agents / HITL** | LangGraph, LangChain | MIT |
| **Object storage** | MinIO (S3 API) | AGPL (server) |
| **DB** | PostgreSQL | PostgreSQL |
| **Queue / streaming** | Redis, Celery, Kafka (Redpanda optional) | BSD / Apache |
| **Orchestration** | Prefect OSS, Apache Airflow | Apache |
| **Data quality** | Great Expectations OSS, Pandera | Apache |
| **Migrations** | Alembic | MIT |
| **PHI / PII** | Microsoft Presidio | MIT |
| **Moderation** | HF toxicity models, Detoxify | Apache |
| **Speech** | whisper (openai-whisper / faster-whisper) | MIT |
| **Translation** | Argos Translate, Helsinki-NLP OPUS-MT (HF) | MIT |
| **Vision OCR** | PaddleOCR, EasyOCR | Apache |
| **Metrics** | Prometheus, Grafana, OpenTelemetry | Apache |
| **Auth** | Keycloak | Apache |
| **UI** | Streamlit | Apache |

**No paid cloud AI required** — only optional GPU for faster HF inference.

---

## 1) Open-source document processing

### Pipeline (recommended)

```
Upload (API) → MinIO → Celery worker
  → doc type classify (HF zero-shot or sklearn)
  → extract:
      digital PDF → pdfplumber / unstructured
      scan/image  → PaddleOCR or Tesseract
      forms       → HF LayoutLMv3 / Donut (optional GPU)
  → NER / fields → spaCy + HF token classification (referral_ner)
  → validate     → Pydantic + Pandera
  → redact PII   → Presidio
  → JSON artifact + Postgres document_jobs
  → CareRequest / match pipeline
```

### Libraries

| Library | Purpose |
|---------|---------|
| **unstructured** | Partition PDF/HTML; chunking for RAG |
| **pdfplumber** / **pypdf** | Digital PDF text and tables |
| **paddleocr** or **easyocr** | Scanned docs, photos |
| **pytesseract** | Light OCR (requires `tesseract` binary) |
| **transformers** | LayoutLMv3, Donut, NER, doc classification |
| **datasets** + **accelerate** | Fine-tune field extractors on your labels |
| **presidio-analyzer** | PHI detection before logs/embeddings |

### Suggested `pyproject` extra

```toml
ocr = [
  "unstructured[pdf]>=0.16.0",
  "pdfplumber>=0.11.0",
  "paddleocr>=2.7.0",
  "pytesseract>=0.3.10",
]
idp = [
  "transformers>=4.46.0",
  "torch>=2.5.0",
  "datasets>=3.0.0",
]
```

### HF models (local, Hub download once)

| Task | Model (examples) |
|------|-------------------|
| Doc type | Zero-shot DeBERTa (already in `configs/models.yaml`) |
| NER / referral | `dslim/bert-base-NER` + fine-tune on `data/training/referral_ner.jsonl` |
| Layout / forms | `microsoft/layoutlmv3-base`, `naver-clova-ix/donut-base` |
| Table-like | Camelot (`camelot-py`) for digital PDF tables |

---

## 2) Human-in-the-loop (open source)

| Component | OSS solution |
|-----------|--------------|
| Workflow | **LangGraph** `interrupt()` + Postgres checkpointer (`langgraph-checkpoint-postgres`) |
| Task queue | **Celery** + **Redis** |
| Review UI | **Streamlit** (extend current app) or **Label Studio** for span labeling |
| Labeling for retrain | **Label Studio** (doccano alternative) → export JSONL |
| Audit trail | **PostgreSQL** append-only `audit_events` |
| Auth / RBAC | **Keycloak** + JWT in FastAPI |
| Explainability | Show confidence + `source: ocr|hf_ner|rule` per field in API |

**Label Studio** (Apache 2.0): coordinators correct extracted fields; export feeds HF `Trainer`.

---

## 3) Multimodal AI (no Azure)

| Capability | Open-source approach | Libraries |
|------------|----------------------|-----------|
| **Language / NLU** | HF classifiers, zero-shot, existing specialty pipeline | `transformers`, `spacy` |
| **Vision** | Insurance card photo → PaddleOCR + regex + HF NER | `paddleocr`, `opencv-python-headless` |
| **Speech** | Upload audio → text → same intake | `faster-whisper` or `openai-whisper` |
| **Translation** | Hindi → English for coordinator | `transformers` Helsinki-NLP OPUS-MT or **argostranslate** |
| **Moderation** | Toxic / abuse in free text | `unitary/toxic-bert`, **detoxify** |
| **Summaries** | Proposal text | **BART** (`hf/summarizer.py`) or **Ollama** |
| **Analytics** | Dashboards on Postgres | **Metabase** or **Apache Superset** + SQL views |
| **Tracing** | Agent/debug | **LangSmith** optional; or **Langfuse** (OSS self-host) |

### Optional extras

```toml
speech = ["faster-whisper>=1.0.0"]
translate = ["argostranslate>=1.9.0"]  # or transformers only
moderation = ["detoxify>=0.5.0"]
analytics = []  # Metabase/Superset via Docker, not pip
```

---

## 4) Secure healthcare / payer data pipelines (OSS)

### Storage & ingest

| Layer | OSS |
|-------|-----|
| Raw files | **MinIO** (S3-compatible) — Docker in compose |
| Transactional | **PostgreSQL** |
| Stream / queue | **Redis** (Celery), **Apache Kafka** or **Redpanda** (Kafka API, simpler ops) |
| Bulk files | SFTP → **Python watchdog** / Prefect flow |

### Medallion pattern (filesystem or Postgres schemas)

```
raw/          → landing (MinIO bucket raw/)
bronze/       → copy + metadata
silver/       → typed columns, PHI-scoped columns
gold/         → golden_record (existing Pandas/Postgres)
indices/      → FAISS rebuild (existing scripts)
```

### Data quality

| Tool | Use |
|------|-----|
| **Pandera** | DataFrame contracts on ingest (already started) |
| **Great Expectations** | Expectation suites, HTML data docs, CI gate |
| **Soda Core** | Alternative lightweight DQ (optional) |

### Schema migrations

| Tool | Use |
|------|-----|
| **Alembic** | Version payer staging tables, document_jobs, HITL tasks |

### Near-real-time claims (if required)

| Component | OSS |
|-----------|-----|
| Bus | **Kafka** / **Redpanda** topic `claims.events` |
| Consumer | FastAPI background or **Celery** worker; **idempotent** by `claim_id` |
| Parser | Custom Python (837/JSON) → Pydantic `ClaimStaging` |
| Join | Pandas/SQL into gold network eligibility |

**Libraries:** `confluent-kafka` or `aiokafka`, `tenacity`, `sqlalchemy`.

### Security (OSS)

| Control | Tool |
|---------|------|
| PHI redaction | **Presidio** |
| Secrets | **Docker secrets** / **HashiCorp Vault** OSS |
| TLS | **Caddy** or **nginx** reverse proxy + Let's Encrypt |
| Encryption at rest | Postgres + MinIO server-side encryption |
| API auth | **Keycloak** OIDC |

### Monitoring

| Tool | Purpose |
|------|---------|
| **Prometheus** + **Grafana** | API latency, queue depth, DQ failures |
| **OpenTelemetry** + **Jaeger** | Distributed traces (API → worker → HF) |
| **structlog** | JSON logs (already in stack) |

---

## Docker Compose (OSS full stack)

Add to `docker-compose.yml`:

| Service | Image | Port |
|---------|-------|------|
| postgres | postgres:16-alpine | 5432 |
| redis | redis:7-alpine | 6379 |
| minio | minio/minio | 9000, 9001 |
| ollama | ollama/ollama | 11434 |
| kafka or redpanda | redpanda (optional) | 9092 |
| keycloak | quay.io/keycloak/keycloak (optional) | 8080 |
| metabase | metabase/metabase (optional) | 3000 |
| celery-worker | same as api image | — |
| prometheus/grafana | optional | 9090/3000 |

**Env for app:**

```bash
S3_ENDPOINT=http://minio:9000
S3_ACCESS_KEY=minioadmin
S3_SECRET_KEY=minioadmin
DATABASE_URL=postgresql+psycopg://...
REDIS_URL=redis://redis:6379/0
OLLAMA_BASE_URL=http://ollama:11434
```

**Python client:** `boto3` pointed at MinIO (S3-compatible).

---

## OSS vs Azure (when to stay OSS)

| Requirement | Stay OSS |
|-------------|----------|
| Portfolio / learning | Yes |
| On-prem / hospital IT policy | Yes |
| No BAA / cloud budget | Yes |
| Highest accuracy on messy scans at any cost | Consider managed DI later; tune Paddle + fine-tuned LayoutLM first |

---

## Implementation phases (OSS-only)

| Phase | Weeks | Deliverables | Status |
|-------|-------|----------------|--------|
| **1** | 2–3 | MinIO upload, Celery, pdfplumber + Tesseract path | **Largely done** (no unstructured yet) |
| **2** | 2–3 | PaddleOCR path, HF NER, Pydantic schemas, Presidio | **Partial** (Pydantic + rule NER; no Paddle/Presidio) |
| **3** | 2 | LangGraph HITL interrupts, Streamlit doc review | **Partial** (review API + OCR tab; no graph interrupt) |
| **4** | 2 | Label Studio export → HF fine-tune referral NER |
| **5** | 2 | GE + Pandera on payer CSV; Alembic staging |
| **6** | 2 | Optional: Kafka consumer, faster-whisper, Metabase |
| **7** | ongoing | Prometheus/Grafana, Keycloak |

**Total MVP:** ~8–10 weeks (phases 1–4 + DQ basics).

---

## Map to your existing repo

| Existing module | OSS enhancement | Status |
|-----------------|-----------------|--------|
| `connectors/referral_upload.py` | Shim to `documents/pdf_digital.py` | **Done** |
| `documents/pipeline.py` + MinIO | Upload + OCR | **Done** |
| `hf/referral_ner.py` | Fine-tune with Label Studio export | Planned |
| `agents/graph_care_match.py` | Add HITL `interrupt` after extract | Planned |
| `validate/provider_rules.py` | Extend GE suites | Planned |
| `flows/prefect/nightly_ingest.py` | Bronze/silver/gold MinIO + Postgres | Planned |
| `persistence/` | `document_jobs` | **Done**; `hitl_tasks` table planned |

---

## Single `requirements` profile (OSS enhancement)

```bash
pip install -e ".[db,ui,dev,ml,ocr,idp,speech,worker,dq]"
```

See [RUNBOOK.md](./RUNBOOK.md) for local + Docker infra.

---

*All components above can run on a single developer machine with Docker; scale workers and Kafka when payer volume requires it.*