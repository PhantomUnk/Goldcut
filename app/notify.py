from . import settings

_sender = None

TEMPLATES = {
    "ru": {
        "title": "Нарезчик",
        "analysis_done": "Анализ завершён: {name} · сцен: {n}",
        "analysis_error": "Ошибка анализа «{name}»: {err}",
        "batch_ready": "Видео «{name}» готово к ревью сцен",
        "rating_done": "Оценка сцен завершена: {name}",
        "render_done": "Итог собран: «{name}» · {minutes} мин, {size}",
        "render_error": "Ошибка сборки «{name}»: {err}",
        "render_cancelled": "Сборка «{name}» отменена",
        "cleanup_done": "Исходники удалены в корзину · освобождено {size}",
    },
    "en": {
        "title": "Narezchik",
        "analysis_done": "Analysis done: {name} · {n} scenes",
        "analysis_error": "Analysis failed for {name}: {err}",
        "batch_ready": "“{name}” is ready for scene review",
        "rating_done": "Scene rating done: {name}",
        "render_done": "Result ready: “{name}” · {minutes} min, {size}",
        "render_error": "Render failed for “{name}”: {err}",
        "render_cancelled": "Render cancelled: “{name}”",
        "cleanup_done": "Sources moved to Recycle Bin · {size} freed",
    },
}


def set_sender(fn):
    global _sender
    _sender = fn


def fmt_size(n) -> str:
    n = float(n or 0)
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if n < 1024 or unit == "ГБ":
            return f"{n:.0f} {unit}" if unit == "Б" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} ГБ"


def notify(key: str, **kwargs):
    if _sender is None:
        return
    try:
        s = settings.get_app_settings()
        if not s.get("notifications", True):
            return
        lang = "en" if s.get("ui_language") == "en" else "ru"
        tpl = TEMPLATES.get(lang, TEMPLATES["ru"])
        if isinstance(kwargs.get("size"), (int, float)):
            kwargs["size"] = fmt_size(kwargs["size"])
        msg = tpl.get(key, key).format(**kwargs)
        _sender(tpl["title"], msg)
    except Exception:
        pass
