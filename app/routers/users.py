from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import require_admin
from app.models import User
from app.schemas.auth import UserAdminUpdate, UserOut
from app.services import user_service

# Весь роутер доступен только администратору
router = APIRouter(prefix="/users", tags=["Users (admin)"], dependencies=[Depends(require_admin)])


@router.get("", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db)):
    return user_service.list_users(db)


@router.patch("/{user_id}", response_model=UserOut)
def update_user(user_id: int, payload: UserAdminUpdate,
                db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return user_service.update_user(db, admin, user_id, payload.model_dump(exclude_unset=True, exclude_none=True))
