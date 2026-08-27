"""Страницы каталога: список, автор, карточка книги.

Сюда ставьте точку останова, если баг в поиске, фильтрах или карточке.
"""

from __future__ import annotations

from flask import abort, flash, g, redirect, render_template, request, url_for

from config import PAGE_SIZE
from database import fetch_book


def catalog():
    """Поиск и список книг с фильтрами и постраничным выводом.

    Параметры приходят в query string: /catalog?q=Толстой&category=classic.
    SQL собираем кусками: базовое «WHERE 1=1», затем AND-условия.
    Знаки ? и список params защищают от SQL-инъекции: пользовательский
    текст никогда не склеивается в запрос как код, только как данные.
    LIKE '%текст%' — подстрока в названии, авторе, описании, ISBN.

    Пагинация: LIMIT N OFFSET (страница-1)*N. Сначала считаем COUNT(*),
    чтобы знать число страниц. page ограничиваем диапазоном 1…pages.
    «Свободно» = copies минус незакрытые выдачи (returned_at IS NULL).
    """
    q = (request.args.get("q") or "").strip()
    category = (request.args.get("category") or "").strip()
    available_only = request.args.get("available") == "1"
    sort = request.args.get("sort") or "title"
    page = max(int(request.args.get("page") or 1), 1)
    order = {
        "title": "b.title COLLATE NOCASE",
        "author": "b.author COLLATE NOCASE, b.title",
        "year": "b.year DESC, b.title",
        "rating": "rating DESC, b.title",
    }.get(sort, "b.title COLLATE NOCASE")

    where = ["1 = 1"]
    params: list = []
    if q:
        where.append(
            "(b.title LIKE ? OR b.author LIKE ? OR b.description LIKE ? OR IFNULL(b.isbn,'') LIKE ?)"
        )
        like = f"%{q}%"
        params.extend([like, like, like, like])
    if category:
        where.append("c.slug = ?")
        params.append(category)
    if available_only:
        where.append(
            """
            (b.copies - (SELECT COUNT(*) FROM loans l
                         WHERE l.book_id = b.id AND l.returned_at IS NULL)) > 0
            """
        )
    where_sql = " AND ".join(where)
    count = g.db.execute(
        f"""
        SELECT COUNT(*) FROM books b
        JOIN categories c ON c.id = b.category_id
        WHERE {where_sql}
        """,
        params,
    ).fetchone()[0]
    pages = max((count + PAGE_SIZE - 1) // PAGE_SIZE, 1)
    page = min(page, pages)
    books = g.db.execute(
        f"""
        SELECT b.id, b.title, b.author, b.year, b.description, b.copies, b.isbn,
               c.name AS category, c.slug AS category_slug,
               (SELECT COUNT(*) FROM loans l
                WHERE l.book_id = b.id AND l.returned_at IS NULL) AS taken,
               COALESCE((SELECT ROUND(AVG(rating), 1) FROM reviews r WHERE r.book_id = b.id), 0) AS rating,
               (SELECT COUNT(*) FROM reviews r WHERE r.book_id = b.id) AS review_count
        FROM books b
        JOIN categories c ON c.id = b.category_id
        WHERE {where_sql}
        ORDER BY {order}
        LIMIT ? OFFSET ?
        """,
        [*params, PAGE_SIZE, (page - 1) * PAGE_SIZE],
    ).fetchall()
    categories = g.db.execute(
        "SELECT slug, name FROM categories ORDER BY name"
    ).fetchall()
    return render_template(
        "catalog.html",
        books=books,
        categories=categories,
        q=q,
        category=category,
        available_only=available_only,
        sort=sort,
        page=page,
        pages=pages,
        count=count,
    )


def author(name: str):
    """Все издания одного автора. <path:name> берёт и пробелы, и слэши.

    Сравнение точное: имя должно совпасть с полем books.author как в базе.
    Пустой список → сообщение и возврат в каталог, а не пустая страница.
    """
    books = g.db.execute(
        """
        SELECT b.id, b.title, b.year, c.name AS category
        FROM books b
        JOIN categories c ON c.id = b.category_id
        WHERE b.author = ?
        ORDER BY b.year, b.title
        """,
        (name,),
    ).fetchall()
    if not books:
        flash("Автор не найден в фонде.", "error")
        return redirect(url_for("catalog"))
    return render_template("author.html", name=name, books=books)


def book_detail(book_id: int):
    """Карточка издания: описание, кнопки, отзывы, похожие книги.

    int:book_id — Flask сам отвергнет URL вроде /book/abc.
    Нет строки → abort(404). Дальше для гостя достаточно общих данных;
    для вошедшего дополнительно: в избранном ли книга, есть ли активная
    выдача, его отзыв, место в очереди (сколько заявок с id не больше его —
    грубая «позиция», потому что id растёт по мере вставания в очередь).
    available = всего экземпляров минус сколько сейчас на руках.
    """
    book = fetch_book(g.db, book_id)
    if book is None:
        abort(404)
    is_favorite = False
    active_loan = None
    user_review = None
    in_queue = False
    queue_pos = None
    if g.user:
        is_favorite = bool(
            g.db.execute(
                "SELECT 1 FROM favorites WHERE user_id = ? AND book_id = ?",
                (g.user["id"], book_id),
            ).fetchone()
        )
        active_loan = g.db.execute(
            """
            SELECT id, due_at, renewed FROM loans
            WHERE user_id = ? AND book_id = ? AND returned_at IS NULL
            """,
            (g.user["id"], book_id),
        ).fetchone()
        user_review = g.db.execute(
            "SELECT rating, body FROM reviews WHERE user_id = ? AND book_id = ?",
            (g.user["id"], book_id),
        ).fetchone()
        hold = g.db.execute(
            """
            SELECT id FROM holds
            WHERE user_id = ? AND book_id = ? AND fulfilled_at IS NULL
            """,
            (g.user["id"], book_id),
        ).fetchone()
        in_queue = bool(hold)
        if in_queue:
            queue_pos = g.db.execute(
                """
                SELECT COUNT(*) FROM holds
                WHERE book_id = ? AND fulfilled_at IS NULL AND id <= ?
                """,
                (book_id, hold["id"]),
            ).fetchone()[0]
    reviews = g.db.execute(
        """
        SELECT r.rating, r.body, r.created_at, u.name
        FROM reviews r JOIN users u ON u.id = r.user_id
        WHERE r.book_id = ?
        ORDER BY r.created_at DESC
        """,
        (book_id,),
    ).fetchall()
    related = g.db.execute(
        """
        SELECT b.id, b.title, b.author, c.name AS category
        FROM books b
        JOIN categories c ON c.id = b.category_id
        WHERE b.category_id = ? AND b.id != ?
        ORDER BY b.title
        LIMIT 4
        """,
        (book["category_id"], book_id),
    ).fetchall()
    queue_len = g.db.execute(
        "SELECT COUNT(*) FROM holds WHERE book_id = ? AND fulfilled_at IS NULL",
        (book_id,),
    ).fetchone()[0]
    available = book["copies"] - book["taken"]
    return render_template(
        "book.html",
        book=book,
        available=available,
        is_favorite=is_favorite,
        active_loan=active_loan,
        reviews=reviews,
        user_review=user_review,
        related=related,
        in_queue=in_queue,
        queue_pos=queue_pos,
        queue_len=queue_len,
    )
