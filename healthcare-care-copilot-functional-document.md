# Healthcare Care Copilot — Functional Document

**Product:** `healthcare-care-copilot`  
**Stack:** 100% Python · Open Source · Local Hugging Face inference · LangGraph agents  
**Version:** 1.0 (functional spec)  
**Last updated:** 2025-11-22  

**Scope:** This document applies **only** to **Healthcare Care Copilot** (`healthcare-care-copilot`)—provider and facility matching, price/location constraints, and patient care proposals for healthcare care navigation.

**Executive summary (Q&A: what/why/users/revenue/flows/HF):** [docs/APPLICATION_OVERVIEW.md](docs/APPLICATION_OVERVIEW.md)

---

## What this app is (one paragraph)

**Healthcare Care Copilot** is an open-source, Python-based **care navigation** system. A patient—or staff on their behalf—describes a **treatment need** (symptoms in plain language, a referral PDF, or a planned procedure) with **location** (pincode / radius) and **budget** constraints. The system **ingests and validates** provider, facility, fee, and insurance-network data; **classifies** the care path using **Hugging Face** models (specialty, safety, NER) plus rules; **filters** by distance and price; **semantically retrieves and reranks** providers and facilities; **explains** matches with grounded citations; composes a **full draft care proposal** (PDF/Markdown) for the patient; and routes outcomes through **human-in-the-loop (HITL)** approval before publish. It is **not** a diagnostic device—it **matches, routes, explains, and proposes** navigation options.

---

## Primary purpose

| Goal | How the app helps |
|------|-------------------|
| **Right provider** | Maps complaint/referral → specialty; HF zero-shot/fine-tuned classifiers; cross-encoder rerank on provider profiles |
| **Right facility** | Procedure type → clinic / day-care / hospital with capability matrix |
| **Right network** | Filters cashless / in-network before ranking |
| **Price & location fit** | Hard filters + scores on consult fees, package bands, `max_radius_km` |
| **Less manual work** | Coordinators receive brief + shortlist + draft patient proposal |
| **Traceability** | Postgres audit + LangGraph traces + optional LangSmith |
| **Continuous improvement** | Feedback and HITL overrides feed rankers and HF fine-tunes |

---

## Personas and how they use it

| Persona | Interface | What they need |
|---------|-----------|----------------|
| **Patient / caregiver** | Streamlit intake (future: WhatsApp) | Shortlist by budget & distance; downloadable proposal |
| **Hospital front desk** | Coordinator console | In-hospital or network match for walk-ins |
| **Referral coordinator** | Console + PDF upload | Parse referral → in-network specialist + facility |
| **Care navigator / nurse** | HITL review queue | Approve/edit matches and proposals; handle sensitive cases |
| **Hospital ops / network manager** | Admin ingest | Fresh provider/facility/fee/network data |
| **Insurance / TPA liaison** | Network view | Confirm in-network suggestions |
| **Data / platform engineer** | Prefect/Celery jobs | Golden record, FAISS rebuild, HF model cache |

---

## Functional use cases (detailed)

### UC-01 — Patient self-serve: right doctor (price + radius)

**Trigger:** *"Knee pain 3 months, Pune, budget ₹300–800 consult, 15 km, Star Health."*

**Flow:** Intake → HF safety gate → HF zero-shot/fine-tuned specialty → geo filter → price filter → network filter → FAISS retrieve → HF cross-encoder rerank → proposal composer → optional HITL → publish.

**Outcome:** Top 3–5 providers + facilities with fees, km, network status, draft proposal PDF.

### UC-02 — Referral PDF upload

**Trigger:** Coordinator uploads GP referral PDF.

**Flow:** pdfplumber extract → HF NER (specialty, procedure spans) → enrich match features → similar-case FAISS → SOP RAG → proposal → HITL.

### UC-03 — Facility capability match

**Trigger:** *"Chemo day care, max package ₹25,000, 30 km."*

**Flow:** Facility-type classification → capability join → location + procedure budget → proposal with package bands.

### UC-04 — Insurance / cashless-aware shortlist

**Trigger:** TPA + employer tier + optional OOP cap.

**Flow:** Network intersect → HF extractive QA on FAQ chunks → rank in-network first; disclaimers on estimates.

