import argparse
import ctypes
import json
import os
import socket
import sys
import threading
import time
import traceback
import urllib.request
from ctypes import wintypes

from . import notify, paths, settings, tray as tray_mod

MIN_W, MIN_H = 900, 580
DEFAULT_W, DEFAULT_H = 1020, 680
_INSTANCE_MUTEX = None


class _VS_FIXEDFILEINFO(ctypes.Structure):
    _fields_ = [
        ("dwSignature", wintypes.DWORD),
        ("dwStrucVersion", wintypes.DWORD),
        ("dwFileVersionMS", wintypes.DWORD),
        ("dwFileVersionLS", wintypes.DWORD),
        ("dwProductVersionMS", wintypes.DWORD),
        ("dwProductVersionLS", wintypes.DWORD),
        ("dwFileFlagsMask", wintypes.DWORD),
        ("dwFileFlags", wintypes.DWORD),
        ("dwFileOS", wintypes.DWORD),
        ("dwFileType", wintypes.DWORD),
        ("dwFileSubtype", wintypes.DWORD),
        ("dwFileVersionDate", wintypes.DWORD),
    ]


def _file_version(path):
    if os.name != "nt":
        return ()
    try:
        version = ctypes.WinDLL("version", use_last_error=True)
        version.GetFileVersionInfoSizeW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(wintypes.DWORD)]
        version.GetFileVersionInfoSizeW.restype = wintypes.DWORD
        version.GetFileVersionInfoW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID]
        version.GetFileVersionInfoW.restype = wintypes.BOOL
        version.VerQueryValueW.argtypes = [
            wintypes.LPVOID,
            wintypes.LPCWSTR,
            ctypes.POINTER(wintypes.LPVOID),
            ctypes.POINTER(wintypes.UINT),
        ]
        version.VerQueryValueW.restype = wintypes.BOOL
        dummy = wintypes.DWORD()
        size = version.GetFileVersionInfoSizeW(str(path), ctypes.byref(dummy))
        if not size:
            return ()
        buf = ctypes.create_string_buffer(size)
        if not version.GetFileVersionInfoW(str(path), 0, size, buf):
            return ()
        ptr = wintypes.LPVOID()
        n = wintypes.UINT()
        if not version.VerQueryValueW(buf, "\\", ctypes.byref(ptr), ctypes.byref(n)):
            return ()
        fi = ctypes.cast(ptr, ctypes.POINTER(_VS_FIXEDFILEINFO)).contents
        return (
            fi.dwFileVersionMS >> 16,
            fi.dwFileVersionMS & 0xFFFF,
            fi.dwFileVersionLS >> 16,
            fi.dwFileVersionLS & 0xFFFF,
        )
    except Exception:
        return ()


def _setup_frozen_logging():
    if not paths.is_frozen():
        return
    try:
        log_dir = paths.DATA_DIR / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        f = open(log_dir / "app.log", "a", encoding="utf-8", buffering=1)
        sys.stdout = f
        sys.stderr = f
    except Exception:
        pass


def find_port(start: int = 8765) -> int:
    for port in range(start, start + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("Не нашёл свободный порт для локального сервера")


def wait_server(url: str, timeout: float = 20.0) -> bool:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with urllib.request.urlopen(url + "/api/ping", timeout=1) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.15)
    return False


def _acquire_single_instance() -> bool:
    global _INSTANCE_MUTEX
    if os.name != "nt":
        return True
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel32.CloseHandle.restype = wintypes.BOOL
    ctypes.set_last_error(0)
    handle = kernel32.CreateMutexW(None, False, "Local\\Goldcut.SingleInstance")
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        kernel32.CloseHandle(handle)
        return False
    _INSTANCE_MUTEX = handle
    return True


