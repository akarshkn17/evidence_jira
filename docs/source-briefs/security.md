# Security Guide

## Security objectives

- protect Jira credentials
- enforce read-only access
- restrict service-to-service calls
- preserve auditability
- minimize secret exposure
- avoid overcomplication

---

## Authentication model

### Jira API access
Use a dedicated Jira integration identity with the smallest possible read permissions.

Preferred:
- Jira API token for a controlled integration account
- project-scoped permissions if feasible

### Cloud service identity
Use per-service service accounts:
- one for client app
- one for MCP server

### Service-to-service calls
Require authenticated invocation from client app to MCP server.

---

## Secret handling

Use **Secret Manager** for:
- Jira API token
- Jira integration email
- LLM credentials or API keys
- screenshot bootstrap credentials if needed

Rules:
- never hardcode secrets
- never print secrets in logs
- never return secrets in API responses
- never store secrets in evidence artifacts

---

## Read-only enforcement

The Jira MCP server must implement read-only tools only.

Explicitly avoid:
- issue create
- issue update
- transition
- comment create/update
- attachment upload/delete
- admin endpoints

Add unit tests to prove no write methods are registered.

---

## Input validation

### Natural language request validation
- enforce length limits
- reject empty requests
- classify request type before execution

### JQL validation
- validate structured LLM output
- apply allowlists for projects where needed
- enforce result caps
- sanitize ordering / field selection

### MCP input validation
- validate keys, IDs, pagination, and field selections
- use pydantic models for all tool inputs

---

## Logging and audit

Use structured JSON logs.

Log:
- request ID
- service name
- operation name
- tool name
- duration
- result counts
- safe status codes
- safe GCS paths

Do not log:
- Jira token
- raw auth headers
- full browser session state
- sensitive cookies
- excessive issue payloads unless explicitly enabled

---

## Screenshot security

Screenshot capture is the riskiest part of this design because Jira UI access may require SSO and MFA.

Guidelines:
- treat browser automation as optional
- use a separate auth/session mechanism from API reads
- store session state securely
- rotate session state regularly
- protect screenshot job logs
- never bypass MFA controls
- degrade gracefully if policy disallows automation

---

## GCS evidence protection

Recommended controls:
- dedicated bucket for evidence
- least-privilege bucket IAM
- versioning enabled
- lifecycle rules for retention
- optional retention lock if compliance requires it

Avoid public bucket access.

---

## Threats to plan for

- leaked Jira token
- overbroad Jira permissions
- malformed or dangerous JQL
- abuse of screenshot automation
- accidental logging of sensitive data
- unauthorized invocation of MCP service
- evidence bucket misconfiguration

---

## Mitigations

- Secret Manager
- separate service accounts
- authenticated Cloud Run invocation
- least privilege IAM
- structured redacted logging
- explicit read-only tool registry
- result caps and timeouts
- per-request trace IDs
- bucket access restrictions

---

## Security review checklist

- [ ] no credentials in repo
- [ ] no write-capable Jira endpoints exposed
- [ ] MCP server not public unless required
- [ ] service accounts separated
- [ ] secrets loaded from Secret Manager
- [ ] evidence bucket not public
- [ ] logging redaction tested
- [ ] screenshot mode documented and gated
- [ ] dependency scanning enabled
- [ ] Terraform reviewed for least privilege