### UC-05 — Multilingual intake

**Trigger:** Hindi/Hinglish complaint text.

**Flow:** `paraphrase-multilingual-MiniLM` embeddings + zero-shot specialty; English summary for coordinator.

### UC-06 — Front desk internal mode

**Trigger:** Match only within hospital group directory.

**Flow:** Metadata filter on `hospital_group_id`; internal appointment payload stub.

### UC-07 — Similar past referrals

**Trigger:** Coordinator wants precedent.

**Flow:** FAISS on de-identified referral embeddings; show routing history patterns.

### UC-08 — Golden record maintenance

**Trigger:** Nightly HR roster CSV.

**Flow:** Pandera validation → dedupe (recordlinkage/splink) → HF-assisted alias detection → re-embed → rebuild FAISS.

### UC-09 — Feedback & reranking

**Trigger:** Thumbs down or coordinator override.

**Flow:** Log features → sklearn/lightgbm reranker; HF specialty fine-tune queue.

### UC-10 — Safety routing (mandatory)

**Trigger:** Emergency/crisis language.

**Flow:** HF safety classifier + keywords → **no** provider ranking; fixed ER/crisis message → optional navigator follow-up case.

### UC-11 — Cheapest within radius

**Preference:** `prefer_cheapest` — maximize price_fit among feasible set.

### UC-12 — Nearest within budget

**Preference:** `prefer_nearest` — maximize distance score among budget-feasible set.

### UC-13 — Budget/radius miss → expand with consent

**Flow:** LangGraph branch: offer +10% budget or +5 km; separate proposal section for alternatives.

### UC-14 — Coordinator edits proposal

**Flow:** HITL edit → `proposal_v2` → regenerate PDF → audit trail.

### HF use cases (summary)

| ID | Use case | HF technique |
|----|----------|--------------|
| HF-UC1 | Multilingual complaint | `paraphrase-multilingual-MiniLM-L12-v2` |
| HF-UC2 | Zero-shot specialty | `deberta-v3-base-zeroshot-v1.1` |
| HF-UC3 | Referral NER | `bert-base-NER` / fine-tuned token clf |
| HF-UC4 | Emergency gate | Custom DistilBERT or zero-shot |
| HF-UC5 | Cross-encoder rerank | `ms-marco-MiniLM-L-6-v2` |
| HF-UC6 | PII before logs | `piiranha-v1` + Presidio |
| HF-UC7 | Proposal summaries | `bart-large-cnn` |
| HF-UC8 | Similar referrals | Bi-encoder + FAISS |
| HF-UC9 | Provider dedupe | Embedding cosine |
| HF-UC10 | FAQ extractive QA | `deberta-v3-base-squad2` |
| HF-UC11 | Fine-tuned specialty | DistilBERT + Trainer |
| HF-UC12 | Few-shot specialty | SetFit |

---

## Flow diagram

### End-to-end care navigation pipeline

```
┌──────────────────────────┐
│ Patient / Caregiver      │
│ Hospital Front Desk      │
│ Referral Coordinator     │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│   Care Request Raised    │
│ + Budget Min/Max         │
│ + Location + Max Radius  │
│ + Referral PDF (opt)     │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│      Data Ingestion      │
│         Pandas           │
│ CSV / API / Database     │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ Data Validation          │
│ Pydantic / Pandera / GE  │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ Data Transformation      │
│ Golden Record + Network  │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ HF Safety Classifier     │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ HF Specialty (ZS / FT)   │
│ spaCy / sklearn fallback │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ **Location Filter**      │
│ geopy / haversine        │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ **Price Filter**         │
│ consult + package bands  │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ HF Embeddings            │
│ Sentence-Transformers    │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ Vector Database          │
│ FAISS / ChromaDB         │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ Semantic Search          │
│ Provider / Facility / SOP│
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ HF Cross-Encoder Rerank  │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ Multi-Criteria Rank      │
│ fit + dist + price + net │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ LangChain RAG + Ollama   │
│ Grounded KB snippets     │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ LangGraph Agents         │
│ + Proposal Composer      │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ **Draft Care Proposal**  │
│ MD / PDF + JSON          │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ Human Review (HITL)      │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ Final Match & Proposal   │
│ Patient / CRM / API      │
└──────────────────────────┘
```

