from __future__ import annotations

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
from packages.shared.logging import configure_logging
from packages.shared.models import RequestContext

settings = get_settings()
configure_logging(settings.log_level)
jql_service = JqlGenerationService(settings)
mcp_client = McpServerClient(settings)
evidence_service = EvidenceService(settings)
screenshot_service = ScreenshotService(settings)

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
    try:
        plan = jql_service.generate(query, screenshot_requested=want_screenshot)
    except JqlGenerationError as exc:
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
        response = mcp_client.call_tool(tool_name, tool_payload)
    except httpx.HTTPError as exc:
        st.error(f"Failed to reach the Jira MCP server: {exc}")
    else:
        bundle_dir = evidence_service.get_bundle_dir(context)
        screenshot_result = None
        if want_screenshot:
            screenshot_result = screenshot_service.capture(bundle_dir, plan, response)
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

        st.subheader("Result summary")
        st.json(response.model_dump(mode="json"))

        st.subheader("Evidence bundle")
        st.write(f"Local artifact directory: `{bundle.local_directory}`")
        if bundle.gcs_prefix:
            st.write(f"GCS prefix: `{bundle.gcs_prefix}`")

        for artifact in bundle.artifacts:
            st.write(f"- `{artifact.name}` -> `{artifact.local_path}`")
