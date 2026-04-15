from __future__ import annotations

import time
from typing import Any

import httpx

from packages.shared.config import AppSettings
from packages.shared.logging import get_logger, sanitize_for_logging
from packages.shared.models import JiraEnvelope

logger = get_logger("jira_client_app.mcp_client")


def _safe_response_body(response: httpx.Response) -> Any:
    try:
        return response.json()
    except (AttributeError, ValueError):
        return getattr(response, "text", "")[:2000]


class McpServerClient:
    def __init__(self, settings: AppSettings):
        self.settings = settings

    def call_tool(
        self,
        tool_name: str,
        payload: dict[str, Any],
        request_id: str | None = None,
    ) -> JiraEnvelope:
        url = f"{self.settings.mcp_server_url.rstrip('/')}/mcp/tool/{tool_name}"
        headers = {"X-Request-ID": request_id} if request_id else {}
        logger.info(
            "mcp_tool_request_started",
            tool_name=tool_name,
            url=url,
        )
        logger.debug(
            "mcp_tool_request_body",
            tool_name=tool_name,
            request_body=sanitize_for_logging(payload),
        )
        started_at = time.perf_counter()
        response = httpx.post(
            url,
            json=payload,
            headers=headers,
            timeout=self.settings.jira_timeout_seconds,
        )
        duration_ms = round((time.perf_counter() - started_at) * 1000, 2)
        logger.info(
            "mcp_tool_response_received",
            tool_name=tool_name,
            status_code=getattr(response, "status_code", None),
            duration_ms=duration_ms,
        )
        logger.debug(
            "mcp_tool_response_body",
            tool_name=tool_name,
            response_body=sanitize_for_logging(_safe_response_body(response)),
        )
        response.raise_for_status()
        return JiraEnvelope.model_validate(response.json())
