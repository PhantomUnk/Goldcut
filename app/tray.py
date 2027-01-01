import ctypes
import threading
import traceback

from . import settings

# (акцент, тёмная ли тема) для попап-меню в цвет текущей темы
ACCENTS = {
    "gold": ("#ffc24a", True),
    "gold-light": ("#9a6a0f", False),
    "ember": ("#e07a4f", True),
    "paper": ("#c2542b", False),
    "midnight": ("#6ea8fe", True),
    "daylight": ("#2563eb", False),
    "nord": ("#88c0d0", True),
    "frost": ("#2b6cb0", False),
    "moss": ("#a3c96b", True),
    "sage": ("#3f7d3a", False),
    "plum": ("#d98fc7", True),
    "blush": ("#c2456b", False),
}


def _cursor_pos():
    try:
        from ctypes import wintypes

        pt = wintypes.POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
        return pt.x, pt.y
    except Exception:
        return 200, 200


def _draw_menu_icon(canvas, kind: str, color: str):
    if kind == "quit":
        canvas.create_line(3, 3, 11, 11, fill=color, width=1.6, capstyle="round")
        canvas.create_line(11, 3, 3, 11, fill=color, width=1.6, capstyle="round")
        return
    canvas.create_rectangle(2, 3, 12, 12, outline=color, width=1.4)
    canvas.create_line(2, 6, 12, 6, fill=color, width=1.4)


class Tray:
    """Иконка в трее: левый клик / «Открыть» — показать окно, «Выйти» — завершить; правое меню своё, в цветах темы."""

    def __init__(self, icon_path: str, on_open, on_quit):
        self.icon_path = icon_path
        self.on_open = on_open
        self.on_quit = on_quit
        self.icon = None
        self._last_popup_rect = None

    def _menu(self):
        import pystray

        def lang():
            return "en" if settings.get_app_settings().get("ui_language") == "en" else "ru"

        return pystray.Menu(
            pystray.MenuItem(lambda item: "Открыть" if lang() == "ru" else "Open", lambda icon, item: self.on_open(), default=True),
            pystray.MenuItem(lambda item: "Выйти" if lang() == "ru" else "Quit", lambda icon, item: self.on_quit()),
        )

    def start(self) -> bool:
        try:
            import pystray
            from PIL import Image

            img = Image.open(self.icon_path)
            img.load()
            owner = self

            class _PrettyIcon(pystray.Icon):
                def _on_notify(self, wparam, lparam):
                    if int(lparam) == 0x0205:  # WM_RBUTTONUP
                        try:
                            if owner._show_custom_menu():
                                return
                        except Exception:
                            traceback.print_exc()
                    return super()._on_notify(wparam, lparam)

            self.icon = _PrettyIcon("goldcut", img, "Goldcut", self._menu())
            self.icon.run_detached()
            return True
        except Exception:
            traceback.print_exc()
            self.icon = None
            return False

    def _show_custom_menu(self, auto_close_ms=None) -> bool:
        try:
            import tkinter  # noqa: F401
        except Exception:
            return False
        threading.Thread(target=self._run_popup_menu, kwargs={"auto_close_ms": auto_close_ms}, daemon=True).start()
        return True

    def _run_popup_menu(self, auto_close_ms=None):
        try:
            import tkinter as tk
        except Exception:
            return
        try:
            s = settings.get_app_settings()
            lang = "en" if s.get("ui_language") == "en" else "ru"
            accent, dark = ACCENTS.get(s.get("theme") or "gold", ACCENTS["gold"])
            if dark:
                bg, border, fg, hover, sep, danger = "#1c1a18", "#3d362f", "#efe9de", "#282420", "#2e2b27", "#e06c60"
            else:
                bg, border, fg, hover, sep, danger = "#fdfbf7", "#d9d2c7", "#1f1b16", "#efe9df", "#e6dfd2", "#c62f2f"
            root = tk.Tk()
            root.withdraw()
            root.overrideredirect(True)
            try:
                root.attributes("-topmost", True)
            except Exception:
                pass
            W, ROW, PAD = 214, 34, 6
            H = PAD * 2 + ROW * 2 + 5
            x, y = _cursor_pos()
            px, py = x - W + 14, y - H - 8
            sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
            px = max(8, min(px, sw - W - 8))
            py = max(8, min(py, sh - H - 8))
            self._last_popup_rect = (px, py, W, H)
            root.geometry(f"{W}x{H}+{px}+{py}")
            root.configure(bg=border)
            outer = tk.Frame(root, bg=border)
            outer.pack(fill="both", expand=True)
            inner = tk.Frame(outer, bg=bg)
            inner.pack(fill="both", expand=True, padx=1, pady=1)

            def destroy():
                try:
                    root.destroy()
                except Exception:
                    pass

            def add_row(text, cb, color, icon_color, icon_kind, first=False):
                row = tk.Frame(inner, bg=bg, height=ROW, cursor="hand2")
                row.pack(fill="x", padx=PAD, pady=(PAD if first else 0, 0))
                row.pack_propagate(False)
                icon = tk.Canvas(row, width=14, height=14, bg=bg, highlightthickness=0, bd=0)
                _draw_menu_icon(icon, icon_kind, icon_color)
                icon.pack(side="left", padx=(7, 8))
                lbl = tk.Label(row, text=text, bg=bg, fg=color, font=("Segoe UI", 10), anchor="w")
                lbl.pack(side="left", fill="both", expand=True)

                def paint(c):
                    for w in (row, lbl, icon):
                        w.configure(bg=c)

                def on_click(_):
                    destroy()
                    cb()

                for w in (row, lbl, icon):
                    w.bind("<Enter>", lambda _e: paint(hover))
                    w.bind("<Leave>", lambda _e: paint(bg))
                    w.bind("<Button-1>", on_click)

            add_row("Открыть" if lang == "ru" else "Open", self.on_open, fg, accent, "open", first=True)
            tk.Frame(inner, bg=sep, height=1).pack(fill="x", padx=PAD + 4, pady=(4, 0))
            add_row("Выйти" if lang == "ru" else "Quit", self.on_quit, danger, danger, "quit")
            root.deiconify()
            root.bind("<Escape>", lambda _e: destroy())
            root.after(120, lambda: (root.focus_force(), root.bind("<FocusOut>", lambda _e: root.after(60, destroy))))
            root.after(auto_close_ms or 7000, destroy)
            root.mainloop()
            self._last_popup_rect = None
        except Exception:
            traceback.print_exc()

    def notify(self, title: str, message: str):
        if self.icon is None:
            return
        try:
            self.icon.notify(message, title)
        except Exception:
            pass

    def stop(self):
        try:
            if self.icon is not None:
                self.icon.stop()
        except Exception:
            pass
        self.icon = None
