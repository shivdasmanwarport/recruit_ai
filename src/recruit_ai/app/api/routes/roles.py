import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from recruit_ai.app.db.database import SessionLocal
from recruit_ai.app.services import roles as role_service


router = APIRouter(
    prefix="/roles",
    tags=["Roles"],
)
logger = logging.getLogger(__name__)


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


class RoleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)


@router.get("")
def list_roles(db: Session = Depends(get_db)):
    return {"roles": role_service.list_roles(db)}


@router.post("", status_code=201)
def create_role(
    request: RoleCreate,
    db: Session = Depends(get_db),
):
    try:
        return role_service.create_role(db, request.name)

    except role_service.RoleInvalid as e:
        raise HTTPException(status_code=422, detail=str(e))

    except role_service.RoleConflict as e:
        raise HTTPException(status_code=409, detail=str(e))
