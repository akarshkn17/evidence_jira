# Evidence Model

## Goal

Every request should create a durable, inspectable, human-readable evidence bundle.

## Required artifacts

- request metadata JSON
- generated JQL
- MCP request payload
- MCP response summary
- normalized JSON result
- CSV export for list responses
- markdown summary
- workflow diagram
- logs for that request
- optional screenshots

## Layout

```text
gs://<bucket>/evidence/<env>/<yyyy>/<mm>/<dd>/<request_id>/
  request.json
  generated_jql.txt
  mcp_request.json
  mcp_response_summary.json
  issues.json
  issues.csv
  summary.md
  workflow.mmd
  workflow.md
  logs.jsonl
  screenshots/
```

## Metadata fields

Recommended `request.json` fields:
- request_id
- created_at
- environment
- user_query
- generated_jql
- screenshot_requested
- target_tool
- jira_scope
- result_count
- status
- gcs_prefix
- errors

## Workflow artifact

Use Mermaid for a simple trace.

Example:

```mermaid
flowchart LR
    A[User Query] --> B[LLM Generated JQL]
    B --> C[MCP Tool Call]
    C --> D[Jira API Response]
    D --> E[Artifact Generation]
    E --> F[GCS Upload]
```

## Retention guidance

Artifacts may contain sensitive operational information. Apply:
- access controls
- versioning
- lifecycle management
- retention policy aligned to team needs
