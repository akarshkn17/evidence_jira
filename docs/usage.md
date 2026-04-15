# Usage Guide

This guide describes how to use the code that exists in the repository today.

## Prerequisites

- Python 3.11+
- `uv`
- Jira Cloud URL, email, and API token
- optional GCP credentials if you want GCS uploads

## Environment setup

Copy the example file and fill in the Jira settings:

```bash
cp .env.example .env
```

Recommended minimum config:

```bash
APP_ENV=dev
LOG_LEVEL=INFO
ARTIFACT_ROOT=.artifacts
MCP_SERVER_URL=http://localhost:8080
JIRA_BASE_URL=https://your-domain.atlassian.net
JIRA_EMAIL=integration-account@example.com
JIRA_API_TOKEN=your-token
JIRA_MAX_RESULTS=50
LLM_PROVIDER=openai
LLM_MODEL=gpt-4.1-mini
LLM_API_KEY=your-llm-token
ENABLE_SCREENSHOTS=false
```

For an internal hosted OpenAI-compatible endpoint:

```bash
LLM_PROVIDER=internal
LLM_MODEL=your-model-name
LLM_API_BASE_URL=https://your-internal-llm-host/v1
LLM_API_TOKEN=your-token
LLM_TIMEOUT_SECONDS=30
```

Optional GCS config:

```bash
GCS_EVIDENCE_BUCKET=your-bucket-name
GCP_PROJECT_ID=your-project-id
```

## Terraform environment config

Do not put real project IDs, bucket names, or image references into the tracked example files.

Use the committed example as a starting point:

```bash
cp infra/terraform/environments/dev/terraform.tfvars.example infra/terraform/environments/dev/terraform.tfvars
```

Then fill in your real values only in the local `terraform.tfvars` file.

The repo ignores `*.tfvars` by default, so your environment-specific Terraform values stay local unless you explicitly override that behavior.

## Install dependencies

```bash
uv sync --extra dev
```

## Run the services

### Start the Jira MCP server

```bash
uv run uvicorn apps.jira_mcp_server.main:app --host 0.0.0.0 --port 8080
```

Useful endpoints:

- `GET /healthz`
- `GET /readyz`
- `POST /mcp/tool/health_check`
- `POST /mcp/tool/get_current_user_visibility`
- `POST /mcp/tool/get_issue`
- `POST /mcp/tool/search_issues`
- `POST /mcp/tool/list_project_issues`

### Start the client app

```bash
uv run streamlit run apps/jira_client_app/app.py
```

The app will:

1. accept a natural-language request
2. send the request to the configured LLM endpoint
3. choose `get_issue` or `search_issues`
4. call the Jira MCP server
5. write the evidence bundle
6. show the response envelope and artifact locations

## Local Docker workflow

Build and start both services:

```bash
docker compose up --build -d
```

Check container health:

```bash
curl http://localhost:8080/healthz
curl http://localhost:8501/
```

The Docker Compose setup overrides the client container MCP target to:

```text
http://jira-mcp-server:8080
```

so the Streamlit container talks to the MCP container over the Compose network instead of trying to call itself on `localhost`.

Artifacts are bind-mounted to the host at:

```text
.artifacts/
```

If `PLAYWRIGHT_STORAGE_STATE_PATH` is set in your local `.env`, Docker Compose mounts that file into the client container and rewrites the in-container path automatically for screenshot capture.

GCS uploads from inside Docker require credentials inside the container environment. If you only authenticated on the host, the client container will not automatically inherit those credentials.

Stop the stack with:

```bash
docker compose down
```

## How NL-to-JQL works now

The current implementation supports two modes:

### 1. LLM mode

If `LLM_PROVIDER` is anything other than `heuristic`, the client app sends a request to an OpenAI-compatible
`/chat/completions` endpoint with:

- a system prompt that forces strict JSON output
- the natural-language Jira query
- the screenshot flag
- the optional Jira project allowlist

