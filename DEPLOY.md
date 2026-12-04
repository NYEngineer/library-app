# Deployment (Render)

Live application: **<ВСТАВЬТЕ ССЫЛКУ ПОСЛЕ ДЕПЛОЯ, например https://library-app.onrender.com>**
API docs (Swagger): `<ссылка>/docs`

## Вариант 1: Blueprint (быстрее всего)
1. Загрузите проект на GitHub (корень репозитория = папка с `app/`, `alembic/`, `frontend/`, `render.yaml`).
2. Render → **New → Blueprint** → выберите репозиторий.
3. Render спросит значения `ADMIN_EMAIL` и `ADMIN_PASSWORD` (буквы+цифры, от 8 символов) — введите.
4. Дождитесь статуса *Live* и откройте ссылку сервиса.

## Вариант 2: вручную
1. **New → PostgreSQL** (Free) → после создания скопируйте *Internal Database URL*.
2. **New → Web Service** → репозиторий.
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. Environment Variables:
   - `DATABASE_URL` — URL из шага 1 (префикс `postgresql://` приводится к нужному виду автоматически)
   - `SECRET_KEY` — `python -c "import secrets; print(secrets.token_hex(32))"`
   - `ADMIN_EMAIL`, `ADMIN_PASSWORD` — первый администратор создаётся при старте
   - `PYTHON_VERSION` — `3.12.8`

## Отдельный хостинг фронтенда (необязательно)
Папка `frontend/` — статический сайт. Разместите её (Render Static Site / Netlify / GitHub Pages),
в `frontend/config.js` укажите `API_URL: "https://<адрес API>"`,
а в переменных бэкенда задайте `CORS_ORIGINS=https://<адрес фронтенда>`.

## Что нужно знать про бесплатный план Render
- Бесплатный веб-сервис «засыпает» при простое: первый запрос после паузы идёт долго (до ~минуты). Откройте сайт заранее перед показом.
- Бесплатная база PostgreSQL удаляется через 30 дней после создания — создайте её незадолго до защиты.
- Миграции применяются автоматически при каждом старте (`alembic upgrade head`).
