import pytest

from apps.jira_client_app.services.jql import JqlGenerationError, JqlGenerationService
from packages.shared.config import AppSettings


def test_jql_service_detects_issue_key() -> None:
    service = JqlGenerationService(
        AppSettings(
            LLM_PROVIDER="heuristic",
            LLM_MODEL="heuristic-jql-v1",
            LLM_API_BASE_URL="",
            LLM_API_KEY="",
            LLM_API_TOKEN="",
        )
    )

    result = service.generate("Please show ticket ABC-123 in detail")

    assert result.intent == "get_issue"
    assert result.issue_keys_if_any == ["ABC-123"]
    assert result.expected_result_type == "issue"


def test_jql_service_builds_search_query() -> None:
    service = JqlGenerationService(
        AppSettings(
            LLM_PROVIDER="heuristic",
            LLM_MODEL="heuristic-jql-v1",
            LLM_API_BASE_URL="",
            LLM_API_KEY="",
            LLM_API_TOKEN="",
        )
    )

    result = service.generate("Find high priority bugs in project SEC from last 30 days")

    assert result.intent == "search_issues"
    assert 'project = "SEC"' in result.jql
    assert 'issuetype = "Bug"' in result.jql
    assert 'priority = "High"' in result.jql


def test_jql_service_calls_openai_compatible_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, object]:
            return {
                "choices": [
                    {
                        "message": {
                            "content": (
                                '{"intent":"search_issues","jql":"summary ~ \\"onboarding\\" '
                                'AND created >= \\"2025-01-01\\" AND created < \\"2026-01-01\\" '
                                'ORDER BY updated DESC","explanation":"Converted the request into '
                                'a summary search scoped to calendar year 2025.",'
                                '"expected_result_type":"issue_list",'
                                '"screenshot_requested":false,"issue_keys_if_any":[]}'
                            )
                        }
                    }
                ]
            }

    class FakeClient:
        def __init__(self, timeout: int):
            captured["timeout"] = timeout

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def post(self, url: str, headers: dict[str, str], json: dict[str, object]) -> FakeResponse:
            captured["url"] = url
            captured["headers"] = headers
            captured["payload"] = json
            return FakeResponse()

    monkeypatch.setattr("apps.jira_client_app.services.jql.httpx.Client", FakeClient)

    settings = AppSettings(
        LLM_PROVIDER="openai",
        LLM_MODEL="gpt-4.1-mini",
        LLM_API_BASE_URL="",
        LLM_API_KEY="test-token",
    )
    service = JqlGenerationService(settings)

    result = service.generate("fetch the list of onboardingg tickets in 2025 year")

    assert captured["url"] == "https://api.openai.com/v1/chat/completions"
    assert result.intent == "search_issues"
    assert 'created >= "2025-01-01"' in result.jql
    assert result.model_name == "gpt-4.1-mini"


def test_jql_service_rejects_inferred_project_and_falls_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, object]:
            return {
                "choices": [
                    {
                        "message": {
                            "content": (
                                '{"intent":"search_issues","jql":"project = ONBOARDING AND '
                                'created >= \\"2025-01-01\\" AND created <= \\"2025-12-31\\"",'
                                '"explanation":"Fetching onboarding tickets '
                                'created in the year 2025.",'
                                '"expected_result_type":"issue_list","screenshot_requested":false,'
                                '"issue_keys_if_any":[]}'
                            )
                        }
                    }
                ]
            }

    class FakeClient:
        def __init__(self, timeout: int):
            self.timeout = timeout

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def post(self, url: str, headers: dict[str, str], json: dict[str, object]) -> FakeResponse:
            return FakeResponse()

    monkeypatch.setattr("apps.jira_client_app.services.jql.httpx.Client", FakeClient)

    service = JqlGenerationService(
        AppSettings(
            LLM_PROVIDER="openrouter",
            LLM_MODEL="openai/gpt-4o-mini",
            LLM_API_KEY="test-token",
            LLM_API_BASE_URL="https://openrouter.ai/api/v1",
            LLM_FALLBACK_TO_HEURISTIC="true",
        )
    )

    result = service.generate("fetch the list of onboarding tickets in 2025 year")

    assert "heuristic-fallback" in result.model_name
    assert 'summary ~ "\\"onboarding\\""' in result.jql
    assert 'created >= "2025-01-01"' in result.jql
    assert 'created < "2026-01-01"' in result.jql
    assert "did not specify a project" in result.explanation


