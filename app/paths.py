import sys
from pathlib import Path


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


PACKAGE_DIR = Path(__file__).resolve().parent


def app_dir() -> Path:
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return PACKAGE_DIR.parent


def static_dir() -> Path:
    if is_frozen():
        return Path(sys._MEIPASS) / "app" / "static"
    return PACKAGE_DIR / "static"


APP_DIR = app_dir()
DATA_DIR = APP_DIR / "data"
WORK_DIR = DATA_DIR / "work"
TMP_DIR = DATA_DIR / "tmp"
CACHE_DIR = DATA_DIR / "cache"
DB_PATH = DATA_DIR / "app.db"
ENV_PATH = APP_DIR / ".env"
DEFAULT_OUTPUT_DIR = APP_DIR / "output"
