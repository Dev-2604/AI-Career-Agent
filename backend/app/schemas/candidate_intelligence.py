
from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class CandidateIntelligenceProfile(BaseModel):
    full_name: str | None = None
    headline: str | None = None
    summary: str | None = None
    skills: list[Any] = Field(default_factory=list)
    experience_level: str | None = None
    total_experience_months: int | None = None
    education: list[Any] = Field(default_factory=list)
    preferred_roles: list[str] = Field(default_factory=list)


class CandidateIntelligencePreference(BaseModel):
    id: UUID
    target_role: str
    country: str | None = None
    city: str | None = None
    remote_type: str | None = None
    employment_type: str | None = None
    experience_level: str | None = None
    min_salary: float | None = None
    max_salary: float | None = None
    salary_currency: str | None = None
    active: bool


class CandidateResumeEvidence(BaseModel):
    id: UUID
    filename: str
    file_type: str
    is_default: bool
    version: int
    created_at: datetime
    has_parsed_content: bool
    parsed_character_count: int
    structured_data: dict[str, Any] | None = None


class GitHubRepositoryEvidence(BaseModel):
    id: UUID
    repository_name: str
    repository_url: str
    description: str | None = None
    technologies: list[str] = Field(default_factory=list)
    technology_evidence: dict[str, Any] = Field(default_factory=dict)
    analysis_method: str | None = None
    analyzed_at: datetime | None = None


class CandidateGitHubEvidence(BaseModel):
    connected: bool
    username: str | None = None
    repository_count: int = 0
    repositories: list[GitHubRepositoryEvidence] = Field(default_factory=list)
    interpretation_note: str = (
        "GitHub repository signals indicate project usage and do not independently "
        "verify personal authorship or professional proficiency."
    )


class CandidateIntelligenceResponse(BaseModel):
    profile: CandidateIntelligenceProfile | None = None
    active_preferences: list[CandidateIntelligencePreference] = Field(
        default_factory=list
    )
    resume: CandidateResumeEvidence | None = None
    github: CandidateGitHubEvidence
    completeness: dict[str, bool]
    generated_at: datetime
