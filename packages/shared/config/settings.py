from functools import lru_cache

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    app_env: str = Field(default="dev", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    artifact_root: str = Field(default=".artifacts", alias="ARTIFACT_ROOT")

    jira_base_url: str = Field(default="", alias="JIRA_BASE_URL")
    jira_email: str = Field(default="", alias="JIRA_EMAIL")
    jira_api_token: str = Field(default="", alias="JIRA_API_TOKEN")
    jira_project_allowlist: str = Field(default="", alias="JIRA_PROJECT_ALLOWLIST")
    jira_timeout_seconds: int = Field(default=20, alias="JIRA_TIMEOUT_SECONDS")
    jira_max_results: int = Field(default=50, alias="JIRA_MAX_RESULTS")

    mcp_server_url: str = Field(default="http://localhost:8080", alias="MCP_SERVER_URL")
    mcp_server_audience: str = Field(default="", alias="MCP_SERVER_AUDIENCE")

    gcp_project_id: str = Field(default="", alias="GCP_PROJECT_ID")
    gcs_evidence_bucket: str = Field(default="", alias="GCS_EVIDENCE_BUCKET")

    llm_provider: str = Field(default="heuristic", alias="LLM_PROVIDER")
    llm_model: str = Field(default="heuristic-jql-v1", alias="LLM_MODEL")
    llm_api_base_url: str = Field(default="", alias="LLM_API_BASE_URL")
    llm_api_key: str = Field(default="", alias="LLM_API_KEY")
    llm_api_token: str = Field(default="", alias="LLM_API_TOKEN")
    llm_timeout_seconds: int = Field(default=30, alias="LLM_TIMEOUT_SECONDS")
    llm_fallback_to_heuristic: bool = Field(default=True, alias="LLM_FALLBACK_TO_HEURISTIC")

    enable_screenshots: bool = Field(default=False, alias="ENABLE_SCREENSHOTS")
    playwright_storage_state_path: str = Field(default="", alias="PLAYWRIGHT_STORAGE_STATE_PATH")
    playwright_browser: str = Field(default="chromium", alias="PLAYWRIGHT_BROWSER")
    playwright_headless: bool = Field(default=True, alias="PLAYWRIGHT_HEADLESS")
    playwright_navigation_timeout_seconds: int = Field(
        default=30,
        alias="PLAYWRIGHT_NAVIGATION_TIMEOUT_SECONDS",
    )
    screenshot_issue_limit: int = Field(default=3, alias="SCREENSHOT_ISSUE_LIMIT")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @computed_field
    @property
    def jira_project_allowlist_values(self) -> list[str]:
        if not self.jira_project_allowlist:
            return []
        return [item.strip() for item in self.jira_project_allowlist.split(",") if item.strip()]

    @computed_field
    @property
    def llm_bearer_token(self) -> str:
        return self.llm_api_key or self.llm_api_token


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    return AppSettings()
