# Jira Evidence Hub

A lightweight, production-minded platform for querying Jira through a remote **MCP server**, generating **JQL from natural language**, and storing **evidence bundles** in **Google Cloud Storage**.

This project is designed for:
- low operational overhead
- internal team reuse
- secure secret handling
- read-only Jira access
- optional screenshot evidence capture
- deployment on **Google Cloud Run**

---

## What this system does

The solution has two services:

### 1. Jira MCP Server
A remote, containerized service that exposes **read-only Jira tools** through MCP.

Examples:
- get a ticket by key
- search by JQL
- list project issues
- fetch comments
- fetch changelog
- fetch issue links
- inspect project metadata

### 2. Jira Client App
A Python-first app that:
- accepts natural-language requests
- asks an LLM to generate JQL
- calls the remote Jira MCP server
- displays the results
- stores evidence artifacts in GCS
- optionally captures Playwright screenshots

---

## Why this architecture

This approach keeps the system simple:

- **MCP server** = reusable Jira access layer
- **Client app** = user workflow, JQL generation, evidence collection
- **Cloud Run** = low-cost, low-ops hosting
- **Cloud Storage** = durable evidence storage
- **Secret Manager** = secure secret handling

---

## Key capabilities

- read-only Jira access
- natural-language to JQL generation
- ticket list and single-ticket retrieval
- evidence bundling into JSON / CSV / markdown
- optional Jira UI screenshot capture
- request-level traceability
- structured logging
- team-shareable deployment model
- reusable by other internal agents and tools

---

## Recommended stack

- Python 3.11+
- Streamlit
- FastAPI
- httpx
- Playwright
- Google Cloud Storage SDK
- Pydantic
- Structured JSON logging
- Terraform
- Cloud Run
- Secret Manager
- Artifact Registry

---

## Architecture

```mermaid
flowchart LR
    U[User] --> UI[Jira Client App]
    UI --> LLM[LLM JQL Generator]
    UI --> MCP[Jira MCP Server]
    MCP --> JIRA[Jira Cloud API]
    UI --> GCS[Cloud Storage Evidence Bucket]
    UI --> LOGS[Cloud Logging / Monitoring]

    UI -. optional .-> PW[Playwright Screenshot Worker]
    PW --> JIRA
    PW --> GCS
```

---

## Main request flow

```mermaid
sequenceDiagram
    participant User
    participant App as Jira Client App
    participant LLM as LLM
    participant MCP as Jira MCP Server
    participant Jira as Jira Cloud
    participant GCS as Cloud Storage

    User->>App: Natural language query
    App->>LLM: Convert request to JQL
    LLM-->>App: Structured JQL result
    App->>MCP: Read-only tool request
    MCP->>Jira: Jira API request
    Jira-->>MCP: Jira response
    MCP-->>App: Normalized response
    App->>GCS: Upload evidence bundle
    App-->>User: Results + JQL + evidence links
```

---

## Example use cases

- “Fetch onboarding tickets from last 30 days”
- “Get ABC-123 with full detail”
- “List high-priority bugs in project SEC”
- “Show offboarding tickets assigned to security”
- “Fetch the tickets and capture a screenshot of the list”

---

## Repository structure

```text
jira-evidence-hub/
  apps/
    jira_client_app/
    jira_mcp_server/
  packages/
    shared/
  infra/
    terraform/
  docs/
  tests/
  scripts/
  Dockerfile.client
  Dockerfile.mcp
  docker-compose.yml
  pyproject.toml
  README.md
```

---

## Jira MCP tools

Minimum tool set:

- `get_issue`
- `search_issues`
- `list_project_issues`
- `get_issue_comments`
- `get_issue_changelog`
- `get_issue_transitions`
- `get_issue_links`
- `get_issue_attachments_metadata`
- `list_projects`
- `get_project_metadata`
- `get_current_user_visibility`
- `health_check`

All tools must remain **read-only**.

---

## Evidence model

Each request should create a dedicated evidence directory:

