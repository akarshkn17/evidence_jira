# Jira Evidence Hub

This repository now contains the first working implementation of the Jira Evidence Hub:

- a FastAPI-based Jira MCP server shell
- a Streamlit client app shell
- shared config, logging, and evidence models
- local evidence bundle generation
- starter Terraform and container scaffolding

The original planning and requirement documents have been preserved under [docs/source-briefs](docs/source-briefs).

## Current implementation status

Implemented now:

- shared settings and structured logging
- Jira REST client wiring for read-only access
- MCP-style HTTP tool endpoints for:
  - `health_check`
  - `get_current_user_visibility`
  - `get_issue`
  - `search_issues`
  - `list_project_issues`
- Streamlit UI for natural-language Jira queries
- LLM-backed JQL generation via OpenAI or an internal OpenAI-compatible endpoint
- deterministic issue-key detection and heuristic fallback mode
- evidence bundle generation to local storage
- optional GCS upload when a bucket is configured
- tests for config parsing, JQL generation, and evidence bundle creation

Not implemented yet:

- true MCP protocol transport beyond the current HTTP tool surface
- remaining Jira read-only tools like comments, changelog, links, and attachments
- Playwright screenshot execution and 2FA session bootstrap
- complete Terraform IAM bindings and production deployment flow

## Repository layout

```text
apps/
  jira_client_app/
  jira_mcp_server/
packages/
  shared/
infra/
  terraform/
docs/
  architecture.md
  usage.md
  current-status.md
  source-briefs/
tests/
```

## Quick start

### 1. Install dependencies

```bash
uv sync --extra dev
```

### 2. Create local env

```bash
cp .env.example .env
```

Minimum useful variables:

```bash
APP_ENV=dev
MCP_SERVER_URL=http://localhost:8080
JIRA_BASE_URL=https://your-domain.atlassian.net
JIRA_EMAIL=integration-account@example.com
JIRA_API_TOKEN=your-token
LLM_PROVIDER=openai
LLM_MODEL=gpt-4.1-mini
LLM_API_KEY=your-llm-token
```

If `GCS_EVIDENCE_BUCKET` is empty, evidence artifacts stay local under `.artifacts/`.

For an internal hosted OpenAI-compatible model, set:

```bash
LLM_PROVIDER=internal
LLM_API_BASE_URL=https://your-internal-llm-host/v1
LLM_API_TOKEN=your-internal-token
```

## Terraform config safety

Keep real Terraform environment values out of Git.

Use the tracked example only as a template:

```bash
cp infra/terraform/environments/dev/terraform.tfvars.example infra/terraform/environments/dev/terraform.tfvars
```

Then edit the local `terraform.tfvars` with your real `project_id`, bucket name, and image paths.

The repo now ignores `*.tfvars` and `*.tfvars.json` by default, while still tracking `*.tfvars.example`.

### 3. Start the Jira MCP server

```bash
uv run uvicorn apps.jira_mcp_server.main:app --host 0.0.0.0 --port 8080
```

### 4. Start the client app

```bash
uv run streamlit run apps/jira_client_app/app.py
```

Open the Streamlit app in your browser and enter a request like:

- `Get ABC-123 in full detail`
- `Find high priority bugs in project SEC from last 30 days`

## Evidence output

Each successful client-app request writes a local evidence bundle under:

```text
.artifacts/evidence/<env>/<yyyy>/<mm>/<dd>/<request_id>/
```

The current implementation writes:

- `request.json`
- `generated_jql.txt`
- `mcp_request.json`
- `mcp_response_summary.json`
- `issues.json`
- `issues.csv` for list responses
- `summary.md`
- `workflow.mmd`
- `workflow.md`
- `logs.jsonl`

If `GCS_EVIDENCE_BUCKET` is configured and Google credentials are available, the same directory is uploaded to GCS.

## Local Docker smoke test

Build and run both services locally with Docker Compose:

```bash
docker compose up --build -d
```

Then verify:

```bash
curl http://localhost:8080/healthz
curl http://localhost:8501/
```

Important notes for container testing:

- keep `MCP_SERVER_URL` in `.env` generic; Docker Compose overrides it to `http://jira-mcp-server:8080` for the client container
- artifacts are written to `.artifacts/` on the host through a bind mount
- screenshots work in the client image because Playwright and Chromium are installed there
- if `PLAYWRIGHT_STORAGE_STATE_PATH` is set in `.env`, Docker Compose mounts that host file into the client container and rewrites the in-container path automatically
- GCS uploads from inside Docker still need credentials available inside the container; local host ADC does not automatically appear inside the container

Stop the stack with:

```bash
docker compose down
```

## Documentation

- Current implementation architecture: [docs/architecture.md](docs/architecture.md)
- Current usage guide: [docs/usage.md](docs/usage.md)
- Current implementation scope and gaps: [docs/current-status.md](docs/current-status.md)
- Original source briefs: [docs/source-briefs](docs/source-briefs)

## Validation

```bash
uv run --extra dev ruff check .
uv run --extra dev pytest
```
