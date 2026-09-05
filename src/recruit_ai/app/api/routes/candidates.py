from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from recruit_ai.app.db.database import SessionLocal
from recruit_ai.app.services.candidate_workspace import (
    CandidateWorkspaceService,
)

router = APIRouter(
    prefix="/candidates",
    tags=["Candidates"],
)


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


@router.get("/{candidate_id}")
def get_candidate_workspace(
    candidate_id: str,
    db: Session = Depends(get_db),
):
    service = CandidateWorkspaceService(db)

    try:
        return service.get_candidate(candidate_id)

    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e),
        )

    except FileNotFoundError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e),
        )