from sqlalchemy import select
from sqlalchemy.orm import Session

from app.exceptions import BusinessRuleError, NotFoundError
from app.models import User


def list_users(db: Session) -> list[User]:
    return list(db.scalars(select(User).order_by(User.id)))


def update_user(db: Session, actor: User, user_id: int, changes: dict) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError(f"Пользователь с id={user_id} не найден")
    if user.id == actor.id:
        # защита от случайной блокировки: администратор не может понизить/отключить сам себя
        raise BusinessRuleError("Нельзя менять собственную роль или статус")
    for field, value in changes.items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return user
