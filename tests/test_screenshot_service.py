from pathlib import Path
from types import SimpleNamespace

from apps.jira_client_app.browser_automation import ScreenshotService
from packages.shared.config import AppSettings
from packages.shared.models import JiraEnvelope, JqlGenerationResult


def test_screenshot_service_skips_without_storage_state(tmp_path: Path) -> None:
    service = ScreenshotService(
        AppSettings(
            ENABLE_SCREENSHOTS="true",
            PLAYWRIGHT_STORAGE_STATE_PATH="",
            JIRA_BASE_URL="https://example.atlassian.net",
        )
    )

    result = service.capture(
        tmp_path,
        JqlGenerationResult(
            intent="search_issues",
            jql='summary ~ "onboarding"',
            explanation="Test",
            expected_result_type="issue_list",
        ),
        JiraEnvelope(
            status="success",
            request_id="req-1",
            tool_name="search_issues",
            data={"issues": []},
        ),
    )

    assert result.status == "skipped"
    assert "PLAYWRIGHT_STORAGE_STATE_PATH" in result.warnings[0]


def test_screenshot_service_captures_list_and_issue_pages(tmp_path: Path, monkeypatch) -> None:
    storage_state = tmp_path / "storage-state.json"
    storage_state.write_text("{}", encoding="utf-8")
    helper_script = tmp_path / "scripts" / "capture_jira_screenshots.py"
    helper_script.parent.mkdir(parents=True, exist_ok=True)
    helper_script.write_text("# fake helper", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    def fake_run(args, capture_output, text, check):
        output_dir = Path(args[args.index("--output-dir") + 1])
        output_dir.mkdir(parents=True, exist_ok=True)
        list_file = output_dir / "issue-list.png"
        issue_file = output_dir / "ABC-1.png"
        list_file.write_text("fake image", encoding="utf-8")
        issue_file.write_text("fake image", encoding="utf-8")
        payload = {
            "status": "completed",
            "metadata": [
                {
                    "name": "issue-list",
                    "url": "https://example.atlassian.net/issues/?jql=summary",
                    "local_path": str(list_file.resolve()),
                },
                {
                    "name": "ABC-1",
                    "url": "https://example.atlassian.net/browse/ABC-1",
                    "local_path": str(issue_file.resolve()),
                },
            ],
        }
        return SimpleNamespace(returncode=0, stdout=json_dumps(payload), stderr="")

    monkeypatch.setattr(
        "apps.jira_client_app.browser_automation.screenshot_service.subprocess.run",
        fake_run,
    )

    service = ScreenshotService(
        AppSettings(
            ENABLE_SCREENSHOTS="true",
            PLAYWRIGHT_STORAGE_STATE_PATH=str(storage_state),
            JIRA_BASE_URL="https://example.atlassian.net",
            SCREENSHOT_ISSUE_LIMIT=1,
        )
    )

    result = service.capture(
        tmp_path,
        JqlGenerationResult(
            intent="search_issues",
            jql='summary ~ "onboarding"',
            explanation="Test",
            expected_result_type="issue_list",
        ),
        JiraEnvelope(
            status="success",
            request_id="req-1",
            tool_name="search_issues",
            data={
                "issues": [
                    {"key": "ABC-1", "fields": {}},
                    {"key": "ABC-2", "fields": {}},
                ]
            },
        ),
    )

    assert result.status == "completed"
    assert len(result.files) == 2
    assert (tmp_path / "screenshots" / "issue-list.png").exists()
    assert (tmp_path / "screenshots" / "ABC-1.png").exists()
    assert all(item["url"].startswith("https://example.atlassian.net") for item in result.metadata)
    assert "capture_jira_screenshots.py" in str(helper_script)


def json_dumps(payload: dict[str, object]) -> str:
    import json

    return json.dumps(payload)
