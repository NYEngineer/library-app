"""Автотесты на SQLite in-memory (PostgreSQL для них не нужен).
Запуск: pip install -r requirements-dev.txt && pytest
"""
import os

os.environ["DATABASE_URL"] = "sqlite://"                       # должно быть до импорта app
os.environ["SECRET_KEY"] = "test-secret-key-only-for-tests-0123456789abcdef"

import jwt  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402

import app.models  # noqa: E402,F401
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.security import create_access_token  # noqa: E402
from app.services import auth_service  # noqa: E402

c = TestClient(app)
PW = "Passw0rd123"


def setup_function():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


# ---------- помощники ----------
def _register(email="user@lib.kz", name="Test User", password=PW):
    return c.post("/auth/register", json={"email": email, "full_name": name, "password": password})


def _login(email, password=PW):
    return c.post("/auth/login", data={"username": email, "password": password})


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


def _user(email="user@lib.kz"):
    _register(email)
    return _bearer(_login(email).json()["access_token"])


def _admin():
    with SessionLocal() as db:
        auth_service.create_admin(db, "admin@lib.kz", PW)
    return _bearer(_login("admin@lib.kz").json()["access_token"])


def _member_id(headers):
    return c.get("/auth/me", headers=headers).json()["member_id"]


def _book(admin, copies=1, isbn="1234567890"):
    return c.post("/books", json={"title": "Clean Code", "author": "Martin", "isbn": isbn,
                                  "total_copies": copies}, headers=admin).json()


# ---------- регистрация ----------
def test_register_success_and_password_is_hashed():
    r = _register()
    assert r.status_code == 201
    body = r.json()
    assert body["role"] == "user" and body["member_id"] is not None
    assert "password" not in body and "hashed_password" not in body
    with SessionLocal() as db:
        stored = db.scalar(select(User).where(User.email == "user@lib.kz"))
        assert stored.hashed_password != PW and stored.hashed_password.startswith("$2")


def test_register_cannot_choose_role():
    r = c.post("/auth/register", json={"email": "x@lib.kz", "full_name": "Hacker", "password": PW, "role": "admin"})
    assert r.status_code == 201 and r.json()["role"] == "user"


def test_register_duplicate_and_validation():
    assert _register().status_code == 201
    assert _register().status_code == 409
    assert _register("USER@lib.kz").status_code == 409                 # регистр не важен
    assert _register("bad-email").status_code == 422
    assert _register("a@lib.kz", password="short1").status_code == 422
    assert _register("b@lib.kz", password="onlyletters").status_code == 422


# ---------- вход ----------
def test_login_success_and_invalid_credentials():
    _register()
    ok = _login("user@lib.kz")
    assert ok.status_code == 200 and ok.json()["token_type"] == "bearer" and ok.json()["access_token"]
    wrong = _login("user@lib.kz", "WrongPass123")
    unknown = _login("nobody@lib.kz")
    assert wrong.status_code == 401 and unknown.status_code == 401
    assert wrong.json()["detail"] == unknown.json()["detail"]         # не раскрываем, что именно неверно


# ---------- защищённые эндпоинты ----------
def test_protected_endpoints_require_valid_token():
    assert c.get("/books").status_code == 401                          # без токена
    assert c.get("/books", headers=_bearer("garbage")).status_code == 401
    h = _user()
    assert c.get("/books", headers=h).status_code == 200
    assert c.get("/auth/me", headers=h).json()["email"] == "user@lib.kz"
    tampered = h["Authorization"] + "x"
    assert c.get("/books", headers={"Authorization": tampered}).status_code == 401
    forged = jwt.encode({"sub": "1"}, "other-secret", algorithm="HS256")
    assert c.get("/books", headers=_bearer(forged)).status_code == 401


def test_expired_token_rejected():
    _register()
    expired = create_access_token(1, expires_minutes=-1)
    r = c.get("/books", headers=_bearer(expired))
    assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer"


# ---------- роли ----------
def test_role_restrictions():
    admin, user = _admin(), _user()
    new_book = {"title": "T", "author": "A", "isbn": "1234567890", "total_copies": 1}
    assert c.post("/books", json=new_book, headers=user).status_code == 403
    assert c.post("/books", json=new_book, headers=admin).status_code == 201
    assert c.patch("/books/1", json={"total_copies": 3}, headers=user).status_code == 403
    assert c.delete("/books/1", headers=user).status_code == 403
    assert c.get("/members", headers=user).status_code == 403
    assert c.get("/members", headers=admin).status_code == 200
    assert c.get("/users", headers=user).status_code == 403
    assert c.get("/users", headers=admin).status_code == 200


