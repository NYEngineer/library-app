"""Демо-данные для защиты: книги, читатели, выдачи за последние 14 дней (в т.ч. просрочки и штрафы).
Запуск (после alembic upgrade head):  python seed_demo.py
Безопасно запускать повторно: существующие книги/читатели пропускаются."""
import random
from datetime import date, timedelta

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Book, Loan, Member, User
from app.services import auth_service

BOOKS = [("Clean Code", "Robert Martin"), ("The Pragmatic Programmer", "Hunt & Thomas"), ("Dune", "Frank Herbert"),
         ("Абай жолы", "Мухтар Ауэзов"), ("1984", "George Orwell"), ("Sapiens", "Yuval Harari"),
         ("Мастер и Маргарита", "Михаил Булгаков"), ("Atomic Habits", "James Clear"), ("Deep Work", "Cal Newport"),
         ("The Hobbit", "J.R.R. Tolkien"), ("Python Crash Course", "Eric Matthes"), ("Design Patterns", "Gamma et al.")]
READERS = ["Айдар Нурланов", "Динара Сериккызы", "Тимур Ахметов", "Алия Бекова", "Арман Сулейменов"]

random.seed(7)
with SessionLocal() as db:
    for i, (title, author) in enumerate(BOOKS):
        isbn = f"97860{i:08d}"
        if not db.scalar(select(Book).where(Book.isbn == isbn)):
            db.add(Book(title=title, author=author, isbn=isbn, total_copies=random.randint(2, 5), available_copies=0))
    db.flush()
    for b in db.scalars(select(Book)):
        if b.available_copies == 0 and not db.scalar(select(Loan).where(Loan.book_id == b.id)):
            b.available_copies = b.total_copies
    db.commit()

    for n, name in enumerate(READERS):
        email = f"reader{n + 1}@demo.kz"
        if not db.scalar(select(User).where(User.email == email)):
            auth_service.register(db, {"email": email, "full_name": name, "password": "Demo12345"})

    if not db.scalar(select(Loan)):                       # выдачи создаём один раз
        books, members, today = list(db.scalars(select(Book))), list(db.scalars(select(Member))), date.today()
        for _ in range(30):
            m, b = random.choice(members), random.choice(books)
            ago = random.randint(0, 13) if random.random() > 0.25 else random.randint(15, 30)   # часть — просрочена
            taken = today - timedelta(days=ago)
            due = taken + timedelta(days=14)
            if b.available_copies < 1 or any(l.member_id == m.id and l.book_id == b.id for l in db.scalars(select(Loan))):
                continue
            returned = random.random() < 0.4
            fine = 0
            loan = Loan(member_id=m.id, book_id=b.id, borrowed_at=taken, due_date=due)
            if returned:
                back = min(today, taken + timedelta(days=random.randint(3, 20)))
                fine = max(0, (back - due).days) * 50
                loan.status, loan.returned_at, loan.fine = "returned", back, fine
                m.unpaid_fines += fine
            else:
                b.available_copies -= 1
            db.add(loan)
            db.flush()
        db.commit()
print("Демо-данные готовы: читатели reader1..5@demo.kz / Demo12345")
