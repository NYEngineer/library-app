from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.models import Loan, Member


def get_member(db: Session, member_id: int) -> Member:
    member = db.get(Member, member_id)
    if member is None:
        raise NotFoundError(f"Читатель с id={member_id} не найден")
    return member


def _check_email_unique(db: Session, email: str, exclude_id: int | None = None) -> None:
    stmt = select(Member).where(func.lower(Member.email) == email.lower())
    if exclude_id is not None:
        stmt = stmt.where(Member.id != exclude_id)
    if db.scalar(stmt):
        raise ConflictError(f"Email {email} уже используется")


def create_member(db: Session, data: dict) -> Member:
    _check_email_unique(db, data["email"])
    member = Member(**data)
    db.add(member)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConflictError(f"Email {data['email']} уже используется")
    db.refresh(member)
    return member


def list_members(db: Session) -> list[Member]:
    return list(db.scalars(select(Member).order_by(Member.id)))


def update_member(db: Session, member_id: int, changes: dict) -> Member:
    member = get_member(db, member_id)
    if "email" in changes:
        _check_email_unique(db, changes["email"], exclude_id=member_id)
    for field, value in changes.items():
        setattr(member, field, value)
    db.commit()
    db.refresh(member)
    return member


def delete_member(db: Session, member_id: int) -> None:
    member = get_member(db, member_id)
    if member.user_id is not None:
        raise ConflictError("Нельзя удалить читателя, привязанного к аккаунту пользователя")
    loans = list(db.scalars(select(Loan).where(Loan.member_id == member_id)))
    if any(l.status == "active" for l in loans):
        raise ConflictError("Нельзя удалить читателя с невозвращёнными книгами")
    if loans:
        raise ConflictError("Нельзя удалить читателя: у него есть история выдач")
    if member.unpaid_fines > 0:
        raise ConflictError("Нельзя удалить читателя с неоплаченными штрафами")
    from app.services import loan_service  # локальный импорт — чтобы избежать цикла
    loan_service.cancel_member_reservations(db, member_id)
    db.delete(member)  # брони удаляются каскадом
    db.commit()        # одна транзакция: либо всё, либо ничего


def pay_fine(db: Session, member_id: int, amount: int) -> Member:
    member = get_member(db, member_id)
    if member.unpaid_fines == 0:
        raise ConflictError("У читателя нет штрафов")
    if amount > member.unpaid_fines:
        raise BusinessRuleError(f"Сумма больше долга ({member.unpaid_fines} тг)")
    member.unpaid_fines -= amount
    db.commit()
    db.refresh(member)
    return member
