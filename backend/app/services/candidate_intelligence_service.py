
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import (
    CandidateProfile,
    GitHubAccount,
    GitHubRepository,
    JobPreference,
    Resume,
)


def build_candidate_intelligence(db: Session, user_id: UUID) -> dict:
    """Build a tenant-scoped candidate intelligence snapshot."""

    profile = db.scalar(
        select(CandidateProfile).where(
            CandidateProfile.user_id == user_id
        )
    )

    preferences = list(
        db.scalars(
            select(JobPreference)
            .where(
                JobPreference.user_id == user_id,
                JobPreference.active.is_(True),
            )
            .order_by(JobPreference.created_at.desc())
        ).all()
    )

    resumes = list(
        db.scalars(
            select(Resume)
            .where(Resume.user_id == user_id)
            .order_by(
                Resume.is_default.desc(),
                Resume.created_at.desc(),
            )
        ).all()
    )

    selected_resume = resumes[0] if resumes else None

    github_account = db.scalar(
        select(GitHubAccount).where(
            GitHubAccount.user_id == user_id
        )
    )

    repositories = []

    if github_account is not None:
        repositories = list(
            db.scalars(
                select(GitHubRepository)
                .where(
                    GitHubRepository.account_id == github_account.id
                )
                .order_by(GitHubRepository.analyzed_at.desc())
            ).all()
        )

    profile_data = None

    if profile is not None:
        profile_data = {
            "full_name": profile.full_name,
            "headline": profile.headline,
            "summary": profile.summary,
            "skills": profile.skills or [],
            "experience_level": profile.experience_level,
            "total_experience_months": profile.total_experience_months,
            "education": profile.education or [],
            "preferred_roles": profile.preferred_roles or [],
        }

    resume_data = None

    if selected_resume is not None:
        parsed_content = selected_resume.parsed_content or ""

        resume_data = {
            "id": selected_resume.id,
            "filename": selected_resume.filename,
            "file_type": selected_resume.file_type,
            "is_default": selected_resume.is_default,
            "version": selected_resume.version,
            "created_at": selected_resume.created_at,
            "has_parsed_content": bool(parsed_content.strip()),
            "parsed_character_count": len(parsed_content),
            "structured_data": selected_resume.extracted_data,
        }

    repository_data = []

    for repository in repositories:
        analysis = repository.analysis or {}

        repository_data.append({
            "id": repository.id,
            "repository_name": repository.repository_name,
            "repository_url": repository.repository_url,
            "description": repository.description,
            "technologies": repository.technologies or [],
            "technology_evidence": analysis.get(
                "technology_evidence", {}
            ),
            "analysis_method": analysis.get("analysis_method"),
            "analyzed_at": repository.analyzed_at,
        })

    return {
        "profile": profile_data,

        "active_preferences": [
            {
                "id": item.id,
                "target_role": item.target_role,
                "country": item.country,
                "city": item.city,
                "remote_type": item.remote_type,
                "employment_type": item.employment_type,
                "experience_level": item.experience_level,
                "min_salary": item.min_salary,
                "max_salary": item.max_salary,
                "salary_currency": item.salary_currency,
                "active": item.active,
            }
            for item in preferences
        ],

        "resume": resume_data,

        "github": {
            "connected": github_account is not None,
            "username": (
                github_account.github_username
                if github_account is not None
                else None
            ),
            "repository_count": len(repository_data),
            "repositories": repository_data,
        },

        "completeness": {
            "profile_exists": profile is not None,
            "profile_has_skills": bool(
                profile and profile.skills
            ),
            "has_active_job_preferences": bool(preferences),
            "has_resume": selected_resume is not None,
            "resume_has_parsed_content": bool(
                selected_resume
                and (selected_resume.parsed_content or "").strip()
            ),
            "github_connected": github_account is not None,
            "github_has_analyzed_repositories": bool(repository_data),
        },

        "generated_at": datetime.now(timezone.utc),
    }
