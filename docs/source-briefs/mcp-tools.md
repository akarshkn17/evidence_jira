# MCP Tools

## Principles

- all tools are read-only
- inputs are schema-validated
- outputs are normalized
- large responses are paginated where possible
- all calls include request IDs in logs

## Tools

### `get_issue`
Fetch a single issue by key or ID.

**Input**
- `issue_key_or_id`
- `fields` optional
- `expand` optional

**Output**
- normalized issue object
- selected raw fields
- metadata block

### `search_issues`
Run JQL search.

**Input**
- `jql`
- `fields`
- `max_results`
- `start_at`
- `order_by`

**Output**
- issue list
- paging metadata
- total count

### `list_project_issues`
Convenience wrapper for project-scoped searches.

### `get_issue_comments`
Return issue comments.

### `get_issue_changelog`
Return issue history.

### `get_issue_transitions`
Return readable transition metadata only.

### `get_issue_links`
Return linked issues.

### `get_issue_attachments_metadata`
Return attachment metadata only.

### `list_projects`
Return visible projects.

### `get_project_metadata`
Return project metadata.

### `get_current_user_visibility`
Return integration account visibility information.

### `health_check`
Return service readiness and optional Jira connectivity status.

---

## Output normalization

Every tool should return:
- `status`
- `request_id`
- `tool_name`
- `data`
- `meta`
- `errors` if any
