from pathlib import Path

from apps.jira_client_app.services.evidence import EvidenceService
from packages.shared.config import AppSettings
from packages.shared.models import JiraEnvelope, JqlGenerationResult, RequestContext


def test_evidence_service_writes_expected_files(tmp_path: Path) -> None:
    settings = AppSettings(
        ARTIFACT_ROOT=str(tmp_path),
        GCS_EVIDENCE_BUCKET="",
    )
    service = EvidenceService(settings)
    context = RequestContext(environment="test")
    plan = JqlGenerationResult(
        intent="search_issues",
        jql='project = "ABC"',
        explanation="Test search",
        expected_result_type="issue_list",
    )
    response = JiraEnvelope(
        status="success",
        request_id=context.request_id,
        tool_name="search_issues",
        data={
            "issues": [
                {
                    "id": "1",
                    "key": "ABC-1",
                    "self": "https://jira/issues/1",
                    "fields": {
                        "summary": "Onboarding ticket",
                        "status": {"name": "Done"},
                        "labels": ["hr", "onboarding"],
                    },
                }
            ]
        },
        meta={},
    )

    bundle = service.build_bundle(
        context,
        "Find project ABC issues",
        plan,
        {"jql": plan.jql},
        response,
    )

    bundle_dir = Path(bundle.local_directory)
    assert (bundle_dir / "request.json").exists()
    assert (bundle_dir / "generated_jql.txt").exists()
    assert (bundle_dir / "issues.json").exists()
    assert (bundle_dir / "issues.csv").exists()
    csv_text = (bundle_dir / "issues.csv").read_text(encoding="utf-8")
    assert "fields.summary" in csv_text
    assert "fields.status.name" in csv_text
    assert "Onboarding ticket" in csv_text


def test_evidence_service_writes_single_issue_detail_exports(tmp_path: Path) -> None:
    settings = AppSettings(
        ARTIFACT_ROOT=str(tmp_path),
        GCS_EVIDENCE_BUCKET="",
    )
    service = EvidenceService(settings)
    context = RequestContext(environment="test")
    plan = JqlGenerationResult(
        intent="get_issue",
        jql='key = "ABC-1"',
        explanation="Direct issue lookup",
        expected_result_type="issue",
        issue_keys_if_any=["ABC-1"],
    )
    response = JiraEnvelope(
        status="success",
        request_id=context.request_id,
        tool_name="get_issue",
        data={
            "issue": {
                "id": "1",
                "key": "ABC-1",
                "self": "https://jira/issues/1",
                "fields": {
                    "summary": "Onboarding ticket",
                    "priority": {"name": "High"},
                    "customfield_10010": "HR-42",
                },
            }
        },
        meta={},
    )

    bundle = service.build_bundle(
        context,
        "Get ABC-1 in full detail",
        plan,
        {"issue_key_or_id": "ABC-1"},
        response,
    )

    bundle_dir = Path(bundle.local_directory)
    assert (bundle_dir / "issue.json").exists()
    assert (bundle_dir / "issue.csv").exists()
    issue_csv_text = (bundle_dir / "issue.csv").read_text(encoding="utf-8")
    assert "fields.summary" in issue_csv_text
    assert "fields.priority.name" in issue_csv_text
    assert "customfield_10010" in issue_csv_text
