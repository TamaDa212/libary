"""Хуки Flask: открыть/закрыть базу и узнать, кто сейчас в сессии."""

from __future__ import annotations

import secrets

from flask import Flask, g, session

from database import due_alerts, get_db


def register_hooks(app: Flask) -> None:
    """Повесить before_request / teardown_request на приложение."""

    @app.before_request
    def open_db() -> None:
        """Выполняется ПЕРЕД каждой страницей.

        1) CSRF-токен: случайная строка в cookie-сессии. Формы шлют её скрытым
           полем; так чужой сайт не сможет «кликнуть» выдачу от вашего имени.
        2) Открываем SQLite и кладём соединение в g.db — это «карман» на время
           одного запроса, его видят все функции в views/.
        3) Если в сессии есть user_id, читаем пользователя. Нет строки в users
           (удалили аккаунт) — g.user останется None.
        4) Для вошедшего считаем предупреждения о сроке возврата.
        """
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(16)
        g.db = get_db()
        g.user = None
        g.alerts = []
        user_id = session.get("user_id")
        if user_id:
            g.user = g.db.execute(
                """
                SELECT id, email, name, phone, card_number, created_at
                FROM users WHERE id = ?
                """,
                (user_id,),
            ).fetchone()
            if g.user:
                g.alerts = due_alerts(g.db, g.user["id"])

    @app.teardown_request
    def close_db(_exc: BaseException | None) -> None:
        """После ответа (даже если была ошибка) закрыть файл базы.

        Иначе при многих посетителях накопятся открытые соединения.
        g.pop забирает db и стирает ключ, чтобы случайно не закрыть дважды.
        _exc Flask передаёт, если запрос упал; нам он не нужен.
        """
        db = g.pop("db", None)
        if db is not None:
            db.close()
