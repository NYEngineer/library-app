from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError

from app.config import ADMIN_EMAIL, ADMIN_PASSWORD, CORS_ORIGINS
from app.db import SessionLocal

from app.exceptions import (
    BusinessRuleError, ConflictError, ForbiddenError, NotFoundError, UnauthorizedError,
)
from app.routers import auth, books, loans, members, reservations, stats, users

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


def _bootstrap_admin() -> None:
    """Если заданы ADMIN_EMAIL и ADMIN_PASSWORD — создаёт (или повышает) администратора при старте."""
    if not (ADMIN_EMAIL and ADMIN_PASSWORD):
        return
    from pydantic import ValidationError
    from app.schemas.auth import UserRegister
    from app.services import auth_service
    try:
        data = UserRegister(email=ADMIN_EMAIL, full_name="Administrator", password=ADMIN_PASSWORD)
        with SessionLocal() as db:
            auth_service.create_admin(db, data.email, data.password)
    except ValidationError as exc:
        print("ADMIN_EMAIL/ADMIN_PASSWORD не прошли проверку:", exc.errors()[0]["msg"])
    except Exception as exc:  # старт приложения не должен падать из-за этого
        print("Не удалось создать администратора:", exc)


@asynccontextmanager
async def lifespan(_: FastAPI):
    _bootstrap_admin()
    yield


app = FastAPI(title="Library Management API", version="5.0.0", lifespan=lifespan,
              description="Fullstack: FastAPI + PostgreSQL + SQLAlchemy + Alembic + JWT, фронтенд на /app")

if CORS_ORIGINS:
    # Авторизация идёт через заголовок Authorization (не cookies), поэтому credentials не нужны
    app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS,
                       allow_methods=["*"], allow_headers=["*"])

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(books.router)
app.include_router(members.router)
app.include_router(loans.router)
app.include_router(reservations.router)
app.include_router(stats.router)


def _error(status_code: int, error: str, detail: str, headers: dict | None = None) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"error": error, "detail": detail}, headers=headers)


@app.exception_handler(NotFoundError)
async def not_found_handler(_: Request, exc: NotFoundError):
    return _error(404, "not_found", str(exc))


@app.exception_handler(ConflictError)
async def conflict_handler(_: Request, exc: ConflictError):
    return _error(409, "conflict", str(exc))


@app.exception_handler(BusinessRuleError)
async def rule_handler(_: Request, exc: BusinessRuleError):
    return _error(400, "business_rule_violation", str(exc))


@app.exception_handler(UnauthorizedError)
async def unauthorized_handler(_: Request, exc: UnauthorizedError):
    return _error(401, "unauthorized", str(exc), headers={"WWW-Authenticate": "Bearer"})


@app.exception_handler(ForbiddenError)
async def forbidden_handler(_: Request, exc: ForbiddenError):
    return _error(403, "forbidden", str(exc))


@app.exception_handler(IntegrityError)
async def integrity_handler(_: Request, exc: IntegrityError):
    """Страховка: если ограничение БД сработало раньше проверки в коде."""
    return _error(409, "integrity_error", "Операция нарушает ограничения целостности данных")


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def root():
    if FRONTEND_DIR.exists():
        return RedirectResponse("/app/")
    return {"status": "ok", "docs": "/docs"}


# Фронтенд (статические файлы) отдаётся тем же сервером: https://<домен>/app/
if FRONTEND_DIR.exists():
    app.mount("/app", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
