from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user, require_admin
from app.schemas.books import BookCreate, BookOut, BookUpdate
from app.services import book_service

# Каталог читают все авторизованные; изменять — только админ
router = APIRouter(prefix="/books", tags=["Books"], dependencies=[Depends(get_current_user)])


@router.post("", response_model=BookOut, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_admin)])
def create_book(payload: BookCreate, db: Session = Depends(get_db)):
    return book_service.create_book(db, payload.model_dump())


@router.get("", response_model=list[BookOut])
def list_books(
    author: str | None = None,
    search: str | None = Query(default=None, description="Поиск по названию"),
    available_only: bool = False,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return book_service.list_books(db, author, search, available_only, skip, limit)


@router.get("/{book_id}", response_model=BookOut)
def get_book(book_id: int, db: Session = Depends(get_db)):
    return book_service.get_book(db, book_id)


@router.patch("/{book_id}", response_model=BookOut, dependencies=[Depends(require_admin)])
def update_book(book_id: int, payload: BookUpdate, db: Session = Depends(get_db)):
    return book_service.update_book(db, book_id, payload.model_dump(exclude_unset=True, exclude_none=True))


@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_admin)])
def delete_book(book_id: int, db: Session = Depends(get_db)):
    book_service.delete_book(db, book_id)
