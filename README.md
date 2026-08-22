# Либра — библиотека

Веб-приложение каталога книг: SQLite, регистрация, личный кабинет, поиск по тексту и категориям.

## Запуск

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Откройте [http://127.0.0.1:5050](http://127.0.0.1:5050).

Демо-читатель: `reader@library.local` / `library123`.

База создаётся автоматически в `instance/library.db` при первом запуске (категории и ~30 книг).
