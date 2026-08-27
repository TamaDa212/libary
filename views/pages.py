"""Главная, «о библиотеке», справка и страницы ошибок."""

from __future__ import annotations

from flask import flash, g, redirect, render_template, request, url_for

from security import require_csrf


def index():
    """Главная: цифры фонда, популярные книги, разделы, «новые» по году.

    Несколько отдельных SELECT, а не один огромный: так проще читать.
    «Популярность» = сколько раз книгу вообще выдавали (включая историю).
    COALESCE(..., 0) подставляет ноль, если отзывов ещё нет (AVG даёт NULL).
    """
    stats = g.db.execute(
        """
        SELECT
          (SELECT COUNT(*) FROM books) AS books,
          (SELECT COUNT(*) FROM categories) AS categories,
          (SELECT COUNT(*) FROM users) AS readers,
          (SELECT COUNT(*) FROM loans WHERE returned_at IS NULL) AS on_hands
        """
    ).fetchone()
    popular = g.db.execute(
        """
        SELECT b.id, b.title, b.author, b.year, b.isbn, c.name AS category,
               c.slug AS category_slug,
               (SELECT COUNT(*) FROM loans l WHERE l.book_id = b.id) AS popularity,
               COALESCE((SELECT ROUND(AVG(rating), 1) FROM reviews r WHERE r.book_id = b.id), 0) AS rating
        FROM books b
        JOIN categories c ON c.id = b.category_id
        ORDER BY popularity DESC, b.title
        LIMIT 8
        """
    ).fetchall()
    categories = g.db.execute(
        """
        SELECT c.slug, c.name, COUNT(b.id) AS book_count
        FROM categories c
        LEFT JOIN books b ON b.category_id = c.id
        GROUP BY c.id
        ORDER BY c.name
        """
    ).fetchall()
    newest = g.db.execute(
        """
        SELECT b.id, b.title, b.author, b.year, c.name AS category
        FROM books b
        JOIN categories c ON c.id = b.category_id
        ORDER BY b.year DESC, b.title
        LIMIT 4
        """
    ).fetchall()
    return render_template(
        "index.html",
        stats=stats,
        popular=popular,
        categories=categories,
        newest=newest,
    )


def about():
    """Статическая страница правил и часов. Данных из базы не нужно."""
    return render_template("about.html")


def help_page():
    """Справка + форма обращения. Имя функции не help: это имя встроенной help().

    Гость заполняет поля сам; у вошедшего подставляем имя и email как значение
    по умолчанию (их всё равно можно поменять в HTML).
    Строка пишется в tickets — «журнал», отдельной админки нет.
    """
    if request.method == "POST":
        require_csrf()
        name = (request.form.get("name") or (g.user["name"] if g.user else "")).strip()
        email = (request.form.get("email") or (g.user["email"] if g.user else "")).strip()
        body = (request.form.get("body") or "").strip()
        if not name or not email or not body:
            flash("Заполните обращение полностью.", "error")
        else:
            g.db.execute(
                """
                INSERT INTO tickets (name, email, body, user_id)
                VALUES (?, ?, ?, ?)
                """,
                (name, email, body, g.user["id"] if g.user else None),
            )
            g.db.commit()
            flash("Обращение принято. Ответим на указанный email.", "ok")
            return redirect(url_for("help_page"))
    return render_template("help.html")


def not_found(_e):
    """Нет маршрута или abort(404): своя страница, не стандартный текст Flask."""
    return render_template("error.html", code=404, message="Страница не найдена."), 404


def bad_request(_e):
    """Сюда же попадает провал CSRF (abort(400))."""
    return render_template(
        "error.html",
        code=400,
        message="Сессия устарела. Обновите страницу и повторите действие.",
    ), 400
