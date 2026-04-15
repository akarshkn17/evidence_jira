from __future__ import annotations

import time
from typing import Any

import httpx

from packages.shared.config import AppSettings
from packages.shared.logging import get_logger, sanitize_for_logging

logger = get_logger("jira_mcp_server.jira_client")


class JiraClientError(RuntimeError):
    """Raised when Jira returns an error or the client cannot complete a request."""


class JiraClient:
    def __init__(self, settings: AppSettings):
        self.settings = settings

    @property
    def configured(self) -> bool:
        return bool(
            self.settings.jira_base_url
            and self.settings.jira_email
            and self.settings.jira_api_token
        )

    def _client(self) -> httpx.Client:
        if not self.configured:
            raise JiraClientError("Jira credentials are not configured.")
        return httpx.Client(
            base_url=self.settings.jira_base_url.rstrip("/"),
            auth=(self.settings.jira_email, self.settings.jira_api_token),
            headers={"Accept": "application/json"},
            timeout=self.settings.jira_timeout_seconds,
        )

    def health_check(self) -> dict[str, Any]:
        if not self.configured:
            return {
                "jira_configured": False,
                "jira_reachable": False,
                "message": "Jira credentials are not configured.",
            }
        try:
            current_user = self.get_current_user_visibility()
            return {
                "jira_configured": True,
                "jira_reachable": True,
                "account": current_user["account"],
            }
        except JiraClientError as exc:
            return {
                "jira_configured": True,
                "jira_reachable": False,
                "message": str(exc),
            }

    def get_current_user_visibility(self) -> dict[str, Any]:
        logger.info("jira_request_started", operation="get_current_user_visibility")
        started_at = time.perf_counter()
        with self._client() as client:
            response = client.get("/rest/api/3/myself")
        logger.info(
            "jira_response_received",
            operation="get_current_user_visibility",
            status_code=response.status_code,
            duration_ms=round((time.perf_counter() - started_at) * 1000, 2),
        )
        self._raise_for_status(response, "get_current_user_visibility")
        payload = response.json()
        return {
            "account": {
                "account_id": payload.get("accountId"),
                "display_name": payload.get("displayName"),
                "email_address": payload.get("emailAddress"),
                "active": payload.get("active"),
            }
        }

    def get_issue(self, issue_key_or_id: str, fields: list[str] | None = None) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if fields:
            params["fields"] = ",".join(fields)
        logger.info(
            "jira_request_started",
            operation="get_issue",
            issue_key_or_id=issue_key_or_id,
        )
        logger.debug(
            "jira_request_params",
            operation="get_issue",
            issue_key_or_id=issue_key_or_id,
            params=sanitize_for_logging(params),
        )
        started_at = time.perf_counter()
        with self._client() as client:
            response = client.get(f"/rest/api/3/issue/{issue_key_or_id}", params=params)
        logger.info(
            "jira_response_received",
            operation="get_issue",
            issue_key_or_id=issue_key_or_id,
            status_code=response.status_code,
            duration_ms=round((time.perf_counter() - started_at) * 1000, 2),
        )
        self._raise_for_status(response, "get_issue")
        payload = response.json()
        return {
            "issue": {
                "id": payload.get("id"),
                "key": payload.get("key"),
                "self": payload.get("self"),
                "fields": payload.get("fields", {}),
            }
        }

    def search_issues(
        self,
        jql: str,
        fields: list[str] | None = None,
        max_results: int | None = None,
        start_at: int = 0,
    ) -> dict[str, Any]:
        if start_at:
            raise JiraClientError(
                "Enhanced Jira search does not support start_at pagination "
                "in the current implementation."
            )

        payload: dict[str, Any] = {
            "jql": jql,
            "maxResults": min(
                max_results or self.settings.jira_max_results,
                self.settings.jira_max_results,
            ),
            "fieldsByKeys": False,
        }
        payload["fields"] = fields if fields else ["*all"]
        logger.info(
            "jira_request_started",
            operation="search_issues",
        )
        logger.debug(
            "jira_request_body",
            operation="search_issues",
            request_body=sanitize_for_logging(payload),
        )
        started_at = time.perf_counter()
        with self._client() as client:
            response = client.post("/rest/api/3/search/jql", json=payload)
        logger.info(
            "jira_response_received",
            operation="search_issues",
            status_code=response.status_code,
            duration_ms=round((time.perf_counter() - started_at) * 1000, 2),
        )
        self._raise_for_status(response, "search_issues")
        data = response.json()
        issues = [
            {
                "id": issue.get("id"),
                "key": issue.get("key"),
                "self": issue.get("self"),
                "fields": issue.get("fields", {}),
            }
            for issue in data.get("issues", [])
        ]
        return {
            "issues": issues,
            "paging": {
                "start_at": start_at,
                "max_results": data.get("maxResults", len(issues)),
                "total": data.get("total", len(issues)),
                "next_page_token": data.get("nextPageToken"),
                "is_last": data.get("isLast"),
            },
        }

    def list_project_issues(
        self,
        project_key: str,
        max_results: int | None = None,
    ) -> dict[str, Any]:
        return self.search_issues(
            jql=f'project = "{project_key}" ORDER BY updated DESC',
            max_results=max_results,
        )

    def _raise_for_status(self, response: httpx.Response, operation: str) -> None:
        if response.is_success:
            return
        detail = response.text[:500]
        logger.warning(
            "jira_request_failed",
            operation=operation,
            status_code=response.status_code,
            response_text=detail,
        )
        raise JiraClientError(f"{operation} failed with status {response.status_code}: {detail}")
