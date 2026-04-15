from __future__ import annotations

import json
import re
import time
from typing import Any

import httpx
from pydantic import ValidationError

from packages.shared.config import AppSettings
from packages.shared.logging import get_logger, sanitize_for_logging
from packages.shared.models import JqlGenerationResult

ISSUE_KEY_PATTERN = re.compile(r"\b([A-Z][A-Z0-9]+-\d+)\b")
logger = get_logger("jira_client_app.jql")


def _safe_response_body(response: httpx.Response) -> Any:
    try:
        return response.json()
    except (AttributeError, ValueError):
        return getattr(response, "text", "")[:2000]

JQL_SYSTEM_PROMPT = """
You convert natural-language Jira requests into strict JSON for a read-only Jira client.

Return valid JSON only with this exact schema:
{
  "intent": "get_issue" | "search_issues",
  "jql": "string",
  "explanation": "string",
  "expected_result_type": "issue" | "issue_list",
  "screenshot_requested": boolean,
  "issue_keys_if_any": ["ABC-123"]
}

Rules:
- Use read-only Jira search behavior only.
- If the user is clearly asking for one issue by key, use intent=get_issue.
- For search requests, return a valid JQL string.
- Do not infer Jira project keys from generic business words like onboarding, security,
  payroll, or incidents.
- Only use a project clause when the user explicitly says "project XYZ"
  or provides a clear Jira project key.
- When uncertain, prefer summary or text search over guessing a project.
- Prefer precise date ranges when the user mentions calendar years or explicit periods.
- Keep the explanation concise.
- Do not wrap the JSON in markdown.
""".strip()


class JqlGenerationError(RuntimeError):
    """Raised when the configured JQL generator cannot produce a valid plan."""


