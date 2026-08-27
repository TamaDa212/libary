"""Кабинет читателя и профиль (имя, телефон, пароль)."""

from __future__ import annotations

from flask import flash, g, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from security import login_required, require_csrf


@login_required
def cabinet():
    """Личный кабинет: на руках, очередь, избранное, история.

    Все выдачи одним запросом, потом Python делит список:
    returned_at пустой — книга ещё у читателя; иначе — архив.
    ORDER BY returned_at IS NOT NULL — в SQLite это 0/1, активные сверху.
    """
    loans = g.db.execute(
        """
        SELECT l.id, l.due_at, l.borrowed_at, l.returned_at, l.renewed,
               b.id AS book_id, b.title, b.author, c.name AS category
        FROM loans l
        JOIN books b ON b.id = l.book_id
        JOIN categories c ON c.id = b.category_id
        WHERE l.user_id = ?
        ORDER BY l.returned_at IS NOT NULL, l.due_at
        """,
        (g.user["id"],),
    ).fetchall()
    favorites = g.db.execute(
        """
        SELECT b.id, b.title, b.author, c.name AS category
        FROM favorites f
        JOIN books b ON b.id = f.book_id
        JOIN categories c ON c.id = b.category_id
        WHERE f.user_id = ?
        ORDER BY f.created_at DESC
        """,
        (g.user["id"],),
    ).fetchall()
    holds = g.db.execute(
        """
        SELECT h.id, h.created_at, b.id AS book_id, b.title, b.author
        FROM holds h
        JOIN books b ON b.id = h.book_id
        WHERE h.user_id = ? AND h.fulfilled_at IS NULL
        ORDER BY h.created_at
        """,
        (g.user["id"],),
    ).fetchall()
    active = [row for row in loans if row["returned_at"] is None]
    history = [row for row in loans if row["returned_at"] is not None]
    return render_template(
        "cabinet.html",
        active=active,
        history=history,
        favorites=favorites,
        holds=holds,
    )


@login_required
def profile():
    """Две формы на одной странице: профиль и смена пароля.

    Скрытое поле action говорит, какую ветку выполнить.
    Email здесь не меняем — это логин. Пароль меняем только если
    текущий введён верно, иначе любой мог бы задать новый с чужой сессии
    (плюс CSRF уже проверен).
    """
    if request.method == "POST":
        require_csrf()
        action = request.form.get("action")
        if action == "profile":
            name = (request.form.get("name") or "").strip()
            phone = (request.form.get("phone") or "").strip()
            if not name:
                flash("Имя не может быть пустым.", "error")
            else:
                g.db.execute(
                    "UPDATE users SET name = ?, phone = ? WHERE id = ?",
                    (name, phone, g.user["id"]),
                )
                g.db.commit()
                flash("Профиль обновлён.", "ok")
                return redirect(url_for("profile"))
        elif action == "password":
            current = request.form.get("current") or ""
            new = request.form.get("new") or ""
            row = g.db.execute(
                "SELECT password_hash FROM users WHERE id = ?",
                (g.user["id"],),
            ).fetchone()
            if not check_password_hash(row["password_hash"], current):
                flash("Текущий пароль указан неверно.", "error")
            elif len(new) < 8:
                flash("Новый пароль должен быть не короче 8 символов.", "error")
            else:
                g.db.execute(
                    "UPDATE users SET password_hash = ? WHERE id = ?",
                    (generate_password_hash(new), g.user["id"]),
                )
                g.db.commit()
                flash("Пароль изменён.", "ok")
                return redirect(url_for("profile"))
    return render_template("profile.html")