class JsApi:
    """Мост для кастомного заголовка окна и диалогов."""

    def __init__(self):
        self._win = None
        self.maximized = False
        self.restore_rect = None
        self.quitting = False

    def minimize(self):
        try:
            self._win.minimize()
        except Exception:
            pass
        return True

    def close(self):
        try:
            self._win.destroy()
        except Exception:
            pass
        return True

    def toggle_maximize(self):
        if self._win is None:
            return False
        try:
            if not self.maximized:
                try:
                    self.restore_rect = (
                        int(self._win.x),
                        int(self._win.y),
                        int(self._win.width),
                        int(self._win.height),
                    )
                except Exception:
                    self.restore_rect = None
                rect = wintypes.RECT()
                # рабочая область экрана без панели задач (frameless-окно не должно её перекрывать)
                ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0)
                self._win.resize(int(rect.right - rect.left), int(rect.bottom - rect.top))
                self._win.move(int(rect.left), int(rect.top))
                self.maximized = True
            else:
                if self.restore_rect:
                    x, y, w, h = self.restore_rect
                    self._win.resize(max(MIN_W, int(w)), max(MIN_H, int(h)))
                    self._win.move(int(x), int(y))
                self.maximized = False
        except Exception:
            traceback.print_exc()
        return self.maximized

    def resize(self, width, height):
        if self._win is None or self.maximized:
            return None
        try:
            w = max(MIN_W, int(width))
            h = max(MIN_H, int(height))
            self._win.resize(w, h)
            return [w, h]
        except Exception:
            return None

    def pick_files(self):
        from . import dialogs

        try:
            return dialogs.pick_files() or []
        except Exception:
            return []



