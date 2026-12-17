.PHONY: install test run ui docker-up docker-infra docker-down

install:
	pip install -e ".[db,ui,dev]"

test:
	pytest -q

run:
	uvicorn healthcare_care_copilot.main:app --reload --app-dir src

ui:
	streamlit run ui/streamlit/app.py

# All services in containers
docker-up:
	docker compose up --build -d

docker-down:
	docker compose down

# Postgres + Redis + Ollama only (run API on host with .env.local.example)
docker-infra:
	docker compose up -d postgres redis ollama