from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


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
    from recruit_ai.app.db.models import Candidate

    Base.metadata.create_all(bind=engine)