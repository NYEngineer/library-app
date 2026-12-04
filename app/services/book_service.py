from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.models import Book, Loan


def get_book(db: Session, book_id: int, lock: bool = False) -> Book:
    """lock=True -> SELECT ... FOR UPDATE: блокирует строку до конца транзакции (защита от гонок)."""
    book = db.get(Book, book_id, with_for_update=lock)
    if book is None:
        raise NotFoundError(f"Книга с id={book_id} не найдена")
    return book


def create_book(db: Session, data: dict) -> Book:
    if db.scalar(select(Book).where(Book.isbn == data["isbn"])):
        raise ConflictError(f"Книга с ISBN {data['isbn']} уже существует")
    book = Book(**data, available_copies=data["total_copies"])
    db.add(book)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConflictError(f"Книга с ISBN {data['isbn']} уже существует")
    db.refresh(book)
    return book


def list_books(db: Session, author=None, search=None, available_only=False, skip=0, limit=20) -> list[Book]:
    stmt = select(Book).order_by(Book.id)
    if author:
        stmt = stmt.where(Book.author.ilike(f"%{author}%"))
    if search:
        stmt = stmt.where(Book.title.ilike(f"%{search}%"))
    if available_only:
        stmt = stmt.where(Book.available_copies > 0)
    return list(db.scalars(stmt.offset(skip).limit(limit)))


def update_book(db: Session, book_id: int, changes: dict) -> Book:
    book = get_book(db, book_id, lock=True)
    new_total = changes.get("total_copies")
    if new_total is not None:
        # сколько экземпляров сейчас «не на полке» (выдано или удержано под бронь)
        out_of_stock = book.total_copies - book.available_copies
        if new_total < out_of_stock:
            raise BusinessRuleError(
                f"Нельзя уменьшить до {new_total}: {out_of_stock} экз. сейчас выдано/забронировано"
            )
        book.available_copies = new_total - out_of_stock
    for field, value in changes.items():
        setattr(book, field, value)
    db.commit()
    db.refresh(book)
    return book


def delete_book(db: Session, book_id: int) -> None:
    book = get_book(db, book_id, lock=True)
    if book.total_copies != book.available_copies:
        raise ConflictError("Нельзя удалить книгу: есть выданные или забронированные экземпляры")
    loans_count = db.scalar(select(func.count()).select_from(Loan).where(Loan.book_id == book_id))
    if loans_count:
        raise ConflictError("Нельзя удалить книгу: у неё есть история выдач")
    db.delete(book)  # брони удаляются каскадом (cascade="all, delete-orphan")
    db.commit()
