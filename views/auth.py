"""Регистрация, вход и выход. Сессия живёт в cookie, пароль — только хеш."""

from __future__ import annotations

import secrets

from flask import flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from database import next_card_number
from security import require_csrf


def register():
    """Регистрация: GET показывает форму, POST создаёт читателя.

    Уже вошёл — сразу в кабинет, незачем второй билет.
    Пароль не пишем в базу открытым текстом: generate_password_hash
    делает односторонний хеш (из хеша пароль не восстановить).
    Email приводим к нижнему регистру, чтобы Reader@ и reader@ не двоились.
    После INSERT читаем id и кладём user_id в сессию — человек сразу «внутри».
    session.clear() перед этим сбрасывает чужой/старый csrf, затем новый токен.
    """
    if g.user:
        return redirect(url_for("cabinet"))
    if request.method == "POST":
        require_csrf()
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        phone = (request.form.get("phone") or "").strip()
        password = request.form.get("password") or ""
        if not name or not email or not password:
            flash("Заполните обязательные поля.", "error")
        elif len(password) < 8:
            flash("Пароль должен быть не короче 8 символов.", "error")
        elif g.db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
            flash("Этот email уже зарегистрирован.", "error")
        else:
            g.db.execute(
                """
                INSERT INTO users (email, name, phone, password_hash, card_number)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    email,
                    name,
                    phone,
                    generate_password_hash(password),
                    next_card_number(g.db),
                ),
            )
            g.db.commit()
            user = g.db.execute(
                "SELECT id FROM users WHERE email = ?", (email,)
            ).fetchone()
            session.clear()
            session["user_id"] = user["id"]
            session["csrf_token"] = secrets.token_hex(16)
            flash("Читательский билет оформлен. Добро пожаловать.", "ok")
            return redirect(url_for("cabinet"))
    return render_template("auth.html", mode="register")


def login():
    """Вход: сравнить пароль с хешем, записать user_id в сессию.

    check_password_hash сам учитывает соль внутри строки хеша.
    Одинаковое сообщение «неверный email или пароль» — чтобы не подсказывать,
    существует ли аккаунт.
    next — куда вернуть после входа (из login_required). Проверка startswith('/')
    режет открытый редирект на чужой сайт (evil.com).
    """
    if g.user:
        return redirect(url_for("cabinet"))
    if request.method == "POST":
        require_csrf()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        user = g.db.execute(
            "SELECT id, password_hash FROM users WHERE email = ?",
            (email,),
        ).fetchone()
        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Неверный email или пароль.", "error")
        else:
            session.clear()
            session["user_id"] = user["id"]
            session["csrf_token"] = secrets.token_hex(16)
            flash("Сессия открыта. Данные защищены.", "ok")
            nxt = request.args.get("next") or url_for("cabinet")
            if not str(nxt).startswith("/"):
                nxt = url_for("cabinet")
            return redirect(nxt)
    return render_template("auth.html", mode="login")


def logout():
    """Выйти: стереть сессию (user_id и csrf). Cookie станет «пустой»."""
    session.clear()
    flash("Сессия завершена.", "info")
    return redirect(url_for("index"))
