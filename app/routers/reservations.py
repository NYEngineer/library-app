from typing import Literal

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import User
from app.schemas.loans import ReservationCreate, ReservationOut
from app.services import loan_service, permissions

router = APIRouter(prefix="/reservations", tags=["Reservations"], dependencies=[Depends(get_current_user)])


@router.post("", response_model=ReservationOut, status_code=status.HTTP_201_CREATED)
def create_reservation(payload: ReservationCreate, db: Session = Depends(get_db),
                       user: User = Depends(get_current_user)):
    permissions.ensure_self_or_admin(user, payload.member_id)
    return loan_service.create_reservation(db, payload.member_id, payload.book_id)


@router.get("", response_model=list[ReservationOut])
def list_reservations(
    member_id: int | None = None,
    book_id: int | None = None,
    status: Literal["waiting", "ready", "fulfilled", "cancelled"] | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    member_id = permissions.scope_member_id(user, member_id)
    return loan_service.list_reservations(db, member_id, book_id, status)


@router.get("/{reservation_id}", response_model=ReservationOut)
def get_reservation(reservation_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    res = loan_service.get_reservation(db, reservation_id)
    permissions.ensure_self_or_admin(user, res.member_id)
    return res


@router.delete("/{reservation_id}", response_model=ReservationOut)
def cancel_reservation(reservation_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Отмена брони (мягкое удаление: статус -> cancelled). Только владелец или админ."""
    res = loan_service.get_reservation(db, reservation_id)
    permissions.ensure_self_or_admin(user, res.member_id)
    return loan_service.cancel_reservation(db, reservation_id)
