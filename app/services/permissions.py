"""Правила авторизации (кто что может).

Роли:
  admin — библиотекарь: полный доступ ко всем ресурсам.
  user  — читатель: видит каталог книг и только СВОИ данные (профиль, выдачи, брони).
"""
from app.exceptions import ForbiddenError
from app.models import User


def is_admin(user: User) -> bool:
    return user.role == "admin"


def own_member_id(user: User) -> int | None:
    return user.member.id if user.member else None


def ensure_self_or_admin(user: User, member_id: int) -> None:
    """Доступ к ресурсу читателя: админу — всегда, пользователю — только к своему."""
    if is_admin(user):
        return
    if own_member_id(user) != member_id:
        raise ForbiddenError("Нет доступа к данным другого читателя")


def scope_member_id(user: User, requested: int | None) -> int | None:
    """Для списков: админ видит всё (или фильтрует), пользователь — только своё."""
    if is_admin(user):
        return requested
    own = own_member_id(user)
    if own is None:
        raise ForbiddenError("К аккаунту не привязан профиль читателя")
    if requested is not None and requested != own:
        raise ForbiddenError("Нет доступа к данным другого читателя")
    return own


def ensure_can_update_member(user: User, member_id: int, changes: dict) -> None:
    ensure_self_or_admin(user, member_id)
    if not is_admin(user) and "email" in changes:
        raise ForbiddenError("Менять email может только администратор")


def ensure_can_override_return_date(user: User, returned_on) -> None:
    """Дата возврата вручную — только админ (иначе пользователь мог бы обойти штраф)."""
    if returned_on is not None and not is_admin(user):
        raise ForbiddenError("Указывать дату возврата может только администратор")