The response is validated against the internal `JqlGenerationResult` schema before being used.

### 2. Heuristic mode

If `LLM_PROVIDER=heuristic`, the app uses a local rule-based translator instead of a model call.

This is useful for offline development, but it is much less flexible than LLM mode.

## Example requests

Examples that work best with the current heuristic JQL generator:

- `Get ABC-123 in full detail`
- `Find high priority bugs in project SEC from last 30 days`
- `Show project HR onboarding tickets from last week`

Examples that benefit from the LLM-backed generator:

- `fetch the list of onboarding tickets in 2025 year`
- `show offboarding tickets assigned to security from q1 2025`
- `find SSO-related incidents from last quarter`

## Calling the Jira MCP server directly

### `health_check`

```bash
curl -X POST http://localhost:8080/mcp/tool/health_check
```

### `get_issue`

```bash
curl -X POST http://localhost:8080/mcp/tool/get_issue \
  -H "Content-Type: application/json" \
  -d "{\"issue_key_or_id\":\"ABC-123\",\"fields\":[]}"
```

### `search_issues`

```bash
curl -X POST http://localhost:8080/mcp/tool/search_issues \
  -H "Content-Type: application/json" \
  -d "{\"jql\":\"project = \\\"SEC\\\" ORDER BY updated DESC\",\"fields\":[],\"max_results\":25}"
```

## Evidence bundle behavior

Artifacts are written under:

```text
.artifacts/evidence/<env>/<yyyy>/<mm>/<dd>/<request_id>/
```

The current implementation always writes:

- request metadata
- generated JQL
- MCP request payload
- MCP response summary
- result JSON
- markdown summary
- Mermaid workflow
- request log snapshot

For list results it also writes `issues.csv`.

If `GCS_EVIDENCE_BUCKET` is configured, the bundle uploader attempts to mirror the artifact directory to:

```text
gs://<bucket>/evidence/<env>/<yyyy>/<mm>/<dd>/<request_id>/
```

## Current screenshot behavior

Screenshot capture is not implemented yet.

What exists today:

- screenshot config flags in settings
- UI toggle wiring
- Playwright screenshot service using stored Jira browser session state
- request-folder screenshot artifacts under `screenshots/`
- screenshot status and metadata in `request.json`

What does not exist yet:

- automated Jira login bootstrap flow
- managed rotation of stored browser session state

### Local screenshot setup

1. Install the Playwright browser runtime:

```bash
uv run playwright install chromium
```

2. Create a Playwright storage state file after completing Jira login manually.
   The app expects `PLAYWRIGHT_STORAGE_STATE_PATH` to point to that file.

3. Set these values in `.env`:

```bash
ENABLE_SCREENSHOTS=true
PLAYWRIGHT_STORAGE_STATE_PATH=C:\\path\\to\\jira-storage-state.json
PLAYWRIGHT_BROWSER=chromium
PLAYWRIGHT_HEADLESS=true
PLAYWRIGHT_NAVIGATION_TIMEOUT_SECONDS=30
SCREENSHOT_ISSUE_LIMIT=3
```

4. Restart the app and check the `Request screenshots` box in Streamlit.

The current implementation can capture:

- the Jira issue list page for search requests
- up to `SCREENSHOT_ISSUE_LIMIT` issue detail pages from list results
- the issue detail page for single-issue requests

## Tests and lint

```bash
uv run --extra dev ruff check .
uv run --extra dev pytest
```

## Troubleshooting

### Jira calls fail with configuration errors

Check:

- `JIRA_BASE_URL`
- `JIRA_EMAIL`
- `JIRA_API_TOKEN`

### Client app cannot reach the MCP server

Check:

- the MCP server is running on port `8080`
- `MCP_SERVER_URL` points to the correct base URL

### GCS upload fails

Check:

- `GCS_EVIDENCE_BUCKET`
- local Google credentials
- bucket permissions
