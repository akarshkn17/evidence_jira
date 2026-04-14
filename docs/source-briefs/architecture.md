# Architecture

## Overview

The system consists of two deployable services and a small set of managed GCP dependencies.

```mermaid
flowchart TB
    subgraph Users
        U1[Analyst / Engineer]
        U2[Other Internal Agents]
    end

    subgraph CloudRun
        APP[Jira Client App]
        MCP[Jira MCP Server]
    end

    subgraph GCP
        SM[Secret Manager]
        GCS[Cloud Storage]
        LOG[Cloud Logging]
        MON[Cloud Monitoring]
        AR[Artifact Registry]
    end

    subgraph External
        LLM[LLM Provider]
        JIRA[Jira Cloud]
    end

    U1 --> APP
    U2 --> APP
    U2 --> MCP
    APP --> LLM
    APP --> MCP
    MCP --> JIRA
    APP --> GCS
    APP --> LOG
    MCP --> LOG
    LOG --> MON
    APP -. reads secrets .-> SM
    MCP -. reads secrets .-> SM
    AR --> APP
    AR --> MCP
```

## Core components

### Jira MCP Server
Purpose:
- provide a stable, reusable, read-only Jira interface
- abstract Jira API specifics away from callers
- standardize output shape and error handling

Key properties:
- remote deployable
- team-shareable
- authenticated
- read-only
- normalized responses
- observable

### Jira Client App
Purpose:
- provide the user-facing workflow
- turn natural language into JQL
- execute Jira lookups through MCP
- generate evidence artifacts
- capture optional screenshots
- display results and request trace

## Component boundaries

### What belongs in the MCP server
- Jira authentication
- Jira REST API calls
- pagination handling
- response normalization
- MCP tool schema
- Jira-specific validation
- read-only enforcement

### What belongs in the client app
- NL request intake
- LLM prompt and JQL generation
- UI / API surface
- evidence packaging
- screenshot orchestration
- GCS uploads
- visualization generation
- user-facing summaries

## Request lifecycle

```mermaid
flowchart LR
    A[User query] --> B[Validate input]
    B --> C[Generate request ID]
    C --> D[Ask LLM for JQL]
    D --> E[Validate JQL result]
    E --> F[Call MCP tool]
    F --> G[Get Jira response]
    G --> H[Normalize results]
    H --> I[Generate CSV/JSON/summary]
    I --> J{Screenshot requested?}
    J -- Yes --> K[Capture Playwright screenshots]
    J -- No --> L[Skip screenshot stage]
    K --> M[Upload artifacts to GCS]
    L --> M
    M --> N[Generate workflow diagram]
    N --> O[Return results + evidence paths]
```

## Deployment model

Use Cloud Run for both services.

### Service A: jira-mcp-server
- private ingress when possible
- authenticated invocation only
- dedicated service account
- low min instances
- moderate timeout

### Service B: jira-client-app
- internal or externally reachable depending org requirements
- authenticated to call MCP server
- dedicated service account
- environment-based config

## Why Cloud Run

Cloud Run is the best first deployment target here because:
- container-native
- scales down for low usage
- avoids cluster operations
- integrates well with service accounts and secrets
- easy to replicate across team environments

## Data model

Each request should produce:
- one request metadata record
- one normalized Jira result set
- one human-readable summary
- optional screenshot set
- one workflow trace artifact
- references to GCS object paths

## Evidence design

```mermaid
graph TD
    R[Request ID] --> M1[request.json]
    R --> M2[generated_jql.txt]
    R --> M3[mcp_request.json]
    R --> M4[mcp_response_summary.json]
    R --> M5[issues.json]
    R --> M6[issues.csv]
    R --> M7[summary.md]
    R --> M8[workflow.mmd]
    R --> M9[logs.jsonl]
    R --> S[screenshots/]
```

## Screenshot architecture

Keep screenshots optional and isolated.

```mermaid
sequenceDiagram
    participant User
    participant App
    participant Browser as Playwright
    participant Jira
    participant GCS

    User->>App: Request data + screenshot
    App->>Browser: Start authenticated browser flow
    Browser->>Jira: Navigate to issue list / issue pages
    Jira-->>Browser: Rendered UI
    Browser->>Browser: Capture full-page screenshot
    Browser->>GCS: Upload image artifact
    App-->>User: Return evidence links
```

## Reliability notes

- use timeouts for Jira and LLM calls
- apply retries on safe transient failures
- keep screenshots best-effort
- always emit a request summary even on partial failure
- keep evidence metadata separate from large payloads

## Multi-team reuse

The architecture supports reuse by:
- exposing a stable Jira MCP contract
- keeping deployment environment-driven
- separating Jira access from caller logic
- providing documentation for external consumers
