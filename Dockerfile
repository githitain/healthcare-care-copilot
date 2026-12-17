FROM python:3.11-slim

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends build-essential tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY src ./src
COPY configs ./configs
COPY data/sample ./data/sample
COPY ui ./ui
COPY scripts ./scripts
RUN pip install --no-cache-dir -e ".[db,ui,worker,storage,ocr]" && \
    mkdir -p /app/data/processed/proposals /app/data/indices/faiss /app/models/hf/hf_cache

EXPOSE 8000 8501
CMD ["uvicorn", "healthcare_care_copilot.main:app", "--host", "0.0.0.0", "--port", "8000"]