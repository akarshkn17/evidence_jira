PYTHON ?= python

.PHONY: install lint test run-mcp run-client docker-build docker-up docker-down docker-logs

install:
	uv sync --extra dev

lint:
	uv run ruff check .

test:
	uv run pytest

run-mcp:
	uv run uvicorn apps.jira_mcp_server.main:app --host 0.0.0.0 --port 8080

run-client:
	uv run streamlit run apps/jira_client_app/app.py

docker-build:
	docker compose build

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down

docker-logs:
	docker compose logs -f
