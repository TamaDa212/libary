"""Работа с SQLite: соединение, карточка книги, создание таблиц.

Таблицы (упрощённо):
users — читатели; categories — разделы; books — издания;
loans — выдачи (книга на руках, пока returned_at пустой);
favorites — избранное; reviews — отзывы; holds — очередь;
tickets — обращения в справку.
"""

from __future__ import annotations

import sqlite3
from datetime import date, datetime

from werkzeug.security import generate_password_hash

from config import BASE_DIR, DB_PATH
from seed_data import CATEGORIES, SEED_BOOKS


def get_db() -> sqlite3.Connection:
    """Открыть файл SQLite и настроить удобный режим строк.

    row_factory = Row: результат как dict — row['title'], а не row[3].
    PRAGMA foreign_keys: SQLite по умолчанию не проверяет REFERENCES;
    без этого можно вставить выдачу на несуществующую книгу.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def fetch_book(db: sqlite3.Connection, book_id: int) -> sqlite3.Row | None:
    """Одна книга плюс имя раздела, сколько на руках, средний рейтинг.

    b.* — все колонки books. Подзапросы (taken, rating) считаются для этой
    строки. fetchone() вернёт None, если id нет — вызывающий сам решает 404.
    """
    return db.execute(
        """
        SELECT b.*, c.name AS category, c.slug AS category_slug,
               (SELECT COUNT(*) FROM loans l
                WHERE l.book_id = b.id AND l.returned_at IS NULL) AS taken,
               COALESCE((SELECT ROUND(AVG(rating), 1) FROM reviews r WHERE r.book_id = b.id), 0) AS rating,
               (SELECT COUNT(*) FROM reviews r WHERE r.book_id = b.id) AS review_count
        FROM books b
        JOIN categories c ON c.id = b.category_id
        WHERE b.id = ?
        """,
        (book_id,),
    ).fetchone()


def due_alerts(db: sqlite3.Connection, user_id: int) -> list[dict]:
    """Список баннеров над шапкой: просрочка или срок ≤ 3 дней.

    Считается на каждый запрос вошедшего (см. hooks.open_db). kind задаёт цвет в CSS.
    """
    rows = db.execute(
        """
        SELECT l.due_at, b.title
        FROM loans l JOIN books b ON b.id = l.book_id
        WHERE l.user_id = ? AND l.returned_at IS NULL
        """,
        (user_id,),
    ).fetchall()
    today = date.today()
    alerts = []
    for row in rows:
        due = datetime.strptime(row["due_at"][:10], "%Y-%m-%d").date()
        left = (due - today).days
        if left < 0:
            alerts.append({"kind": "overdue", "text": f"Просрочено: «{row['title']}»"})
        elif left <= 3:
            alerts.append(
                {"kind": "soon", "text": f"Срок «{row['title']}» истекает {due.strftime('%d.%m.%Y')}"}
            )
    return alerts


def notify_next_in_queue(db: sqlite3.Connection, book_id: int) -> None:
    """Заглушка «уведомить следующего».

    В полной системе здесь было бы письмо. Сейчас очередь видна в кабинете,
    а выдача — ручная. commit оставлен, чтобы точка расширения была явной.
    """
    db.commit()


def next_card_number(db: sqlite3.Connection) -> str:
    """Номер билета вида LB-000007: следующий id пользователя с нулями слева.

    MAX(id)+1 совпадает с будущим AUTOINCREMENT, пока нет дыр в id.
    Для учёбы этого достаточно.
    """
    n = db.execute("SELECT IFNULL(MAX(id), 0) + 1 FROM users").fetchone()[0]
    return f"LB-{n:06d}"


def table_columns(db: sqlite3.Connection, table: str) -> set[str]:
    """Имена колонок таблицы. PRAGMA table_info — встроенный «паспорт» SQLite."""
    return {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}


def ensure_column(db: sqlite3.Connection, table: str, name: str, ddl: str) -> None:
    """Добавить колонку, если база уже существовала без неё (мягкая миграция).

    CREATE TABLE IF NOT EXISTS не меняет старую схему. Без ALTER старый
    instance/library.db сломал бы SELECT phone, isbn и т.д.
    """
    if name not in table_columns(db, table):
        db.execute(f"ALTER TABLE {table} ADD COLUMN {ddl}")


def init_db() -> None:
    """Создать таблицы при первом запуске и долить демо-данные.

    Порядок:
    1) CREATE IF NOT EXISTS — безопасен при повторном старте.
    2) ensure_column — догнать старые файлы базы.
    3) Категории и книги — только если таблица пустая (не затираем правки).
       Если книги уже есть, но isbn пустой — дописываем метаданные по названию.
    4) Демо-читатель Anna, если users пуст.
    5) Билеты тем, у кого card_number ещё не заполнен.
    6) Один отзыв и закрытая выдача «Мастера», если отзывов ноль —
       чтобы главная не выглядела пустой.
    commit сохраняет всё на диск, close закрывает это служебное соединение
    (у запросов сайта будет своё через hooks.open_db).
    """
    (BASE_DIR / "instance").mkdir(exist_ok=True)
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          email TEXT UNIQUE NOT NULL,
          name TEXT NOT NULL,
          password_hash TEXT NOT NULL,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS categories (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          slug TEXT UNIQUE NOT NULL,
          name TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS books (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          title TEXT NOT NULL,
          author TEXT NOT NULL,
          year INTEGER,
          description TEXT,
          copies INTEGER NOT NULL DEFAULT 1,
          category_id INTEGER NOT NULL REFERENCES categories(id)
        );
        CREATE TABLE IF NOT EXISTS loans (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          user_id INTEGER NOT NULL REFERENCES users(id),
          book_id INTEGER NOT NULL REFERENCES books(id),
          borrowed_at TEXT NOT NULL,
          due_at TEXT NOT NULL,
          returned_at TEXT
        );
        CREATE TABLE IF NOT EXISTS favorites (
          user_id INTEGER NOT NULL REFERENCES users(id),
          book_id INTEGER NOT NULL REFERENCES books(id),
          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          PRIMARY KEY (user_id, book_id)
        );
        CREATE TABLE IF NOT EXISTS reviews (
          user_id INTEGER NOT NULL REFERENCES users(id),
          book_id INTEGER NOT NULL REFERENCES books(id),
          rating INTEGER NOT NULL,
          body TEXT NOT NULL,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          PRIMARY KEY (user_id, book_id)
        );
        CREATE TABLE IF NOT EXISTS holds (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          user_id INTEGER NOT NULL REFERENCES users(id),
          book_id INTEGER NOT NULL REFERENCES books(id),
          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          fulfilled_at TEXT
        );
        CREATE TABLE IF NOT EXISTS tickets (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          name TEXT NOT NULL,
          email TEXT NOT NULL,
          body TEXT NOT NULL,
          user_id INTEGER,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    ensure_column(db, "users", "phone", "phone TEXT")
    ensure_column(db, "users", "card_number", "card_number TEXT")
    ensure_column(db, "books", "isbn", "isbn TEXT")
    ensure_column(db, "books", "publisher", "publisher TEXT")
    ensure_column(db, "books", "pages", "pages INTEGER")
    ensure_column(db, "books", "language", "language TEXT")
    ensure_column(db, "loans", "renewed", "renewed INTEGER DEFAULT 0")

    if db.execute("SELECT COUNT(*) FROM categories").fetchone()[0] == 0:
        db.executemany(
            "INSERT INTO categories (slug, name) VALUES (?, ?)",
            CATEGORIES,
        )
    cat_ids = {
        row["slug"]: row["id"]
        for row in db.execute("SELECT id, slug FROM categories")
    }
    if db.execute("SELECT COUNT(*) FROM books").fetchone()[0] == 0:
        db.executemany(
            """
            INSERT INTO books
              (title, author, year, category_id, description, copies, isbn, publisher, pages, language)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    b["title"],
                    b["author"],
                    b["year"],
                    cat_ids[b["slug"]],
                    b["description"],
                    b["copies"],
                    b["isbn"],
                    b["publisher"],
                    b["pages"],
                    b["language"],
                )
                for b in SEED_BOOKS
            ],
        )
    else:
        for b in SEED_BOOKS:
            db.execute(
                """
                UPDATE books SET isbn = ?, publisher = ?, pages = ?, language = ?
                WHERE title = ? AND (isbn IS NULL OR isbn = '')
                """,
                (b["isbn"], b["publisher"], b["pages"], b["language"], b["title"]),
            )
    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        db.execute(
            """
            INSERT INTO users (email, name, phone, password_hash, card_number)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "reader@library.local",
                "Анна Читатель",
                "+7 495 000-12-34",
                generate_password_hash("library123"),
                "LB-000001",
            ),
        )
    for row in db.execute("SELECT id FROM users WHERE card_number IS NULL OR card_number = ''"):
        db.execute(
            "UPDATE users SET card_number = ? WHERE id = ?",
            (f"LB-{row['id']:06d}", row["id"]),
        )
    if db.execute("SELECT COUNT(*) FROM reviews").fetchone()[0] == 0:
        demo = db.execute("SELECT id FROM users WHERE email = ?", ("reader@library.local",)).fetchone()
        book = db.execute("SELECT id FROM books WHERE title = ?", ("Мастер и Маргарита",)).fetchone()
        if demo and book:
            db.execute(
                "INSERT INTO reviews (user_id, book_id, rating, body) VALUES (?, ?, ?, ?)",
                (
                    demo["id"],
                    book["id"],
                    5,
                    "Издание в хорошем состоянии, выдача прошла без очереди. Рекомендую к повторному чтению.",
                ),
            )
            db.execute(
                """
                INSERT INTO loans (user_id, book_id, borrowed_at, due_at, returned_at, renewed)
                VALUES (?, ?, '2026-07-01', '2026-07-22', '2026-07-18', 0)
                """,
                (demo["id"], book["id"]),
            )
    db.commit()
    db.close()