def test_admin_manages_users_and_deactivation():
    admin, user = _admin(), _user()
    uid = c.get("/auth/me", headers=user).json()["id"]
    assert c.patch(f"/users/{uid}", json={"role": "admin"}, headers=admin).json()["role"] == "admin"
    assert c.get("/users", headers=user).status_code == 200            # роль берётся из БД, токен тот же
    c.patch(f"/users/{uid}", json={"role": "user", "is_active": False}, headers=admin)
    assert c.get("/books", headers=user).status_code == 401            # деактивирован
    assert _login("user@lib.kz").status_code == 401
    admin_id = c.get("/auth/me", headers=admin).json()["id"]
    assert c.patch(f"/users/{admin_id}", json={"role": "user"}, headers=admin).status_code == 400  # себя нельзя


# ---------- владение ресурсами ----------
def test_ownership_of_members_loans_and_reservations():
    admin = _admin()
    a, b = _user("a@lib.kz"), _user("b@lib.kz")
    ma, mb = _member_id(a), _member_id(b)
    book = _book(admin, copies=2)

    assert c.post("/loans", json={"member_id": mb, "book_id": book["id"]}, headers=a).status_code == 403  # за другого нельзя
    loan = c.post("/loans", json={"member_id": ma, "book_id": book["id"]}, headers=a)
    assert loan.status_code == 201
    lid = loan.json()["id"]

    assert c.get(f"/loans/{lid}", headers=b).status_code == 403
    assert c.get(f"/loans/{lid}", headers=a).status_code == 200
    assert c.get(f"/loans/{lid}", headers=admin).status_code == 200
    assert [l["id"] for l in c.get("/loans", headers=a).json()] == [lid]       # только свои
    assert c.get("/loans", headers=b).json() == []
    assert len(c.get("/loans", headers=admin).json()) == 1
    assert c.get(f"/loans?member_id={ma}", headers=b).status_code == 403

    assert c.get(f"/members/{ma}", headers=b).status_code == 403
    assert c.get(f"/members/{ma}", headers=a).status_code == 200
    assert c.get(f"/members/{ma}/loans", headers=b).status_code == 403
    assert c.patch(f"/members/{ma}", json={"name": "Hacked"}, headers=b).status_code == 403
    assert c.patch(f"/members/{ma}", json={"name": "New Name"}, headers=a).status_code == 200
    assert c.patch(f"/members/{ma}", json={"email": "x@y.kz"}, headers=a).status_code == 403
    assert c.delete(f"/members/{ma}", headers=a).status_code == 403

    assert c.post(f"/loans/{lid}/return", headers=b).status_code == 403
    assert c.post(f"/loans/{lid}/return", params={"returned_on": "2099-01-01"}, headers=a).status_code == 403
    assert c.post(f"/loans/{lid}/return", params={"returned_on": "2099-01-01"}, headers=admin).json()["fine"] > 0
    assert c.post(f"/members/{ma}/fines/payments", json={"amount": 10}, headers=a).status_code == 403


# ---------- бизнес-логика продолжает работать ----------
def test_reservation_queue_with_auth():
    admin = _admin()
    a, b = _user("a@lib.kz"), _user("b@lib.kz")
    ma, mb = _member_id(a), _member_id(b)
    book = _book(admin)
    loan = c.post("/loans", json={"member_id": ma, "book_id": book["id"]}, headers=a).json()
    res = c.post("/reservations", json={"member_id": mb, "book_id": book["id"]}, headers=b)
    assert res.status_code == 201
    assert c.get(f"/reservations/{res.json()['id']}", headers=a).status_code == 403
    assert c.delete(f"/reservations/{res.json()['id']}", headers=a).status_code == 403
    c.post(f"/loans/{loan['id']}/return", headers=a)
    assert c.get(f"/reservations/{res.json()['id']}", headers=b).json()["status"] == "ready"
    assert c.post("/loans", json={"member_id": mb, "book_id": book["id"]}, headers=b).status_code == 201
    assert c.get(f"/reservations/{res.json()['id']}", headers=b).json()["status"] == "fulfilled"


def test_integrity_rules_still_apply():
    admin = _admin()
    u = _user()
    m = _member_id(u)
    book = _book(admin)
    c.post("/loans", json={"member_id": m, "book_id": book["id"]}, headers=u)
    assert c.delete(f"/books/{book['id']}", headers=admin).status_code == 409
    assert c.delete(f"/members/{m}", headers=admin).status_code == 409        # привязан к аккаунту / есть выдачи
    assert c.get("/books/999", headers=admin).status_code == 404


# ---------- статистика (дашборд администратора) ----------
def test_stats_admin_only_and_counts():
    admin = _admin()
    user = _user()
    assert c.get("/stats", headers=user).status_code == 403          # читателю нельзя
    assert c.get("/stats").status_code == 401                        # без токена нельзя

    book = _book(admin, copies=2)
    c.post("/loans", json={"member_id": _member_id(user), "book_id": book["id"]}, headers=user)

    s = c.get("/stats", headers=admin).json()
    assert s["books"] == 1 and s["copies_total"] == 2 and s["copies_available"] == 1
    assert s["active_loans"] == 1 and s["overdue"] == 0
    assert len(s["loans_by_day"]) == 14 and s["loans_by_day"][-1]["count"] == 1
    assert s["top_books"][0] == {"title": "Clean Code", "loans": 1}
