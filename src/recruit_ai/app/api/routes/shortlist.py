from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from recruit_ai.app.db.database import SessionLocal
from recruit_ai.app.db.models import Candidate


router = APIRouter(
    prefix="/shortlist",
    tags=["Shortlist"],
)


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
    candidates: list[ShortlistCandidate]


@router.post("")
def shortlist_candidates(
    request: ShortlistRequest,
    db: Session = Depends(get_db),
):
    shortlisted = []
    already_shortlisted = []

    for candidate in request.candidates:

        existing = (
            db.query(Candidate)
            .filter(
                Candidate.candidate_id
                == candidate.candidate_id
            )
            .first()
        )

        if existing:
            already_shortlisted.append(
                candidate.candidate_id
            )
            continue

        new_candidate = Candidate(
            candidate_id=candidate.candidate_id,
            file_name=candidate.file_name,
            status="shortlisted",
        )

        db.add(new_candidate)

        shortlisted.append(
            candidate.candidate_id
        )

    db.commit()

    return {
        "shortlisted": shortlisted,
        "already_shortlisted": already_shortlisted,
        "count": len(shortlisted),
    }