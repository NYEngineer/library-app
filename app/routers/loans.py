from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import User
from app.schemas.loans import LoanCreate, LoanOut
from app.services import loan_service, permissions

router = APIRouter(prefix="/loans", tags=["Loans"], dependencies=[Depends(get_current_user)])


@router.post("", response_model=LoanOut, status_code=status.HTTP_201_CREATED)
def borrow_book(payload: LoanCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    permissions.ensure_self_or_admin(user, payload.member_id)   # пользователь берёт книги только на себя
    return loan_service.borrow(db, payload.member_id, payload.book_id)


@router.get("", response_model=list[LoanOut])
def list_loans(
    member_id: int | None = None,
    book_id: int | None = None,
    status: Literal["active", "returned"] | None = None,
    overdue: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    member_id = permissions.scope_member_id(user, member_id)    # пользователь видит только свои выдачи
    return loan_service.list_loans(db, member_id, book_id, status, overdue)


@router.get("/{loan_id}", response_model=LoanOut)
def get_loan(loan_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    loan = loan_service.get_loan(db, loan_id)
    permissions.ensure_self_or_admin(user, loan.member_id)
    return loan


@router.post("/{loan_id}/return", response_model=LoanOut)
def return_book(
    loan_id: int,
    returned_on: date | None = Query(default=None, description="Дата возврата (только для администратора, для демонстрации штрафа)"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    loan = loan_service.get_loan(db, loan_id)
    permissions.ensure_self_or_admin(user, loan.member_id)
    permissions.ensure_can_override_return_date(user, returned_on)
    return loan_service.return_book(db, loan_id, returned_on)
