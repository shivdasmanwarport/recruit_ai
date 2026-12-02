import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from recruit_ai.app.db.database import SessionLocal
from recruit_ai.app.services import roles as role_service


router = APIRouter(
    prefix="/shortlist",
    tags=["Shortlist"],
)
logger = logging.getLogger(__name__)


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


class ShortlistCandidate(BaseModel):
    candidate_id: str
    file_name: str


class ShortlistRequest(BaseModel):
    role_id: int
    candidates: list[ShortlistCandidate]


@router.get("")
def get_shortlist(
    role_id: int,
    db: Session = Depends(get_db),
):
    try:
        return {
            "role_id": role_id,
            "candidates": role_service.get_shortlist(db, role_id),
        }

    except role_service.RoleNotFound as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("")
def shortlist_candidates(
    request: ShortlistRequest,
    db: Session = Depends(get_db),
):
    try:
        return role_service.add_to_shortlist(
            db,
            request.role_id,
            [c.model_dump() for c in request.candidates],
        )

    except role_service.RoleNotFound as e:
        raise HTTPException(status_code=404, detail=str(e))
