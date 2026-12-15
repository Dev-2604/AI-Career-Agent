
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.entities import User
from app.schemas.candidate_intelligence import (
    CandidateIntelligenceResponse,
)
from app.services.candidate_intelligence_service import (
    build_candidate_intelligence,
)


router = APIRouter()


@router.get(
    "/",
    response_model=CandidateIntelligenceResponse,
)
def get_my_candidate_intelligence(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return build_candidate_intelligence(
        db=db,
        user_id=current_user.id,
    )
