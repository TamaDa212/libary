from __future__ import annotations

import hashlib
import secrets
import sqlite3
from datetime import date, datetime, timedelta
from functools import wraps
from pathlib import Path

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "instance" / "library.db"
LOAN_DAYS = 21
RENEW_DAYS = 14
MAX_ACTIVE_LOANS = 5
PAGE_SIZE = 8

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
    {
        "title": "Преступление и наказание",
        "author": "Фёдор Достоевский",
        "year": 1866,
        "slug": "classic",
        "description": "Психологический роман о студенте Раскольникове и цене идеи «необыкновенного человека».",
        "copies": 4,
        "isbn": "978-5-389-01234-1",
        "publisher": "Азбука",
        "pages": 608,
        "language": "Русский",
    },
    {
        "title": "Война и мир",
        "author": "Лев Толстой",
        "year": 1869,
        "slug": "classic",
        "description": "Эпопея о русском обществе в эпоху наполеоновских войн.",
        "copies": 3,
        "isbn": "978-5-389-04567-2",
        "publisher": "Эксмо",
        "pages": 1274,
        "language": "Русский",
    },
    {
        "title": "Мастер и Маргарита",
        "author": "Михаил Булгаков",
        "year": 1967,
        "slug": "fiction",
        "description": "Сатира, мистика и роман о Пилате, переплетённые в московских главах.",
        "copies": 5,
        "isbn": "978-5-17-098765-3",
        "publisher": "АСТ",
        "pages": 480,
        "language": "Русский",
    },
    {
        "title": "Анна Каренина",
        "author": "Лев Толстой",
        "year": 1877,
        "slug": "classic",
        "description": "История страсти, семьи и общества в петербургско-московском свете.",
        "copies": 3,
        "isbn": "978-5-389-07890-4",
        "publisher": "Азбука",
        "pages": 864,
        "language": "Русский",
    },
    {
        "title": "Евгений Онегин",
        "author": "Александр Пушкин",
        "year": 1833,
        "slug": "poetry",
        "description": "Роман в стихах: денди, деревня, дуэль и «энциклопедия русской жизни».",
        "copies": 4,
        "isbn": "978-5-08-012345-5",
        "publisher": "Детская литература",
        "pages": 288,
        "language": "Русский",
    },
    {
        "title": "Отцы и дети",
        "author": "Иван Тургенев",
        "year": 1862,
        "slug": "classic",
        "description": "Конфликт поколений вокруг нигилиста Базарова.",
        "copies": 3,
        "isbn": "978-5-389-01122-6",
        "publisher": "Азбука",
        "pages": 320,
        "language": "Русский",
    },
    {
        "title": "Идиот",
        "author": "Фёдор Достоевский",
        "year": 1869,
        "slug": "classic",
        "description": "Князь Мышкин возвращается в Россию — и сталкивается с «прекрасным» миром.",
        "copies": 2,
        "isbn": "978-5-389-03344-7",
        "publisher": "Эксмо",
        "pages": 736,
        "language": "Русский",
    },
    {
        "title": "Обломов",
        "author": "Иван Гончаров",
        "year": 1859,
        "slug": "classic",
        "description": "Портрет русского барства и человека, которому трудно встать с дивана.",
        "copies": 3,
        "isbn": "978-5-17-044455-8",
        "publisher": "АСТ",
        "pages": 576,
        "language": "Русский",
    },
    {
        "title": "1984",
        "author": "Джордж Оруэлл",
        "year": 1949,
        "slug": "scifi",
        "description": "Антиутопия о тотальном контроле, языке и правде.",
        "copies": 5,
        "isbn": "978-5-17-090001-9",
        "publisher": "АСТ",
        "pages": 320,
        "language": "Русский",
    },
    {
        "title": "Дюна",
        "author": "Фрэнк Герберт",
        "year": 1965,
        "slug": "scifi",
        "description": "Планета Арракис, специи и борьба великих домов.",
        "copies": 3,
        "isbn": "978-5-17-112233-0",
        "publisher": "АСТ",
        "pages": 704,
        "language": "Русский",
    },
    {
        "title": "Солярис",
        "author": "Станислав Лем",
        "year": 1961,
        "slug": "scifi",
        "description": "Океан-разум и пределы человеческого понимания.",
        "copies": 3,
        "isbn": "978-5-17-223344-1",
        "publisher": "АСТ",
        "pages": 288,
        "language": "Русский",
    },
    {
        "title": "Пикник на обочине",
        "author": "Аркадий и Борис Стругацкие",
        "year": 1972,
        "slug": "scifi",
        "description": "Зона, сталкеры и артефакты после визита «гостей».",
        "copies": 4,
        "isbn": "978-5-17-334455-2",
        "publisher": "АСТ",
        "pages": 256,
        "language": "Русский",
    },
    {
        "title": "Трудно быть богом",
        "author": "Аркадий и Борис Стругацкие",
        "year": 1964,
        "slug": "scifi",
        "description": "Наблюдатель с Земли на планете средневековья.",
        "copies": 3,
        "isbn": "978-5-17-445566-3",
        "publisher": "АСТ",
        "pages": 320,
        "language": "Русский",
    },
    {
        "title": "Убийство в «Восточном экспрессе»",
        "author": "Агата Кристи",
        "year": 1934,
        "slug": "detective",
        "description": "Пуаро расследует преступление в заснеженном поезде.",
        "copies": 4,
        "isbn": "978-5-04-556677-4",
        "publisher": "Эксмо",
        "pages": 256,
        "language": "Русский",
    },
    {
        "title": "Собака Баскервилей",
        "author": "Артур Конан Дойл",
        "year": 1902,
        "slug": "detective",
        "description": "Холмс и Ватсон против легенды дартмурских болот.",
        "copies": 4,
        "isbn": "978-5-389-667788-5",
        "publisher": "Азбука",
        "pages": 224,
        "language": "Русский",
    },
    {
        "title": "Десять негритят",
        "author": "Агата Кристи",
        "year": 1939,
        "slug": "detective",
        "description": "Гости на острове исчезают один за другим.",
        "copies": 3,
        "isbn": "978-5-04-778899-6",
        "publisher": "Эксмо",
        "pages": 288,
        "language": "Русский",
    },
    {
        "title": "Краткая история времени",
        "author": "Стивен Хокинг",
        "year": 1988,
        "slug": "science",
        "description": "Большой взрыв, чёрные дыры и устройство вселенной — без формул.",
        "copies": 3,
        "isbn": "978-5-17-889900-7",
        "publisher": "АСТ",
        "pages": 272,
        "language": "Русский",
    },
    {
        "title": "Сапиенс",
        "author": "Юваль Ной Харари",
        "year": 2011,
        "slug": "science",
        "description": "Как Homo sapiens стал доминирующим видом.",
        "copies": 4,
        "isbn": "978-5-17-990011-8",
        "publisher": "Синдбад",
        "pages": 512,
        "language": "Русский",
    },
    {
        "title": "Думать быстро и медленно",
        "author": "Даниэль Канеман",
        "year": 2011,
        "slug": "science",
        "description": "Две системы мышления и ловушки интуиции.",
        "copies": 3,
        "isbn": "978-5-9614-0012-9",
        "publisher": "Альпина",
        "pages": 653,
        "language": "Русский",
    },
    {
        "title": "Космос",
        "author": "Карл Саган",
        "year": 1980,
        "slug": "science",
        "description": "Путешествие по вселенной и истории науки.",
        "copies": 2,
        "isbn": "978-5-17-112233-1",
        "publisher": "Альпина нон-фикшн",
        "pages": 432,
        "language": "Русский",
    },
    {
        "title": "История государства Российского",
        "author": "Николай Карамзин",
        "year": 1818,
        "slug": "history",
        "description": "Классическое повествование о русской истории (избранные главы).",
        "copies": 2,
        "isbn": "978-5-389-223344-2",
        "publisher": "Эксмо",
        "pages": 960,
        "language": "Русский",
    },
    {
        "title": "Чернобыль. История катастрофы",
        "author": "Сергей Плохий",
        "year": 2018,
        "slug": "history",
        "description": "Расследование аварии 1986 года и её последствий.",
        "copies": 3,
        "isbn": "978-5-17-334455-3",
        "publisher": "АСТ",
        "pages": 416,
        "language": "Русский",
    },
    {
        "title": "Sapiens. Краткая история человечества",
        "author": "Юваль Ной Харари",
        "year": 2011,
        "slug": "history",
        "description": "От когнитивной революции до капитализма.",
        "copies": 2,
        "isbn": "978-5-17-445566-4",
        "publisher": "Синдбад",
        "pages": 520,
        "language": "Русский",
    },
    {
        "title": "Стихотворения",
        "author": "Анна Ахматова",
        "year": 1965,
        "slug": "poetry",
        "description": "Избранная лирика Серебряного века.",
        "copies": 4,
        "isbn": "978-5-08-556677-5",
        "publisher": "Азбука",
        "pages": 192,
        "language": "Русский",
    },
    {
        "title": "Избранное",
        "author": "Сергей Есенин",
        "year": 1925,
        "slug": "poetry",
        "description": "Деревня, любовь и «голубая Русь».",
        "copies": 4,
        "isbn": "978-5-08-667788-6",
        "publisher": "Эксмо",
        "pages": 256,
        "language": "Русский",
    },
    {
        "title": "Маленький принц",
        "author": "Антуан де Сент-Экзюпери",
        "year": 1943,
        "slug": "kids",
        "description": "Сказка о дружбе, розе и ответственности.",
        "copies": 6,
        "isbn": "978-5-699-778899-7",
        "publisher": "Эксмо",
        "pages": 96,
        "language": "Русский",
    },
    {
        "title": "Гарри Поттер и философский камень",
        "author": "Дж. К. Роулинг",
        "year": 1997,
        "slug": "kids",
        "description": "Первый год в Хогвартсе.",
        "copies": 5,
        "isbn": "978-5-353-889900-8",
        "publisher": "Махаон",
        "pages": 399,
        "language": "Русский",
    },
    {
        "title": "Алиса в Стране чудес",
        "author": "Льюис Кэрролл",
        "year": 1865,
        "slug": "kids",
        "description": "Кроличья нора, Чеширский кот и безумное чаепитие.",
        "copies": 4,
        "isbn": "978-5-389-990011-9",
        "publisher": "Азбука",
        "pages": 160,
        "language": "Русский",
    },
    {
        "title": "Хоббит",
        "author": "Дж. Р. Р. Толкин",
        "year": 1937,
        "slug": "fiction",
        "description": "Бильбо Бэггинс отправляется к Одинокой горе.",
        "copies": 4,
        "isbn": "978-5-17-001122-0",
        "publisher": "АСТ",
        "pages": 320,
        "language": "Русский",
    },
    {
        "title": "Сто лет одиночества",
        "author": "Габриэль Гарсиа Маркес",
        "year": 1967,
        "slug": "fiction",
        "description": "Макондо и род Буэндиа в магическом реализме.",
        "copies": 3,
        "isbn": "978-5-17-112233-2",
        "publisher": "АСТ",
        "pages": 544,
        "language": "Русский",
    },
]


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "dev-library-change-me"
    (BASE_DIR / "instance").mkdir(exist_ok=True)

    @app.context_processor
    def inject_globals():
        return {
            "csrf_token": session.get("csrf_token", ""),
            "today": date.today().isoformat(),
            "max_loans": MAX_ACTIVE_LOANS,
            "loan_days": LOAN_DAYS,
        }

    @app.template_filter("ru_date")
    def ru_date(value: str | None) -> str:
        if not value:
            return "—"
        try:
            return datetime.strptime(value[:10], "%Y-%m-%d").strftime("%d.%m.%Y")
        except ValueError:
            return value

    @app.template_filter("cover_tone")
    def cover_tone(title: str) -> str:
        tones = ["forest", "wine", "navy", "bronze", "slate", "olive"]
        digest = hashlib.md5(title.encode("utf-8")).hexdigest()
        return tones[int(digest[:2], 16) % len(tones)]

    @app.before_request
    def open_db() -> None:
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
        db = g.pop("db", None)
        if db is not None:
            db.close()

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                flash("Войдите в кабинет, чтобы продолжить.", "info")
                return redirect(url_for("login", next=request.path))
            return view(*args, **kwargs)

        return wrapped

    def require_csrf() -> None:
        token = request.form.get("csrf_token", "")
        if not token or token != session.get("csrf_token"):
            abort(400)

    @app.route("/")
    def index():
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

    @app.route("/catalog")
    def catalog():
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

    @app.route("/authors/<path:name>")
    def author(name: str):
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

    @app.route("/book/<int:book_id>")
    def book_detail(book_id: int):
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

    @app.route("/register", methods=["GET", "POST"])
    def register():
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

    @app.route("/login", methods=["GET", "POST"])
    def login():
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

    @app.route("/logout")
    def logout():
        session.clear()
        flash("Сессия завершена.", "info")
        return redirect(url_for("index"))

    @app.route("/cabinet")
    @login_required
    def cabinet():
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

    @app.route("/profile", methods=["GET", "POST"])
    @login_required
    def profile():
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

    @app.route("/about")
    def about():
        return render_template("about.html")

    @app.route("/help", methods=["GET", "POST"])
    def help_page():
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

    @app.post("/book/<int:book_id>/borrow")
    @login_required
    def borrow(book_id: int):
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

    @app.post("/loan/<int:loan_id>/return")
    @login_required
    def return_book(loan_id: int):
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

    @app.post("/loan/<int:loan_id>/renew")
    @login_required
    def renew(loan_id: int):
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

    @app.post("/book/<int:book_id>/hold")
    @login_required
    def place_hold(book_id: int):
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

    @app.post("/hold/<int:hold_id>/cancel")
    @login_required
    def cancel_hold(hold_id: int):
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

    @app.post("/book/<int:book_id>/favorite")
    @login_required
    def toggle_favorite(book_id: int):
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

    @app.post("/book/<int:book_id>/review")
    @login_required
    def add_review(book_id: int):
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

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("error.html", code=404, message="Страница не найдена."), 404

    @app.errorhandler(400)
    def bad_request(_e):
        return render_template(
            "error.html",
            code=400,
            message="Сессия устарела. Обновите страницу и повторите действие.",
        ), 400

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
    # Queue is visible in cabinet; fulfillment happens on next borrow.
    db.commit()


def next_card_number(db: sqlite3.Connection) -> str:
    n = db.execute("SELECT IFNULL(MAX(id), 0) + 1 FROM users").fetchone()[0]
    return f"LB-{n:06d}"


def table_columns(db: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}


def ensure_column(db: sqlite3.Connection, table: str, name: str, ddl: str) -> None:
    if name not in table_columns(db, table):
        db.execute(f"ALTER TABLE {table} ADD COLUMN {ddl}")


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


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=5050)
