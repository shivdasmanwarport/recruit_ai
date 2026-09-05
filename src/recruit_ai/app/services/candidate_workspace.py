import json
from pathlib import Path

from sqlalchemy.orm import Session

from recruit_ai.app.db.models import Candidate
from recruit_ai.app.rag.loader import extract_text
from recruit_ai.app.services.profile_extractor import extract_profile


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
            raise ValueError(
                f"Candidate not found: {candidate_id}"
            )

        # -----------------------------------------
        # PROFILE ALREADY EXISTS
        # -----------------------------------------

        if candidate.profile:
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

        resume_path = self._find_resume(
            candidate.file_name
        )

        resume_text = extract_text(resume_path)

        profile = extract_profile(resume_text)

        # Save profile to SQLite
        candidate.profile = json.dumps(profile)

        self.db.commit()
        self.db.refresh(candidate)

        return {
            "candidate_id": candidate.candidate_id,
            "file_name": candidate.file_name,
            "status": candidate.status,
            "profile": profile,
        }

    @staticmethod
    def _find_resume(file_name: str) -> Path:

        resume_path = Path("data/resumes") / file_name

        if not resume_path.exists():
            raise FileNotFoundError(
                f"Resume file not found: {resume_path}"
            )

        return resume_path