### Pipeline highlights (price, location, proposal)

Core care-navigation capabilities beyond semantic search alone:

- **Budget Min/Max** and **Max Radius km** at intake  
- **Location Filter Agent** (geofence)  
- **Price Filter Agent** (consult + procedure package)  
- **Draft Care Proposal** (full patient document)  
- **HITL** before publish  

---

## LangGraph workflow

```
Care Request (budget + location + optional PDF)
              │
              ▼
       Intake Agent
              │
              ▼
     HF Safety Classifier ──(emergency)──► Crisis Message [END]
              │
              ▼
     Classification Agent (HF zero-shot / fine-tuned)
              │
     ┌────────┴────────┐
     ▼                 ▼
Location Constraint   Price Constraint
Agent                 Agent
     │                 │
     └────────┬────────┘
              ▼
     Provider Match Agent (FAISS + filters)
              ▼
     Facility Match Agent
              ▼
     HF Cross-Encoder Rerank
              ▼
     Similar Case Agent
              ▼
     Knowledge Base Agent (RAG)
              ▼
     Explainability Agent (grounded)
              ▼
     HF Summarizer + Proposal Composer Agent
              ▼
     Missing-Info / Relax Policy? ──(consent)──► widen budget/radius
              ▼
        Human Approval (HITL)
              ▼
     Publish (API / PDF / CRM webhook)
```

**Agent nodes (build):** `intake`, `classify`, `location_agent`, `price_agent`, `provider_agent`, `facility_agent`, `similar_case_agent`, `kb_agent`, `explain_agent`, `proposal_agent`, `hitl_interrupt`.

---

## Feature list by module (what you actually build)

| Module | Features |
|--------|----------|
| **core** | Settings, logging, security, exceptions |
| **connectors / ingest / validate / transform** | CSV load, Pandera, golden record, network join, dedupe |
| **geo** | Geocode, haversine, radius filter |
| **pricing** | Budget models, fee filter, price score, relax policy |
| **nlp** | Keyword specialty, safety keywords |
| **hf** | Zero-shot, embeddings, cross-encoder, NER, PII, summarizer, QA |
| **embeddings / vectorstore** | Document build, FAISS/Chroma, retriever |
| **rank / match** | Feature blend, pipeline, MatchService |
| **rag** | Ollama LLM, chains, prompts |
| **proposals** | Composer, Jinja2 templates, PDF export, versioning |
| **agents** | LangGraph graph + tools |
| **persistence** | Postgres ORM, audit |
| **api / services** | REST v1: match, intake, proposals, feedback, approve |
| **ui/streamlit** | Intake, results, proposal preview, HITL |
| **flows** | Prefect nightly ingest, Celery PDF jobs |
| **training** | DistilBERT specialty, SetFit, referral NER |
| **eval / observability** | Golden cases, ragas, Prometheus, LangSmith |

---

## Milestones

| Milestone | Sprint | Proof |
|-----------|--------|-------|
| **M0** Foundations | 0 | Docker, health API, sample CSV |
| **M1** Smart filter | 1 | Price + radius + specialty API; 0 violations on golden set |
| **M2** Semantic + HF rank | 2 | Multilingual embed + cross-encoder; zero-shot specialty |
| **M3** Patient proposal | 3 | PDF with fees, km, network, disclaimer |
| **M4** Safe intake | 4 | PDF referral NER + HF safety + PII scrub |
| **M5** Explainable | 5 | HF BART summaries + Ollama RAG grounded |
| **M6** Enterprise flow | 6 | LangGraph HITL + Postgres audit |
| **M7** Operable | 7 | CI eval + Prefect reindex + HF fine-tune path |

**HF-specific:**

| Milestone | Proof |
|-----------|-------|
| **M2b** | Zero-shot specialty on 10+ labels with confidence |
| **M4b** | Emergency cases never return ranked providers |
| **M7b** | Fine-tuned DistilBERT beats rules on held-out 20% |

---

## Functional scenarios (sprint map)

