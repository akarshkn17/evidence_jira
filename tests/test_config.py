from packages.shared.config import AppSettings


def test_settings_parse_allowlist() -> None:
    settings = AppSettings(JIRA_PROJECT_ALLOWLIST="ABC, DEF , GHI")

    assert settings.jira_project_allowlist_values == ["ABC", "DEF", "GHI"]


def test_settings_default_screenshots_disabled() -> None:
    settings = AppSettings(
        ENABLE_SCREENSHOTS="false",
        PLAYWRIGHT_STORAGE_STATE_PATH="",
    )

    assert settings.enable_screenshots is False
