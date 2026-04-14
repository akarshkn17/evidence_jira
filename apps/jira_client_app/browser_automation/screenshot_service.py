from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import quote

from packages.shared.config import AppSettings
from packages.shared.models import JiraEnvelope, JqlGenerationResult


@dataclass
class ScreenshotCaptureResult:
    status: str
    files: list[Path] = field(default_factory=list)
    metadata: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class ScreenshotService:
    def __init__(self, settings: AppSettings):
        self.settings = settings

    def capture(
        self,
        bundle_dir: Path,
        jql_result: JqlGenerationResult,
        tool_response: JiraEnvelope,
    ) -> ScreenshotCaptureResult:
        if not self.settings.enable_screenshots:
            return ScreenshotCaptureResult(
                status="skipped",
                warnings=["Screenshot capture is disabled by configuration."],
            )

        if not self.settings.playwright_storage_state_path:
            return ScreenshotCaptureResult(
                status="skipped",
                warnings=["PLAYWRIGHT_STORAGE_STATE_PATH is not configured."],
            )

        storage_state_path = Path(self.settings.playwright_storage_state_path)
        if not storage_state_path.exists():
            return ScreenshotCaptureResult(
                status="skipped",
                warnings=[
                    f"Playwright storage state file was not found: {storage_state_path}"
                ],
            )

        screenshot_dir = bundle_dir / "screenshots"
        screenshot_dir.mkdir(parents=True, exist_ok=True)

        files: list[Path] = []
        metadata: list[dict[str, Any]] = []
        warnings: list[str] = []

        targets = self._build_targets(jql_result, tool_response)
        if not targets:
            return ScreenshotCaptureResult(
                status="skipped",
                warnings=["No screenshot targets were available for this request."],
            )

        helper_script = (
            Path(__file__).resolve().parents[3]
            / "scripts"
            / "capture_jira_screenshots.py"
        )
        if not helper_script.exists():
            return ScreenshotCaptureResult(
                status="failed",
                warnings=[f"Screenshot helper script was not found: {helper_script}"],
            )

        targets_file = screenshot_dir / "targets.json"
        targets_file.write_text(json.dumps(targets, indent=2), encoding="utf-8")

        try:
            completed = subprocess.run(
                [
                    sys.executable,
                    str(helper_script),
                    "--storage-state",
                    str(storage_state_path),
                    "--output-dir",
                    str(screenshot_dir),
                    "--browser",
                    self.settings.playwright_browser,
                    "--navigation-timeout-seconds",
                    str(self.settings.playwright_navigation_timeout_seconds),
                    "--targets-file",
                    str(targets_file),
                    *(["--headless"] if self.settings.playwright_headless else []),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"Screenshot helper execution failed: {exc}")
            return ScreenshotCaptureResult(
                status="failed",
                files=files,
                metadata=metadata,
                warnings=warnings,
            )

        if completed.returncode != 0:
            stderr = completed.stderr.strip()
            stdout = completed.stdout.strip()
            detail = stderr or stdout or "unknown error"
            warnings.append(f"Screenshot capture failed: {detail}")
            return ScreenshotCaptureResult(
                status="failed",
                files=files,
                metadata=metadata,
                warnings=warnings,
            )

        try:
            payload = json.loads(completed.stdout.strip())
        except json.JSONDecodeError:
            warnings.append(
                "Screenshot helper returned an unexpected response and no metadata could be parsed."
            )
            payload = {"metadata": []}

        metadata = payload.get("metadata", [])
        files = [Path(item["local_path"]) for item in metadata if item.get("local_path")]

        return ScreenshotCaptureResult(
            status="completed",
            files=files,
            metadata=metadata,
            warnings=warnings,
        )

    def _build_targets(
        self,
        jql_result: JqlGenerationResult,
        tool_response: JiraEnvelope,
    ) -> list[dict[str, str]]:
        base_url = self.settings.jira_base_url.rstrip("/")
        targets: list[dict[str, str]] = []

        if jql_result.intent == "search_issues":
            targets.append(
                {
                    "name": "issue-list",
                    "url": f"{base_url}/issues/?jql={quote(jql_result.jql, safe='')}",
                    "filename": "issue-list.png",
                }
            )
            for issue in tool_response.data.get("issues", [])[
                : self.settings.screenshot_issue_limit
            ]:
                issue_key = issue.get("key")
                if not issue_key:
                    continue
                targets.append(
                    {
                        "name": issue_key,
                        "url": f"{base_url}/browse/{issue_key}",
                        "filename": f"{issue_key}.png",
                    }
                )
            return targets

        issue = tool_response.data.get("issue", {})
        issue_key = issue.get("key")
        if issue_key:
            targets.append(
                {
                    "name": issue_key,
                    "url": f"{base_url}/browse/{issue_key}",
                    "filename": f"{issue_key}.png",
                }
            )
        return targets
