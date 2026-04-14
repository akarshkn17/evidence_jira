from datetime import UTC, datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(tz=UTC)


class ErrorInfo(BaseModel):
    code: str
    message: str
    detail: dict[str, Any] = Field(default_factory=dict)


class RequestContext(BaseModel):
    request_id: str = Field(default_factory=lambda: f"req-{uuid4().hex[:12]}")
    created_at: datetime = Field(default_factory=utc_now)
    environment: str = "dev"
    actor: str = "interactive-user"
    screenshot_requested: bool = False


class JiraEnvelope(BaseModel):
    status: Literal["success", "partial", "failed"]
    request_id: str
    tool_name: str
    data: dict[str, Any] = Field(default_factory=dict)
    meta: dict[str, Any] = Field(default_factory=dict)
    errors: list[ErrorInfo] = Field(default_factory=list)


class JqlGenerationResult(BaseModel):
    intent: Literal["get_issue", "search_issues"]
    jql: str = ""
    explanation: str
    expected_result_type: Literal["issue", "issue_list"]
    screenshot_requested: bool = False
    issue_keys_if_any: list[str] = Field(default_factory=list)
    model_name: str = "heuristic-jql-v1"