| Scenario | Description | Sprint |
|----------|-------------|--------|
| S01 | Patient intake API | 0–1 |
| S02 | Postgres persistence | 6 |
| S03–S05 | Ingest, validate, golden record | 1 |
| S06–S09 | Geo + pricing | 1 |
| S10 | Network filter | 1 |
| HF-S01–S05 | HF specialty, embed, FAISS, rerank | 2 |
| HF-S06–S09 | Safety, PDF, NER, PII | 4 |
| S12–S14 | Match pipeline, similar cases | 2–4 |
| HF-S10–S11 | FAQ QA, BART summary | 5 |
| S15–S16 | RAG chunks, Ollama | 5 |
| S17–S19 | Proposal, PDF, match API | 3 |
| S20–S22 | LangGraph, HITL, relax policy | 6 |
| S23 | Streamlit | 3–6 |
| S24 | Prefect/Celery | 7 |
| HF-S12–S14 | Training jobs | 7 |
| S25–S30 | Eval, metrics, config, Docker | 0–7 |

---

## Open Source Technology Mapping

```
Frontend
│
├── Streamlit          (patient intake + coordinator console)
└── Gradio             (optional demo)

Backend
│
├── FastAPI
└── Python 3.11+

Data Layer
│
├── Pandas
├── NumPy
├── Pydantic
├── Pandera
└── Great Expectations

ML / Classical
│
├── Scikit-Learn
└── LightGBM

Hugging Face
│
├── torch
├── transformers
├── sentence-transformers
├── huggingface_hub
├── datasets
├── evaluate
├── accelerate
└── setfit (optional)

NLP / Safety
│
├── spaCy
└── presidio-analyzer

Vector Search
│
├── FAISS
└── ChromaDB

LLM
│
├── Llama 3 / Mistral / DeepSeek / Phi via Ollama

Agent Layer
│
├── LangChain
└── LangGraph

Geo & Price
│
├── geopy
└── recordlinkage / splink

Patient Proposal
│
├── jinja2
└── weasyprint or reportlab

Async / Pipelines
│
├── Celery + Redis
└── Prefect

Deployment
│
├── Docker
├── Kubernetes (optional)
└── Linux

Monitoring
│
├── Prometheus
├── Grafana
├── LangSmith (optional)
└── structlog
```

---

## Locked tech stack (whole project)

| Layer | Technology | Purpose |
|-------|------------|---------|
| Language | Python 3.11+ | Single runtime |
| API | FastAPI, Uvicorn | REST services |
| UI | Streamlit | Intake, HITL, proposal preview |
| Config | pydantic-settings, PyYAML | Weights, models, feature flags |
| Data | Pandas, NumPy | ETL, joins, rank features |
| Validation | Pandera, Great Expectations | CSV contracts |
| DB | PostgreSQL, SQLAlchemy 2, Alembic | Requests, proposals, audit |
| Cache/queue | Redis, Celery | Async PDF, jobs |
| Orchestration | Prefect | Nightly ingest, reindex |
| Geo | geopy, NumPy haversine | Distance, radius |
| Price | Pydantic, Pandas | Budget filters, scoring |
| ML | scikit-learn, lightgbm | Rerank, baselines |
| HF | torch, transformers, sentence-transformers, hub, datasets, evaluate, accelerate, setfit | Classify, embed, NER, summarize, train |
| Vectors | FAISS, ChromaDB | ANN search |
| LLM | Ollama | Local grounded explanations |
| Agents | LangChain, LangGraph | Workflows, HITL |
| RAG eval | ragas, pytest | Regression |
| Tracing | LangSmith, structlog | Traces, audit logs |
| Docs | pdfplumber, jinja2, weasyprint | Referral parse, proposal PDF |
| Safety | Presidio + HF PII models | PHI in logs |
| Containers | Docker Compose | api, ui, postgres, redis, ollama |
| Lint/test | ruff, pytest | CI |

**Policy:** Hugging Face **libraries + cached weights** only—no PHI to HF Inference API.

---

## Recommended layout (monorepo root)

```
healthcare-care-copilot/
├── README.md
├── pyproject.toml
├── requirements.txt
├── .env.example
├── docker-compose.yml
├── Dockerfile
├── Makefile
├── configs/
├── data/
├── docs/
├── eval/
├── flows/
├── migrations/
├── scripts/
├── src/healthcare_care_copilot/
├── ui/
├── tests/
├── deployments/
└── models/hf/
```

