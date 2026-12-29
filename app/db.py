import sqlite3
import threading
import time
from contextlib import contextmanager

from . import paths

_lock = threading.RLock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS batches (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'draft',
  settings_json TEXT NOT NULL DEFAULT '{}',
  target_minutes REAL NOT NULL DEFAULT 15,
  quality_preset TEXT NOT NULL DEFAULT 'quality',
  stage TEXT NOT NULL DEFAULT '',
  stage_detail TEXT NOT NULL DEFAULT '',
  progress REAL NOT NULL DEFAULT 0,
  pending_task TEXT NOT NULL DEFAULT '',
  error TEXT,
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL,
  uploaded_at REAL,
  archived_at REAL,
  output_dir TEXT,
  upload_url TEXT,
  freed_bytes INTEGER
);
CREATE TABLE IF NOT EXISTS files (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  batch_id INTEGER NOT NULL REFERENCES batches(id) ON DELETE CASCADE,
  path TEXT NOT NULL,
  name TEXT NOT NULL,
  size INTEGER NOT NULL DEFAULT 0,
  mtime REAL NOT NULL DEFAULT 0,
  duration REAL,
  fps REAL,
  width INTEGER,
  height INTEGER,
  audio_tracks INTEGER,
  tracks_json TEXT NOT NULL DEFAULT '[]',
  roles_json TEXT NOT NULL DEFAULT '[]',
  gains_json TEXT NOT NULL DEFAULT '[]',
  mode TEXT,
  status TEXT NOT NULL DEFAULT 'pending',
  stage TEXT NOT NULL DEFAULT '',
  stage_detail TEXT NOT NULL DEFAULT '',
  progress REAL NOT NULL DEFAULT 0,
  error TEXT,
  rating_error TEXT,
  order_idx INTEGER NOT NULL DEFAULT 0,
  created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS scenes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
  idx INTEGER NOT NULL,
  start_sec REAL NOT NULL,
  end_sec REAL NOT NULL,
  duration REAL NOT NULL,
  score REAL,
  type TEXT,
  title TEXT,
  summary TEXT,
  keep_auto INTEGER NOT NULL DEFAULT 0,
  keep_user INTEGER
);
CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  batch_id INTEGER,
  ts REAL NOT NULL,
  level TEXT NOT NULL DEFAULT 'info',
  message TEXT NOT NULL
);
"""


def now() -> float:
    return time.time()


def init_db():
    paths.DATA_DIR.mkdir(parents=True, exist_ok=True)
    with _lock, _connect() as c:
        c.executescript(SCHEMA)
        _ensure_columns(c)


def _ensure_columns(c):
    cols = {r[1] for r in c.execute("PRAGMA table_info(files)").fetchall()}
    if "stage_detail" not in cols:
        c.execute("ALTER TABLE files ADD COLUMN stage_detail TEXT NOT NULL DEFAULT ''")
    for name in ("tracks_json", "roles_json", "gains_json"):
        if name not in cols:
            c.execute(f"ALTER TABLE files ADD COLUMN {name} TEXT NOT NULL DEFAULT '[]'")
    scols = {r[1] for r in c.execute("PRAGMA table_info(scenes)").fetchall()}
    for name, ddl in (
        ("hook", "TEXT"),
        ("hook_start", "REAL"),
        ("hook_end", "REAL"),
        ("score_llm", "REAL"),
        ("features_json", "TEXT"),
    ):
        if name not in scols:
            c.execute(f"ALTER TABLE scenes ADD COLUMN {name} {ddl}")
    bcols = {r[1] for r in c.execute("PRAGMA table_info(batches)").fetchall()}
    if "target_mode" not in bcols:
        c.execute("ALTER TABLE batches ADD COLUMN target_mode TEXT NOT NULL DEFAULT 'manual'")
    if "pending_task" not in bcols:
        c.execute("ALTER TABLE batches ADD COLUMN pending_task TEXT NOT NULL DEFAULT ''")


@contextmanager
def _connect():
    c = sqlite3.connect(paths.DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


@contextmanager
def tx():
    with _lock, _connect() as c:
        yield c


def query(sql, params=()):
    with _lock, _connect() as c:
        return [dict(r) for r in c.execute(sql, params).fetchall()]


def query_one(sql, params=()):
    rows = query(sql, params)
    return rows[0] if rows else None


def execute(sql, params=()):
    with _lock, _connect() as c:
        return c.execute(sql, params).lastrowid


def log_event(batch_id, message, level="info"):
    try:
        execute(
            "INSERT INTO events(batch_id, ts, level, message) VALUES(?,?,?,?)",
            (batch_id, now(), level, message),
        )
    except Exception:
        pass
    try:
        from . import logs

        logs.log(level, (f"#{batch_id} " if batch_id is not None else "") + str(message))
    except Exception:
        pass
