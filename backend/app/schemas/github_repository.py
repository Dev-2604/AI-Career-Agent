
from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class GitHubRepositoryItem(BaseModel):
    id: UUID
    repository_name: str
    repository_url: str
    description: str | None = None
    technologies: list[str] = Field(default_factory=list)
    analysis: dict[str, Any] | None = None
    analyzed_at: datetime | None = None


class GitHubRepositoryListResponse(BaseModel):
    total: int
    repositories: list[GitHubRepositoryItem]



class GitHubRepositorySyncResponse(BaseModel):
    total_repositories: int
    analyzed_repositories: int
    failed_repositories: int = 0
    warnings: list[str] = Field(default_factory=list)
    message: str
