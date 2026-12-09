
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.entities import User
from app.schemas.github_repository import (
    GitHubRepositoryItem,
    GitHubRepositoryListResponse,
    GitHubRepositorySyncResponse,
)
from app.services.github_account_service import (
    GitHubReauthorizationRequired,
)
from app.services.github_repository_service import (
    GitHubAPIError,
    list_github_repositories,
    sync_github_repositories,
)


router = APIRouter()


@router.post(
    "/repositories/sync",
    response_model=GitHubRepositorySyncResponse,
)
async def sync_repositories(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return await sync_github_repositories(
            db=db,
            user_id=current_user.id,
        )

    except GitHubReauthorizationRequired as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    except GitHubAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to synchronize GitHub repositories.",
        ) from exc


@router.get(
    "/repositories",
    response_model=GitHubRepositoryListResponse,
)
def get_repositories(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        repositories = list_github_repositories(
            db=db,
            user_id=current_user.id,
        )

        items = [
            GitHubRepositoryItem.model_validate(
                repository,
                from_attributes=True,
            )
            for repository in repositories
        ]

        return GitHubRepositoryListResponse(
            total=len(items),
            repositories=items,
        )

    except GitHubAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
