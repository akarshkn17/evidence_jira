# agents.md

## Objective

Build a production-ready, low-ops, team-shareable **Jira Evidence Hub** composed of two containerized services:

1. **Remote Jira MCP Server**
   - Connects to Jira Cloud securely.
   - Exposes robust **read-only MCP tools** for Jira ticket retrieval and search.
   - Designed for remote hosting in the cloud.
   - Reusable by multiple teams and projects.

2. **Jira Client App**
   - Accepts natural-language questions from users.
   - Uses an LLM to generate JQL from the user request.
   - Calls the remote Jira MCP server to execute Jira reads.
   - Displays results to the user.
   - Stores evidence artifacts in GCP Cloud Storage.
   - Optionally captures **Playwright screenshots** of Jira ticket lists and ticket detail pages as evidence.
   - Stores workflow metadata, generated JQL, response summary, screenshots, and logs for each request.

The solution must be **simple, secure, observable, easy to operate, containerized, and deployable on GCP Cloud Run**.

---

## Primary Design Principles

- Keep the architecture simple.
- Favor managed services over self-managed infrastructure.
- Use **Cloud Run** instead of GKE unless a hard requirement appears later.
- Keep Jira access **read-only**.
- Minimize operational burden.
- Design for reuse across teams.
- Separate responsibilities cleanly:
  - MCP server = Jira access abstraction
  - Client app = NL query, orchestration, evidence generation, UI/API
- Make local development easy.
- Make cloud deployment reproducible.
- Make secrets safe by default.
- Make logs and request traces easy to inspect.
- Make each request auditable.

---

## Recommended Architecture

### Service 1: jira-mcp-server
A Python service exposing MCP tools over HTTP/SSE or streamable transport suitable for remote MCP clients.

Responsibilities:
- Authenticate to Jira Cloud using service credentials or API token backed by secure secret storage.
- Expose read-only tools for Jira issue retrieval.
- Validate and sanitize input.
- Enforce pagination, rate limits, timeouts, retries, and structured error handling.
- Return normalized Jira responses.
- Emit structured logs and request IDs.
- Support health/readiness endpoints.
- Support per-team configuration through environment variables and secret references.

Suggested stack:
- Python 3.11+
- FastAPI
- MCP server library / protocol implementation
- httpx
- pydantic
- structlog or standard structured JSON logging

### Service 2: jira-client-app
A Python application with a lightweight UI and API.

Responsibilities:
- Accept natural-language requests.
- Ask an LLM to generate JQL.
- Show generated JQL to the user before or alongside results.
- Call the remote Jira MCP server.
- Render results in a user-friendly way.
- Generate evidence bundles.
- Optionally run Playwright to capture Jira screenshots.
- Upload evidence and workflow metadata to GCS.
- Provide a per-request audit view showing:
  - user prompt
  - generated JQL
  - MCP request payload
  - MCP response summary
  - artifacts generated
  - GCS object paths
  - timestamps
  - request ID / correlation ID

Suggested stack:
- Python 3.11+
- **Streamlit** for fastest Python-first UI
- FastAPI for backend API endpoints if needed
- httpx
- Playwright
- google-cloud-storage
- pydantic
- structlog

### Why Streamlit over a custom frontend
Use Streamlit first because:
- you prefer Python
- low UI complexity
- fast iteration
- easy internal sharing
- sufficient for low usage
- avoids overbuilding

Use FastAPI behind the scenes only where backend APIs or internal separation is useful.

---

## Functional Requirements

### A. Jira MCP Server Tools
Implement comprehensive **read-only** Jira operations.

Minimum tools:
1. `get_issue`
   - Input: issue key or issue id
   - Output: full issue details with selected fields and raw payload option

2. `search_issues`
   - Input: JQL, fields, max_results, start_at, order_by
   - Output: paginated issue list

3. `list_project_issues`
   - Input: project key, filters, max_results
   - Output: issue list for a project

4. `get_issue_comments`
   - Input: issue key
   - Output: comments

5. `get_issue_changelog`
   - Input: issue key
   - Output: change history

6. `get_issue_transitions`
   - Input: issue key
   - Output: transition metadata if readable

7. `get_issue_links`
   - Input: issue key
   - Output: linked issue references

8. `get_issue_attachments_metadata`
   - Input: issue key
   - Output: attachment metadata only, no unsafe direct download by default

9. `list_projects`
   - Input: optional filters
   - Output: visible Jira projects

10. `get_project_metadata`
   - Input: project key
   - Output: project details, issue types, statuses if available

11. `get_current_user_visibility`
   - Output: who the Jira integration account is, and what access scope is available

12. `health_check`
   - Output: app health + Jira connectivity check

Nice-to-have tools:
- `search_users_readonly` if compliance allows
- `get_boards` / `get_sprints` only if clearly needed later
- `expand_issue_bundle` to fetch issue + comments + changelog together

