from pydantic import BaseModel, Field


class GetIssueInput(BaseModel):
    issue_key_or_id: str
    fields: list[str] = Field(default_factory=list)


class SearchIssuesInput(BaseModel):
    jql: str
    fields: list[str] = Field(default_factory=list)
    max_results: int = 25
    start_at: int = 0


class ListProjectIssuesInput(BaseModel):
    project_key: str
    max_results: int = 25
