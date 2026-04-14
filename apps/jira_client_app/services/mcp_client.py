from __future__ import annotations

from typing import Any

import httpx

from packages.shared.config import AppSettings
from packages.shared.models import JiraEnvelope


class McpServerClient:
    def __init__(self, settings: AppSettings):
        self.settings = settings

    def call_tool(self, tool_name: str, payload: dict[str, Any]) -> JiraEnvelope:
        url = f"{self.settings.mcp_server_url.rstrip('/')}/mcp/tool/{tool_name}"
        response = httpx.post(url, json=payload, timeout=self.settings.jira_timeout_seconds)
        response.raise_for_status()
        return JiraEnvelope.model_validate(response.json())
