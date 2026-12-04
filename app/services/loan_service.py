"""Основная бизнес-логика: выдача, возврат со штрафом, очередь бронирований.

Каждая публичная функция = одна транзакция: db.commit() вызывается в конце.
Если по пути возникло исключение, сессия закрывается и изменения откатываются.
"""
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.models import Book, Loan, Reservation
from app.services.book_service import get_book
from app.services.member_service import get_member

LOAN_DAYS = 14          # срок выдачи
MAX_ACTIVE_LOANS = 3    # лимит книг на руках
FINE_PER_DAY = 50       # штраф за день просрочки (тг)


# ---------- вспомогательные ----------
def _active_loans_of(db: Session, member_id: int) -> list[Loan]:
    stmt = select(Loan).where(Loan.member_id == member_id, Loan.status == "active")
    return list(db.scalars(stmt))


def _first_waiting_reservation(db: Session, book_id: int) -> Reservation | None:
    stmt = (select(Reservation)
            .where(Reservation.book_id == book_id, Reservation.status == "waiting")
            .order_by(Reservation.id)          # FIFO
            .limit(1))
    return db.scalars(stmt).first()


def _release_copy(db: Session, book: Book) -> None:
    """Экземпляр освободился: отдаём первому в очереди, иначе возвращаем на полку."""
    nxt = _first_waiting_reservation(db, book.id)
    if nxt:
        nxt.status = "ready"           # экземпляр удерживается, available_copies НЕ растёт
    else:
        book.available_copies += 1


# ---------- workflow 1: выдача ----------
def borrow(db: Session, member_id: int, book_id: int) -> Loan:
    member = get_member(db, member_id)
    book = get_book(db, book_id, lock=True)   # блокируем строку книги на время транзакции

    if member.unpaid_fines > 0:
        raise BusinessRuleError(f"Есть неоплаченный штраф {member.unpaid_fines} тг")
    active = _active_loans_of(db, member_id)
    if len(active) >= MAX_ACTIVE_LOANS:
        raise BusinessRuleError(f"Достигнут лимит: {MAX_ACTIVE_LOANS} книги на руках")
    if any(l.book_id == book_id for l in active):
        raise ConflictError("Эта книга уже выдана данному читателю")

    ready = db.scalars(select(Reservation).where(
        Reservation.member_id == member_id,
        Reservation.book_id == book_id,
        Reservation.status == "ready",
    )).first()
    if ready:
        ready.status = "fulfilled"      # экземпляр уже был удержан под эту бронь
    elif book.available_copies > 0:
        book.available_copies -= 1
    else:
        raise BusinessRuleError("Свободных экземпляров нет. Оформите бронь: POST /reservations")

    today = date.today()
    loan = Loan(member_id=member_id, book_id=book_id, borrowed_at=today,
                due_date=today + timedelta(days=LOAN_DAYS), fine=0, status="active")
    db.add(loan)
    db.commit()
    db.refresh(loan)
    return loan


# ---------- workflow 2: возврат и штраф ----------
def get_loan(db: Session, loan_id: int) -> Loan:
    loan = db.get(Loan, loan_id)
    if loan is None:
        raise NotFoundError(f"Выдача с id={loan_id} не найдена")
    return loan


def return_book(db: Session, loan_id: int, returned_on: date | None = None) -> Loan:
    loan = get_loan(db, loan_id)
    if loan.status == "returned":
        raise ConflictError("Книга уже возвращена")

    returned_on = returned_on or date.today()
    if returned_on < loan.borrowed_at:
        raise BusinessRuleError("Дата возврата раньше даты выдачи")

    book = get_book(db, loan.book_id, lock=True)
    member = get_member(db, loan.member_id)

    fine = max(0, (returned_on - loan.due_date).days) * FINE_PER_DAY
    loan.status = "returned"
    loan.returned_at = returned_on
    loan.fine = fine
    member.unpaid_fines += fine
    _release_copy(db, book)

    db.commit()
    db.refresh(loan)
    return loan


def list_loans(db: Session, member_id=None, book_id=None, status=None, overdue=False) -> list[Loan]:
    stmt = select(Loan).order_by(Loan.id)
    if member_id:
        stmt = stmt.where(Loan.member_id == member_id)
    if book_id:
        stmt = stmt.where(Loan.book_id == book_id)
    if status:
        stmt = stmt.where(Loan.status == status)
    if overdue:
        stmt = stmt.where(Loan.status == "active", Loan.due_date < date.today())
    return list(db.scalars(stmt))


# ---------- workflow 3: бронирование (очередь) ----------
def create_reservation(db: Session, member_id: int, book_id: int) -> Reservation:
    get_member(db, member_id)
    book = get_book(db, book_id, lock=True)

    if book.available_copies > 0:
        raise ConflictError("Книга доступна — бронь не нужна, оформите выдачу")
    if any(l.book_id == book_id for l in _active_loans_of(db, member_id)):
        raise ConflictError("Эта книга уже на руках у читателя")
    duplicate = db.scalar(select(func.count()).select_from(Reservation).where(
        Reservation.member_id == member_id,
        Reservation.book_id == book_id,
        Reservation.status.in_(("waiting", "ready")),
    ))
    if duplicate:
        raise ConflictError("У читателя уже есть активная бронь на эту книгу")

    res = Reservation(member_id=member_id, book_id=book_id, status="waiting")
    db.add(res)
    db.commit()
    db.refresh(res)
    return res


def get_reservation(db: Session, res_id: int) -> Reservation:
    res = db.get(Reservation, res_id)
    if res is None:
        raise NotFoundError(f"Бронь с id={res_id} не найдена")
    return res


def list_reservations(db: Session, member_id=None, book_id=None, status=None) -> list[Reservation]:
    stmt = select(Reservation).order_by(Reservation.id)
    if member_id:
        stmt = stmt.where(Reservation.member_id == member_id)
    if book_id:
        stmt = stmt.where(Reservation.book_id == book_id)
    if status:
        stmt = stmt.where(Reservation.status == status)
    return list(db.scalars(stmt))


def _cancel(db: Session, res: Reservation) -> None:
    """Отмена без commit (используется и при удалении читателя)."""
    was_ready = res.status == "ready"
    res.status = "cancelled"
    if was_ready:                       # удержанный экземпляр нужно передать дальше
        _release_copy(db, get_book(db, res.book_id, lock=True))


def cancel_reservation(db: Session, res_id: int) -> Reservation:
    res = get_reservation(db, res_id)
    if res.status not in ("waiting", "ready"):
        raise ConflictError(f"Бронь в статусе '{res.status}' нельзя отменить")
    _cancel(db, res)
    db.commit()
    db.refresh(res)
    return res


def cancel_member_reservations(db: Session, member_id: int) -> None:
    stmt = select(Reservation).where(
        Reservation.member_id == member_id, Reservation.status.in_(("waiting", "ready"))
    )
    for res in list(db.scalars(stmt)):
        _cancel(db, res)
