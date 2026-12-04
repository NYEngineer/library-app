"""Переиспользуемые зависимости FastAPI для аутентификации и авторизации."""
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.db import get_db
from app.exceptions import ForbiddenError, UnauthorizedError
from app.models import User
from app.security import decode_access_token

# tokenUrl нужен Swagger'у: кнопка Authorize отправит логин на этот адрес
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    """Достаёт токен из заголовка Authorization: Bearer ..., проверяет его и возвращает пользователя."""
    payload = decode_access_token(token)
    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError):
        raise UnauthorizedError("Недействительный токен")
    user = db.get(User, user_id)
    if user is None:
        raise UnauthorizedError("Пользователь не найден")
    if not user.is_active:
        raise UnauthorizedError("Аккаунт деактивирован")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise ForbiddenError("Требуются права администратора")
    return user