### B. LLM + JQL Generation
The client app must:
- accept natural-language requests
- generate JQL deterministically where possible
- show generated JQL to the user
- allow the user to review the JQL
- call `search_issues` using generated JQL
- allow fetching individual ticket details using `get_issue`

Examples:
- “Fetch onboarding tickets from last 30 days”
- “Get all high priority bugs in project ABC”
- “Show ticket ABC-123 in full detail”
- “List offboarding tickets assigned to security”
- “Find tickets related to SSO failures last week”

### C. Evidence Storage
For every request, store an evidence bundle in GCS.

Evidence bundle should include:
- request metadata JSON
- natural language prompt
- generated JQL
- final Jira query parameters
- MCP request payload
- MCP response summary JSON
- normalized result JSON
- CSV export for list results
- optional HTML or markdown summary
- screenshot files if requested
- visualization / workflow artifact
- timestamps
- request ID / trace ID
- actor / app identity
- status (success / partial / failed)

Recommended object layout:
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

### D. Screenshot Feature
If the user asks for screenshots:
- use Playwright
- log in to Jira through supported enterprise auth flow
- navigate to the ticket list or issue pages
- capture full-page screenshots
- upload screenshots to GCS
- show screenshot links or previews in the client app

Important:
- build screenshot capture as an **optional mode**
- keep browser execution isolated
- protect secrets and session state
- handle SSO carefully

### E. Audit & Visualization
For each request generate a human-readable visualization artifact that explains:
- what the user asked
- what JQL was generated
- what MCP tool was called
- what response came back
- what evidence files were written
- where those files were stored

Use Mermaid diagrams for simplicity.

---

## Security Requirements

### Jira Authentication
Support secure Jira authentication patterns.
Preferred options:
1. Jira API token stored in Secret Manager
2. Service/integration account with least privilege
3. If enterprise SSO is required for screenshots, use a separate controlled browser-auth flow

Do not hardcode credentials.
Do not store secrets in repo.
Do not log secrets.
Do not expose raw auth headers.

### Secret Management
Use:
- GCP Secret Manager for Jira credentials
- GCP Secret Manager for LLM/API configuration if needed
- GCP Secret Manager for any session bootstrap secrets

### Access Control
- Keep Jira MCP server private by default.
- Require service-to-service authentication between client app and MCP server.
- Use per-service service accounts.
- Apply least privilege IAM.
- Limit GCS bucket access to writing/reading required paths only.

### Read-only Principle
The Jira MCP server must expose **read-only tools only**.
No create, update, transition, comment, or delete operations.

### Logging & Compliance
- Structured JSON logs
- Redact secrets and tokens
- Avoid logging entire raw Jira payloads unless explicitly configured
- Log request IDs, tool names, durations, result counts, and error classes
- Keep a safe audit trail

### Network & Exposure
- Client app may be public to authorized users or protected behind IAM/IAP depending on enterprise setup.
- MCP server should remain private/internal where possible.
- Prefer authenticated Cloud Run invocations.

---

## SSO / 2FA / Screenshot Strategy

Jira reads via API and screenshot capture should be treated separately.

### For Jira API Reads
Prefer API-based access using an integration account or token with read permissions.

### For Screenshot Capture
Because Jira UI uses SSO / 2FA:
- build screenshot capture as a separate component or code path
- support one of these patterns:
  1. Playwright persistent authenticated session stored securely and rotated carefully
  2. Manual bootstrap login flow to establish session state
  3. Enterprise-approved service account/browser automation identity if available

Do not assume password-only login.
Do not try to bypass MFA.
Document session bootstrap and renewal clearly.

If screenshot automation is too fragile for strict SSO environments, degrade gracefully:
- still return Jira data via API
- mark screenshot step as manual-or-admin-assisted
- preserve request metadata and explain why screenshot capture was skipped

---

## Cloud Deployment Requirements

### Preferred Platform
Use **Google Cloud Run** for both services:
- `jira-mcp-server`
- `jira-client-app`

### Supporting GCP Services
- Artifact Registry for images
- Secret Manager for secrets
- Cloud Storage for evidence
- Cloud Logging for centralized logs
- Cloud Monitoring for metrics and alerts
- IAM service accounts per service

Optional:
- Cloud Scheduler / Cloud Tasks only if async jobs are later needed
- Firestore or Cloud SQL only if request history persistence becomes necessary beyond GCS

### Why Cloud Run
- low ops
- low usage friendly
- container-native
- simple deployment
- scales down
- good fit for HTTP services
- works well with Secret Manager and service accounts

---

## Deliverables to Generate

The code generation agent should produce:

### 1. Repository Structure
A clean mono-repo, for example:
```text
jira-evidence-hub/
  apps/
    jira_client_app/
      app.py
      api/
      services/
      ui/
      playwright/
    jira_mcp_server/
      main.py
      tools/
      jira/
      auth/
  packages/
    shared/
      models/
      logging/
      config/
      gcs/
  infra/
    terraform/
      modules/
      environments/
        dev/
        prod/
  docs/
    architecture.md
    deployment.md
    security.md
    runbooks.md
    integration-guide.md
  tests/
  scripts/
  Dockerfile.client
  Dockerfile.mcp
  docker-compose.yml
  pyproject.toml
  README.md
```

