"""Фильтры Jinja и переменные, общие для всех HTML-шаблонов."""

from __future__ import annotations

import hashlib
from datetime import date, datetime

from flask import Flask, session

from config import LOAN_DAYS, MAX_ACTIVE_LOANS


def register_templating(app: Flask) -> None:
    """Подключить фильтры и context_processor к приложению."""

    @app.context_processor
    def inject_globals():
        """Подмешать переменные во ВСЕ шаблоны Jinja.

        Иначе csrf_token, today, лимит выдачи пришлось бы передавать
        в каждом render_template вручную. context_processor делает это сам.
        """
        return {
            "csrf_token": session.get("csrf_token", ""),
            "today": date.today().isoformat(),
            "max_loans": MAX_ACTIVE_LOANS,
            "loan_days": LOAN_DAYS,
        }

    @app.template_filter("ru_date")
    def ru_date(value: str | None) -> str:
        """Фильтр шаблона: '2026-08-25' → '25.08.2026'.

        В базе даты лежат как текст ISO (удобно сравнивать строками).
        На экране человеку привычнее день.месяц.год.
        value[:10] отрезает время, если вдруг пришла полная метка SQLite.
        Если строка битая — показываем как есть, а не падаем с ошибкой.
        """
        if not value:
            return "—"
        try:
            return datetime.strptime(value[:10], "%Y-%m-%d").strftime("%d.%m.%Y")
        except ValueError:
            return value

    @app.template_filter("cover_tone")
    def cover_tone(title: str) -> str:
        """По названию книги выбрать стабильный цвет «обложки» в CSS.

        Настоящих картинок нет — рисуем корешок классом cover-forest и т.д.
        MD5 от названия даёт одинаковый хеш всегда: одна книга = один цвет
        при каждой перезагрузке. Берём первые 2 hex-цифры как число 0–255
        и делим по модулю на число палитр.
        """
        tones = ["forest", "wine", "navy", "bronze", "slate", "olive"]
        digest = hashlib.md5(title.encode("utf-8")).hexdigest()
        return tones[int(digest[:2], 16) % len(tones)]
