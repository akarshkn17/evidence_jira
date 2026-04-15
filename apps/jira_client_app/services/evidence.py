from __future__ import annotations

import csv
import json
from datetime import UTC
from pathlib import Path
from typing import Any

from packages.shared.config import AppSettings
from packages.shared.gcs import GcsArtifactUploader
from packages.shared.logging import get_logger
from packages.shared.models import (
    ArtifactRecord,
    EvidenceBundle,
    JiraEnvelope,
    JqlGenerationResult,
    RequestContext,
)

logger = get_logger("jira_client_app.evidence")


class EvidenceService:
    def __init__(self, settings: AppSettings):
        self.settings = settings

    def build_bundle(
        self,
        context: RequestContext,
        query: str,
        jql_result: JqlGenerationResult,
        tool_payload: dict[str, Any],
        tool_response: JiraEnvelope,
        bundle_dir: Path | None = None,
        extra_files: list[Path] | None = None,
        extra_metadata: dict[str, Any] | None = None,
    ) -> EvidenceBundle:
        timestamp = context.created_at.astimezone(UTC)
        bundle_dir = bundle_dir or self.get_bundle_dir(context)
        bundle_dir.mkdir(parents=True, exist_ok=True)
        bundle_status = tool_response.status
        bundle_errors = [error.message for error in tool_response.errors]
        logger.info(
            "evidence_bundle_build_started",
            request_id=context.request_id,
            bundle_dir=str(bundle_dir),
            tool_name=tool_response.tool_name,
        )

        request_json = {
            "request_id": context.request_id,
            "created_at": context.created_at.isoformat(),
            "environment": context.environment,
            "actor": context.actor,
            "user_query": query,
            "generated_jql": jql_result.jql,
            "screenshot_requested": context.screenshot_requested,
            "target_tool": tool_response.tool_name,
            "status": tool_response.status,
            "errors": [error.model_dump() for error in tool_response.errors],
        }
        if extra_metadata:
            request_json.update(extra_metadata)

        artifacts = [
            self._write_json(bundle_dir / "request.json", request_json),
            self._write_text(bundle_dir / "generated_jql.txt", jql_result.jql),
            self._write_json(bundle_dir / "mcp_request.json", tool_payload),
            self._write_json(
                bundle_dir / "mcp_response_summary.json",
                tool_response.model_dump(mode="json"),
            ),
            self._write_json(bundle_dir / "issues.json", tool_response.data),
            self._write_text(
                bundle_dir / "summary.md",
                self._build_summary(context, query, jql_result, tool_response),
            ),
            self._write_text(
                bundle_dir / "workflow.mmd",
                self._build_mermaid(query, jql_result, tool_response),
            ),
            self._write_text(
                bundle_dir / "workflow.md",
                self._build_workflow_markdown(query, jql_result, tool_response),
            ),
            self._write_text(
                bundle_dir / "logs.jsonl",
                json.dumps(tool_response.model_dump(mode="json")) + "\n",
            ),
        ]

        issues = tool_response.data.get("issues", [])
        if issues:
            artifacts.append(self._write_issues_csv(bundle_dir / "issues.csv", issues))

        issue = tool_response.data.get("issue")
        if issue:
            artifacts.append(self._write_json(bundle_dir / "issue.json", issue))
            artifacts.append(self._write_issue_csv(bundle_dir / "issue.csv", issue))

        for extra_file in extra_files or []:
            artifacts.append(
                self._artifact_record(
                    extra_file,
                    self._guess_content_type(extra_file),
                )
            )

        gcs_prefix = None
        if self.settings.gcs_evidence_bucket:
            try:
                logger.info(
                    "gcs_upload_started",
                    request_id=context.request_id,
                    bucket_name=self.settings.gcs_evidence_bucket,
                )
                uploader = GcsArtifactUploader(
                    self.settings.gcs_evidence_bucket,
                    project_id=self.settings.gcp_project_id or None,
                )
                prefix = (
                    f"evidence/{context.environment}/{timestamp.strftime('%Y')}/"
                    f"{timestamp.strftime('%m')}/{timestamp.strftime('%d')}/{context.request_id}"
                )
                uploaded_paths = uploader.upload_directory(bundle_dir, prefix)
                gcs_prefix = f"gs://{self.settings.gcs_evidence_bucket}/{prefix}/"
                for artifact in artifacts:
                    artifact.gcs_path = next(
                        (path for path in uploaded_paths if path.endswith(artifact.relative_path)),
                        None,
                    )
                logger.info(
                    "gcs_upload_completed",
                    request_id=context.request_id,
                    gcs_prefix=gcs_prefix,
                    uploaded_count=len(uploaded_paths),
                )
            except Exception as exc:
                bundle_errors.append(f"GCS upload failed: {exc}")
                logger.warning(
                    "gcs_upload_failed",
                    request_id=context.request_id,
                    error=str(exc),
                )
                if bundle_status == "success":
                    bundle_status = "partial"

        logger.info(
            "evidence_bundle_build_completed",
            request_id=context.request_id,
            status=bundle_status,
            artifact_count=len(artifacts),
            gcs_prefix=gcs_prefix,
        )
        return EvidenceBundle(
            request_id=context.request_id,
            created_at=context.created_at,
            status=bundle_status,
            gcs_prefix=gcs_prefix,
            local_directory=str(bundle_dir.resolve()),
            artifacts=artifacts,
            errors=bundle_errors,
        )

    def get_bundle_dir(self, context: RequestContext) -> Path:
        timestamp = context.created_at.astimezone(UTC)
        return (
            Path(self.settings.artifact_root)
            / "evidence"
            / context.environment
            / timestamp.strftime("%Y")
            / timestamp.strftime("%m")
            / timestamp.strftime("%d")
            / context.request_id
        )

    def _build_summary(
        self,
        context: RequestContext,
        query: str,
        jql_result: JqlGenerationResult,
        tool_response: JiraEnvelope,
    ) -> str:
        return "\n".join(
            [
                "# Jira Evidence Summary",
                "",
                f"- Request ID: `{context.request_id}`",
                f"- User query: {query}",
                f"- Generated JQL: `{jql_result.jql}`",
                f"- Tool: `{tool_response.tool_name}`",
                f"- Status: `{tool_response.status}`",
                f"- Result keys: `{', '.join(sorted(tool_response.data.keys()))}`",
            ]
        )

    def _build_mermaid(
        self,
        query: str,
        jql_result: JqlGenerationResult,
        tool_response: JiraEnvelope,
    ) -> str:
        return "\n".join(
            [
                "flowchart LR",
                f'    A["User Query: {query[:50]}"] --> B["Generated JQL: {jql_result.jql[:50]}"]',
                f'    B --> C["Tool Call: {tool_response.tool_name}"]',
                f'    C --> D["Status: {tool_response.status}"]',
                '    D --> E["Artifacts Written"]',
            ]
        )

    def _build_workflow_markdown(
        self,
        query: str,
        jql_result: JqlGenerationResult,
        tool_response: JiraEnvelope,
    ) -> str:
        return "\n".join(
            [
                "# Workflow Trace",
                "",
                f"1. User query received: `{query}`",
                f"2. JQL generated: `{jql_result.jql}`",
                f"3. MCP tool invoked: `{tool_response.tool_name}`",
                f"4. Tool status: `{tool_response.status}`",
            ]
        )

    def _write_json(self, path: Path, payload: dict[str, Any]) -> ArtifactRecord:
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return self._artifact_record(path, "application/json")

    def _write_text(self, path: Path, content: str) -> ArtifactRecord:
        path.write_text(content, encoding="utf-8")
        return self._artifact_record(path, "text/plain")

    def _write_issues_csv(self, path: Path, issues: list[dict[str, Any]]) -> ArtifactRecord:
        flattened_rows = [self._flatten_record(issue) for issue in issues]
        fieldnames = self._collect_fieldnames(flattened_rows)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            for row in flattened_rows:
                writer.writerow({name: row.get(name, "") for name in fieldnames})
        return self._artifact_record(path, "text/csv")

    def _write_issue_csv(self, path: Path, issue: dict[str, Any]) -> ArtifactRecord:
        flattened_issue = self._flatten_record(issue)
        fieldnames = self._collect_fieldnames([flattened_issue])
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerow({name: flattened_issue.get(name, "") for name in fieldnames})
        return self._artifact_record(path, "text/csv")

    def _collect_fieldnames(self, rows: list[dict[str, str]]) -> list[str]:
        ordered_keys: list[str] = []
        priority_keys = ["id", "key", "self"]
        seen_keys: set[str] = set()

        for key in priority_keys:
            if any(key in row for row in rows):
                ordered_keys.append(key)
                seen_keys.add(key)

        for row in rows:
            for key in sorted(row.keys()):
                if key not in seen_keys:
                    ordered_keys.append(key)
                    seen_keys.add(key)

        return ordered_keys

    def _flatten_record(
        self,
        value: Any,
        prefix: str = "",
    ) -> dict[str, str]:
        flattened: dict[str, str] = {}

        if isinstance(value, dict):
            for key, nested_value in value.items():
                next_prefix = f"{prefix}.{key}" if prefix else key
                flattened.update(self._flatten_record(nested_value, next_prefix))
            return flattened

        if isinstance(value, list):
            if all(not isinstance(item, (dict, list)) for item in value):
                flattened[prefix] = ", ".join("" if item is None else str(item) for item in value)
                return flattened

            for index, item in enumerate(value):
                next_prefix = f"{prefix}[{index}]"
                flattened.update(self._flatten_record(item, next_prefix))
            return flattened

        flattened[prefix] = "" if value is None else str(value)
        return flattened

    def _artifact_record(self, path: Path, content_type: str) -> ArtifactRecord:
        return ArtifactRecord(
            name=path.name,
            relative_path=path.name,
            content_type=content_type,
            size_bytes=path.stat().st_size,
            local_path=str(path.resolve()),
        )

    def _guess_content_type(self, path: Path) -> str:
        suffix = path.suffix.lower()
        if suffix == ".png":
            return "image/png"
        if suffix == ".jpg" or suffix == ".jpeg":
            return "image/jpeg"
        if suffix == ".json":
            return "application/json"
        if suffix == ".csv":
            return "text/csv"
        if suffix in {".md", ".mmd", ".txt", ".jsonl"}:
            return "text/plain"
        return "application/octet-stream"
