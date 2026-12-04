"""Создание первого администратора.

Использование:
    python create_admin.py admin@example.com Admin12345
"""
import sys

from pydantic import ValidationError

from app.db import SessionLocal
from app.schemas.auth import UserRegister
from app.services import auth_service


def main() -> None:
    if len(sys.argv) != 3:
        print("Использование: python create_admin.py <email> <пароль>")
        sys.exit(1)
    email, password = sys.argv[1], sys.argv[2]
    try:
        data = UserRegister(email=email, full_name="Administrator", password=password)  # те же правила валидации
    except ValidationError as exc:
        print("Неверные данные:", exc.errors()[0]["msg"])
        sys.exit(1)
    with SessionLocal() as db:
        user = auth_service.create_admin(db, data.email, data.password)
        print(f"Готово: {user.email} теперь администратор (id={user.id})")


if __name__ == "__main__":
    main()
