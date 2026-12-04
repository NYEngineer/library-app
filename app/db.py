"""Подключение к БД: engine, фабрика сессий, базовый класс моделей и зависимость get_db."""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import DATABASE_URL

if DATABASE_URL.startswith("sqlite"):
    # SQLite используется только в автотестах (in-memory)
    engine = create_engine(
        DATABASE_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
else:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine, autoflush=True, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    """Одна сессия на один HTTP-запрос; закрывается после ответа."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
