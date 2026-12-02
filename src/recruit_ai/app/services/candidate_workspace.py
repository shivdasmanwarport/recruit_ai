import json
import logging
from pathlib import Path

from sqlalchemy.orm import Session

from recruit_ai.app.db.models import Candidate
from recruit_ai.app.rag.loader import extract_text
from recruit_ai.app.services.profile_extractor import extract_profile

logger = logging.getLogger(__name__)

# src/recruit_ai/data/resumes, independent of the process working directory.
RESUME_DIR = Path(__file__).resolve().parents[2] / "data" / "resumes"

# Opened from search but not shortlisted yet.
NEW_STATUS = "new"


def find_resume_file(candidate_id: str) -> Path | None:
    """Resume file whose name (without extension) is candidate_id, if any."""

    if not RESUME_DIR.exists():
        return None

    # Match by listing the directory so the id never becomes part of a path.
    return next(
        (
            f
            for f in RESUME_DIR.iterdir()
            if f.is_file() and f.stem == candidate_id
        ),
        None,
    )


class CandidateWorkspaceService:

    def __init__(self, db: Session):
        self.db = db

    def get_candidate(self, candidate_id: str) -> dict:

        candidate = (
            self.db.query(Candidate)
            .filter(
                Candidate.candidate_id == candidate_id
            )
            .first()
        )

        if not candidate:
            candidate = self._register(candidate_id)

        # -----------------------------------------
        # PROFILE ALREADY EXISTS
        # -----------------------------------------

        if candidate.profile:
            logger.info("Using cached profile for %s", candidate_id)
            profile = json.loads(candidate.profile)

            return {
                "candidate_id": candidate.candidate_id,
                "file_name": candidate.file_name,
                "status": candidate.status,
                "profile": profile,
            }

        # -----------------------------------------
        # FIRST TIME -> EXTRACT PROFILE
        # -----------------------------------------

        logger.info(
            "No cached profile for %s, extracting from %s",
            candidate_id,
            candidate.file_name,
        )

        resume_path = self._find_resume(
            candidate.file_name
        )

        resume_text = extract_text(resume_path)

        profile = extract_profile(resume_text)

        # Save profile to SQLite
        candidate.profile = json.dumps(profile)

        self.db.commit()
        self.db.refresh(candidate)

        logger.info("Profile saved for %s", candidate_id)

        return {
            "candidate_id": candidate.candidate_id,
            "file_name": candidate.file_name,
            "status": candidate.status,
            "profile": profile,
        }

    def _register(self, candidate_id: str) -> Candidate:
        """Create a not-yet-shortlisted record for a resume that exists on disk."""

        resume = find_resume_file(candidate_id)

        if resume is None:
            logger.warning("No resume found for candidate: %s", candidate_id)
            raise ValueError(
                f"Candidate not found: {candidate_id}"
            )

        candidate = Candidate(
            candidate_id=candidate_id,
            file_name=resume.name,
            status=NEW_STATUS,
        )

        self.db.add(candidate)
        self.db.commit()
        self.db.refresh(candidate)

        logger.info("Registered unshortlisted candidate %s", candidate_id)

        return candidate

    @staticmethod
    def _find_resume(file_name: str) -> Path:

        # Strip directories so a stored name can never point outside RESUME_DIR.
        resume_path = RESUME_DIR / Path(file_name).name

        if not resume_path.exists():
            logger.error("Resume file missing: %s", resume_path)
            raise FileNotFoundError(
                f"Resume file not found: {resume_path}"
            )

        return resume_path