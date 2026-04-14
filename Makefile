PYTHON ?= python

.PHONY: install lint test run-mcp run-client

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
