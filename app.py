"""
Либра — учебное веб-приложение библиотеки на Flask.

Как читать проект новичку
-------------------------
app.py        — сборка приложения (фабрика create_app), точка запуска.
config.py     — пути и правила фонда (срок выдачи, лимит книг).
seed_data.py  — стартовые категории и книги.
database.py   — SQLite: соединение, карточка книги, создание таблиц.
security.py   — вход обязателен, проверка CSRF у форм.
hooks.py      — до/после каждого запроса: открыть базу, узнать пользователя.
templating.py — фильтры дат/обложек и общие переменные шаблонов.
routes.py     — таблица URL → функция.
views/        — обработчики страниц (логика «что показать / что записать»).

Поток одного запроса:
браузер → Flask по routes.py выбирает функцию → hooks.open_db() открывает
базу и кладёт пользователя в g → функция в views/ рисует HTML или меняет
данные → hooks.close_db() закрывает соединение.
"""

from __future__ import annotations

from flask import Flask

from config import BASE_DIR, SECRET_KEY
from database import init_db
from hooks import register_hooks
from routes import register_routes
from templating import register_templating


def create_app() -> Flask:
    """Собрать и вернуть готовое Flask-приложение.

    Почему фабрика, а не «просто app = Flask() внизу»: так удобнее тестировать
    (test_client) и понимать, что маршруты подключаются явно.
    В конце вызывается init_db(): таблицы и демо-данные появятся сами.
    """
    app = Flask(__name__)
    app.config["SECRET_KEY"] = SECRET_KEY
    (BASE_DIR / "instance").mkdir(exist_ok=True)
    register_templating(app)
    register_hooks(app)
    register_routes(app)
    init_db()
    return app


# Создаём приложение при импорте модуля (удобно для flask --app и тестов).
app = create_app()

if __name__ == "__main__":
    # python app.py: встроенный сервер только для разработки, порт 5050.
    app.run(debug=True, port=5050)
