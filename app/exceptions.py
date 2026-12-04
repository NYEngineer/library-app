"""Доменные исключения. Сервисы кидают их, main.py превращает в HTTP-ответы."""


class NotFoundError(Exception):
    """Ресурс не найден -> 404."""


class ConflictError(Exception):
    """Конфликт состояния (дубликат, уже возвращено и т.п.) -> 409."""


class BusinessRuleError(Exception):
    """Нарушено бизнес-правило (лимит, штраф, нет копий) -> 400."""


class UnauthorizedError(Exception):
    """Не аутентифицирован: нет/неверный/просроченный токен, неверный пароль -> 401."""


class ForbiddenError(Exception):
    """Аутентифицирован, но прав недостаточно -> 403."""
