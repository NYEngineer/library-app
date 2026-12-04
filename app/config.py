"""Настройки приложения. Всё чувствительное берётся из переменных окружения (.env)."""
import os

from dotenv import load_dotenv

load_dotenv()  # читает файл .env (не перезаписывает уже заданные переменные окружения)

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError(
        "Не задана переменная окружения DATABASE_URL. "
        "Скопируйте .env.example в .env и укажите строку подключения к PostgreSQL."
    )

# Хостинги (Render, Heroku и др.) отдают URL вида postgres:// или postgresql:// —
# приводим к виду, который понимает SQLAlchemy с драйвером psycopg 3.
for _prefix in ("postgres://", "postgresql://"):
    if DATABASE_URL.startswith(_prefix):
        DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL[len(_prefix):]
        break

SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("Не задана переменная окружения SECRET_KEY (секрет для подписи JWT).")

JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))

# Адреса фронтенда, которым разрешено обращаться к API (через запятую).
# Нужно только если фронтенд размещён на ДРУГОМ домене. Пример: https://my-site.onrender.com
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]

# Необязательно: при старте создаёт/повышает администратора (удобно на хостинге без консоли).
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")
