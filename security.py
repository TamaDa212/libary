"""Вход на страницы и защита POST-форм.

login_required и require_csrf вызываются из маршрутов в views/.
Они читают g и session текущего запроса Flask — импортировать их
можно из любого модуля, главное вызывать уже внутри обработчика.
"""

from __future__ import annotations

from functools import wraps

from flask import abort, flash, g, redirect, request, session, url_for


def login_required(view):
    """Декоратор: «эта страница только для вошедших».

    Пишем @login_required над функцией маршрута. Flask сначала вызовет
    wrapped: нет g.user — редирект на /login?next=/текущий-путь,
    чтобы после входа вернуть человека туда, куда он шёл.
    wraps копирует имя исходной функции — иначе Flask путает отладку.
    """

    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Войдите в кабинет, чтобы продолжить.", "info")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def require_csrf() -> None:
    """Проверить скрытое поле формы с токеном из сессии.

    Вызываем в начале POST-обработчиков. Несовпадение → HTTP 400
    (см. errors.bad_request): типичный случай — устаревшая вкладка.
    """
    token = request.form.get("csrf_token", "")
    if not token or token != session.get("csrf_token"):
        abort(400)