def _verify_build(out_path: str = "") -> int:
    import importlib
    import json
    from pathlib import Path

    result = {"ok": False, "python": sys.version.split()[0], "frozen": paths.is_frozen(), "missing": [], "ffmpeg": "", "ffprobe": "", "runtime": {}}
    mods = ("webview", "pystray", "PIL", "faster_whisper", "ctranslate2", "numpy", "av", "onnxruntime",
            "fastapi", "uvicorn", "tokenizers", "huggingface_hub", "clr")
    for mod in mods:
        try:
            importlib.import_module(mod)
        except Exception as e:
            result["missing"].append(f"{mod}: {type(e).__name__}: {e}")
    if paths.is_frozen():
        base = Path(getattr(sys, "_MEIPASS", ""))
        for name in ("msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
            p = base / name
            ver = _file_version(p) if p.is_file() else ()
            result["runtime"][name] = ".".join(str(x) for x in ver) if ver else "missing"
        ver = tuple(int(x) for x in result["runtime"].get("msvcp140.dll", "").split(".")) if "." in result["runtime"].get("msvcp140.dll", "") else ()
        if ver and ver < (14, 40):
            result["missing"].append(f"bundled msvcp140.dll is outdated: {result['runtime']['msvcp140.dll']} (need >= 14.40, rebuild with current app.spec)")
        elif not ver:
            result["missing"].append("bundled msvcp140.dll not found")
    try:
        from . import media

        for name, key in (("ffmpeg", "ffmpeg"), ("ffprobe", "ffprobe")):
            found = media.find_tool(name)
            result[key] = found or ""
            if not found:
                result["missing"].append(f"{name} binary not found")
    except Exception as e:
        result["missing"].append(f"media check: {type(e).__name__}: {e}")
    try:
        sd = paths.static_dir()
        if not (sd / "index.html").is_file() or not (sd / "app.js").is_file():
            result["missing"].append("static index.html/app.js missing")
    except Exception as e:
        result["missing"].append(f"static check: {e}")
    result["ok"] = not result["missing"]
    if out_path:
        try:
            Path(out_path).parent.mkdir(parents=True, exist_ok=True)
            Path(out_path).write_text(json.dumps(result, ensure_ascii=False, indent=2), "utf-8")
        except Exception:
            pass
    return 0 if result["ok"] else 2


def main():
    parser = argparse.ArgumentParser(description="Goldcut")
    parser.add_argument("--no-window", action="store_true", help="Только сервер, без окна (отладка)")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--verify-build", action="store_true", help="Проверить модули и инструменты сборки и выйти")
    parser.add_argument("--verify-out", default="", help="Файл JSON-отчёта для --verify-build")
    args = parser.parse_args()
    if args.verify_build:
        raise SystemExit(_verify_build(args.verify_out))
    if not _acquire_single_instance():
        if args.no_window:
            print("Goldcut уже запущен", file=sys.stderr)
        else:
            ctypes.windll.user32.MessageBoxW(None, "Goldcut уже запущен", "Goldcut", 0x40)
        return
    _setup_frozen_logging()
    from . import logs

    logs.install()

    import uvicorn

    from .server import app

    port = args.port or find_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, name="uvicorn", daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{port}"
    if not wait_server(url):
        print("Сервер не запустился", file=sys.stderr)
        sys.exit(1)
    print(f"Goldcut запущен: {url}", flush=True)

    if args.no_window:
        try:
            while thread.is_alive():
                thread.join(1)
        except KeyboardInterrupt:
            pass
        return

    import webview

    from . import dialogs

    s = settings.get_app_settings()
    win = s.get("window") or {}
    width = max(MIN_W, int(win.get("w") or DEFAULT_W))
    height = max(MIN_H, int(win.get("h") or DEFAULT_H))
    theme = s.get("theme")
    bg = "#fbf6e9" if theme == "gold-light" else ("#f7f4ee" if theme in ("paper", "daylight", "frost", "sage", "blush") else "#0b0a08")

    api = JsApi()
    window = webview.create_window(
        "Goldcut",
        url,
        width=width,
        height=height,
        min_size=(MIN_W, MIN_H),
        frameless=True,
        easy_drag=False,
        resizable=True,
        js_api=api,
        background_color=bg,
        text_select=True,
    )
    api._win = window
    dialogs.set_window(window)

    holder = {"tray": None}

    def save_geometry():
        try:
            if api.maximized and api.restore_rect:
                _, _, w, h = api.restore_rect
            else:
                w, h = int(window.width), int(window.height)
            if w >= MIN_W and h >= MIN_H:
                settings.save_app_settings({"window": {"w": w, "h": h}})
        except Exception:
            traceback.print_exc()

    def on_closing():
        save_geometry()
        tr = holder["tray"]
        if api.quitting or tr is None:
            return True
        try:
            if settings.get_app_settings().get("close_to_tray", True):
                window.hide()
                return False
        except Exception:
            traceback.print_exc()
        return True

    window.events.closing += on_closing

    def tray_open():
        try:
            window.show()
        except Exception:
            traceback.print_exc()

    def tray_quit():
        api.quitting = True
        try:
            from .worker import worker

            worker.cancel_event.set()
        except Exception:
            pass
        try:
            if holder["tray"] is not None:
                holder["tray"].stop()
        except Exception:
            pass
        try:
            window.destroy()
        except Exception:
            pass
        # executor-потоки анализа не daemon · выходим принудительно
        threading.Timer(0.6, lambda: os._exit(0)).start()

    def _on_drop(e):
        try:
            files = ((e or {}).get("dataTransfer") or {}).get("files") or []
            dropped = []
            for item in files:
                p = item.get("pywebviewFullPath")
                if p:
                    dropped.append(p)
            if dropped:
                window.evaluate_js("window.NR && window.NR.onFilesDropped(" + json.dumps(dropped, ensure_ascii=False) + ")")
        except Exception:
            traceback.print_exc()

    def _after_start():
        try:
            window.events.loaded.wait(30)
            window.dom.document.on("drop", _on_drop)
        except Exception:
            traceback.print_exc()
        try:
            icon_path = str(paths.static_dir() / "icon.ico")
            tr = tray_mod.Tray(icon_path, tray_open, tray_quit)
            if tr.start():
                holder["tray"] = tr
                notify.set_sender(tr.notify)
        except Exception:
            traceback.print_exc()

    webview.start(_after_start)
    server.should_exit = True


if __name__ == "__main__":
    main()
