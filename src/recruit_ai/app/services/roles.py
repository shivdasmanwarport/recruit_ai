import logging

from sqlalchemy import func
from sqlalchemy.orm import Session

from recruit_ai.app.db.models import Candidate, Role, RoleShortlist

logger = logging.getLogger(__name__)


class RoleError(Exception):
    """Base class for role and shortlist errors."""


class RoleNotFound(RoleError):
    pass


class RoleConflict(RoleError):
    pass


class RoleInvalid(RoleError):
    pass


def _serialize(role: Role, count: int) -> dict:
    return {
        "id": role.id,
        "name": role.name,
        "shortlist_count": count,
    }


def list_roles(db: Session) -> list[dict]:
    counts = dict(
        db.query(RoleShortlist.role_id, func.count(RoleShortlist.id))
        .group_by(RoleShortlist.role_id)
        .all()
    )

    roles = db.query(Role).order_by(Role.id).all()

    return [_serialize(r, counts.get(r.id, 0)) for r in roles]


def create_role(db: Session, name: str) -> dict:
    name = " ".join(name.split())

    if not name:
        raise RoleInvalid("Role name cannot be empty")

    if len(name) > 80:
        raise RoleInvalid("Role name must be at most 80 characters")

    existing = (
        db.query(Role)
        .filter(func.lower(Role.name) == name.lower())
        .first()
    )

    if existing:
        raise RoleConflict(f"Role already exists: {existing.name}")

    role = Role(name=name)
    db.add(role)
    db.commit()
    db.refresh(role)

    logger.info("Role created: %s", role.name)

    return _serialize(role, 0)


def get_role(db: Session, role_id: int) -> Role:
    role = db.get(Role, role_id)

    if not role:
        raise RoleNotFound(f"Role not found: {role_id}")

    return role


def find_role(db: Session, role: str | int) -> Role:
    """Look a role up by numeric id or by name (case-insensitive)."""

    text = str(role).strip()

    if text.isdigit():
        found = db.get(Role, int(text))
    else:
        found = (
            db.query(Role)
            .filter(func.lower(Role.name) == " ".join(text.split()).lower())
            .first()
        )

    if not found:
        raise RoleNotFound(f"Role not found: {role}")

    return found


def get_shortlist(db: Session, role_id: int) -> list[dict]:
    role = get_role(db, role_id)

    rows = (
        db.query(Candidate)
        .join(
            RoleShortlist,
            RoleShortlist.candidate_id == Candidate.candidate_id,
        )
        .filter(RoleShortlist.role_id == role.id)
        .order_by(RoleShortlist.id)
        .all()
    )

    return [
        {
            "candidate_id": c.candidate_id,
            "file_name": c.file_name,
        }
        for c in rows
    ]


def add_to_shortlist(
    db: Session,
    role_id: int,
    candidates: list[dict],
) -> dict:
    """Add candidates ({candidate_id, file_name}) to one role's shortlist."""

    role = get_role(db, role_id)

    shortlisted = []
    already_shortlisted = []
    seen = set()

    for candidate in candidates:
        candidate_id = candidate["candidate_id"]

        # Autoflush is off, so repeats inside one call must be caught here.
        if candidate_id in seen:
            continue

        seen.add(candidate_id)

        existing = (
            db.query(RoleShortlist)
            .filter(
                RoleShortlist.role_id == role.id,
                RoleShortlist.candidate_id == candidate_id,
            )
            .first()
        )

        if existing:
            already_shortlisted.append(candidate_id)
            continue

        # The candidate record (profile cache) is shared across roles.
        record = (
            db.query(Candidate)
            .filter(Candidate.candidate_id == candidate_id)
            .first()
        )

        if not record:
            db.add(
                Candidate(
                    candidate_id=candidate_id,
                    file_name=candidate["file_name"],
                    status="shortlisted",
                )
            )
        elif record.status == "new":
            record.status = "shortlisted"

        db.add(
            RoleShortlist(
                role_id=role.id,
                candidate_id=candidate_id,
            )
        )

        shortlisted.append(candidate_id)

    db.commit()

    logger.info(
        "Shortlist updated for role %r: added=%d already_shortlisted=%d",
        role.name,
        len(shortlisted),
        len(already_shortlisted),
    )

    return {
        "role_id": role.id,
        "shortlisted": shortlisted,
        "already_shortlisted": already_shortlisted,
        "count": len(shortlisted),
    }
