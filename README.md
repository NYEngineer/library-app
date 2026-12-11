# Library Management (FastAPI + PostgreSQL + SQLAlchemy + Alembic + JWT + frontend)

**Deployed application:** <ВСТАВЬТЕ ССЫЛКУ ПОСЛЕ ДЕПЛОЯ> · Swagger: `<ссылка>/docs` · см. [DEPLOY.md](DEPLOY.md)

Фронтенд (`frontend/`, чистый HTML/CSS/JS) отдаётся тем же сервером на `/app/`.

## 1. База данных (один раз)
```bash
psql -U postgres -h localhost -d postgres
```
```sql
CREATE USER libraryuser WITH PASSWORD 'dev_password';
CREATE DATABASE librarydb OWNER libraryuser;
```

## 2. Окружение
```bash
python -m venv venv && venv\Scripts\activate      # Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                            # Mac/Linux: cp .env.example .env
```
В `.env` задайте `DATABASE_URL` и `SECRET_KEY`
(`python -c "import secrets; print(secrets.token_hex(32))"`). Файл `.env` в Git не попадает.

## 3. Миграции, администратор, запуск
```bash
alembic upgrade head
python create_admin.py admin@example.com Admin12345
python -m uvicorn app.main:app --reload
```
Приложение: http://127.0.0.1:8000/ (открывает фронтенд `/app/`)
Swagger UI: http://127.0.0.1:8000/docs → кнопка **Authorize** (username = email).

## Роли
| | user (читатель) | admin (библиотекарь) |
|---|---|---|
| Каталог книг (GET) | да | да |
| Создать/изменить/удалить книгу | нет | да |
| Свой профиль, выдачи, брони | да | — |
| Чужие данные | нет (403) | да |
| Взять/вернуть/забронировать | только для себя | для любого |
| Указать дату возврата, принять оплату штрафа | нет | да |
| Список читателей, пользователи, роли | нет | да |

## Структура
- `app/models.py` — таблицы (User, Member, Book, Loan, Reservation)
- `app/security.py` — bcrypt и JWT
- `app/dependencies.py` — `get_current_user`, `require_admin`
- `app/services/permissions.py` — правила доступа (роль + владение)
- `app/services/auth_service.py` — регистрация и вход
- `app/routers/`, `app/schemas/`, `app/services/` — как раньше
- `alembic/versions/` — миграции (0001 схема, 0002 пользователи)
- `frontend/` — интерфейс (вход, каталог, выдачи, брони, профиль, админ-панель)
- `render.yaml`, `DEPLOY.md` — деплой; `DEBUGGING.md` — журнал ошибок и использование ИИ

## Что нового в v5
- **Дашборд администратора** — `GET /stats` (только admin): счётчики, выдачи за 14 дней, топ книг, просрочки и штрафы.
- **Интерфейс Library/4D** — Three.js: фон со спроецированным 4D-гиперкубом (тессерактом), 3D-карточки книг с наклоном за курсором, тёмная спортивная тема.
- **Демо-данные** — `python seed_demo.py` (читатели `reader1..5@demo.kz` / `Demo12345`).
- Тест `/stats` (права 401/403 и счётчики).

## Тесты
Ручные через `/docs`; автотесты (SQLite in-memory): `pip install -r requirements-dev.txt && pytest`