def test_jql_service_allows_explicit_project_clause(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, object]:
            return {
                "choices": [
                    {
                        "message": {
                            "content": (
                                '{"intent":"search_issues","jql":"project = SEC AND '
                                'created >= \\"2025-01-01\\" AND created < \\"2026-01-01\\"",'
                                '"explanation":"Scoped to project SEC for calendar year 2025.",'
                                '"expected_result_type":"issue_list","screenshot_requested":false,'
                                '"issue_keys_if_any":[]}'
                            )
                        }
                    }
                ]
            }

    class FakeClient:
        def __init__(self, timeout: int):
            self.timeout = timeout

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def post(self, url: str, headers: dict[str, str], json: dict[str, object]) -> FakeResponse:
            return FakeResponse()

    monkeypatch.setattr("apps.jira_client_app.services.jql.httpx.Client", FakeClient)

    service = JqlGenerationService(
        AppSettings(
            LLM_PROVIDER="openrouter",
            LLM_MODEL="openai/gpt-4o-mini",
            LLM_API_KEY="test-token",
            LLM_API_BASE_URL="https://openrouter.ai/api/v1",
        )
    )

    result = service.generate("fetch the list of tickets in project SEC in 2025 year")

    assert result.model_name == "openai/gpt-4o-mini"
    assert "project = SEC" in result.jql


def test_jql_service_requires_credentials_for_llm_provider() -> None:
    service = JqlGenerationService(
        AppSettings(
            LLM_PROVIDER="openai",
            LLM_MODEL="gpt-4.1-mini",
            LLM_API_KEY="",
            LLM_API_TOKEN="",
        )
    )

    with pytest.raises(JqlGenerationError):
        service.generate("find onboarding tickets in 2025")


def test_jql_service_falls_back_on_429(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeResponse:
        status_code = 429
        text = "rate limited"

        def raise_for_status(self) -> None:
            request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
            response = httpx.Response(429, request=request, text=self.text)
            raise httpx.HTTPStatusError("429 Too Many Requests", request=request, response=response)

    class FakeClient:
        def __init__(self, timeout: int):
            self.timeout = timeout

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def post(self, url: str, headers: dict[str, str], json: dict[str, object]) -> FakeResponse:
            return FakeResponse()

    import httpx

    monkeypatch.setattr("apps.jira_client_app.services.jql.httpx.Client", FakeClient)

    service = JqlGenerationService(
        AppSettings(
            LLM_PROVIDER="openai",
            LLM_MODEL="gpt-4.1-mini",
            LLM_API_KEY="test-token",
            LLM_FALLBACK_TO_HEURISTIC="true",
        )
    )

    result = service.generate("fetch the list of onboardingg tickets in 2025 year")

    assert result.intent == "search_issues"
    assert "heuristic-fallback" in result.model_name
    assert "429 Too Many Requests" in result.explanation


def test_jql_service_raises_on_429_when_fallback_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeResponse:
        status_code = 429
        text = "rate limited"

        def raise_for_status(self) -> None:
            request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
            response = httpx.Response(429, request=request, text=self.text)
            raise httpx.HTTPStatusError("429 Too Many Requests", request=request, response=response)

    class FakeClient:
        def __init__(self, timeout: int):
            self.timeout = timeout

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def post(self, url: str, headers: dict[str, str], json: dict[str, object]) -> FakeResponse:
            return FakeResponse()

    import httpx

    monkeypatch.setattr("apps.jira_client_app.services.jql.httpx.Client", FakeClient)

    service = JqlGenerationService(
        AppSettings(
            LLM_PROVIDER="openai",
            LLM_MODEL="gpt-4.1-mini",
            LLM_API_KEY="test-token",
            LLM_FALLBACK_TO_HEURISTIC="false",
        )
    )

    with pytest.raises(JqlGenerationError, match="429 Too Many Requests"):
        service.generate("fetch the list of onboarding tickets in 2025")
