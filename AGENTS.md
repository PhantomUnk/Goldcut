# AGENTS.md — Rules for AI coding agents (Goldcut)

## What this repo is
Goldcut is a native Windows desktop app (pywebview/WebView2 frameless window, FastAPI + uvicorn, SQLite, vanilla HTML/CSS/JS without build step or CDN) packaged to a portable Windows `.exe` via PyInstaller. It transcribes gaming recordings locally with faster-whisper, segments and rates scenes via LLM, lets the owner review/edit the cut, renders one `final.mp4` and (only after explicit UI confirmation) recycles source files into the Windows Recycle Bin.

## Read first (do not explore from scratch blindly)
1. [ARCHITECTURE.md](ARCHITECTURE.md) — runtime threads, module DAG, complete file map, end-to-end flows.
2. `docs/` — [API.md](docs/API.md), [DATA_MODEL.md](docs/DATA_MODEL.md), [FRONTEND.md](docs/FRONTEND.md), [BUILDING.md](docs/BUILDING.md).
3. Relevant module code. Keep these docs updated in the same change whenever you change routes, DB schema/columns, module responsibilities, settings keys or build scripts.

## Architecture & layering rules
- **Strict import DAG at top level**: `worker.py` must never import `server.py`; `rating.py` must never import `pipeline.py`; shared low-level domain helpers belong in `batches.py` (or lower modules: `db.py`, `paths.py`, `settings.py`). Put shared DB/domain queries in low modules — never pull HTTP-layer helpers into worker.
- **HTTP handlers never block on heavy jobs**: `server.py` validates input, mutates SQLite, enqueues via `worker.enqueue(kind, ...)` and returns. Analysis and LLM file rating run in worker pool slots; rate/rerank/render/editor_render run sequentially on the worker thread. Durable state lives in SQLite so restart recovery (`Worker.recover`) works.
- **SQLite conventions**: add new columns to BOTH `db.SCHEMA` and `db._ensure_columns` (idempotent `ALTER TABLE`). Use `db.query` / `db.query_one` / `db.execute` / `db.tx()`. `db.query` returns plain `dict`s. Resolve `paths.DB_PATH` dynamically (tests monkeypatch `paths.*`).
- **Minimal dependencies**: stdlib + packages already pinned in `requirements.txt` (FastAPI, uvicorn, pywebview, pystray, Pillow, pythonnet, faster-whisper, ctranslate2, numpy, av, onnxruntime, huggingface_hub, tokenizers, nvidia cu12 wheels). Adding a new package requires strong justification and pinned update of `requirements.txt` (and PyInstaller config if native/hidden imports). Never exclude `PIL` in `app.spec` (tray needs Pillow).
- **Code style**: minimal comments (only non-obvious WHY), no long docstrings for trivial helpers, no speculative abstractions or unused backwards-compatibility shims — delete unused code cleanly. Do not mix unrelated refactors into bug fixes.

## Media & subprocess rules
- ffmpeg/ffprobe via **argument lists, `shell=False`**, always with Windows `CREATE_NO_WINDOW` (`media._flags()` or explicit flags) — otherwise console windows flash from the windowed exe. Use bundled 7.1.1 in `tools/ffmpeg/bin` (looked up first) rather than newer PATH ffmpeg on driver <610.
- Concat lists: UTF-8 text, absolute paths with forward slashes. Temp render files go under `paths.TMP_DIR` and are deleted in `finally`.
- Editor replaces `final.mp4` atomically (`replace_retry` + `FILE_SHARE_DELETE` reading) with `final.prev.mp4` backup — preserve this contract.

## Frontend rules (`app/static/`)
- Strings in **both** `I18N.ru` and `I18N.en` with matching `{placeholders}`. **Never use em dash `—` in UI strings** (use `·`, `-` or `:`). Escape dynamic text with `esc()` before putting it in `innerHTML`.
- No CDN links, external fonts or scripts. Use CSS variables (`--surface`, `--accent`, etc.) so all 12 themes work; check both a dark theme and light theme (`paper` or `gold-light`) for contrast. Give new buttons `data-tip` tooltips with `tip.*` strings in both locales.
- `style.css` has CRLF line endings and appended overrides at the bottom — single-line edits or appended rules are safest. Follow existing `edPushUndo()` before / `edAfterChange()` after pattern for every editor mutation.
- Do not edit `legacy/` if a local copy exists (it is not part of the public repo).

## Secrets & source safety
- API keys live **only in `.env`** (gitignored) or process env. Never store keys in SQLite JSON, never log them, never return raw keys from `/api/settings` (only boolean flags like `provider_keys`). Keep values in `.env.example` empty.
- Owner source videos are untouchable: never modify, move, rename or hard-delete them, and never copy them into the repo. Deletion only via `cleanup.recycle_files` (Windows Recycle Bin) after explicit UI confirmation (`confirm=true`). Never commit videos/audio (`*.mp4`, `*.wav`, …), `data/`, `output/`, `.env`, `tools/` or build outputs.

## Verification workflow (run after changes)
1. From repo root run:
   - `.venv/Scripts/python.exe scripts/check_project.py` (on Windows with project venv, or `python scripts/check_project.py`)
   - It checks Python/spec syntax, zero top-level import cycles, JS syntax (if node on PATH), I18N ru/en key & placeholder parity + em dash ban, no CDN and empty keys in `.env.example`. It must pass before committing.
2. Backend changes: smoke-test endpoints on an **isolated temp copy of a DB** with `paths.DATA_DIR`, `paths.DB_PATH`, `paths.WORK_DIR`, `paths.TMP_DIR`, `paths.CACHE_DIR`, `paths.ENV_PATH` monkeypatched to a temp dir and `server.worker.start = lambda: None` (or stub worker) so real user data and LLM APIs are never touched. Clean up temp dirs afterwards.
3. LLM calls in tests must be **mocked** — never spend real API credits without explicit owner approval. Avoid heavy Whisper runs on full multi-hour recordings unless required; test with short `-ss`/`-t` clips in a temp folder and delete them.
4. Rebuilding the exe (`build.bat`): it self-creates `.venv` and installs `requirements-dev.txt` + FFmpeg if missing, refuses to run while `Goldcut.exe` is open, and enforces a post-build `Goldcut.exe --verify-build` gate (never smoke-test frozen exe only with `--no-window` — it skips importing `webview`). Output is `dist/Goldcut/Goldcut.exe`.
5. Installer (`build_installer.bat` / `installer/Goldcut.iss`): builds `release/GoldcutSetup.exe` via Inno Setup. **Never remove the `Excludes` guard** for `.env`, `data` and `output` in `Goldcut.iss` — otherwise developer API keys or DB could be packed into a public Release installer. Keep default install dir user-writable (`{localappdata}\Programs\Goldcut`) because the app writes `data/` and `output/` next to `Goldcut.exe`. Do not commit `dist/` or `release/` — upload `GoldcutSetup.exe` to GitHub Releases.
6. Commits: create clean commits on local branches; never commit secrets or binaries; never push to remote unless the user explicitly asks.