```text
gs://<bucket>/evidence/<env>/<yyyy>/<mm>/<dd>/<request_id>/
  request.json
  generated_jql.txt
  mcp_request.json
  mcp_response_summary.json
  issues.csv
  issues.json
  summary.md
  workflow.mmd
  workflow.md
  screenshots/
    issue-list.png
    ABC-123.png
  logs.jsonl
```

---

## Deployment model

Deploy both services on **Cloud Run**:

- `jira-mcp-server`
- `jira-client-app`

Supporting GCP services:
- Artifact Registry
- Secret Manager
- Cloud Storage
- Cloud Logging
- Cloud Monitoring
- IAM service accounts

---

## Security model

### Secrets
Store Jira credentials, LLM config, and other secrets in **Secret Manager**.

### Identity
Use separate service accounts:
- client app service account
- MCP server service account

### Access
- keep the MCP server private
- let the client app call it using authenticated service-to-service access
- use least-privilege permissions on GCS and secrets

### Jira safety
Only support **read** operations.
No ticket creation, updates, comments, or transitions.

---

## Screenshot support

Screenshot capture is optional because Jira UI automation often depends on enterprise SSO.

Recommended approach:
- treat screenshots as a separate workflow
- use Playwright with controlled session management
- support persistent authenticated session state where enterprise policy allows
- degrade gracefully if SSO prevents reliable automation

---

## Local development

### Prerequisites
- Python 3.11+
- `uv`
- Docker
- GCP project
- Jira Cloud access
- access to required secrets

### Typical local steps
```bash
uv sync
cp .env.example .env
docker compose up --build
```

---

## Cloud deployment

### High level
1. create Artifact Registry
2. create GCS evidence bucket
3. create Secret Manager secrets
4. create service accounts
5. deploy Jira MCP server to Cloud Run
6. deploy Jira client app to Cloud Run
7. bind IAM permissions
8. configure authenticated service-to-service invocation

---

## Example environment variables

```bash
APP_ENV=dev
GCP_PROJECT_ID=your-project
GCS_EVIDENCE_BUCKET=your-bucket
JIRA_BASE_URL=https://your-domain.atlassian.net
JIRA_EMAIL=integration-account@example.com
JIRA_API_TOKEN_SECRET=jira-api-token
MCP_SERVER_URL=https://jira-mcp-server-xxxxx.run.app
LLM_PROVIDER=openai
LLM_MODEL=gpt-5
ENABLE_SCREENSHOTS=false
```

---

## Terraform scope

Terraform should provision:
- Artifact Registry repository
- GCS bucket
- Secret Manager secrets
- Cloud Run services
- service accounts
- IAM bindings
- optional alerting primitives

Keep it modular and easy to understand.

---

## Operational guidance

### Observability
Capture:
- request ID
- JQL generated
- MCP tool used
- Jira endpoint group used
- result count
- artifact paths
- latency
- error category

### Runbooks
Include:
- Jira auth failures
- invalid JQL
- screenshot login expiry
- GCS upload failures
- Cloud Run deployment rollback
- secret rotation steps

---

## Integration by other agents

Other apps or agents should be able to:
1. generate or provide JQL
2. call the remote Jira MCP server
3. receive normalized Jira data
4. optionally write their own evidence to GCS or delegate that to this hub

See `docs/integration-guide.md`.

---

## Suggested roadmap

### Phase 1
- MCP read tools
- Streamlit app
- JQL generation
- GCS evidence upload
- Cloud Run deployment
- basic logging

### Phase 2
- screenshot capture
- richer request trace UI
- more robust audit views
- additional Jira metadata tools

### Phase 3
- stronger policy controls
- project-specific allowlists
- shared request history index
- richer dashboards

---

## Non-goals

- Jira write operations
- GKE-first deployment
- complex microservice sprawl
- heavy frontend framework
- overengineered async architecture

---

## Success criteria

The project is successful when:
- users can fetch issue lists or single issue details
- JQL generation is visible and auditable
- results are stored in GCS as evidence
- screenshots work where permitted
- Cloud Run deployment is simple
- another team can deploy and reuse the platform from the docs
