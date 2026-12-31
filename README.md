# Goldcut

**English** · [Русский](README.ru.md)

## Navigation

- [For Users](#for-users)
- [For Developers](#for-developers)
- [Documentation](#documentation)
- [License](#license)

---

## For Users

### What is Goldcut?

Goldcut is a free Windows program that turns a long gaming (and not only) recording into one short highlight video. For example, you played with friends for 50 minutes and recorded it on video — Goldcut "listens" to the recording, finds the funny and exciting moments, lets you look over them, and glues the best parts into a single file.

What the program does by itself:

- cuts the long video into scenes and rates each one from 0 to 10;
- invents short titles for the scenes;
- picks the best scenes by itself to fit the desired video length (15 minutes by default);
- assembles the final video with clean sound (no OBS, Premiere or settings needed);
- lets you trim and tweak the result in a simple built-in editor;

Everything runs in one ordinary window on your computer. You do not need to install Python, FFmpeg, browsers or any other programs. The installer sets everything up itself.

### Watch the promo

| English | Русский |
|---|---|
| [![Goldcut promo video (English)](promo/goldcut_promo_16x9_en.gif)](promo/goldcut_promo_16x9_en.mp4) | [![Goldcut promo video (Russian)](promo/goldcut_promo_16x9_ru.gif)](promo/goldcut_promo_16x9_ru.mp4) |
| 40 seconds, click for the full video with sound | 40 seconds, click for the full video with sound |

### How to install (step by step)

You need Windows 10 or Windows 11 (64-bit).

1. Open the **Releases** section on the right side of this GitHub page.
2. Download the file **`GoldcutSetup.exe`**
3. Double-click the downloaded `GoldcutSetup.exe`.
   - If Windows shows a blue window saying **"Windows protected your PC"**, click **"More info"**, then **"Run anyway"**. This happens because small free programs do not have a paid Microsoft certificate — it is normal.
4. In the installer window click **Next** → leave the folder as it is (or choose another one) → **Next** → **Install**.
5. Wait 1–3 minutes (the installer unpacks all the libraries it needs by itself). Click **Finish** — the program can start right away.
6. A **Goldcut** shortcut appears on your Desktop and in the Start Menu.

What the installer puts inside for you, so you never think about it:

- the program itself;
- all the libraries, including NVIDIA video card support (CUDA);
- the video tool **FFmpeg 7.1.1**;
- **WebView2 Runtime** (if your Windows is missing it — the installer downloads and installs it itself).

Small notes:

- The installation needs about **3 GB** of free disk space.
- On the **first** transcription Goldcut downloads its speech recognition model once (~1.6 GB) from the internet and keeps it. After that, you can work offline.

### First launch: add your AI key (optional, but recommended)

To let the program rate scenes and write titles by itself, you need an AI service key:

1. Open the **Settings** tab at the top of the window.
2. Choose a provider (the easiest is **DeepSeek**; OpenAI, Anthropic, OpenRouter or your own API also work).
3. Take an API key from the personal account page of the chosen service (for DeepSeek — on the website dashboard after signing up and topping up the balance by a couple of dollars).
4. Paste the key into the field, click **Save**, then **Test key**.
5. The key is stored only in your own `.env` file next to the program and is sent only to the service you chose.

> **💡 Local model — no key or internet needed?**
> Yes, you can use a local model instead of a cloud service. Choose the **Custom (OpenAI-compatible)** provider and enter the address of your local server in the **API address (base URL)** field, for example:
> - **LM Studio** — `http://localhost:1234/v1`
> - **Ollama** — `http://localhost:11434/v1`
> - **llama.cpp** / **vLLM** — your server address
>
> An API key is usually not needed for a local API (leave the field empty), and the model list is loaded automatically from the address you entered. In this mode nothing leaves your PC at all.

**No key? The program still works.** Without a key Goldcut will still transcribe the recording, cut scenes and assemble the video — the scenes just won't have scores and titles until you add a key and click **Rate scenes**.

### How to make a highlight video (6 easy steps)

1. **Create a video project.** On the **Videos** tab click **+ New batch**, or simply drag your recording file straight into the Goldcut window.
2. **Wait for analysis.** You will see a progress bar. On the very first run the speech model is downloaded once. A 1-hour recording takes about 3–5 minutes on an NVIDIA video card and a bit longer on the CPU. Progress is saved — nothing is lost if you close the program.
3. **Look at the scenes.** The program shows a list of scenes: time, duration, score (0–10), type and short description.
   - The best scenes are already ticked automatically to fit the **target runtime** at the top (default 15 minutes — change it to whatever you want).
   - You can tick or untick any scene by hand, or press **Keep all** / **Clear all**.
   - If you changed the AI key, model or prompt — press **Re-rate**.
4. **Build the final cut.** Click the big button in the bottom-left corner (**Build final**) and wait. When it finishes — press **Open folder**: your result is in `output\<your video name>\final.mp4`.
5. **Optional: tidy up in the Editor.** Open the **Editor** tab. Move the timeline cursor, press **`S`** to cut the clip at the cursor, **`Del`** to remove the highlighted piece, **`Ctrl+Z`** to undo, **`J` / `L`** for slower/faster playback, **`M`** to place a flag/marker. Then press **Rebuild final**. The old version is kept as `final.prev.mp4` just in case.

### Helpful things to know

- **Where is my finished video?** In the program install folder: `output\<video name>\final.mp4`. The easiest way: click **Open folder** on the result card.
- **I clicked X, but the program is still in the tray.** Goldcut hides to the system tray icon near the clock to stay quick. To quit completely: right-click the tray icon → **Quit**. You can turn this off in Settings.
- **Where does Goldcut keep its files?** By default the program is installed to `C:\Users\<you>\AppData\Local\Programs\Goldcut`. Inside there are `data\` (database and cache) and `output\` (your finished videos).
- **How to uninstall.** Windows Settings → Apps → Installed apps → **Goldcut** → **Uninstall**. Your finished videos and project database are not deleted — they stay in the install folder.
- **No internet?** Transcription, cutting and assembly work offline (after the model is downloaded once). Only AI scene rating needs the internet.
- **Without an NVIDIA card** everything still works — transcription simply runs on the CPU, slower.
- **Is my recording safe?** Yes. Goldcut never changes, moves or copies your sources into itself, and a recording can only be deleted by personally pressing "Delete sources to Recycle Bin". Speech is transcribed locally on your computer; only short text excerpts of scenes go to the chosen AI service for rating.
- **Language and look.** At the top there is a theme switcher: 12 themes (dark and light, dark gold by default), 3 layouts (Console / Stack / Filmstrip), Russian and English UI, adjustable interface scale.

---

## For Developers

### Architecture at a glance

Goldcut is a single-process Windows desktop app without a frontend bundler:

- **Window:** `pywebview` on the WebView2 engine — a native frameless window with a `JsApi` bridge (file dialogs, drag-and-drop paths, window buttons).
- **Backend:** FastAPI + uvicorn on `127.0.0.1` (35 JSON routes, HTTP Range for `final.mp4` with Windows `FILE_SHARE_DELETE` so a rebuild can replace the file during playback).
- **Jobs:** one `Worker` thread (`worker.py`) runs `rate` / `render` / `editor_render` sequentially, and dispatches `analyze` to a 1–3 thread pool (Whisper model slots when VRAM allows, otherwise a shared model under a lock with automatic CPU fallback).
- **State:** SQLite (`data/app.db`) is the single source of truth; HTTP handlers only change DB rows and enqueue jobs. Interrupted jobs recover on restart (`Worker.recover`).
- **Pipeline:** ffprobe → 16 kHz mono WAV extraction → faster-whisper (CUDA/CPU) → 15–150 s scenes snapped to phrase boundaries and quiet spots → audio features (laughter, voice overlap, speech/game envelopes, optional motion) → LLM rating with prompt v6 (`PROMPT_VERSION = 6`) and verbatim hook quote matching → optional second-pass `rerank` → diversity-aware autoselect under manual/auto runtime target → cached NVENC/x264 clip render → final assembly with 2-pass `loudnorm`.
- **Editor:** non-destructive layer on top of the current `final.mp4` timeline (parts, "Draft" skips disabled parts on the fly, rebuild cuts from cached clips/sources and atomically swaps `final.mp4`, keeping `final.prev.mp4`).
- **Cleanup:** source videos are sent to the Windows Recycle Bin via `SHFileOperationW` with `FOF_ALLOWUNDO` only after explicit confirmation.
- **Frontend:** one classic `app.js` (no npm, bundler or CDN), plain CSS with 12 themes via `[data-theme]`, hash routing (`#/`, `#/batch/<id>`, `#/editor/<id?>`, `#/settings`, `#/dev`), 444-key `I18N` ru/en dictionary, polling every 1.2 s while jobs run.

Top-level internal imports form a strict **acyclic DAG** (checked by `scripts/check_project.py`): `worker` and `rating` never import `server`; `rating` never imports `pipeline`; shared low-level domain helpers live in `app/batches.py`. Full file map and Mermaid diagrams: [ARCHITECTURE.md](ARCHITECTURE.md).

### Tech stack

| Layer | What is used |
|---|---|
| Window / dialogs / tray | pywebview 6.2 (WebView2, WinForms), pythonnet 3.2, pystray, Pillow |
| HTTP backend | FastAPI 0.168, uvicorn 0.58, SQLite (stdlib `sqlite3`) |
| Speech recognition | faster-whisper 1.2.1, ctranslate2 4.9, CUDA 12 wheels (`nvidia-cublas/cuda-nvrtc/cudnn-cu12`) with CPU fallback, huggingface_hub (model download) |
| Media | FFmpeg 7.1.1 (`ffmpeg.exe` + `ffprobe.exe`), `av`, `numpy`, `onnxruntime`; NVENC on NVIDIA, libx264 fallback |
| Frontend | Vanilla HTML/CSS/JS, zero dependencies |
| Packaging | PyInstaller 6.22 (`app.spec`, onedir windowed), Inno Setup 6 |

### Repository layout

```text
Goldcut/
├── app/
│   ├── __main__.py       # CLI (--no-window/--port/--verify-build), uvicorn thread, WebView2 window, tray
│   ├── server.py         # FastAPI + 35 routes, Range streaming, settings PATCH rules
│   ├── worker.py         # Queue/threads: analyze pool, rate, render, editor_render, recover after restart
│   ├── batches.py        # Low-level domain helpers (workdir, file_scenes, status, output meta)
│   ├── pipeline.py       # Scene assembly, features, target runtime, autoselect, resegment from cache
│   ├── scenes.py         # Pure scene math: 15-150 s, phrase/quiet snapping, autoselect
│   ├── rating.py         # LLM providers, prompt v5, rating/rerank cache, hook quote search
│   ├── transcribe.py     # faster-whisper wrapper: CUDA DLL, model slots, CPU fallback
│   ├── features.py       # Audio/video envelopes and scene score bonus
│   ├── media.py          # ffmpeg/ffprobe runner (CREATE_NO_WINDOW), probe, wav, NVENC, loudnorm
│   ├── editor.py         # Clip cache keys/cutting, editor state, thumbnails, waveform
│   ├── db.py             # SQLite DDL, additive column migrations, connections/transactions, events
│   ├── settings.py       # Defaults, migrations, .env read/write, LLM provider configs
│   ├── paths.py          # Dev/frozen exe paths (data/output next to exe in exe mode)
│   ├── cleanup.py        # Windows Recycle Bin (SHFileOperationW, FOF_ALLOWUNDO)
│   ├── logs.py / notify.py / tray.py / dialogs.py
│   └── static/           # index.html, app.js, style.css, icon.png/icon.ico (no build step)
├── scripts/
│   ├── check_project.py  # Offline health check (syntax, import DAG, I18N, em dash, CDN, .env.example)
│   ├── get_ffmpeg.py     # Installs FFmpeg 7.1.1 into tools/ffmpeg/bin (download or --from)
│   └── make_icon.py      # Converts app/static/icon.png to icon.ico
├── installer/Goldcut.iss # Inno Setup script (per-user install, auto-WebView2, Excludes guard)
├── docs/                 # API.md, DATA_MODEL.md, FRONTEND.md, BUILDING.md
├── ARCHITECTURE.md       # Architecture and file map entry point
├── AGENTS.md             # Rules for AI agents
├── app.spec              # PyInstaller config (APP_NAME env, strict collect_all)
├── build.bat             # Self-bootstrapping app build + --verify-build gate
├── build_installer.bat   # Builds app (optional) + compiles release/GoldcutSetup.exe
├── promo/                # 40 s promo videos (EN/RU) + GIF previews used in README
├── requirements.txt / requirements-dev.txt / .env.example
├── run.py / start.bat
```

### Getting started from source

Requirements: **Windows 10/11 x64**, **Python 3.13 x64** (`python` on PATH or the `py` launcher). Optional: **Node.js** (for JS syntax and I18N checks in `check_project.py`), **Inno Setup 6** (only for building the installer — `build_installer.bat` installs it itself via `winget`). NVIDIA GPU is optional, CPU fallback is automatic.

**Easiest path — let `build.bat` set everything up itself:**

```bat
build.bat
```

It creates `.venv` if missing, installs `requirements-dev.txt` into it, downloads FFmpeg 7.1.1 into `tools/ffmpeg/bin`, runs PyInstaller and verifies the built exe. You never need to prepare Python packages manually.

**Manual setup for development:**

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
python scripts\get_ffmpeg.py          :: or --from <local ffmpeg folder or zip>
start.bat                             :: runs .venv\Scripts\python.exe -m app
```

Useful launch flags (work both from source and from the built exe):

```bat
python -m app                          :: normal window
python -m app --no-window --port 8899  :: headless server only (API / CDP testing)
python -m app --verify-build --verify-out verify.json
```

`--verify-build` imports `webview`, `faster_whisper`, `ctranslate2`, `av`, `onnxruntime`, `pystray`, `PIL`, `fastapi`, `uvicorn`, `tokenizers`, `huggingface_hub`, `clr` inside the exe, checks the bundled `ffmpeg`/`ffprobe` and static files, exits with code 0/2 and writes a JSON report. **Do not test a frozen exe only via `--no-window`**: `__main__.py` imports `webview` already after the early return for `--no-window`, so a build without `webview` "works" in this mode and crashes in windowed mode. That is exactly why `--verify-build` exists and is wired into `build.bat`.

### API keys in development

A key can be pasted in the app's **Settings** (it is written to `.env` next to the app/exe), or copy `.env.example` → `.env` and fill in `DEEPSEEK_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENROUTER_API_KEY`, `CUSTOM_API_KEY`. Secrets are not stored in SQLite JSON and are not returned by `/api/settings` (only the boolean `provider_keys` / `llm_key_set`). `.env` is gitignored — keep it that way.

### Building releases

**Portable app folder:**

```bat
build.bat
```

- Output: **`dist\Goldcut\Goldcut.exe`** in the `dist\Goldcut\` folder (~2.7 GB unpacked — mostly CUDA DLLs and bundled FFmpeg). The whole folder is portable (`data/` and `output/` are created next to the exe).
- `build.bat` refuses to run while `Goldcut.exe` is open; preserves and restores `dist\Goldcut\{data,output,.env}` around PyInstaller `--clean`; fails the build if any required Python package is missing (`app.spec` is strict — no silent swallowing by `collect_all`); runs the `--verify-build` gate at the end.
- Output name comes from the `APP_NAME` environment variable (in this repository's `build.bat` — `Goldcut`, `app.spec` reads it).

**Windows installer (`GoldcutSetup.exe`):**

```bat
build_installer.bat               :: rebuilds app and compiles installer
build_installer.bat --skip-build  :: packages only the existing dist\Goldcut
```

- Compiles `installer/Goldcut.iss` with Inno Setup 6 into **`release\GoldcutSetup.exe`** (LZMA2/max, ~1.1 GB).
- Release version is the `#define MyAppVersion` line at the top of `installer/Goldcut.iss`; bump it before a release.
- Installer design (`installer/Goldcut.iss`):
  - `PrivilegesRequired=lowest`, `DefaultDirName={localappdata}\Programs\Goldcut` — the app writes `data/` and `output/` next to `Goldcut.exe`, so the install folder must be user-writable without admin rights.
  - English and Russian wizard; Start Menu and Desktop shortcuts; launch after install; uninstall keeps user `data/` and `output/`.
  - `CurStepChanged(ssPostInstall)` checks the WebView2 registry key `{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}` (`pv`) under HKLM32/HKLM64/HKCU and, if missing, downloads Microsoft's official Evergreen bootstrapper (`LinkId=2124703`) and runs `/silent /install` (with a bilingual hint on failure).
  - `[Files] Excludes: ".env,.env.*,data,output,data\*,output\*"` — **security invariant, never remove it**: `build.bat` keeps `data/` and `.env` inside `dist\Goldcut`, and they must never end up in a public installer.
- `dist/`, `build/`, `release/`, `.venv/`, `tools/` are gitignored. Only `release\GoldcutSetup.exe` is published as a **GitHub Release** asset; never commit binaries or build artifacts to git.

### Checks and testing

Run before every commit (offline, no network, no DB writes):

```bat
.venv\Scripts\python.exe scripts\check_project.py
```

Checks: Python and `app.spec` AST syntax; no cycles in top-level internal imports; `node --check` for `app/static/app.js`; ru/en key parity, `{placeholder}` parity and **ban on the long dash `—` in UI strings**; no CDN; empty key values in `.env.example`.

Testing rules for contributors and AI agents:

- **Backend:** only on a temporary copy of `app.db` with `paths.DATA_DIR / DB_PATH / WORK_DIR / TMP_DIR / CACHE_DIR / ENV_PATH` monkeypatched to a temp folder and `server.worker.start = lambda: None` — never touch the real user database or live `output/`.
- **LLM:** mock provider calls in tests; never spend real API credits without explicit intent.
- **Media:** use short synthetic clips (ffmpeg `lavfi` testsrc / sine) in a temp folder instead of full recordings, and clean up afterwards.
- **Editor/UI:** convenient to test via CDP against headless Edge/Chrome with a `--no-window` server; check UI strings, tooltips and contrast on a dark theme and the light `paper` theme.

### Coding conventions

- **Layers:** `worker.py` / `rating.py` never import `server.py`; `rating.py` never imports `pipeline.py`; put shared domain helpers in `app/batches.py` (or lower: `db.py`, `paths.py`, `settings.py`). The DAG is enforced by `scripts/check_project.py`.
- **UI:** every new visible string goes into **both** locales `I18N.ru` and `I18N.en` with identical placeholders; no long dash `—` (use `·`, `-` or `:`); escape all dynamic text with `esc()`; style via CSS variables (`--surface`, `--accent`, …) so all 12 themes work; give new buttons `data-tip` tooltips.
- **ffmpeg/subprocess:** argument lists only (`shell=False`), always `creationflags=CREATE_NO_WINDOW` (`media._flags()`), temp files under `paths.TMP_DIR` removed in `finally`.
- **Safety:** source videos are never modified, moved or copied; deletion only through `cleanup.recycle_files` (Windows Recycle Bin) after explicit UI confirmation. Secrets only in `.env`; never log or return raw keys.
- **Docs sync:** changing routes, DB schema/columns, module responsibilities or settings keys requires updating `ARCHITECTURE.md` / `docs/*` in the same change.
- **Style:** minimal comments (only non-obvious *why*), no premature abstractions or unnecessary compatibility shims; focused changes.

### Documentation

| Document | What it covers |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Runtime topology, module Mermaid DAG, full file map, end-to-end flows, safety invariants |
| [docs/API.md](docs/API.md) | All 35 HTTP endpoints, request bodies, responses, polling intervals |
| [docs/DATA_MODEL.md](docs/DATA_MODEL.md) | SQLite schema and migrations, settings/`.env`, disk layout, cache keys, `scenes.json` format |
| [docs/FRONTEND.md](docs/FRONTEND.md) | SPA sections, hash routes, UI primitives, `ED` editor model details |
| [docs/BUILDING.md](docs/BUILDING.md) | Clean-clone setup, ffmpeg notes, `.exe`/installer build, release checklist, troubleshooting |
| [AGENTS.md](AGENTS.md) | Rules and verification workflow for AI agents |

---

## License

No license file is included in this repository yet; all rights reserved by the author unless a license is added.