---

## Complete folder structure

```
healthcare-care-copilot/
│
├── README.md
├── pyproject.toml
├── requirements.txt
├── .env.example
├── .gitignore
├── Makefile
├── docker-compose.yml
├── Dockerfile
│
├── configs/
│   ├── app.yaml
│   ├── rank_weights.yaml
│   ├── models.yaml
│   ├── safety_keywords.yaml
│   └── environments/
│       ├── dev.yaml
│       ├── staging.yaml
│       └── prod.yaml
│
├── data/
│   ├── raw/
│   ├── sample/
│   │   ├── providers.csv
│   │   ├── facilities.csv
│   │   ├── provider_fees.csv
│   │   ├── facility_packages.csv
│   │   ├── insurer_network.csv
│   │   ├── pincode_centroids.csv
│   │   └── sops/
│   ├── processed/
│   ├── embeddings/
│   ├── indices/
│   └── training/
│       ├── specialty_labeled.csv
│       ├── referral_ner.jsonl
│       └── emergency_labeled.csv
│
├── docs/
│   ├── ARCHITECTURE.md
│   ├── USE_CASES.md
│   ├── DATA_DICTIONARY.md
│   ├── API.md
│   └── COMPLIANCE_GUARDRAILS.md
│
├── eval/
│   ├── golden_cases/
│   ├── match_metrics.py
│   └── ragas_eval.py
│
├── flows/
│   ├── prefect/
│   └── celery/
│
├── migrations/
├── scripts/
│
├── src/healthcare_care_copilot/
│   ├── main.py
│   ├── core/
│   ├── domain/
│   ├── schemas/
│   ├── connectors/
│   ├── ingest/
│   ├── validate/
│   ├── transform/
│   ├── geo/
│   ├── pricing/
│   ├── nlp/
│   ├── hf/
│   │   ├── model_registry.py
│   │   ├── zero_shot.py
│   │   ├── embeddings.py
│   │   ├── cross_encoder.py
│   │   ├── safety_classifier.py
│   │   ├── referral_ner.py
│   │   ├── pii_detector.py
│   │   ├── summarizer.py
│   │   └── extractive_qa.py
│   ├── training/
│   │   ├── specialty/
│   │   └── referral_ner/
│   ├── embeddings/
│   ├── vectorstore/
│   ├── rag/
│   ├── rank/
│   ├── match/
│   ├── agents/
│   │   ├── state.py
│   │   ├── graph_care_match.py
│   │   └── nodes/
│   ├── proposals/
│   ├── persistence/
│   ├── api/
│   ├── services/
│   └── observability/
│
├── ui/streamlit/
│   ├── app.py
│   └── pages/
│
├── tests/
├── deployments/
└── models/hf/
    └── hf_cache/
```

---

## Implementation order

| Sprint | Focus | HF |
|--------|-------|-----|
| 0 | Repo, Docker, sample CSV, health API, `configs/models.yaml` | Model cache download |
| 1 | Geo, price, rule match, `POST /v1/match` | Interface only |
| 2 | Embeddings, FAISS, zero-shot, cross-encoder | HF-S01–S05 |
| 3 | Proposal PDF, Streamlit | — |
| 4 | PDF, safety, NER, PII | HF-S06–S09 |
| 5 | RAG Ollama, BART summaries, FAQ QA | HF-S10–S11 |
| 6 | LangGraph, HITL, Postgres | — |
| 7 | Eval CI, Prefect, fine-tune jobs | HF-S12–S14 |

---

## Gantt-style view

```
W1   Sprint 0 — Foundations + HF cache
W2   Sprint 1 — Geo/price/rule match API
W3   Sprint 2 — HF embeddings + FAISS + rerank
W4   Sprint 3 — Proposal PDF + Streamlit
W5   Sprint 4 — Referral PDF + HF safety/NER/PII
W6   Sprint 5 — Ollama RAG + HF summarizer
W7   Sprint 6 — LangGraph + HITL + Postgres
W8   Sprint 7 — Eval + Prefect + HF training
```