### 2. Full Documentation
Generate high-quality docs for:
- setup
- local development
- cloud deployment
- secrets
- Jira configuration
- screenshot configuration
- evidence storage structure
- IAM and security model
- troubleshooting
- runbooks
- API and MCP tools

### 3. Terraform
Provide Terraform for:
- Artifact Registry
- service accounts
- IAM bindings
- Cloud Run services
- Secret Manager secrets
- GCS bucket
- optional log-based metrics / monitoring basics

Keep Terraform modular and simple.

### 4. Developer Experience
- `uv` for Python package management
- `.env.example`
- Makefile or task runner
- local docker-compose for dev
- clear commands for lint, test, run, deploy

### 5. Test Coverage
At minimum:
- unit tests for JQL generation pipeline
- Jira API client tests
- MCP tool tests
- evidence bundle generation tests
- screenshot workflow tests with mocks
- config validation tests

---

## Non-Goals

Do not build:
- Jira write operations
- workflow transitions
- comment posting
- ticket creation
- complex multi-cloud abstraction
- heavy frontend SPA
- Kubernetes deployment first
- overengineered event-driven architecture

---

## Implementation Guidance

### Suggested Request Flow
1. User enters natural-language query in client app
2. LLM converts query to JQL
3. App stores request metadata
4. App calls remote Jira MCP server
5. MCP server queries Jira
6. Results normalize into JSON + CSV
7. If requested, Playwright captures screenshots
8. Artifacts upload to GCS
9. App shows results + evidence links + workflow trace

### JQL Generation Guardrails
- ask LLM to return structured JSON
- keep a strict schema:
  - intent
  - jql
  - explanation
  - expected result type
  - screenshot_requested
  - issue_keys_if_any
- validate JQL output
- optionally constrain accessible projects
- reject dangerous or malformed outputs
- log prompt and final JQL separately

### Evidence Bundle Rules
Every request gets a unique request ID.
Always create:
- metadata JSON
- summary markdown
- request/response trace
If result is a list:
- store CSV and JSON
If result is a single issue:
- store issue JSON and human-readable markdown
If screenshots requested:
- add screenshots and screenshot metadata

### Logging Fields
Minimum log fields:
- timestamp
- severity
- request_id
- service_name
- environment
- user_input_hash or safe user identifier
- tool_name
- jira_endpoint
- duration_ms
- issue_count
- artifact_count
- gcs_prefix
- status
- error_code
- error_class

### Error Handling
Handle:
- invalid JQL
- Jira auth failure
- Jira rate limit
- missing ticket
- partial permissions
- screenshot login expiry
- GCS upload failure
- MCP connectivity failure
- LLM malformed output

Return user-friendly messages plus structured internal logs.

---

## Documentation Artifacts to Generate

Please generate these markdown files:

1. `README.md`
2. `docs/architecture.md`
3. `docs/deployment.md`
4. `docs/security.md`
5. `docs/runbooks.md`
6. `docs/integration-guide.md`
7. `docs/mcp-tools.md`
8. `docs/evidence-model.md`

Each should be polished and practical.

---

## Required Diagrams

Use Mermaid diagrams for:
- high-level architecture
- request lifecycle
- sequence diagram for NL query -> JQL -> MCP -> Jira -> GCS
- screenshot capture workflow
- deployment architecture on GCP
- evidence artifact structure

---

## Style Requirements for Generated Code and Docs

- Python-first
- concise and readable
- clear comments
- no unnecessary abstraction
- production-minded but simple
- secure defaults
- explicit configuration
- markdown docs should be copy-paste ready
- diagrams should render in Mermaid-compatible markdown
- examples should include local dev and Cloud Run deployment

---

## Acceptance Criteria

The project is successful when:
- a user can ask for ticket lists or individual ticket details from the client app
- the app generates JQL and shows it
- the client app calls a remote Jira MCP server
- the Jira MCP server returns read-only Jira data
- evidence artifacts are stored in GCS
- screenshots can be captured when supported
- the system is deployable on Cloud Run
- secrets are safely managed
- docs are good enough for another team to deploy and use
- another agent/project can consume this hub using the provided integration guide

---

## Specific Notes for the Coding Agent

- Use `uv`, not pip-based bootstrap.
- Keep code modular but not overabstracted.
- Prefer Cloud Run over GKE.
- Prefer Streamlit for the first UI version.
- Build screenshot support as optional and resilient.
- Keep Jira MCP server reusable by other teams.
- Make repo suitable for internal enterprise sharing.
- Include examples for Antigravity / Codex CLI / other agent-based callers.
- Include example request and response payloads.
- Include sample `.env.example`.
- Include sample Terraform variables.
- Include production deployment docs.

