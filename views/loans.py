"""Выдача, возврат, продление, очередь, избранное, отзывы.

Все эти URL принимают только POST (кнопка формы), не GET из адресной строки.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from flask import abort, flash, g, redirect, request, url_for

from config import LOAN_DAYS, MAX_ACTIVE_LOANS, RENEW_DAYS
from database import fetch_book, notify_next_in_queue
from security import login_required, require_csrf


@login_required
def borrow(book_id: int):
    """Оформить выдачу. Только POST: из адресной строки книгу не «взять».

    Проверки по порядку (важно не нарушать правила фонда):
    книга существует; этой книги ещё нет на руках у вас;
    не превышен лимит MAX_ACTIVE_LOANS; есть свободный экземпляр.
    due_at = сегодня + 21 день в формате YYYY-MM-DD.
    Если читатель стоял в очереди — помечаем hold выполненным (fulfilled_at),
    чтобы заявка исчезла из кабинета.
    """
    require_csrf()
    book = fetch_book(g.db, book_id)
    if book is None:
        abort(404)
    already = g.db.execute(
        """
        SELECT id FROM loans
        WHERE user_id = ? AND book_id = ? AND returned_at IS NULL
        """,
        (g.user["id"], book_id),
    ).fetchone()
    if already:
        flash("Эта книга уже у вас на руках.", "info")
        return redirect(url_for("book_detail", book_id=book_id))
    active_count = g.db.execute(
        "SELECT COUNT(*) FROM loans WHERE user_id = ? AND returned_at IS NULL",
        (g.user["id"],),
    ).fetchone()[0]
    if active_count >= MAX_ACTIVE_LOANS:
        flash(f"Лимит выдачи: не больше {MAX_ACTIVE_LOANS} книг одновременно.", "error")
        return redirect(url_for("cabinet"))
    available = book["copies"] - book["taken"]
    if available <= 0:
        flash("Свободных экземпляров нет. Можно встать в очередь.", "error")
        return redirect(url_for("book_detail", book_id=book_id))
    due = (date.today() + timedelta(days=LOAN_DAYS)).isoformat()
    g.db.execute(
        """
        INSERT INTO loans (user_id, book_id, borrowed_at, due_at, renewed)
        VALUES (?, ?, ?, ?, 0)
        """,
        (g.user["id"], book_id, date.today().isoformat(), due),
    )
    g.db.execute(
        """
        UPDATE holds SET fulfilled_at = ?
        WHERE user_id = ? AND book_id = ? AND fulfilled_at IS NULL
        """,
        (date.today().isoformat(), g.user["id"], book_id),
    )
    g.db.commit()
    flash(f"Выдача оформлена. Верните книгу до {due[8:10]}.{due[5:7]}.{due[:4]}.", "ok")
    return redirect(url_for("cabinet"))


@login_required
def return_book(loan_id: int):
    """Вернуть книгу: не удаляем строку, а ставим returned_at.

    История выдач строится именно на этом. WHERE user_id = свой —
    нельзя вернуть чужую выдачу, подставив id в форму.
    После commit вызываем notify_next_in_queue (очередь смотрит кабинет).
    """
    require_csrf()
    loan = g.db.execute(
        """
        SELECT id, book_id FROM loans
        WHERE id = ? AND user_id = ? AND returned_at IS NULL
        """,
        (loan_id, g.user["id"]),
    ).fetchone()
    if loan is None:
        flash("Запись о выдаче не найдена.", "error")
        return redirect(url_for("cabinet"))
    g.db.execute(
        "UPDATE loans SET returned_at = ? WHERE id = ?",
        (date.today().isoformat(), loan_id),
    )
    g.db.commit()
    notify_next_in_queue(g.db, loan["book_id"])
    flash("Книга принята в фонд. Спасибо.", "ok")
    return redirect(url_for("cabinet"))


@login_required
def renew(loan_id: int):
    """Одно продление: due_at сдвигается на RENEW_DAYS, флаг renewed = 1.

    Повторно продлить нельзя. Если на книгу есть активные holds —
    продление запрещено (очередь важнее комфорта текущего читателя).
    Новый срок считаем от текущего due_at, не от «сегодня».
    """
    require_csrf()
    loan = g.db.execute(
        """
        SELECT id, due_at, renewed, book_id FROM loans
        WHERE id = ? AND user_id = ? AND returned_at IS NULL
        """,
        (loan_id, g.user["id"]),
    ).fetchone()
    if loan is None:
        flash("Выдача не найдена.", "error")
        return redirect(url_for("cabinet"))
    if loan["renewed"]:
        flash("Продление уже использовано для этой выдачи.", "error")
        return redirect(url_for("cabinet"))
    waiting = g.db.execute(
        "SELECT COUNT(*) FROM holds WHERE book_id = ? AND fulfilled_at IS NULL",
        (loan["book_id"],),
    ).fetchone()[0]
    if waiting:
        flash("Продление недоступно: на книгу есть очередь.", "error")
        return redirect(url_for("cabinet"))
    new_due = (
        datetime.strptime(loan["due_at"][:10], "%Y-%m-%d").date()
        + timedelta(days=RENEW_DAYS)
    ).isoformat()
    g.db.execute(
        "UPDATE loans SET due_at = ?, renewed = 1 WHERE id = ?",
        (new_due, loan_id),
    )
    g.db.commit()
    flash("Срок продлён на 14 дней.", "ok")
    return redirect(url_for("cabinet"))


@login_required
def place_hold(book_id: int):
    """Встать в очередь, только если свободных экземпляров нет.

    Дубль заявки не создаём. Когда книга снова свободна, читатель
    сам нажимает «выдачу» — автоматической рассылки писем в этом учебном
    проекте нет.
    """
    require_csrf()
    book = fetch_book(g.db, book_id)
    if book is None:
        abort(404)
    if book["copies"] - book["taken"] > 0:
        flash("Книга сейчас свободна — оформите выдачу.", "info")
        return redirect(url_for("book_detail", book_id=book_id))
    exists = g.db.execute(
        """
        SELECT 1 FROM holds
        WHERE user_id = ? AND book_id = ? AND fulfilled_at IS NULL
        """,
        (g.user["id"], book_id),
    ).fetchone()
    if exists:
        flash("Вы уже в очереди.", "info")
        return redirect(url_for("book_detail", book_id=book_id))
    g.db.execute(
        "INSERT INTO holds (user_id, book_id) VALUES (?, ?)",
        (g.user["id"], book_id),
    )
    g.db.commit()
    flash("Вы в очереди. Сообщим, когда экземпляр освободится.", "ok")
    return redirect(url_for("book_detail", book_id=book_id))


@login_required
def cancel_hold(hold_id: int):
    """Снять свою незакрытую заявку из очереди. Чужие id форма не удалит."""
    require_csrf()
    g.db.execute(
        """
        DELETE FROM holds
        WHERE id = ? AND user_id = ? AND fulfilled_at IS NULL
        """,
        (hold_id, g.user["id"]),
    )
    g.db.commit()
    flash("Заявка из очереди снята.", "info")
    return redirect(url_for("cabinet"))


@login_required
def toggle_favorite(book_id: int):
    """Переключатель избранного: строка есть — удалить, нет — вставить.

    referrer — страница, с которой нажали кнопку (каталог или карточка).
    Если браузер его не прислал, возвращаемся на карточку книги.
    """
    require_csrf()
    exists = g.db.execute(
        "SELECT 1 FROM favorites WHERE user_id = ? AND book_id = ?",
        (g.user["id"], book_id),
    ).fetchone()
    if exists:
        g.db.execute(
            "DELETE FROM favorites WHERE user_id = ? AND book_id = ?",
            (g.user["id"], book_id),
        )
        flash("Убрано из избранного.", "info")
    else:
        g.db.execute(
            "INSERT INTO favorites (user_id, book_id) VALUES (?, ?)",
            (g.user["id"], book_id),
        )
        flash("Сохранено в избранное.", "ok")
    g.db.commit()
    return redirect(request.referrer or url_for("book_detail", book_id=book_id))


@login_required
def add_review(book_id: int):
    """Оценка 1–5 и текст. Один отзыв на пару (читатель, книга).

    Писать можно только если была хотя бы одна выдача (даже возвращённая):
    так отзыв привязан к реальному опыту, а не к случайному посетителю.
    ON CONFLICT DO UPDATE — повторная отправка обновляет старый отзыв,
    потому что PRIMARY KEY (user_id, book_id).
    """
    require_csrf()
    rating = int(request.form.get("rating") or 0)
    body = (request.form.get("body") or "").strip()
    if rating < 1 or rating > 5 or len(body) < 8:
        flash("Оценка 1–5 и отзыв не короче 8 символов.", "error")
        return redirect(url_for("book_detail", book_id=book_id))
    borrowed = g.db.execute(
        "SELECT 1 FROM loans WHERE user_id = ? AND book_id = ?",
        (g.user["id"], book_id),
    ).fetchone()
    if not borrowed:
        flash("Отзыв доступен после хотя бы одной выдачи этой книги.", "error")
        return redirect(url_for("book_detail", book_id=book_id))
    g.db.execute(
        """
        INSERT INTO reviews (user_id, book_id, rating, body)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(user_id, book_id) DO UPDATE SET
          rating = excluded.rating, body = excluded.body, created_at = CURRENT_TIMESTAMP
        """,
        (g.user["id"], book_id, rating, body),
    )
    g.db.commit()
    flash("Отзыв сохранён.", "ok")
    return redirect(url_for("book_detail", book_id=book_id))
