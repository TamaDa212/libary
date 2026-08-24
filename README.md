# Либра — муниципальная библиотека

Электронный каталог с личным кабинетом: выдача, очередь, продление, отзывы, читательский билет.

## Запуск

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Откройте [http://127.0.0.1:5050](http://127.0.0.1:5050).

Демо-читатель: `reader@library.local` / `library123`.

База: `instance/library.db` (создаётся и дополняется при старте).
