import collections
import faulthandler
import json
import logging
import sys
import threading
import time
import traceback
from pathlib import Path

from . import paths

_CRASH_FILE = None
_LOCK = threading.RLock()
_BUF = collections.deque(maxlen=1500)
_SEQ = 0
_LOADED = False
_INSTALLED = False
_MAX_FILE_BYTES = 1_200_000
_KEEP_FILE_LINES = 2500


def log_path() -> Path:
    return paths.DATA_DIR / "logs" / "console.log"


def crash_path() -> Path:
    return paths.DATA_DIR / "logs" / "crash.log"


def _ensure_loaded():
    global _SEQ, _LOADED
    if _LOADED:
        return
    _LOADED = True
    p = log_path()
    if not p.exists():
        return
    try:
        lines = p.read_text("utf-8", errors="replace").splitlines()[-1000:]
        for ln in lines:
            try:
                rec = json.loads(ln)
            except Exception:
                continue
            if not isinstance(rec, dict) or "text" not in rec:
                continue
            _SEQ += 1
            rec["id"] = _SEQ
            rec.setdefault("ts", time.time())
            rec.setdefault("level", "info")
            _BUF.append(rec)
    except Exception:
        pass


def _trim_file():
    p = log_path()
    try:
        lines = p.read_text("utf-8", errors="replace").splitlines()
        if len(lines) > _KEEP_FILE_LINES:
            p.write_text("\n".join(lines[-_KEEP_FILE_LINES:]) + "\n", "utf-8")
    except Exception:
        pass


def log(level: str, text: str):
    global _SEQ
    text = str(text or "").rstrip()
    if not text:
        return
    if level not in ("info", "warn", "error"):
        level = "info"
    rec = {"ts": time.time(), "level": level, "text": text[:6000]}
    with _LOCK:
        _ensure_loaded()
        _SEQ += 1
        item = {"id": _SEQ, **rec}
        _BUF.append(item)
        try:
            p = log_path()
            p.parent.mkdir(parents=True, exist_ok=True)
            if p.exists() and p.stat().st_size > _MAX_FILE_BYTES:
                _trim_file()
            with open(p, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except Exception:
            pass
    return item


def tail(after: int = 0, limit: int = 300, errors_only: bool = False):
    with _LOCK:
        _ensure_loaded()
        items = list(_BUF)
        seq = _SEQ
    if after > 0:
        items = [r for r in items if r["id"] > after][:limit]
    else:
        items = items[-limit:]
    if errors_only:
        items = [r for r in items if r["level"] == "error"]
    return {"lines": items, "last": seq}


class _Tee:
    def __init__(self, orig, level):
        self._orig = orig
        self._level = level
        self._pending = ""

    def write(self, s):
        try:
            self._orig.write(s)
        except Exception:
            pass
        try:
            if isinstance(s, str):
                self._pending += s
                while "\n" in self._pending:
                    line, self._pending = self._pending.split("\n", 1)
                    line = line.rstrip()
                    if line:
                        log(self._level, line)
        except Exception:
            pass
        return len(s)

    def flush(self):
        try:
            self._orig.flush()
        except Exception:
            pass

    def __getattr__(self, name):
        return getattr(self._orig, name)


class _LogHandler(logging.Handler):
    def emit(self, record):
        try:
            msg = record.getMessage()
            lvl = "error" if record.levelno >= logging.ERROR else "warn" if record.levelno >= logging.WARNING else "info"
            if record.exc_info:
                msg += "\n" + "".join(traceback.format_exception(*record.exc_info)).rstrip()
            name = record.name or ""
            prefix = "" if name in ("", "root", "uvicorn.error") else f"{name}: "
            log(lvl, prefix + msg)
        except Exception:
            pass


def install():
    global _INSTALLED, _CRASH_FILE
    _ensure_loaded()
    if _INSTALLED:
        return
    _INSTALLED = True
    try:
        if not faulthandler.is_enabled():
            cp = crash_path()
            cp.parent.mkdir(parents=True, exist_ok=True)
            if cp.exists() and cp.stat().st_size > 200_000:
                cp.write_text("", "utf-8")
            f = open(cp, "a", encoding="utf-8", buffering=1)
            f.write(f"\n=== Goldcut start {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n")
            faulthandler.enable(file=f)
            _CRASH_FILE = f
    except Exception:
        pass
    try:
        if sys.stdout is not None and not isinstance(sys.stdout, _Tee):
            sys.stdout = _Tee(sys.stdout, "info")
        if sys.stderr is not None and not isinstance(sys.stderr, _Tee):
            sys.stderr = _Tee(sys.stderr, "error")
    except Exception:
        pass
    try:
        prev_hook = sys.excepthook

        def _ex_hook(t, v, tb):
            try:
                log("error", "Необработанное исключение: " + "".join(traceback.format_exception(t, v, tb)).strip())
            except Exception:
                pass
            try:
                prev_hook(t, v, tb)
            except Exception:
                pass

        sys.excepthook = _ex_hook

        def _th_hook(args):
            try:
                tname = getattr(args.thread, "name", "?")
                log("error", f"Исключение в потоке {tname}: " + "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)).strip())
            except Exception:
                pass

        threading.excepthook = _th_hook
    except Exception:
        pass
    try:
        h = _LogHandler()
        h.setLevel(logging.WARNING)
        root = logging.getLogger()
        root.addHandler(h)
        if root.level == logging.NOTSET or root.level > logging.WARNING:
            root.setLevel(logging.WARNING)
    except Exception:
        pass