**MVP demo line:** end of **Week 4** (Sprints 0–3).

---

## docker-compose services (reference)

| Service | Image / role | Ports |
|---------|----------------|-------|
| `api` | FastAPI app | 8000 |
| `ui` | Streamlit | 8501 |
| `postgres` | PostgreSQL 16 | 5432 |
| `redis` | Redis 7 | 6379 |
| `ollama` | Ollama (Llama/Mistral) | 11434 |
| `worker` | Celery worker (optional) | — |
| `prometheus` | Metrics (optional) | 9090 |
| `grafana` | Dashboards (optional) | 3000 |

**Volumes:** `data/indices`, `models/hf/hf_cache`, `postgres_data`.

---

## Matrix — flagship app (requested columns)

| Functional area | Purposed app description | High-level scenarios | Python area | Business problem | Target users | Sources (user / system) | Tech stack & implementation |
|-----------------|----------------------------|----------------------|-------------|------------------|--------------|-------------------------|------------------------------|
| **Care navigation** | **Open Provider–Facility Match Copilot** with **price**, **radius**, **HF**, and **patient proposal PDF** | S1 intake. S2 PDF referral. S3 rank providers/facilities. S4 network. S5 similar cases. S6 proposal. S7 HITL. S8 feedback | Ingest, **HF**, FAISS, RAG, LangGraph, geo, pricing, proposals | Wrong provider/facility; cost shock; distance burden; coordinator overload | Patients, caregivers, coordinators, front desk | **User:** text, budget, radius, PDF, feedback. **System:** CSV/API masters, SOPs, insurer network | See Master matrix below |

---

## Legend — data sources

| Source name | What it is |
|-------------|------------|
| **NA** | In-memory / computed only |
| **Postgres** | `care_copilot` database |
| **Sample CSV** | `data/sample/*.csv` |
| **Raw CSV** | `data/raw/` |
| **FAISS index** | `data/indices/faiss/` |
| **ChromaDB** | `data/indices/chroma/` (optional) |
| **HF cache** | `models/hf/hf_cache/` |
| **Local HF weights** | `models/hf/*-v1/` |
| **Ollama** | `http://ollama:11434` |
| **Redis** | Celery broker |
| **S3/blob** | Optional production raw storage |

---

## Master matrix

