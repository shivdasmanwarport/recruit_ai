from sqlalchemy.orm import Session

from recruit_ai.app.db.models import ChatMessage

# Number of most recent messages sent back to the model as context.
HISTORY_LIMIT = 20


def get_history(
    db: Session,
    candidate_id: str,
    channel: str,
    limit: int = HISTORY_LIMIT,
) -> list[ChatMessage]:
    """Return the latest `limit` messages, oldest first."""

    rows = (
        db.query(ChatMessage)
        .filter(
            ChatMessage.candidate_id == candidate_id,
            ChatMessage.channel == channel,
        )
        .order_by(ChatMessage.id.desc())
        .limit(limit)
        .all()
    )

    return list(reversed(rows))


def add_message(
    db: Session,
    candidate_id: str,
    channel: str,
    role: str,
    content: str,
) -> None:
    db.add(
        ChatMessage(
            candidate_id=candidate_id,
            channel=channel,
            role=role,
            content=content,
        )
    )

    db.commit()


def add_exchange(
    db: Session,
    candidate_id: str,
    channel: str,
    question: str,
    answer: str,
) -> None:
    for role, content in (("user", question), ("assistant", answer)):
        db.add(
            ChatMessage(
                candidate_id=candidate_id,
                channel=channel,
                role=role,
                content=content,
            )
        )

    db.commit()
