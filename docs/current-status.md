# Current Status

This file tracks what is implemented in the repository right now.

## Working now

- FastAPI server starts with health endpoints and read-only Jira tool routes
- Jira client can authenticate with Jira Cloud using email and API token
- Streamlit app can generate a request plan and invoke the MCP server
- local evidence bundles are created per request
- GCS upload is supported when bucket configuration and credentials are present
- tests and lint pass locally

## Partially implemented

### Jira tool coverage

Implemented:

- `health_check`
- `get_current_user_visibility`
- `get_issue`
- `search_issues`
- `list_project_issues`

Planned next:

- `get_issue_comments`
- `get_issue_changelog`
- `get_issue_links`
- `get_issue_transitions`
- `get_issue_attachments_metadata`
- `list_projects`
- `get_project_metadata`

### JQL generation

Implemented now:

- deterministic heuristic parser
- issue-key detection
- a few basic filters

Still pending:

- LLM-backed structured generation
- stronger JQL validation and allowlist enforcement

### Screenshots

Implemented now:

- config fields
- UI toggle
- reserved package structure

Still pending:

- Playwright browser execution
- secure Jira auth bootstrap for SSO/2FA
- screenshot artifact generation

## Validation state

Latest local checks completed during implementation:

- `uv run --extra dev pytest`
- `uv run --extra dev ruff check .`

Both passed.

## Source briefs

The original design and planning markdown files are preserved under:

```text
docs/source-briefs/
```
