import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from recruit_ai.app.db.database import SessionLocal
from recruit_ai.app.services.candidate_workspace import (
    CandidateWorkspaceService,
)
from recruit_ai.app.services.research_service import ResearchService
from pydantic import BaseModel, Field

from recruit_ai.app.services.candidate_chat import (
    CandidateChatService,
)
from recruit_ai.app.services.chat_history import (
    add_exchange,
    get_history,
)
from recruit_ai.app.services.candidate_email import (
    CandidateEmailService,
    EmailError,
    Interview,
)
from recruit_ai.app.tools import google_calendar
from recruit_ai.app.tools.mailer import (
    EmailDeliveryError,
    EmailNotConfigured,
)

class ChatRequest(BaseModel):
    question: str
    role_name: str | None = Field(default=None, max_length=80)


class InterviewRequest(BaseModel):
    """A call to schedule: adds a Google Meet link and a Google Calendar invite."""

    start: str = Field(min_length=10, max_length=25, description="Local time, YYYY-MM-DDTHH:MM")
    timezone: str = Field(min_length=1, max_length=64, description="IANA name, e.g. Asia/Kolkata")
    duration_minutes: int = Field(default=45, ge=15, le=480)
    title: str | None = Field(default=None, max_length=200)

    def to_interview(self) -> Interview:
        return Interview(
            start=self.start,
            timezone=self.timezone,
            duration_minutes=self.duration_minutes,
            title=(self.title or "").strip(),
        )


class EmailDraftRequest(BaseModel):
    instructions: str = Field(default="", max_length=2000)
    role_name: str | None = Field(default=None, max_length=80)
    email_type: str = Field(default="other", pattern="^(interview|clarification|follow_up|rejection|other)$")
    interview: InterviewRequest | None = None


class EmailSendRequest(BaseModel):
    recipient: str = Field(min_length=3, max_length=254)
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=10000)
    interview: InterviewRequest | None = None

router = APIRouter(
    prefix="/candidates",
    tags=["Candidates"],
)
logger = logging.getLogger(__name__)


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

    except Exception as e:
        logger.exception("Failed to load candidate %s", candidate_id)
        raise HTTPException(
            status_code=502,
            detail=f"Could not load candidate profile: {e}",
        )


@router.get("/{candidate_id}/history")
def get_candidate_history(
    candidate_id: str,
    channel: str = "chat",
    db: Session = Depends(get_db),
):
    if channel not in ("chat", "research"):
        raise HTTPException(
            status_code=400,
            detail="channel must be 'chat' or 'research'",
        )

    return {
        "candidate_id": candidate_id,
        "channel": channel,
        "messages": [
            {"role": m.role, "content": m.content}
            for m in get_history(db, candidate_id, channel, limit=200)
        ],
    }


@router.post("/{candidate_id}/email/draft")
def draft_candidate_email(
    candidate_id: str,
    request: EmailDraftRequest,
    db: Session = Depends(get_db),
):
    logger.info("Email draft request for candidate %s", candidate_id)

    try:
        return CandidateEmailService(db).draft(
            candidate_id=candidate_id,
            instructions=request.instructions,
            role_name=request.role_name,
            email_type=request.email_type,
            interview=request.interview.to_interview() if request.interview else None,
        )

    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(
            status_code=404,
            detail=str(e),
        )

    except Exception as e:
        logger.exception("Email draft failed for %s", candidate_id)
        raise HTTPException(
            status_code=502,
            detail=f"Could not draft the email: {e}",
        )


@router.post("/{candidate_id}/email/send")
def send_candidate_email(
    candidate_id: str,
    request: EmailSendRequest,
    db: Session = Depends(get_db),
):
    logger.info("Email send request for candidate %s", candidate_id)

    try:
        result = CandidateEmailService(db).send(
            candidate_id=candidate_id,
            recipient=request.recipient,
            subject=request.subject,
            body=request.body,
            interview=request.interview.to_interview() if request.interview else None,
        )

        return {
            "status": "sent",
            "recipient": request.recipient.strip(),
            "subject": request.subject.strip(),
            "event": result["event"],
        }

    except EmailError as e:
        raise HTTPException(
            status_code=422,
            detail=str(e),
        )

    except google_calendar.CalendarInputError as e:
        raise HTTPException(
            status_code=422,
            detail=str(e),
        )

    except (EmailNotConfigured, google_calendar.CalendarNotConfigured) as e:
        raise HTTPException(
            status_code=503,
            detail=str(e),
        )

    except google_calendar.CalendarError as e:
        raise HTTPException(
            status_code=502,
            detail=str(e),
        )

    except EmailDeliveryError as e:
        raise HTTPException(
            status_code=502,
            detail=str(e),
        )

    except (ValueError, FileNotFoundError) as e:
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
    logger.info("Chat request for candidate %s", candidate_id)

    service = CandidateChatService(db)

    try:
        result = service.chat(
            candidate_id=candidate_id,
            question=request.question,
            role_name=request.role_name,
        )

        return {
            "candidate_id": candidate_id,
            "question": request.question,
            "answer": result["answer"],
            "email_draft": result["email_draft"],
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
    logger.info("Research request for candidate %s", candidate_id)

    workspace_service = CandidateWorkspaceService(db)

    try:
        workspace = workspace_service.get_candidate(
            candidate_id
        )

        service = ResearchService()

        answer = service.research(
            candidate_profile=workspace["profile"],
            question=request.question,
            history=get_history(db, candidate_id, "research"),
        )

        add_exchange(
            db,
            candidate_id,
            "research",
            request.question,
            answer,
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