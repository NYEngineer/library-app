"""Аналитика для администратора: сводка по библиотеке для дашборда."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import require_admin
from app.models import Book, Loan, Member, Reservation

router = APIRouter(prefix="/stats", tags=["Stats (admin)"], dependencies=[Depends(require_admin)])


@router.get("")
def library_stats(db: Session = Depends(get_db)):
    today = date.today()
    one = lambda stmt: db.scalar(stmt) or 0
    start = today - timedelta(days=13)

    per_day = {d: c for d, c in db.execute(
        select(Loan.borrowed_at, func.count()).where(Loan.borrowed_at >= start).group_by(Loan.borrowed_at))}
    top = db.execute(
        select(Book.title, func.count(Loan.id).label("n")).join(Loan, Loan.book_id == Book.id)
        .group_by(Book.id).order_by(func.count(Loan.id).desc(), Book.title).limit(5)).all()

    return {
        "books": one(select(func.count()).select_from(Book)),
        "copies_total": one(select(func.sum(Book.total_copies))),
        "copies_available": one(select(func.sum(Book.available_copies))),
        "members": one(select(func.count()).select_from(Member)),
        "active_loans": one(select(func.count()).select_from(Loan).where(Loan.status == "active")),
        "overdue": one(select(func.count()).select_from(Loan).where(Loan.status == "active", Loan.due_date < today)),
        "unpaid_fines": one(select(func.sum(Member.unpaid_fines))),
        "waiting_reservations": one(select(func.count()).select_from(Reservation).where(Reservation.status == "waiting")),
        "loans_by_day": [{"date": str(start + timedelta(days=i)), "count": per_day.get(start + timedelta(days=i), 0)}
                         for i in range(14)],
        "top_books": [{"title": t, "loans": n} for t, n in top],
    }
