from __future__ import annotations

from typing import Any

import httpx

from packages.shared.config import AppSettings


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
        with self._client() as client:
            response = client.get("/rest/api/3/myself")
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
        with self._client() as client:
            response = client.get(f"/rest/api/3/issue/{issue_key_or_id}", params=params)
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
        with self._client() as client:
            response = client.post("/rest/api/3/search/jql", json=payload)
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
        raise JiraClientError(f"{operation} failed with status {response.status_code}: {detail}")
