"""Регистрация и вход."""
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.exceptions import ConflictError, UnauthorizedError
from app.models import Member, User
from app.security import create_access_token, hash_password, verify_password

# Хеш-заглушка: проверяем пароль даже если email не найден, чтобы время ответа
# не выдавало, существует ли такой пользователь.
_DUMMY_HASH = hash_password("dummy-password-1")


def _create_user(db: Session, email: str, password: str, full_name: str,
                 role: str, with_member: bool) -> User:
    email = email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        raise ConflictError("Пользователь с таким email уже зарегистрирован")
    if with_member and db.scalar(select(Member).where(func.lower(Member.email) == email)):
        raise ConflictError("Читатель с таким email уже существует")

    user = User(email=email, hashed_password=hash_password(password), role=role)
    if with_member:
        user.member = Member(name=full_name, email=email)  # профиль читателя создаётся вместе с аккаунтом
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConflictError("Пользователь с таким email уже зарегистрирован")
    db.refresh(user)
    return user


def register(db: Session, data: dict) -> User:
    """Обычная регистрация всегда создаёт роль 'user' — роль из запроса не принимается."""
    return _create_user(db, data["email"], data["password"], data["full_name"],
                        role="user", with_member=True)


def create_admin(db: Session, email: str, password: str) -> User:
    """Создаёт администратора (или повышает существующего пользователя). Вызывается из create_admin.py."""
    email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user:
        user.role = "admin"
        db.commit()
        db.refresh(user)
        return user
    return _create_user(db, email, password, "Administrator", role="admin", with_member=False)


def login(db: Session, email: str, password: str) -> str:
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None:
        verify_password(password, _DUMMY_HASH)
        raise UnauthorizedError("Неверный email или пароль")
    if not verify_password(password, user.hashed_password):
        raise UnauthorizedError("Неверный email или пароль")   # то же сообщение, что и выше
    if not user.is_active:
        raise UnauthorizedError("Аккаунт деактивирован")
    return create_access_token(user.id)
