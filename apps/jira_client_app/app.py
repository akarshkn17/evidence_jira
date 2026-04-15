from __future__ import annotations

from typing import Any

import httpx
import streamlit as st

from apps.jira_client_app.browser_automation import ScreenshotService
from apps.jira_client_app.services import (
    EvidenceService,
    JqlGenerationError,
    JqlGenerationService,
    McpServerClient,
)
from packages.shared.config import get_settings
from packages.shared.logging import (
    bind_log_context,
    clear_log_context,
    configure_logging,
    get_logger,
)
from packages.shared.models import RequestContext

settings = get_settings()
configure_logging(settings.log_level, pretty=True)
logger = get_logger("jira_client_app.app")
jql_service = JqlGenerationService(settings)
mcp_client = McpServerClient(settings)
evidence_service = EvidenceService(settings)
screenshot_service = ScreenshotService(settings)


def _stringify_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, dict):
        if "displayName" in value:
            return str(value["displayName"])
        if "name" in value:
            return str(value["name"])
        if "value" in value:
            return str(value["value"])
        if "key" in value:
            return str(value["key"])
        return str(value)
    if isinstance(value, list):
        return ", ".join(_stringify_value(item) for item in value if item is not None)
    return str(value)


def _build_issue_table_rows(issues: list[dict[str, Any]]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for issue in issues:
        fields = issue.get("fields", {})
        rows.append(
            {
                "Key": _stringify_value(issue.get("key")),
                "Summary": _stringify_value(fields.get("summary")),
                "Status": _stringify_value(fields.get("status")),
                "Priority": _stringify_value(fields.get("priority")),
                "Assignee": _stringify_value(fields.get("assignee")),
                "Reporter": _stringify_value(fields.get("reporter")),
                "Project": _stringify_value(fields.get("project")),
                "Issue Type": _stringify_value(fields.get("issuetype")),
                "Created": _stringify_value(fields.get("created")),
                "Updated": _stringify_value(fields.get("updated")),
            }
        )
    return rows


def _build_issue_detail_rows(issue: dict[str, Any]) -> list[dict[str, str]]:
    fields = issue.get("fields", {})
    detail_keys = [
        ("Key", issue.get("key")),
        ("Summary", fields.get("summary")),
        ("Status", fields.get("status")),
        ("Priority", fields.get("priority")),
        ("Assignee", fields.get("assignee")),
        ("Reporter", fields.get("reporter")),
        ("Project", fields.get("project")),
        ("Issue Type", fields.get("issuetype")),
        ("Created", fields.get("created")),
        ("Updated", fields.get("updated")),
        ("Description", fields.get("description")),
        ("Labels", fields.get("labels")),
    ]
    return [
        {"Field": name, "Value": _stringify_value(value)}
        for name, value in detail_keys
        if _stringify_value(value)
    ]


def _render_result_data(response_data: dict[str, Any]) -> None:
    issues = response_data.get("issues", [])
    issue = response_data.get("issue")

    if issues:
        st.write(f"Returned `{len(issues)}` issue(s).")
        st.dataframe(
            _build_issue_table_rows(issues),
            use_container_width=True,
            height=420,
        )
        with st.expander("Raw response JSON"):
            st.json(response_data)
        return

    if issue:
        st.dataframe(
            _build_issue_detail_rows(issue),
            use_container_width=True,
            height=420,
        )
        with st.expander("Raw response JSON"):
            st.json(response_data)
        return

    st.json(response_data)

st.set_page_config(page_title="Jira Evidence Hub", layout="wide")
st.title("Jira Evidence Hub")
st.caption("Natural-language Jira retrieval with request-level evidence packaging.")

with st.sidebar:
    st.subheader("Runtime")
    st.write(f"Environment: `{settings.app_env}`")
    st.write(f"JQL mode: `{settings.llm_provider}` / `{settings.llm_model}`")
    st.write(f"Screenshots enabled: `{settings.enable_screenshots}`")

query = st.text_area(
    "What do you want to find in Jira?",
    placeholder=(
        'Examples: "Get ABC-123 in full detail" or '
        '"Find high priority bugs in project SEC from last 30 days"'
    ),
    height=120,
)
want_screenshot = st.checkbox(
    "Request screenshots",
    disabled=not settings.enable_screenshots,
    help="Screenshot capture is optional and disabled by default.",
)

if st.button("Run query", type="primary", disabled=not query.strip()):
    context = RequestContext(environment=settings.app_env, screenshot_requested=want_screenshot)
    clear_log_context()
    bind_log_context(
        request_id=context.request_id,
        environment=context.environment,
        service_name="jira-client-app",
    )
    logger.info(
        "jira_client_query_received",
        query=query.strip(),
        screenshot_requested=want_screenshot,
    )
    try:
        plan = jql_service.generate(query, screenshot_requested=want_screenshot)
    except JqlGenerationError as exc:
        logger.error("jql_generation_failed", error=str(exc))
        st.error(f"Failed to generate JQL from the configured LLM path: {exc}")
        st.stop()

    st.subheader("Generated plan")
    st.json(plan.model_dump(mode="json"))
    if "heuristic-fallback" in plan.model_name:
        st.warning(
            "The configured LLM could not generate JQL for this request, "
            "so the app used the built-in heuristic fallback."
        )

    tool_name = "get_issue" if plan.intent == "get_issue" else "search_issues"
    if plan.intent == "get_issue":
        tool_payload = {"issue_key_or_id": plan.issue_keys_if_any[0], "fields": []}
    else:
        tool_payload = {"jql": plan.jql, "fields": [], "max_results": settings.jira_max_results}

    try:
        response = mcp_client.call_tool(tool_name, tool_payload, request_id=context.request_id)
    except httpx.HTTPError as exc:
        logger.error("mcp_tool_call_failed", tool_name=tool_name, error=str(exc))
        st.error(f"Failed to reach the Jira MCP server: {exc}")
    else:
        logger.info(
            "mcp_tool_call_completed",
            tool_name=tool_name,
            response_status=response.status,
        )
        bundle_dir = evidence_service.get_bundle_dir(context)
        screenshot_result = None
        if want_screenshot:
            screenshot_result = screenshot_service.capture(bundle_dir, plan, response)
            logger.info(
                "screenshot_capture_result",
                status=screenshot_result.status,
                warning_count=len(screenshot_result.warnings),
                file_count=len(screenshot_result.files),
            )
            for warning in screenshot_result.warnings:
                st.warning(warning)

        bundle = evidence_service.build_bundle(
            context,
            query,
            plan,
            tool_payload,
            response,
            bundle_dir=bundle_dir,
            extra_files=screenshot_result.files if screenshot_result else None,
            extra_metadata={
                "screenshot_status": (
                    screenshot_result.status if screenshot_result else "not_requested"
                ),
                "screenshot_metadata": screenshot_result.metadata if screenshot_result else [],
                "screenshot_warnings": screenshot_result.warnings if screenshot_result else [],
            },
        )
        logger.info(
            "jira_client_request_completed",
            bundle_status=bundle.status,
            gcs_prefix=bundle.gcs_prefix,
            artifact_count=len(bundle.artifacts),
        )

        st.subheader("Result summary")
        st.write(f"Tool: `{response.tool_name}`")
        st.write(f"Status: `{response.status}`")
        _render_result_data(response.data)
        if response.errors:
            with st.expander("Response errors"):
                st.json([error.model_dump(mode="json") for error in response.errors])
        with st.expander("Response metadata"):
            st.json(response.meta)

        st.subheader("Evidence bundle")
        st.write(f"Local artifact directory: `{bundle.local_directory}`")
        if bundle.gcs_prefix:
            st.write(f"GCS prefix: `{bundle.gcs_prefix}`")

        for artifact in bundle.artifacts:
            st.write(f"- `{artifact.name}` -> `{artifact.local_path}`")
