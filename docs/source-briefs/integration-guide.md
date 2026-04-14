# Integration Guide

This guide explains how other internal agents, tools, or projects can use the Jira Evidence Hub.

---

## Integration options

There are three common ways to integrate:

1. **Call the Jira Client App**
   - best when you want natural-language to JQL plus evidence packaging
2. **Call the Jira MCP Server directly**
   - best when your agent already knows what Jira operation to perform
3. **Reuse the hub pattern in another project**
   - best when you want the same architecture embedded elsewhere

---

## Option 1: Use the Jira Client App

Use this when another agent wants:
- natural-language request handling
- JQL generation
- evidence storage
- optional screenshot generation
- human-readable summaries

Example flow:
1. external agent sends natural-language request
2. client app generates JQL
3. client app calls MCP server
4. client app stores evidence
5. client app returns summary + references

### Good fit for
- Antigravity workflows
- Codex CLI workflows
- internal Python automation
- simple evidence collection tasks

---

## Option 2: Use the Jira MCP Server directly

Use this when another system already has:
- JQL
- issue keys
- its own orchestration
- its own storage strategy

### Good fit for
- agent frameworks
- custom orchestration services
- analyst utilities
- other enterprise internal apps

### Direct MCP examples
- `get_issue("ABC-123")`
- `search_issues(jql="project = ABC AND priority = High")`
- `get_issue_changelog("ABC-123")`

---

## Option 3: Reuse the hub in another project

A separate project can:
- keep its own UI
- keep its own LLM prompt logic
- call the same remote MCP server
- optionally write artifacts to its own bucket

This is the best approach when teams want consistency without duplicating Jira connector code.

---

## Example consumer flow

```mermaid
sequenceDiagram
    participant Agent as External Agent
    participant Hub as Jira Client App
    participant MCP as Jira MCP Server
    participant Jira as Jira Cloud
    participant GCS as Cloud Storage

    Agent->>Hub: Natural language request
    Hub->>MCP: Jira retrieval request
    MCP->>Jira: Read-only API call
    Jira-->>MCP: Response
    MCP-->>Hub: Normalized result
    Hub->>GCS: Store evidence bundle
    Hub-->>Agent: Summary + artifact paths
```

---

## Recommended request contract

For integrations, define a simple request model:

```json
{
  "request_id": "optional-client-generated-id",
  "query": "Fetch onboarding tickets from last 30 days",
  "screenshot": false,
  "result_format": "summary_and_artifacts"
}
```

Example response:

```json
{
  "request_id": "generated-id",
  "status": "success",
  "generated_jql": "project = HR AND summary ~ \"onboarding\"",
  "result_count": 12,
  "artifacts": {
    "gcs_prefix": "gs://bucket/evidence/dev/2026/04/14/req-123/",
    "json": "issues.json",
    "csv": "issues.csv",
    "summary": "summary.md"
  }
}
```

---

## How to configure another agent to use this hub

### Minimal configuration
Provide:
- hub base URL or app URL
- authentication details
- allowed environments
- whether screenshots are permitted
- desired output format

### Suggested settings
- `JIRA_HUB_URL`
- `JIRA_HUB_AUTH_MODE`
- `JIRA_HUB_ENV`
- `JIRA_HUB_ENABLE_SCREENSHOTS`

---

## Antigravity / Codex CLI usage guidance

If you are using Antigravity, Codex CLI, or a similar agent harness:

### Pattern A: Use the hub as the execution layer
- agent interprets user intent
- agent calls the client app endpoint
- client app generates JQL and evidence
- agent returns summary to the user

### Pattern B: Use MCP server directly
- agent generates JQL itself
- agent calls Jira MCP tool directly
- agent handles output and storage separately

### Recommendation
Use **Pattern A** first because it centralizes:
- JQL generation rules
- evidence storage
- request logging
- screenshot handling
- audit model

---

## “CouponCore” / another project usage pattern

For another project or agent platform:
1. create a small adapter module
2. send a natural-language request or direct JQL
3. receive normalized output
4. optionally copy or index the artifact location

Suggested adapter responsibilities:
- request shaping
- auth token handling
- retry logic
- surfacing artifact links

---

## Governance recommendation

If multiple teams consume the same hub:
- publish a versioned API/MCP contract
- maintain shared docs
- publish environment-specific base URLs
- define ownership of secrets and Jira scopes
- define retention policy for evidence artifacts

---

## Best practice summary

- use client app for full workflow and evidence
- use direct MCP for advanced consumers
- keep Jira access read-only
- avoid duplicating Jira connector logic in every project
- standardize evidence output paths
