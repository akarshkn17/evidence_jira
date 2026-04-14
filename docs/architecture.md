# Current Architecture

This document describes the architecture of the implementation that exists in the repository today.

## Overview

The current codebase has two Python applications plus a shared package:

```mermaid
flowchart LR
    U["User"] --> S["Streamlit Client App"]
    S --> J["LLM-backed JQL Generator"]
    S --> M["FastAPI Jira MCP Server"]
    M --> A["Jira REST API"]
    S --> E["Local Evidence Writer"]
    E -. optional .-> G["GCS Upload"]
    J --> L["OpenAI or Internal OpenAI-compatible LLM"]
    S --> P["Shared Models / Config / Logging"]
    M --> P
```

## Components

### 1. Streamlit client app

Location:

- `apps/jira_client_app/app.py`

Responsibilities today:

- capture a natural-language Jira request
- decide whether the request is a direct issue lookup or a search
- display the generated JQL plan
- call the MCP server over HTTP
- write evidence artifacts for the request
- show artifact paths in the UI

### 2. JQL generation service

Location:

- `apps/jira_client_app/services/jql.py`

Responsibilities today:

- detect issue keys like `ABC-123` directly when possible
- otherwise call a configured OpenAI-compatible `/chat/completions` endpoint
- require strict JSON output for the JQL plan
- validate the model response against the shared schema
- support:
  - OpenAI API
  - internal hosted OpenAI-compatible models
  - heuristic fallback mode for local/offline use

### 3. MCP client

Location:

- `apps/jira_client_app/services/mcp_client.py`

Responsibilities today:

- send JSON requests to the FastAPI MCP server surface
- parse the normalized response envelope

### 4. Evidence service

Location:

- `apps/jira_client_app/services/evidence.py`

Responsibilities today:

- create one request directory per user action
- write request metadata, request/response traces, markdown summary, and Mermaid workflow files
- write CSV for list responses
- optionally upload the finished bundle to GCS

### 5. Jira MCP server

Location:

- `apps/jira_mcp_server/main.py`
- `apps/jira_mcp_server/jira/client.py`

Responsibilities today:

- expose a read-only HTTP tool surface
- validate input through Pydantic request models
- call Jira Cloud REST endpoints with API-token auth
- normalize Jira responses into a common envelope
- return safe error structures

## Request flow

```mermaid
sequenceDiagram
    participant User
    participant Client as Streamlit Client App
    participant JQL as JQL Generation Service
    participant LLM as LLM Endpoint
    participant MCP as Jira MCP Server
    participant Jira as Jira Cloud
    participant Evidence as Evidence Service
    participant GCS as Google Cloud Storage

    User->>Client: Natural-language query
    Client->>JQL: Generate structured plan
    JQL->>LLM: OpenAI-compatible chat completion
    LLM-->>JQL: Strict JSON output
    JQL-->>Client: Intent + JQL
    Client->>MCP: get_issue or search_issues
    MCP->>Jira: Read-only REST API call
    Jira-->>MCP: Jira payload
    MCP-->>Client: Normalized response envelope
    Client->>Evidence: Build bundle
    Evidence-->>Client: Local artifact paths
    Evidence-. optional .->GCS: Upload bundle
    Client-->>User: Result summary + artifact paths
```

## Shared package design

The shared package under `packages/shared/` currently provides:

- settings loading from environment variables
- structured JSON logging setup
- request, response, and evidence models
- GCS directory upload helper

This keeps both services aligned on common data structures.

## Current tool surface

The current Jira MCP server implements:

- `health_check`
- `get_current_user_visibility`
- `get_issue`
- `search_issues`
- `list_project_issues`

These are exposed as FastAPI endpoints at:

```text
/mcp/tool/<tool_name>
```

## Current evidence model

For each request, the client app writes:

```mermaid
graph TD
    R["request_id"] --> A["request.json"]
    R --> B["generated_jql.txt"]
    R --> C["mcp_request.json"]
    R --> D["mcp_response_summary.json"]
    R --> E["issues.json"]
    R --> F["issues.csv (list results only)"]
    R --> G["summary.md"]
    R --> H["workflow.mmd"]
    R --> I["workflow.md"]
    R --> J["logs.jsonl"]
```

Storage path today:

```text
.artifacts/evidence/<env>/<yyyy>/<mm>/<dd>/<request_id>/
```

If configured, that directory is mirrored to GCS.

## Deployment scaffolding

The repo already includes:

- `Dockerfile.client`
- `Dockerfile.mcp`
- `docker-compose.yml`
- starter Terraform modules for:
  - Cloud Run
  - GCS bucket
  - Secret Manager
  - service accounts

The Terraform is a baseline scaffold, not a production-complete environment yet.

## Known gaps

The following architecture pieces are still planned rather than implemented:

- real MCP protocol transport
- screenshot worker and 2FA session handling
- richer Jira read-only tools
- full Cloud Run IAM wiring and secret references
- audit/history UI beyond the current single-request display
