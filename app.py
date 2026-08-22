from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from functools import wraps
from pathlib import Path

from flask import (
    Flask,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
    flash,
)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "instance" / "library.db"
LOAN_DAYS = 21

CATEGORIES = [
    ("fiction", "Художественная литература"),
    ("classic", "Классика"),
    ("scifi", "Научная фантастика"),
    ("detective", "Детектив"),
    ("science", "Наука и non-fiction"),
    ("history", "История"),
    ("poetry", "Поэзия"),
    ("kids", "Детская литература"),
]

SEED_BOOKS = [
    ("Преступление и наказание", "Фёдор Достоевский", 1866, "classic",
     "Психологический роман о студенте Раскольникове и цене идеи «необыкновенного человека».", 4),
    ("Война и мир", "Лев Толстой", 1869, "classic",
     "Эпопея о русском обществе в эпоху наполеоновских войн.", 3),
    ("Мастер и Маргарита", "Михаил Булгаков", 1967, "fiction",
     "Сатира, мистика и роман о Пилате, переплетённые в московских главах.", 5),
    ("Анна Каренина", "Лев Толстой", 1877, "classic",
     "История страсти, семьи и общества в петербургско-московском свете.", 3),
    ("Евгений Онегин", "Александр Пушкин", 1833, "poetry",
     "Роман в стихах: денди, деревня, дуэль и «энциклопедия русской жизни».", 4),
    ("Отцы и дети", "Иван Тургенев", 1862, "classic",
     "Конфликт поколений вокруг нигилиста Базарова.", 3),
    ("Идиот", "Фёдор Достоевский", 1869, "classic",
     "Князь Мышкин возвращается в Россию — и сталкивается с «прекрасным» миром.", 2),
    ("Обломов", "Иван Гончаров", 1859, "classic",
     "Портрет русского барства и человека, которому трудно встать с дивана.", 3),
    ("1984", "Джордж Оруэлл", 1949, "scifi",
     "Антиутопия о тотальном контроле, языке и правде.", 5),
    ("Дюна", "Фрэнк Герберт", 1965, "scifi",
     "Планета Арракис, специи и борьба великих домов.", 3),
    ("Солярис", "Станислав Лем", 1961, "scifi",
     "Океан-разум и пределы человеческого понимания.", 3),
    ("Пикник на обочине", "Аркадий и Борис Стругацкие", 1972, "scifi",
     "Зона, сталкеры и артефакты после визита «гостей».", 4),
    ("Трудно быть богом", "Аркадий и Борис Стругацкие", 1964, "scifi",
     "Наблюдатель с Земли на планете средневековья.", 3),
    ("Убийство в «Восточном экспрессе»", "Агата Кристи", 1934, "detective",
     "Пуаро расследует преступление в заснеженном поезде.", 4),
    ("Собака Баскервилей", "Артур Конан Дойл", 1902, "detective",
     "Холмс и Ватсон против легенды дартмурских болот.", 4),
    ("Десять негритят", "Агата Кристи", 1939, "detective",
     "Гости на острове исчезают один за другим.", 3),
    ("Краткая история времени", "Стивен Хокинг", 1988, "science",
     "Большой взрыв, чёрные дыры и устройство вселенной — без формул.", 3),
    ("Сапиенс", "Юваль Ной Харари", 2011, "science",
     "Как Homo sapiens стал доминирующим видом.", 4),
    ("Думать быстро и медленно", "Даниэль Канеман", 2011, "science",
     "Две системы мышления и ловушки интуиции.", 3),
    ("Космос", "Карл Саган", 1980, "science",
     "Путешествие по вселенной и истории науки.", 2),
    ("История государства Российского", "Николай Карамзин", 1818, "history",
     "Классическое повествование о русской истории (избранные главы).", 2),
    ("Чернобыль. История катастрофы", "Сергей Плохий", 2018, "history",
     "Расследование аварии 1986 года и её последствий.", 3),
    ("Sapiens. Краткая история человечества", "Юваль Ной Харари", 2011, "history",
     "От когнитивной революции до капитализма.", 2),
    ("Стихотворения", "Анна Ахматова", 1965, "poetry",
     "Избранная лирика Серебряного века.", 4),
    ("Избранное", "Сергей Есенин", 1925, "poetry",
     "Деревня, любовь и «голубая Русь».", 4),
    ("Маленький принц", "Антуан де Сент-Экзюпери", 1943, "kids",
     "Сказка о дружбе, розе и ответственности.", 6),
    ("Гарри Поттер и философский камень", "Дж. К. Роулинг", 1997, "kids",
     "Первый год в Хогвартсе.", 5),
    ("Алиса в Стране чудес", "Льюис Кэрролл", 1865, "kids",
     "Кроличья нора, Чеширский кот и безумное чаепитие.", 4),
    ("Хоббит", "Дж. Р. Р. Толкин", 1937, "fiction",
     "Бильбо Бэггинс отправляется к Одинокой горе.", 4),
    ("Сто лет одиночества", "Габриэль Гарсиа Маркес", 1967, "fiction",
     "Макондо и род Буэндиа в магическом реализме.", 3),
]


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "dev-library-change-me"
    (BASE_DIR / "instance").mkdir(exist_ok=True)

    @app.before_request
    def open_db() -> None:
        g.db = get_db()
        g.user = None
        user_id = session.get("user_id")
        if user_id:
            g.user = g.db.execute(
                "SELECT id, email, name FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()

    @app.teardown_request
    def close_db(_exc: BaseException | None) -> None:
        db = g.pop("db", None)
        if db is not None:
            db.close()

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                flash("Войдите, чтобы открыть личный кабинет.", "info")
                return redirect(url_for("login", next=request.path))
            return view(*args, **kwargs)

        return wrapped

    @app.route("/")
    def index():
        stats = g.db.execute(
            """
            SELECT
              (SELECT COUNT(*) FROM books) AS books,
              (SELECT COUNT(*) FROM categories) AS categories,
              (SELECT COUNT(*) FROM users) AS readers
            """
        ).fetchone()
        popular = g.db.execute(
            """
            SELECT b.id, b.title, b.author, b.year, c.name AS category,
                   c.slug AS category_slug
            FROM books b
            JOIN categories c ON c.id = b.category_id
            ORDER BY b.copies DESC, b.title
            LIMIT 6
            """
        ).fetchall()
        categories = g.db.execute(
            "SELECT slug, name FROM categories ORDER BY name"
        ).fetchall()
        return render_template(
            "index.html",
            stats=stats,
            popular=popular,
            categories=categories,
        )

    @app.route("/catalog")
    def catalog():
        q = (request.args.get("q") or "").strip()
        category = (request.args.get("category") or "").strip()
        sql = """
            SELECT b.id, b.title, b.author, b.year, b.description, b.copies,
                   c.name AS category, c.slug AS category_slug,
                   (SELECT COUNT(*) FROM loans l
                    WHERE l.book_id = b.id AND l.returned_at IS NULL) AS taken
            FROM books b
            JOIN categories c ON c.id = b.category_id
            WHERE 1 = 1
        """
        params: list = []
        if q:
            sql += " AND (b.title LIKE ? OR b.author LIKE ? OR b.description LIKE ?)"
            like = f"%{q}%"
            params.extend([like, like, like])
        if category:
            sql += " AND c.slug = ?"
            params.append(category)
        sql += " ORDER BY b.title"
        books = g.db.execute(sql, params).fetchall()
        categories = g.db.execute(
            "SELECT slug, name FROM categories ORDER BY name"
        ).fetchall()
        return render_template(
            "catalog.html",
            books=books,
            categories=categories,
            q=q,
            category=category,
        )

    @app.route("/book/<int:book_id>")
    def book_detail(book_id: int):
        book = fetch_book(g.db, book_id)
        if book is None:
            flash("Книга не найдена.", "error")
            return redirect(url_for("catalog"))
        is_favorite = False
        active_loan = None
        if g.user:
            is_favorite = bool(
                g.db.execute(
                    "SELECT 1 FROM favorites WHERE user_id = ? AND book_id = ?",
                    (g.user["id"], book_id),
                ).fetchone()
            )
            active_loan = g.db.execute(
                """
                SELECT id, due_at FROM loans
                WHERE user_id = ? AND book_id = ? AND returned_at IS NULL
                """,
                (g.user["id"], book_id),
            ).fetchone()
        available = book["copies"] - book["taken"]
        return render_template(
            "book.html",
            book=book,
            available=available,
            is_favorite=is_favorite,
            active_loan=active_loan,
        )

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if g.user:
            return redirect(url_for("cabinet"))
        if request.method == "POST":
            name = (request.form.get("name") or "").strip()
            email = (request.form.get("email") or "").strip().lower()
            password = request.form.get("password") or ""
            if not name or not email or not password:
                flash("Заполните все поля.", "error")
            elif len(password) < 6:
                flash("Пароль должен быть не короче 6 символов.", "error")
            elif g.db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
                flash("Этот email уже зарегистрирован.", "error")
            else:
                g.db.execute(
                    "INSERT INTO users (email, name, password_hash) VALUES (?, ?, ?)",
                    (email, name, generate_password_hash(password)),
                )
                g.db.commit()
                user = g.db.execute(
                    "SELECT id FROM users WHERE email = ?", (email,)
                ).fetchone()
                session.clear()
                session["user_id"] = user["id"]
                flash("Добро пожаловать в библиотеку.", "ok")
                return redirect(url_for("cabinet"))
        return render_template("auth.html", mode="register")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.user:
            return redirect(url_for("cabinet"))
        if request.method == "POST":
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
                flash("Вы вошли в систему.", "ok")
                nxt = request.args.get("next") or url_for("cabinet")
                if not str(nxt).startswith("/"):
                    nxt = url_for("cabinet")
                return redirect(nxt)
        return render_template("auth.html", mode="login")

    @app.route("/logout")
    def logout():
        session.clear()
        flash("Вы вышли из аккаунта.", "info")
        return redirect(url_for("index"))

    @app.route("/cabinet")
    @login_required
    def cabinet():
        loans = g.db.execute(
            """
            SELECT l.id, l.due_at, l.borrowed_at, l.returned_at,
                   b.id AS book_id, b.title, b.author, c.name AS category
            FROM loans l
            JOIN books b ON b.id = l.book_id
            JOIN categories c ON c.id = b.category_id
            WHERE l.user_id = ?
            ORDER BY l.returned_at IS NOT NULL, l.borrowed_at DESC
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
        active = [row for row in loans if row["returned_at"] is None]
        history = [row for row in loans if row["returned_at"] is not None]
        return render_template(
            "cabinet.html",
            active=active,
            history=history,
            favorites=favorites,
            today=date.today().isoformat(),
        )

    @app.post("/book/<int:book_id>/borrow")
    @login_required
    def borrow(book_id: int):
        book = fetch_book(g.db, book_id)
        if book is None:
            flash("Книга не найдена.", "error")
            return redirect(url_for("catalog"))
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
        available = book["copies"] - book["taken"]
        if available <= 0:
            flash("Свободных экземпляров нет.", "error")
            return redirect(url_for("book_detail", book_id=book_id))
        due = (date.today() + timedelta(days=LOAN_DAYS)).isoformat()
        g.db.execute(
            """
            INSERT INTO loans (user_id, book_id, borrowed_at, due_at)
            VALUES (?, ?, ?, ?)
            """,
            (g.user["id"], book_id, date.today().isoformat(), due),
        )
        g.db.commit()
        flash(f"Книга выдана до {due}.", "ok")
        return redirect(url_for("cabinet"))

    @app.post("/loan/<int:loan_id>/return")
    @login_required
    def return_book(loan_id: int):
        loan = g.db.execute(
            "SELECT id FROM loans WHERE id = ? AND user_id = ? AND returned_at IS NULL",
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
        flash("Книга возвращена в фонд.", "ok")
        return redirect(url_for("cabinet"))

    @app.post("/book/<int:book_id>/favorite")
    @login_required
    def toggle_favorite(book_id: int):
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
            flash("Добавлено в избранное.", "ok")
        g.db.commit()
        return redirect(request.referrer or url_for("book_detail", book_id=book_id))

    init_db()
    return app


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def fetch_book(db: sqlite3.Connection, book_id: int) -> sqlite3.Row | None:
    return db.execute(
        """
        SELECT b.*, c.name AS category, c.slug AS category_slug,
               (SELECT COUNT(*) FROM loans l
                WHERE l.book_id = b.id AND l.returned_at IS NULL) AS taken
        FROM books b
        JOIN categories c ON c.id = b.category_id
        WHERE b.id = ?
        """,
        (book_id,),
    ).fetchone()


def init_db() -> None:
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
        """
    )
    if db.execute("SELECT COUNT(*) FROM categories").fetchone()[0] == 0:
        db.executemany(
            "INSERT INTO categories (slug, name) VALUES (?, ?)",
            CATEGORIES,
        )
    if db.execute("SELECT COUNT(*) FROM books").fetchone()[0] == 0:
        cat_ids = {
            row["slug"]: row["id"]
            for row in db.execute("SELECT id, slug FROM categories")
        }
        db.executemany(
            """
            INSERT INTO books (title, author, year, category_id, description, copies)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (title, author, year, cat_ids[slug], desc, copies)
                for title, author, year, slug, desc, copies in SEED_BOOKS
            ],
        )
    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        db.execute(
            "INSERT INTO users (email, name, password_hash) VALUES (?, ?, ?)",
            (
                "reader@library.local",
                "Анна Читатель",
                generate_password_hash("library123"),
            ),
        )
    db.commit()
    db.close()


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=5050)
