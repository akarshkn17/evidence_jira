from fastapi import FastAPI, Request

from apps.jira_mcp_server.jira import JiraClient, JiraClientError
from apps.jira_mcp_server.tools import GetIssueInput, ListProjectIssuesInput, SearchIssuesInput
from packages.shared.config import get_settings
from packages.shared.logging import configure_logging, get_logger
from packages.shared.models import ErrorInfo, JiraEnvelope

settings = get_settings()
configure_logging(settings.log_level)
logger = get_logger("jira_mcp_server")
app = FastAPI(title="Jira MCP Server", version="0.1.0")
jira_client = JiraClient(settings)


def _request_id(request: Request, fallback: str) -> str:
    return request.headers.get("X-Request-ID", fallback)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
def readyz() -> dict[str, str]:
    return {"status": "ready"}


@app.post("/mcp/tool/health_check", response_model=JiraEnvelope)
def health_check(request: Request) -> JiraEnvelope:
    request_id = _request_id(request, "server-health-check")
    logger.info("mcp_tool_invoked", tool_name="health_check", request_id=request_id)
    result = jira_client.health_check()
    status = "success" if result.get("jira_reachable") else "partial"
    return JiraEnvelope(
        status=status,
        request_id=request_id,
        tool_name="health_check",
        data=result,
        meta={"service": "jira-mcp-server", "environment": settings.app_env},
    )


@app.post("/mcp/tool/get_current_user_visibility", response_model=JiraEnvelope)
def get_current_user_visibility(request: Request) -> JiraEnvelope:
    request_id = _request_id(request, "server-visibility-check")
    logger.info(
        "mcp_tool_invoked",
        tool_name="get_current_user_visibility",
        request_id=request_id,
    )
    try:
        data = jira_client.get_current_user_visibility()
        return JiraEnvelope(
            status="success",
            request_id=request_id,
            tool_name="get_current_user_visibility",
            data=data,
            meta={"service": "jira-mcp-server", "environment": settings.app_env},
        )
    except JiraClientError as exc:
        logger.warning("jira_current_user_failed", request_id=request_id, error=str(exc))
        return JiraEnvelope(
            status="failed",
            request_id=request_id,
            tool_name="get_current_user_visibility",
            data={},
            meta={"service": "jira-mcp-server", "environment": settings.app_env},
            errors=[ErrorInfo(code="jira_error", message=str(exc))],
        )


@app.post("/mcp/tool/get_issue", response_model=JiraEnvelope)
def get_issue(payload: GetIssueInput, request: Request) -> JiraEnvelope:
    request_id = _request_id(request, "server-get-issue")
    logger.info(
        "mcp_tool_invoked",
        tool_name="get_issue",
        request_id=request_id,
        issue_key_or_id=payload.issue_key_or_id,
    )
    try:
        data = jira_client.get_issue(payload.issue_key_or_id, payload.fields or None)
        return JiraEnvelope(
            status="success",
            request_id=request_id,
            tool_name="get_issue",
            data=data,
            meta={"service": "jira-mcp-server", "environment": settings.app_env},
        )
    except JiraClientError as exc:
        logger.warning(
            "jira_get_issue_failed",
            request_id=request_id,
            issue_key_or_id=payload.issue_key_or_id,
            error=str(exc),
        )
        return JiraEnvelope(
            status="failed",
            request_id=request_id,
            tool_name="get_issue",
            data={},
            meta={"service": "jira-mcp-server", "environment": settings.app_env},
            errors=[ErrorInfo(code="jira_error", message=str(exc))],
        )


@app.post("/mcp/tool/search_issues", response_model=JiraEnvelope)
def search_issues(payload: SearchIssuesInput, request: Request) -> JiraEnvelope:
    request_id = _request_id(request, "server-search-issues")
    logger.info(
        "mcp_tool_invoked",
        tool_name="search_issues",
        request_id=request_id,
        jql=payload.jql,
    )
    try:
        data = jira_client.search_issues(
            jql=payload.jql,
            fields=payload.fields or None,
            max_results=payload.max_results,
            start_at=payload.start_at,
        )
        return JiraEnvelope(
            status="success",
            request_id=request_id,
            tool_name="search_issues",
            data=data,
            meta={"service": "jira-mcp-server", "environment": settings.app_env},
        )
    except JiraClientError as exc:
        logger.warning(
            "jira_search_failed",
            request_id=request_id,
            jql=payload.jql,
            error=str(exc),
        )
        return JiraEnvelope(
            status="failed",
            request_id=request_id,
            tool_name="search_issues",
            data={},
            meta={"service": "jira-mcp-server", "environment": settings.app_env},
            errors=[ErrorInfo(code="jira_error", message=str(exc))],
        )


@app.post("/mcp/tool/list_project_issues", response_model=JiraEnvelope)
def list_project_issues(payload: ListProjectIssuesInput, request: Request) -> JiraEnvelope:
    request_id = _request_id(request, "server-list-project-issues")
    logger.info(
        "mcp_tool_invoked",
        tool_name="list_project_issues",
        request_id=request_id,
        project_key=payload.project_key,
    )
    try:
        data = jira_client.list_project_issues(payload.project_key, payload.max_results)
        return JiraEnvelope(
            status="success",
            request_id=request_id,
            tool_name="list_project_issues",
            data=data,
            meta={"service": "jira-mcp-server", "environment": settings.app_env},
        )
    except JiraClientError as exc:
        logger.warning(
            "jira_list_project_failed",
            request_id=request_id,
            project_key=payload.project_key,
            error=str(exc),
        )
        return JiraEnvelope(
            status="failed",
            request_id=request_id,
            tool_name="list_project_issues",
            data={},
            meta={"service": "jira-mcp-server", "environment": settings.app_env},
            errors=[ErrorInfo(code="jira_error", message=str(exc))],
        )
