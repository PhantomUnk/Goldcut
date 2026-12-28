# Goldcut

> *Hours of gameplay in. Minutes of gold out.*

**English** · [Русский](README.ru.md)

## Navigation

- [For Users](#for-users)
- [For Developers](#for-developers)
- [Documentation](#documentation)
- [License](#license)

---

## For Users

### What is Goldcut?

Goldcut is a free Windows program that turns a long gaming recording into one short highlight video. For example, you record 50 minutes with friends — Goldcut listens to the video, finds the funny and exciting moments, lets you look over them, and glues the best parts into a single `final.mp4`.

It does the boring work for you:
- cuts the long video into scenes and rates them from 0 to 10;
- writes short titles for the scenes;
- picks the best scenes automatically to fit a chosen length (15 minutes by default);
- renders the final video with clean sound (no need to set up OBS, Premiere or anything else);
- lets you trim and reorder the result in a simple built-in editor;
- can send the original huge recording to the Recycle Bin when you are done so your disk is free again.

Everything runs in one simple window on your PC. You do not need Python, FFmpeg, a browser or any other programs.

### How to install (step by step)

You need Windows 10 or Windows 11 (64-bit). No administrator rights needed.

1. Open the **Releases** section on the right side of this GitHub page.
2. Download the file **`GoldcutSetup.exe`** (about 1.1 GB). Do **not** download the "Source code" archives — those are only for programmers.
3. Double-click `GoldcutSetup.exe`.
   - If Windows shows a blue window saying **"Windows protected your PC"**, click **"More info"**, then **"Run anyway"**. This happens because the app does not have a paid Microsoft certificate; it is completely normal for small free apps.
4. In the installer window click **Next** → leave the folder as it is (or choose another one) → **Next** → **Install**.
5. Wait 1–3 minutes (the installer unpacks all the libraries it needs by itself). Click **Finish** — Goldcut can start right away.
6. A **Goldcut** shortcut appears on your Desktop and in the Start Menu.

What the installer puts inside for you, so you never think about it:
- the program itself;
- all the libraries, including CUDA support for NVIDIA video cards;
- the video tool **FFmpeg 7.1.1**;
- **WebView2 Runtime** (installed automatically if your Windows is missing it).

Two small things to know:
- The installer needs about **3 GB** of free disk space.
- On the **first** transcription Goldcut downloads its speech recognition model once (~1.6 GB) from the internet and keeps it. After that, you can work offline.

### First launch: add your AI key (optional, but recommended)

Goldcut uses an AI service to rate scenes and write titles. You can add your key like this:

1. Open the **Настройки / Settings** tab in the top bar.
2. Choose a provider (the easiest is **DeepSeek**; OpenAI, Anthropic, OpenRouter or your own API also work).
3. Take an API key from the provider's personal account page (for DeepSeek — in its website dashboard after signing up and topping up a few cents/dollars).
4. Paste the key into the key field, click **Save**, then **Test key**.
5. The key is stored only in your own `.env` file next to the program and is sent only to the provider you chose.

**No key? It still works.** Without a key Goldcut will still transcribe, cut scenes and render a video — the scenes just won't have scores/titles until you add a key and click **Rate scenes** («Оценить сцены»).

### How to make a highlight video (6 easy steps)

1. **Create a video project.** On the **Видео / Videos** tab click **+ Новая партия**, or simply drag your recording file straight into the Goldcut window.
2. **Wait for analysis.** You will see a progress bar. On the very first run the speech model is downloaded once (~1.6 GB). A 1-hour recording takes about 3–5 minutes on an NVIDIA GPU and a bit longer on CPU. Progress is saved — nothing is lost if you close the app.
3. **Look at the scenes.** Goldcut shows a list of scenes with time, duration, score (0–10), type and short description.
   - The best scenes are already ticked automatically to fit the **target length** at the top (default 15 minutes — change it to whatever you want).
   - You can tick or untick any scene by hand, or press **«Оставить всё»** / **«Снять всё»**.
   - If you changed your AI key, model or prompt — press **«Оценить заново»** to re-rate scenes.
4. **Build the final video.** Click the big button in the bottom-left corner (**«Собрать итог»**) and wait. When it finishes, press **«Открыть папку»** — your result is `final.mp4` inside the `output\<your video name>\` folder.
5. **Optional: tidy up in the Editor.** Open the **Редактор / Editor** tab. Play the video, move the timeline cursor, press **`S`** to cut the clip at the cursor, press **`Del`** to remove the highlighted piece, press **`Ctrl+Z`** to undo, use **`J` / `L`** for slower/faster playback, **`M`** to place a flag/marker, then press **«Пересобрать итог»**. The old version is kept as `final.prev.mp4` just in case.
6. **Done?** Press **«Отметить как опубликованное»** if you want to mark the video as published. When you no longer need the huge originals, press **«Удалить исходники в корзину…»** — they are moved to the **Windows Recycle Bin** (so you can still restore them if you change your mind).

### Helpful things to know

- **Where is my finished video?** In the `output\<video name>\final.mp4` folder inside the program folder. The easiest way: click **«Открыть папку»** on the result card.
- **I clicked X, but the program is still in the tray.** Goldcut hides to the system tray (the small icon near the clock) to stay quick. Right-click the tray icon → **«Выйти»** to quit completely. You can turn this off in Settings.
- **Where does Goldcut keep its files?** By default the app is installed to `C:\Users\<you>\AppData\Local\Programs\Goldcut`. Inside there are `data\` (database, cache) and `output\` (your final videos).
- **How to uninstall.** Windows Settings → Apps → Installed apps → **Goldcut** → **Uninstall**. Your finished videos and project database are not deleted — they stay in the install folder.
- **No internet?** Transcription, cutting and rendering work offline (after the model is downloaded once). Only AI scene rating needs the internet.
- **Without an NVIDIA card** everything still works — transcription simply runs on the CPU, slower.
- **Is my recording safe?** Yes. Goldcut never changes, moves or copies your source videos into itself, and the only way a recording leaves your PC is when you personally press "Delete sources to Recycle Bin". Speech is transcribed locally on your computer; only short text excerpts of scenes go to your chosen AI provider for rating.
- **Interface language and look.** Top-left theme switcher: 10 themes (dark and light), 3 layouts (Console / Stack / Filmstrip), Russian and English UI, adjustable UI scale.

---

## For Developers

### Architecture at a glance

Goldcut is a single-process Windows desktop app with zero frontend build tooling:

- **UI shell:** `pywebview` on the WebView2 engine — a frameless native window with a custom JS header bridge (`JsApi`) for native file dialogs, drag-and-drop paths and window controls.
- **Backend:** FastAPI + uvicorn bound to `127.0.0.1` (35 JSON endpoints, HTTP Range streaming for `final.mp4` with Windows `FILE_SHARE_DELETE` so rebuilds can swap the file while it plays).
- **Jobs:** one `Worker` thread (`worker.py`) runs `rate` / `render` / `editor_render` jobs sequentially and dispatches `analyze` jobs to a 1–3 thread pool (each slot gets its own Whisper model instance when VRAM allows, otherwise a shared model under a lock with automatic CPU fallback).
- **State:** SQLite (`data/app.db`) is the single source of truth; HTTP handlers only mutate DB rows and enqueue jobs. Interrupted jobs recover on restart (`Worker.recover`).
- **Pipeline:** ffprobe probe → 16 kHz mono WAV extraction → faster-whisper (CUDA or CPU) → 15–150 s scenes snapped to phrase boundaries and quiet spots → audio features (laughter, voice overlap, loud speech/game envelopes, optional motion) → LLM rating with prompt v5 (`PROMPT_VERSION = 5`) and verbatim hook quote matching → optional second-pass rerank → diversity-aware autoselect under manual/auto runtime target → NVENC/x264 clip render with content-addressed cache → 2-pass `loudnorm` final assembly.
- **Editor:** non-destructive overlay on the existing `final.mp4` timeline (cuts stored as parts, Draft preview skips disabled parts, rebuild cuts from cached clips or sources and atomically replaces `final.mp4` with a `final.prev.mp4` backup).
- **Cleanup:** source videos are moved to the Windows Recycle Bin via `SHFileOperationW` with `FOF_ALLOWUNDO` only after explicit user confirmation.
- **Frontend:** one classic `app.js` (no bundler, no npm, no CDN), plain CSS with 10 themes via `[data-theme]`, hash routing (`#/`, `#/batch/<id>`, `#/editor/<id?>`, `#/settings`, `#/dev`), 444-key `I18N` ru/en dictionary, polling every 1.2 s while jobs run.

Top-level internal imports form a strict **acyclic DAG** (checked by `scripts/check_project.py`): `worker` and `rating` never import `server`; `rating` never imports `pipeline`; shared low-level domain helpers live in `app/batches.py`. Full details, Mermaid diagrams and per-file map: [ARCHITECTURE.md](ARCHITECTURE.md).

### Tech stack

| Layer | What is used |
|---|---|
| Window / dialogs / tray | pywebview 6.2 (WebView2, WinForms), pythonnet 3.2, pystray, Pillow |
| HTTP backend | FastAPI 0.168, uvicorn 0.58, SQLite (stdlib `sqlite3`) |
| Speech recognition | faster-whisper 1.2.1, ctranslate2 4.9, CUDA 12 wheels (`nvidia-cublas/cuda-nvrtc/cudnn-cu12`) with CPU fallback, huggingface_hub (model download) |
| Media | FFmpeg 7.1.1 (`ffmpeg.exe` + `ffprobe.exe`), `av`, `numpy`, `onnxruntime`; NVENC on NVIDIA, libx264 fallback |
| Frontend | Vanilla HTML/CSS/JS, zero dependencies |
| Packaging | PyInstaller 6.22 (`app.spec`, onedir windowed), Inno Setup 6 (`.iss` compiler) |

### Repository layout

```text
Goldcut/
├── app/
│   ├── __main__.py       # CLI (--no-window/--port/--verify-build), uvicorn thread, WebView2 window, tray
│   ├── server.py         # FastAPI app + 35 HTTP endpoints, Range streaming, settings patch rules
│   ├── worker.py         # Job queue/threads: analyze pool, rate, render, editor_render, restart recovery
│   ├── batches.py        # Low-level domain helpers (workdir, file_scenes, status refresh, output meta)
│   ├── pipeline.py       # Scene assembly, features, target runtime, autoselect, resegment from cache
│   ├── scenes.py         # Pure scene math: 15-150 s split, phrase/quiet boundary snap, autoselect
│   ├── rating.py         # LLM providers, prompt v5, rating/rerank caches, hook quote matching
│   ├── transcribe.py     # faster-whisper wrapper: CUDA DLL registration, model slots, CPU fallback
│   ├── features.py       # Audio/motion envelopes and per-scene bonus
│   ├── media.py          # ffmpeg/ffprobe runner (CREATE_NO_WINDOW), probe, wav, NVENC args, loudnorm
│   ├── editor.py         # Clip cache keys/cutting, editor state, thumbs, waveform peaks
│   ├── db.py             # SQLite DDL, additive column migrations, connections/transactions, events
│   ├── settings.py       # Defaults, migrations, .env read/write, LLM provider configs
│   ├── paths.py          # Dev vs frozen exe paths (data/output next to exe when frozen)
│   ├── cleanup.py        # Windows Recycle Bin wrapper (SHFileOperationW, FOF_ALLOWUNDO)
│   ├── logs.py / notify.py / tray.py / dialogs.py
│   └── static/           # index.html, app.js, style.css, icon.png/icon.ico (no build step)
├── scripts/
│   ├── check_project.py  # Offline health gate (syntax, import DAG, I18N, em dash, CDN, .env.example)
│   ├── get_ffmpeg.py     # Installs pinned FFmpeg 7.1.1 into tools/ffmpeg/bin (download or --from)
│   └── make_icon.py      # Converts app/static/icon.png to icon.ico
├── installer/Goldcut.iss # Inno Setup definition (per-user install, WebView2 auto-install, Excludes guard)
├── docs/                 # API.md, DATA_MODEL.md, FRONTEND.md, BUILDING.md
├── ARCHITECTURE.md       # Architecture & file map entry point
├── AGENTS.md             # Rules for AI coding agents
├── app.spec              # PyInstaller spec (APP_NAME env, strict collect_all)
├── build.bat             # Self-bootstrapping app build + post-build --verify-build gate
├── build_installer.bat   # Builds app (optional) + compiles release/GoldcutSetup.exe
├── requirements.txt / requirements-dev.txt / .env.example
├── run.py / start.bat
```

### Getting started (from source)

Requirements: **Windows 10/11 x64**, **Python 3.13 x64** (on PATH as `python` or via `py` launcher). Optional: **Node.js** (enables JS syntax + I18N checks in `check_project.py`), **Inno Setup 6** (needed only to build the installer — `build_installer.bat` installs it via `winget` automatically). NVIDIA GPU is optional; CPU fallback is automatic.

**Fastest path — let `build.bat` set everything up:**

```bat
build.bat
```

It creates `.venv` if missing, installs `requirements-dev.txt` into it, downloads FFmpeg 7.1.1 into `tools/ffmpeg/bin`, runs PyInstaller, and verifies the built exe. You never need to prepare Python packages manually.

**Manual dev setup:**

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
python scripts\get_ffmpeg.py          :: or --from <local ffmpeg folder or zip>
start.bat                             :: runs .venv\Scripts\python.exe -m app
```

Useful run flags (work both from source and from the built exe):

```bat
python -m app                          :: normal window
python -m app --no-window --port 8899  :: headless server only (API / CDP testing)
python -m app --verify-build --verify-out verify.json
```

`--verify-build` imports `webview`, `faster_whisper`, `ctranslate2`, `av`, `onnxruntime`, `pystray`, `PIL`, `fastapi`, `uvicorn`, `tokenizers`, `huggingface_hub`, `clr` and checks bundled `ffmpeg`/`ffprobe` plus static files, then exits with code 0/2 and writes a JSON report. **Do not smoke-test a frozen exe only with `--no-window`**: `__main__.py` imports `webview` after the `--no-window` early return, so a build missing `webview` looks fine in `--no-window` mode and crashes in windowed mode. This exact bug is why `--verify-build` exists and is wired into `build.bat`.

### API keys in development

Paste a key in the app's **Settings** page (it is written to `.env` next to the app/exe), or copy `.env.example` to `.env` and fill `DEEPSEEK_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENROUTER_API_KEY`, `CUSTOM_API_KEY`. Secrets are stripped from SQLite JSON and never returned by `/api/settings` (only boolean `provider_keys` / `llm_key_set` flags). `.env` is gitignored — keep it that way.

### Building releases

**Portable app folder:**

```bat
build.bat
```

- Output: **`dist\Goldcut\Goldcut.exe`** inside `dist\Goldcut\` (~2.7 GB unpacked, mostly CUDA DLLs + bundled FFmpeg). The whole folder is portable (`data/` and `output/` are created next to the exe).
- `build.bat` refuses to run while `Goldcut.exe` is open, preserves/restores `dist\Goldcut\{data,output,.env}` around PyInstaller `--clean`, fails the build if any required Python package is missing (`app.spec` is strict — no silent `collect_all` swallowing), and runs the `--verify-build` gate at the end.
- Output name comes from `APP_NAME` env var (default `Goldcut` in this repo's `build.bat`, `app.spec` reads it).

**Windows installer (`GoldcutSetup.exe`):**

```bat
build_installer.bat               :: rebuilds app, then compiles installer
build_installer.bat --skip-build  :: packages existing dist\Goldcut only
```

- Compiles `installer/Goldcut.iss` with Inno Setup 6 into **`release\GoldcutSetup.exe`** (LZMA2/max, ~1.1 GB).
- Release version is `#define MyAppVersion` at the top of `installer/Goldcut.iss` — bump it before a release.
- Installer design (see `installer/Goldcut.iss`):
  - `PrivilegesRequired=lowest`, default `DefaultDirName={localappdata}\Programs\Goldcut` — the app writes `data/` and `output/` next to `Goldcut.exe`, so the install folder must stay user-writable without admin rights.
  - English + Russian wizard; Start Menu + optional Desktop shortcut; launches the app after install; uninstaller keeps user `data/` and `output/`.
  - `CurStepChanged(ssPostInstall)` checks WebView2 registry key `{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}` (`pv`) under HKLM32/HKLM64/HKCU and, if missing, downloads Microsoft's official Evergreen bootstrapper (`LinkId=2124703`) and runs `/silent /install` (bilingual offline hint on failure).
  - `[Files] Excludes: ".env,.env.*,data,output,data\*,output\*"` — **security invariant, never remove it**: `build.bat` preserves `data/` and `.env` inside `dist\Goldcut`, and they must never end up in a public installer.
- `dist/`, `build/`, `release/`, `.venv/`, `tools/` are all gitignored. Publish only `release\GoldcutSetup.exe` as a **GitHub Release asset**; never commit binaries or build outputs.

### Quality gate & testing

Run before every commit (offline, no network, no DB writes):

```bat
.venv\Scripts\python.exe scripts\check_project.py
```

Checks: Python and `app.spec` AST syntax; zero top-level internal import cycles; `node --check` on `app/static/app.js`; `I18N` ru/en key parity, `{placeholder}` parity and **no em dash `—` in UI strings**; no CDN scripts/styles; API key values empty in `.env.example`.

Testing rules for contributors and AI agents:

- **Backend:** run against a temporary copy of `app.db` with `paths.DATA_DIR / DB_PATH / WORK_DIR / TMP_DIR / CACHE_DIR / ENV_PATH` monkeypatched to a temp dir and `server.worker.start = lambda: None` — never touch a real user database or live `output/`.
- **LLM:** mock provider calls in tests; never spend real API credits without explicit intent.
- **Media:** use short synthetic clips (ffmpeg `lavfi` testsrc / sine) in a temp folder instead of full recordings, and clean up afterwards.
- **Editor/UI:** CDP against headless Edge/Chrome with `--no-window` server works well; UI strings/tooltips/theme contrast should be checked on both a dark theme and light `paper` theme.

### Coding conventions

- **Layering:** `worker.py` / `rating.py` must never import `server.py`; `rating.py` must never import `pipeline.py`; shared domain helpers belong in `app/batches.py` (or lower: `db.py`, `paths.py`, `settings.py`). `scripts/check_project.py` enforces the DAG.
- **UI:** every new visible string goes into **both** `I18N.ru` and `I18N.en` with matching placeholders; no long dash `—` in UI strings (use `·`, `-` or `:`); escape all dynamic text with `esc()`; use CSS variables (`--surface`, `--accent`, …) so all 10 themes work; add `data-tip` tooltips to new buttons.
- **ffmpeg/subprocess:** argument lists only (`shell=False`), always `creationflags=CREATE_NO_WINDOW` (`media._flags()`), temp files under `paths.TMP_DIR` removed in `finally`.
- **Safety:** owner/source videos are never modified, moved or copied; deletion only through `cleanup.recycle_files` (Windows Recycle Bin) after explicit UI confirmation. Secrets only in `.env`; never log or return raw keys.
- **Docs sync:** changing routes, DB schema/columns, module responsibilities or settings keys requires updating `ARCHITECTURE.md` / `docs/*` (and `SPEC`/`AGENTS` equivalents if present) in the same change.
- **Style:** minimal comments (only non-obvious *why*), no speculative abstractions, no unused backwards-compatibility shims; keep changes focused.

### Documentation

| Document | What it covers |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Runtime topology, Mermaid module DAG, full file-by-file map, end-to-end flows, safety invariants |
| [docs/API.md](docs/API.md) | All 35 HTTP endpoints, payloads, response shapes, polling contracts |
| [docs/DATA_MODEL.md](docs/DATA_MODEL.md) | SQLite schema + migrations, settings/`.env`, disk layout, cache key formulas, `scenes.json` |
| [docs/FRONTEND.md](docs/FRONTEND.md) | SPA sections, hash routes, UI primitives, editor `ED` model deep dive |
| [docs/BUILDING.md](docs/BUILDING.md) | Clean-clone setup, ffmpeg notes, `.exe`/installer build, release checklist, troubleshooting |
| [AGENTS.md](AGENTS.md) | Rules and verification workflow for AI coding agents |

---

## License

No license file is included in this repository yet; all rights reserved by the author unless a license file is added.