class JqlGenerationService:
    def __init__(self, settings: AppSettings):
        self.settings = settings

    def generate(self, query: str, screenshot_requested: bool = False) -> JqlGenerationResult:
        normalized_query = query.strip()
        logger.info(
            "jql_generation_started",
            llm_provider=self.settings.llm_provider,
            llm_model=self.settings.llm_model,
            screenshot_requested=screenshot_requested,
            query=normalized_query,
        )
        match = ISSUE_KEY_PATTERN.search(normalized_query.upper())
        if match:
            issue_key = match.group(1)
            logger.info("jql_issue_key_detected", issue_key=issue_key)
            return JqlGenerationResult(
                intent="get_issue",
                jql=f'key = "{issue_key}"',
                explanation=f"Detected issue key {issue_key} and routed to a direct issue lookup.",
                expected_result_type="issue",
                screenshot_requested=screenshot_requested,
                issue_keys_if_any=[issue_key],
                model_name=self.settings.llm_model,
            )

        if self.settings.llm_provider.lower() == "heuristic":
            return self._generate_heuristic(normalized_query, screenshot_requested)

        return self._generate_with_llm(normalized_query, screenshot_requested)

    def _generate_with_llm(
        self,
        query: str,
        screenshot_requested: bool,
    ) -> JqlGenerationResult:
        if not self.settings.llm_bearer_token:
            raise JqlGenerationError(
                "LLM provider is configured, but LLM_API_KEY or LLM_API_TOKEN is missing."
            )

        base_url = self._resolve_base_url()
        headers = {
            "Authorization": f"Bearer {self.settings.llm_bearer_token}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.settings.llm_model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": JQL_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "query": query,
                            "screenshot_requested": screenshot_requested,
                            "explicit_project_reference": self._extract_explicit_project_key(query),
                            "project_allowlist": self.settings.jira_project_allowlist_values,
                        }
                    ),
                },
            ],
        }
        logger.info(
            "llm_request_started",
            llm_base_url=base_url,
            llm_model=self.settings.llm_model,
        )
        logger.debug(
            "llm_request_prepared",
            llm_base_url=base_url,
            llm_request_body=sanitize_for_logging(payload),
        )

        try:
            started_at = time.perf_counter()
            with httpx.Client(timeout=self.settings.llm_timeout_seconds) as client:
                response = client.post(
                    f"{base_url.rstrip('/')}/chat/completions",
                    headers=headers,
                    json=payload,
                )
            duration_ms = round((time.perf_counter() - started_at) * 1000, 2)
            logger.info(
                "llm_response_received",
                llm_status_code=getattr(response, "status_code", None),
                duration_ms=duration_ms,
            )
            logger.debug(
                "llm_response_body",
                llm_response_body=sanitize_for_logging(_safe_response_body(response)),
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            logger.warning(
                "llm_http_status_error",
                llm_status_code=exc.response.status_code,
                llm_response_text=exc.response.text[:2000],
            )
            fallback_message = self._fallback_message_for_status(exc)
            if fallback_message:
                return self._generate_heuristic_with_reason(
                    query,
                    screenshot_requested,
                    fallback_message,
                )
            raise JqlGenerationError(self._friendly_status_error(exc)) from exc
        except httpx.HTTPError as exc:
            logger.error("llm_request_transport_error", error=str(exc))
            if self.settings.llm_fallback_to_heuristic:
                return self._generate_heuristic_with_reason(
                    query,
                    screenshot_requested,
                    "The configured LLM endpoint was unreachable, "
                    "so the app used heuristic JQL generation.",
                )
            raise JqlGenerationError(f"LLM request failed: {exc}") from exc

        content = self._extract_message_content(response.json())
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as exc:
            logger.error("llm_invalid_json_response", llm_raw_content=content)
            raise JqlGenerationError("LLM returned invalid JSON.") from exc

        parsed["screenshot_requested"] = screenshot_requested
        parsed["model_name"] = self.settings.llm_model

        try:
            result = JqlGenerationResult.model_validate(parsed)
        except ValidationError as exc:
            logger.error(
                "llm_schema_validation_failed",
                llm_parsed_output=sanitize_for_logging(parsed),
                error=str(exc),
            )
            raise JqlGenerationError(
                f"LLM output did not match the expected schema: {exc}"
            ) from exc

        try:
            self._validate_result(result, query)
        except JqlGenerationError as exc:
            logger.warning(
                "llm_output_validation_failed",
                llm_result=sanitize_for_logging(result.model_dump(mode="json")),
                error=str(exc),
            )
            if self.settings.llm_fallback_to_heuristic:
                return self._generate_heuristic_with_reason(
                    query,
                    screenshot_requested,
                    f"{exc} Falling back to heuristic JQL generation.",
                )
            raise
        logger.info(
            "jql_generation_completed",
            result=sanitize_for_logging(result.model_dump(mode="json")),
        )
        return result

    def _extract_message_content(self, payload: dict[str, Any]) -> str:
        choices = payload.get("choices", [])
        if not choices:
            raise JqlGenerationError("LLM response did not contain any choices.")
        message = choices[0].get("message", {})
        content = message.get("content")

        if isinstance(content, str):
            return content

        if isinstance(content, list):
            text_parts: list[str] = []
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    text_parts.append(item.get("text", ""))
            if text_parts:
                return "".join(text_parts)

        raise JqlGenerationError("LLM response message content was empty.")

    def _resolve_base_url(self) -> str:
        if self.settings.llm_api_base_url:
            return self.settings.llm_api_base_url
        if self.settings.llm_provider.lower() == "openai":
            return "https://api.openai.com/v1"
        raise JqlGenerationError(
            "LLM_API_BASE_URL is required for non-OpenAI providers."
        )

    def _validate_result(self, result: JqlGenerationResult, query: str) -> None:
        if result.intent == "get_issue" and not result.issue_keys_if_any:
            raise JqlGenerationError("LLM returned get_issue without issue_keys_if_any.")
        if result.intent == "search_issues" and not result.jql.strip():
            raise JqlGenerationError("LLM returned search_issues without JQL.")
        explicit_project_key = self._extract_explicit_project_key(query)
        if not explicit_project_key and self._contains_project_clause(result.jql):
            if self.settings.llm_fallback_to_heuristic:
                raise JqlGenerationError(
                    "LLM inferred a Jira project clause even though the user "
                    "did not specify a project."
                )
            raise JqlGenerationError(
                "LLM returned a project-scoped JQL query, but the user "
                "did not explicitly specify a project."
            )
        if explicit_project_key and self._contains_project_clause(result.jql):
            normalized_project = explicit_project_key.upper()
            if normalized_project not in result.jql.upper():
                raise JqlGenerationError(
                    "LLM returned a different project clause than the one explicitly requested."
                )

    def _extract_explicit_project_key(self, query: str) -> str | None:
        match = re.search(
            r"\bproject\s+([A-Z][A-Z0-9_]+)\b",
            query,
            re.IGNORECASE,
        )
        if not match:
            return None
        return match.group(1).upper()

    def _contains_project_clause(self, jql: str) -> bool:
        return bool(re.search(r"\bproject\s*=\s*\"?[A-Z][A-Z0-9_]+\"?", jql, re.IGNORECASE))

    def _friendly_status_error(self, exc: httpx.HTTPStatusError) -> str:
        status_code = exc.response.status_code
        if status_code == 401:
            return "LLM request failed with 401 Unauthorized. Check LLM_API_KEY or LLM_API_TOKEN."
        if status_code == 403:
            return "LLM request failed with 403 Forbidden. Verify the model and token permissions."
        if status_code == 429:
            return (
                "LLM request failed with 429 Too Many Requests. "
                "Your API key may be rate-limited or out of quota."
            )
        return f"LLM request failed with status {status_code}: {exc.response.text[:300]}"

    def _fallback_message_for_status(self, exc: httpx.HTTPStatusError) -> str | None:
        if not self.settings.llm_fallback_to_heuristic:
            return None

        status_code = exc.response.status_code
        if status_code == 429:
            return (
                "OpenAI or the configured LLM endpoint returned 429 Too Many Requests, "
                "so the app fell back to heuristic JQL generation."
            )
        if 500 <= status_code <= 599:
            return (
                "The configured LLM endpoint returned a temporary server error, "
                "so the app fell back to heuristic JQL generation."
            )
        return None

    def _generate_heuristic_with_reason(
        self,
        normalized_query: str,
        screenshot_requested: bool,
        reason: str,
    ) -> JqlGenerationResult:
        result = self._generate_heuristic(normalized_query, screenshot_requested)
        result.explanation = f"{reason} {result.explanation}"
        result.model_name = f"{self.settings.llm_model}:heuristic-fallback"
        logger.warning(
            "jql_generation_fell_back_to_heuristic",
            reason=reason,
            fallback_result=sanitize_for_logging(result.model_dump(mode="json")),
        )
        return result

    def _generate_heuristic(
        self,
        normalized_query: str,
        screenshot_requested: bool,
    ) -> JqlGenerationResult:
        fragments: list[str] = []
        explanation_parts: list[str] = [
            "Built a deterministic JQL query from the natural language request."
        ]

        project_match = re.search(
            r"\bproject\s+([A-Z][A-Z0-9]+)\b",
            normalized_query,
            re.IGNORECASE,
        )
        if project_match:
            project_key = project_match.group(1).upper()
            fragments.append(f'project = "{project_key}"')
            explanation_parts.append(f"Scoped the search to project {project_key}.")

        lowered_query = normalized_query.lower()
        if "bug" in lowered_query:
            fragments.append('issuetype = "Bug"')
            explanation_parts.append("Filtered to bug issues.")

        if "high priority" in lowered_query or "priority high" in lowered_query:
            fragments.append('priority = "High"')
            explanation_parts.append("Filtered to high-priority issues.")

        if "last 30 days" in lowered_query:
            fragments.append("created >= -30d")
            explanation_parts.append("Limited results to the last 30 days.")
        elif "last week" in lowered_query:
            fragments.append("created >= -7d")
            explanation_parts.append("Limited results to the last 7 days.")
        else:
            year_match = re.search(r"\b(20\d{2})\b", normalized_query)
            if year_match:
                year = year_match.group(1)
                next_year = str(int(year) + 1)
                fragments.append(f'created >= "{year}-01-01"')
                fragments.append(f'created < "{next_year}-01-01"')
                explanation_parts.append(f"Limited results to the {year} calendar year.")

        quoted_terms = re.findall(r'"([^"]+)"', normalized_query)
        search_term = (
            quoted_terms[0]
            if quoted_terms
            else self._extract_keyword_search_term(normalized_query)
        )
        if search_term := search_term.strip():
            escaped_term = search_term.replace('"', '\\"')
            fragments.append(f'summary ~ "\\"{escaped_term}\\""')
            explanation_parts.append("Added a summary text search.")

        if not fragments:
            fragments.append("ORDER BY updated DESC")
        elif "ORDER BY" not in " ".join(fragments):
            fragments.append("ORDER BY updated DESC")

        result = JqlGenerationResult(
            intent="search_issues",
            jql=" AND ".join(fragments),
            explanation=" ".join(explanation_parts),
            expected_result_type="issue_list",
            screenshot_requested=screenshot_requested,
            model_name=self.settings.llm_model,
        )
        logger.info(
            "heuristic_jql_generated",
            result=sanitize_for_logging(result.model_dump(mode="json")),
        )
        return result

    def _extract_keyword_search_term(self, query: str) -> str:
        cleaned = query
        cleaned = re.sub(
            r"\bfetch\b|\bfind\b|\bshow\b|\blist\b|\bget\b",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(r"\btickets?\b|\bissues?\b", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\bin\s+\d{4}\s+year\b", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\blast\s+30\s+days\b|\blast\s+week\b", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\bthe\b|\bof\b", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
        return cleaned or query
