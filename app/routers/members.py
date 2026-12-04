from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user, require_admin
from app.models import User
from app.schemas.loans import LoanOut
from app.schemas.members import FinePayment, MemberCreate, MemberOut, MemberUpdate
from app.services import loan_service, member_service, permissions

router = APIRouter(prefix="/members", tags=["Members"], dependencies=[Depends(get_current_user)])


@router.post("", response_model=MemberOut, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_admin)])
def create_member(payload: MemberCreate, db: Session = Depends(get_db)):
    return member_service.create_member(db, payload.model_dump())


@router.get("", response_model=list[MemberOut], dependencies=[Depends(require_admin)])
def list_members(db: Session = Depends(get_db)):
    return member_service.list_members(db)


@router.get("/{member_id}", response_model=MemberOut)
def get_member(member_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    permissions.ensure_self_or_admin(user, member_id)
    return member_service.get_member(db, member_id)


@router.patch("/{member_id}", response_model=MemberOut)
def update_member(member_id: int, payload: MemberUpdate,
                  db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    permissions.ensure_can_update_member(user, member_id, changes)
    return member_service.update_member(db, member_id, changes)


@router.delete("/{member_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_admin)])
def delete_member(member_id: int, db: Session = Depends(get_db)):
    member_service.delete_member(db, member_id)


@router.get("/{member_id}/loans", response_model=list[LoanOut])
def member_loans(member_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    permissions.ensure_self_or_admin(user, member_id)
    member_service.get_member(db, member_id)  # 404, если читателя нет
    return loan_service.list_loans(db, member_id=member_id)


@router.post("/{member_id}/fines/payments", response_model=MemberOut, dependencies=[Depends(require_admin)])
def pay_fine(member_id: int, payload: FinePayment, db: Session = Depends(get_db)):
    """Приём оплаты штрафа — действие библиотекаря."""
    return member_service.pay_fine(db, member_id, payload.amount)
