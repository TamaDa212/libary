"""Связать функции из views/ с URL. Имена endpoint как раньше: url_for('catalog').

Если шаблон или редирект сломались — смотрите этот файл: опечатка в endpoint
или забытый add_url_rule.
"""

from __future__ import annotations

from flask import Flask

from views import auth, cabinet, catalog, loans, pages


def register_routes(app: Flask) -> None:
    """Навесить все страницы и POST-действия на приложение."""
    app.add_url_rule("/", view_func=pages.index)
    app.add_url_rule("/about", view_func=pages.about)
    app.add_url_rule("/help", view_func=pages.help_page, methods=["GET", "POST"])

    app.add_url_rule("/catalog", view_func=catalog.catalog)
    app.add_url_rule("/authors/<path:name>", view_func=catalog.author)
    app.add_url_rule("/book/<int:book_id>", view_func=catalog.book_detail)

    app.add_url_rule("/register", view_func=auth.register, methods=["GET", "POST"])
    app.add_url_rule("/login", view_func=auth.login, methods=["GET", "POST"])
    app.add_url_rule("/logout", view_func=auth.logout)

    app.add_url_rule("/cabinet", view_func=cabinet.cabinet)
    app.add_url_rule("/profile", view_func=cabinet.profile, methods=["GET", "POST"])

    app.add_url_rule("/book/<int:book_id>/borrow", view_func=loans.borrow, methods=["POST"])
    app.add_url_rule("/loan/<int:loan_id>/return", view_func=loans.return_book, methods=["POST"])
    app.add_url_rule("/loan/<int:loan_id>/renew", view_func=loans.renew, methods=["POST"])
    app.add_url_rule("/book/<int:book_id>/hold", view_func=loans.place_hold, methods=["POST"])
    app.add_url_rule("/hold/<int:hold_id>/cancel", view_func=loans.cancel_hold, methods=["POST"])
    app.add_url_rule("/book/<int:book_id>/favorite", view_func=loans.toggle_favorite, methods=["POST"])
    app.add_url_rule("/book/<int:book_id>/review", view_func=loans.add_review, methods=["POST"])

    app.register_error_handler(404, pages.not_found)
    app.register_error_handler(400, pages.bad_request)