| Functional scenario | Area | Python tech-stack & libraries | Data source | Package / folder path | Lib version (pin) |
|---------------------|------|------------------------------|-------------|------------------------|-------------------|
| S01 Patient intake | API | FastAPI, Pydantic, Uvicorn | Postgres | `api/v1/intake.py`, `schemas/intake.py` | fastapi==0.115.5, pydantic==2.10.3 |
| S02 Persistence & audit | DB | SQLAlchemy, Alembic | Postgres | `persistence/` | sqlalchemy==2.0.36 |
| S03 Load master data | Ingest | Pandas | Sample CSV | `ingest/`, `connectors/` | pandas==2.2.3 |
| S04 Validate tables | Quality | Pandera | Sample CSV | `validate/` | pandera==0.20.4 |
| S05 Golden record | Transform | Pandas, splink | CSV → Postgres | `transform/` | splink==4.0.3 |
| S06 Geocode | Geo | geopy | pincode_centroids.csv | `geo/geocode.py` | geopy==2.4.1 |
| S07 Radius filter | Geo | NumPy, geopy | NA | `geo/distance.py` | numpy==2.1.3 |
| S08 Budget filter | Pricing | Pandas, Pydantic | provider_fees, facility_packages | `pricing/filters.py` | pandas==2.2.3 |
| S09 Price score | Pricing | NumPy | NA | `pricing/score.py` | numpy==2.1.3 |
| S10 Network filter | Match | Pandas | insurer_network.csv | `transform/join_network.py` | pandas==2.2.3 |
| HF-S01 Zero-shot specialty | HF | transformers, torch | HF cache | `hf/zero_shot.py` | transformers==4.46.3 |
| HF-S02 Multilingual embed | HF | sentence-transformers | HF cache | `hf/embeddings.py` | sentence-transformers==3.3.1 |
| HF-S03 FAISS index | Vector | faiss-cpu, ST | FAISS index | `vectorstore/faiss_store.py` | faiss-cpu==1.9.0.post1 |
| HF-S05 Cross-encoder rerank | HF | sentence-transformers | HF cache | `hf/cross_encoder.py` | sentence-transformers==3.3.1 |
| HF-S06 Safety gate | HF | transformers | HF cache | `hf/safety_classifier.py` | transformers==4.46.3 |
| HF-S07 PDF extract | Docs | pdfplumber | upload buffer | `connectors/referral_upload.py` | pdfplumber==0.11.4 |
| HF-S08 Referral NER | HF | transformers | Local HF weights | `hf/referral_ner.py` | transformers==4.46.3 |
| HF-S09 PII scrub | HF | transformers, presidio | NA | `hf/pii_detector.py` | presidio-analyzer==2.2.355 |
| S12 Match pipeline | Match | Pandas | CSV + FAISS | `match/pipeline.py` | — |
| S16 Ollama RAG | RAG | LangChain | Ollama | `rag/llm.py` | langchain==0.3.9 |
| HF-S11 Proposal summary | HF | transformers (BART) | NA | `hf/summarizer.py` | transformers==4.46.3 |
| S17–S18 Proposal PDF | Proposals | jinja2, weasyprint | Postgres | `proposals/` | weasyprint==62.3 |
| S19 Match API | API | FastAPI | Postgres | `api/v1/match.py` | fastapi==0.115.5 |
| S20 LangGraph | Agents | LangGraph | Postgres | `agents/graph_care_match.py` | langgraph==0.2.53 |
| S23 Streamlit UI | UI | Streamlit | via API | `ui/streamlit/` | streamlit==1.40.2 |
| S24 Nightly jobs | Ops | Prefect, Celery | Raw CSV, FAISS | `flows/` | prefect==3.1.2 |
| HF-S12 Fine-tune specialty | Training | transformers, datasets | training CSV | `training/specialty/` | datasets==3.1.0 |
| S25 Eval CI | Eval | pytest, ragas | golden_cases | `eval/` | pytest==8.3.3 |

---

## configs/models.yaml (reference)

```yaml
embeddings:
  provider_index: sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
zero_shot_specialty:
  model: MoritzLaurer/deberta-v3-base-zeroshot-v1.1
cross_encoder:
  model: cross-encoder/ms-marco-MiniLM-L-6-v2
referral_ner:
  base: dslim/bert-base-NER
  finetuned_path: models/hf/referral-ner-v1
safety:
  model: models/hf/emergency-distilbert-v1
summarization:
  model: facebook/bart-large-cnn
pii:
  model: iiiorg/piiranha-v1-detect-personal-information
qa_faq:
  model: deepset/deberta-v3-base-squad2
```

---

## Compliance guardrails

- **Care navigation only** — not a medical diagnosis product.
- **Grounded outputs** — fees, distance, credentials only from DB; cite `provider_id` / `facility_id`.
- **HITL** for high-risk keywords and pediatric/crisis routing.
- **PHI** — Presidio + HF PII; short log retention; no PHI to public LLM/HF APIs.
- **Price disclaimer** — estimates from `tariff_version`; confirm at billing.

---

## Related documents

**Implementation repo:** [`healthcare-care-copilot/`](../healthcare-care-copilot/) (see `docs/IMPLEMENTATION_STATUS.md`).

When implementation continues, add under `healthcare-care-copilot/docs/`:

- `DATA_DICTIONARY.md`
- `API.md`
- `COMPLIANCE_GUARDRAILS.md`
- `DEVELOPMENT_PLAN.md`

This file lives at: `ai-ml-python/healthcare-care-copilot-functional-document.md`

**Related:** [Technical Design Document](./healthcare-care-copilot-technical-design-document.md)

---

## Project summary (elevator pitch)

> **Healthcare Care Copilot** combines deterministic **geo/price/network** filters with **Hugging Face** embeddings and cross-encoder reranking, zero-shot and fine-tuned classifiers for specialty and safety, **NER** on referrals, **FAISS** retrieval, **Ollama** grounded RAG, **LangGraph** with HITL, and a **patient care proposal PDF**—all via **local inference** with cached Hub weights.