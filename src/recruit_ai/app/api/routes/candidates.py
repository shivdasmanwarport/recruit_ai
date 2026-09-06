from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from recruit_ai.app.db.database import SessionLocal
from recruit_ai.app.services.candidate_workspace import (
    CandidateWorkspaceService,
)
from recruit_ai.app.services.research_service import ResearchService
from pydantic import BaseModel

from recruit_ai.app.services.candidate_chat import (
    CandidateChatService,
)

class ChatRequest(BaseModel):
    question: str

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


@router.post("/{candidate_id}/chat")
def chat_with_candidate(
    candidate_id: str,
    request: ChatRequest,
    db: Session = Depends(get_db),
):
    service = CandidateChatService(db)

    try:
        answer = service.chat(
            candidate_id=candidate_id,
            question=request.question,
        )

        return {
            "candidate_id": candidate_id,
            "question": request.question,
            "answer": answer,
        }

    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e),
        )

@router.post("/{candidate_id}/research")
def research_candidate(
    candidate_id: str,
    request: ChatRequest,
    db: Session = Depends(get_db),
):
    workspace_service = CandidateWorkspaceService(db)

    try:
        workspace = workspace_service.get_candidate(
            candidate_id
        )

        service = ResearchService()

        answer = service.research(
            candidate_profile=workspace["profile"],
            question=request.question,
        )

        return {
            "candidate_id": candidate_id,
            "question": request.question,
            "answer": answer,
        }

    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e),
        )