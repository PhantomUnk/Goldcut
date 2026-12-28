import os

_window = None


def set_window(w):
    global _window
    _window = w


def pick_files() -> list[str]:
    """Нативный диалог выбора видеофайлов. Возвращает список абсолютных путей."""
    try:
        return _pick_tk()
    except Exception:
        pass
    if _window is not None:
        try:
            import webview

            res = _window.create_file_dialog(
                webview.OPEN_DIALOG,
                allow_multiple=True,
                file_types=("Видео (*.mp4;*.mkv;*.mov;*.webm;*.avi;*.ts;*.m4v)", "Все файлы (*.*)"),
            )
            return [str(p) for p in (res or [])]
        except Exception:
            pass
    return []


def _pick_tk() -> list[str]:
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    try:
        root.attributes("-topmost", True)
    except Exception:
        pass
    try:
        res = filedialog.askopenfilenames(
            title="Выберите видеофайлы",
            filetypes=[("Видео", "*.mp4 *.mkv *.mov *.webm *.avi *.ts *.m4v"), ("Все файлы", "*.*")],
        )
    finally:
        root.destroy()
    return [os.path.abspath(str(p)) for p in (res or [])]
