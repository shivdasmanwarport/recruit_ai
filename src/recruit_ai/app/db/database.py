import logging
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

logger = logging.getLogger(__name__)


# recruit_ai/
BASE_DIR = Path(__file__).resolve().parents[4]

DATABASE_PATH = BASE_DIR / "data" / "recruit_ai.db"

DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

DATABASE_URL = f"sqlite:///{DATABASE_PATH}"


engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)


SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


class Base(DeclarativeBase):
    pass


def init_db():
    from recruit_ai.app.db import models  # noqa: F401  (registers tables)

    Base.metadata.create_all(bind=engine)
    _migrate_legacy_shortlist()
    logger.info("Database tables ensured at %s", DATABASE_PATH)


def _migrate_legacy_shortlist():
    """Before roles existed, the shortlist was global; move it into a default role."""

    from recruit_ai.app.db.models import Candidate, Role, RoleShortlist

    with SessionLocal() as db:
        if db.query(Role).first():
            return

        legacy = (
            db.query(Candidate)
            .filter(Candidate.status == "shortlisted")
            .all()
        )

        if not legacy:
            return

        role = Role(name="General")
        db.add(role)
        db.flush()

        for candidate in legacy:
            db.add(
                RoleShortlist(
                    role_id=role.id,
                    candidate_id=candidate.candidate_id,
                )
            )

        db.commit()
        logger.info(
            "Moved %d existing shortlisted candidate(s) into role 'General'",
            len(legacy),
        )