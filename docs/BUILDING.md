# Building, Running & Packaging Guide

## 1. System prerequisites (Windows 10/11 x64)

- **Windows 10 (1903+) or Windows 11 x64** — required for Recycle Bin ctypes calls (`SHFileOperationW` with `FOF_ALLOWUNDO`) and WebView2.
- **Microsoft Edge WebView2 Runtime** — preinstalled on current Windows 10/11; otherwise install «Evergreen Standalone Runtime» from Microsoft. pywebview uses WinForms/EdgeChromium backend (no Chrome needed).
- **Python 3.13 64-bit** (project verified on 3.13.5; `pythonnet` 3.2.1 + `pywebview` 6.2.1 wheels required — avoid mixing 32-bit Python).
- **Microsoft Visual C++ 2015-2022 Redistributable (x64)** installed in `System32` (`msvcp140.dll`, `vcruntime140*.dll`). `app.spec` bundles these current system DLLs into `_internal/` so an older copy on `PATH` (for example from a JDK) cannot be picked up by PyInstaller and crash CTranslate2/CUDA when Whisper loads.
- **FFmpeg + ffprobe (7.1.1 recommended)**:
  - The app finds ffmpeg in this order (`media.find_tool`): bundled `tools/ffmpeg/bin/` (or `_internal/tools/ffmpeg/bin` in frozen exe) → **`PATH`** (`shutil.which`).
  - **Why 7.1.1 and not ffmpeg 9.x from PATH:** ffmpeg 9.0.1+ NVENC requires NVIDIA driver ≥610, whereas FFmpeg 7.1.1 NVENC works on driver 581.x. If you have no NVIDIA GPU or already run driver ≥610, libx264 fallback / system ffmpeg also works.
  - Install into project (recommended, also auto-bundled into exe):
    ```bat
    python scripts\get_ffmpeg.py
    ```
    Downloads pinned FFmpeg 7.1.1 build zip from GitHub Releases into a temp folder, copies `ffmpeg.exe` and `ffprobe.exe` to `tools/ffmpeg/bin/`, runs `-version` to verify. Uses `urllib` and falls back to system `curl.exe` (with TLS verification intact) if Python's OpenSSL store rejects a CA chain. Or offline from an existing folder/zip:
    ```bat
    python scripts\get_ffmpeg.py --from "D:\tools\ffmpeg-7.1.1\bin"
    ```
    (Add `--force` to overwrite existing files, `--dest` to test another target folder.)
  - Alternative without downloading into project: install FFmpeg on `PATH` (`winget install Gyan.FFmpeg`) — `find_tool` falls back to PATH automatically. Then PyInstaller build also succeeds because `app.spec` skips missing `tools/ffmpeg` binaries with a warning (the built exe will then rely on PATH ffmpeg at runtime).
- **Optional NVIDIA GPU:** tested on RTX 4060 Ti 8 GB. CUDA works via `nvidia-cublas-cu12`, `nvidia-cuda-nvrtc-cu12`, `nvidia-cudnn-cu12` wheels (`transcribe._register_cuda_dlls` adds every `site-packages/nvidia/*/bin` via `os.add_dll_directory` and prepends to `PATH` before importing ctranslate2). No CUDA Toolkit system install is needed. Without working CUDA/VRAM, transcription falls back automatically to shared GPU model or CPU (`medium` fallback model).

## 2. Set up from a clean clone

```bat
cd <repo-root>
python -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
python scripts\get_ffmpeg.py
```

Notes on dependencies (`requirements.txt`):
- All runtime packages are pinned to the exact versions verified in the shipping build, including `faster-whisper`, `ctranslate2`, `numpy`, `av`, `onnxruntime`, `tokenizers`, `pythonnet` (needed by pywebview on Windows) and CUDA 12 `nvidia-*` wheels. Earlier drafts of `requirements.txt` omitted `faster-whisper`/`numpy` assuming a pre-populated venv — that is fixed.
- Whisper models (`large-v3-turbo`, fallback `medium`) are **not** bundled in git or exe — on first transcription faster-whisper downloads them from Hugging Face into the user profile cache (`~/.cache/huggingface/hub`). First run on a fresh PC therefore needs internet once for the model download (~1.6 GB for large-v3-turbo).
- CPU-only machines may omit the three `nvidia-*` lines from `requirements.txt` (saves ~2 GB disk) — `transcribe.py` falls back to CPU automatically.

### API keys configuration

Two equivalent ways (keys end up in `.env` next to app/exe — never in SQLite and never in git):
1. Launch app → «Настройки» → choose provider (`DeepSeek`, `OpenAI`, `Anthropic`, `OpenRouter` or custom OpenAI-compatible URL) → paste API key → Save (and optionally «Проверить ключ»). The backend writes the right `*_API_KEY` variable into `.env` via `settings._write_env_value`.
2. Manually copy `.env.example` → `.env` and fill in keys (`DEEPSEEK_API_KEY=...`, `OPENAI_API_KEY=...`, etc.).

For a local OpenAI-compatible server (for example Gemma served at `http://localhost:5001/v1`), choose «Свой (OpenAI-совместимый)», enter the full base URL and save. An API key is optional for this provider. Goldcut loads models from `<base URL>/models` after the address is entered and sends ratings to `<base URL>/chat/completions` without an `Authorization` header when the key is empty. You can still enter a key if your custom endpoint requires one.

Default LLM model is `deepseek-flash` (base URL `https://api.deepseek.com`); current model name/base URL can be overridden in Settings and apply to rating calls. Without a configured provider key the app still fully analyzes, transcribes and auto-segments videos (scores stay `NULL` with a clear warning); keyless custom OpenAI-compatible endpoints can still rate scenes.

## 3. Running in development

```bat
start.bat                        :: uses .venv\Scripts\python.exe if present, else python
.venv\Scripts\python.exe -m app  :: same via module entry
.venv\Scripts\python.exe run.py  :: same via run.py (PyInstaller entry point)
```

Debug server-only mode (no WebView2 window, runs uvicorn in foreground loop — useful for API smoke tests or headless CDP testing):

```bat
.venv\Scripts\python.exe -m app --no-window --port 8899
```

- `python -m app` accepts `--port N` (otherwise picks first free port from 8765..8814) and `--no-window`.
- Goldcut allows one running process per Windows session. A second launch shows a short “Goldcut уже запущен” message and exits; the slot is released when the first process exits.
- Window is **frameless**: drag header via `.pywebview-drag-region`, custom minimize/maximize/close buttons call `JsApi` methods on `window.pywebview.api`. Size defaults from `settings.window` (default 1020×680, min 900×580); size saved to `settings.window` on window close (`window.events.closing`).
- Close button behavior: with `close_to_tray=True` (default), closing window hides to tray (menu «Открыть» / «Выйти» and balloon notifications via `tray.py` + `notify.py`); otherwise quits app. «Выйти» sets `worker.cancel_event`, stops tray, closes WebView and sets `uvicorn.Server.should_exit = True` so daemon threads exit cleanly.
- Logs: `data/logs/console.log` (global JSONL log + `stdout`/`stderr` tee via `logs.install()`) and per-batch `events` table shown under «Журнал» with console viewer under it.

## 4. Building the Windows `.exe`

```bat
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
build.bat
```

Result in this repo (`APP_NAME=Goldcut` in `build.bat`): `dist\Goldcut\Goldcut.exe` (**portable onedir** folder `dist\Goldcut\`, executable inside; **the whole folder is portable**, not just the single `.exe` file — `_internal/` contains Python, CUDA DLLs, ffmpeg and static files).

What `build.bat` does (self-bootstrapping — a single `build.bat` run on a machine with Python 3.13 works even without a pre-created `.venv`):
0. Refuses to run while `%APP_NAME%.exe` is in `tasklist` (close via tray Exit first — avoids file-lock corruption of `dist`).
1. If `.venv/Scripts/python.exe` is absent, creates `.venv` with `py -3.13 -m venv .venv` (fallback `python -m venv .venv`). Never uses global system Python with unrelated packages — this was the root cause of exes missing `webview` and `faster_whisper`.
2. Pre-flight import check of `PyInstaller, webview, pystray, PIL, faster_whisper, ctranslate2, numpy, av, onnxruntime, fastapi, uvicorn, tokenizers, huggingface_hub, clr`. If any fails it runs `pip install -r requirements-dev.txt` into `.venv` and re-checks; if still missing, exits 1 instead of building an incomplete exe.
3. Ensures `tools/ffmpeg/bin/{ffmpeg,ffprobe}.exe` exist (runs `scripts/get_ffmpeg.py` automatically if missing) so FFmpeg 7.1.1 is bundled into the exe.
4. Backs up existing `dist/<APP_NAME>/{data,output,.env}` into `%TEMP%/goldcut_preserve_<APP_NAME>`, runs PyInstaller `--clean` with env `APP_NAME` controlling output names, then restores `data`/`output`/`.env`.
5. Post-build verification gate: runs `dist/<APP_NAME>/<APP_NAME>.exe --verify-build --verify-out build/verify_<APP_NAME>.json`, which **imports `webview`, `pystray`, `PIL`, `faster_whisper`, `ctranslate2`, `numpy`, `av`, `onnxruntime`, `fastapi`, `uvicorn`, `tokenizers`, `huggingface_hub`, `clr` inside the frozen exe**, checks bundled `ffmpeg`/`ffprobe` and static files, and verifies bundled `msvcp140.dll` is at least 14.40 (reported alongside `vcruntime140*.dll` versions in the JSON `runtime` field). Non-zero exit fails `build.bat`. Plain `--no-window` smoke tests did NOT catch missing `webview` because `__main__.py` imports `webview` only after the `--no-window` early return — `--verify-build` closes that blind spot. A transient `PermissionError` on `_append_data_to_exe` is retried by PyInstaller (AV scan lock).

What `app.spec` bundles:
- `app/static` → `app/static` (HTML/CSS/JS/ico), optional `tools/ffmpeg/bin/{ffmpeg,ffprobe}.exe` → `tools/ffmpeg/bin`.
- `collect_all` for `faster_whisper`, `ctranslate2`, `onnxruntime`, `webview`, `pythonnet`, `clr_loader`, `av`, `tokenizers`, `huggingface_hub`; hiddenimports for uvicorn submodules and `webview.platforms.winforms` / `edgechromium` / `clr` / `pythonnet` / `tkinter`.
- DLLs from `site-packages/*.libs` (except structure preserved as top-level lib folder) and `site-packages/nvidia/*/bin/*` → `nvidia/<pkg>/bin/`. Site-packages path is derived from `sys.prefix` of the Python running PyInstaller (works with `.venv` or any named virtualenv).
- Current VC++ runtime DLLs (`msvcp140*.dll`, `vcruntime140*.dll`, `concrt140.dll`) from `%SystemRoot%\System32` at the root of `_internal/`, overriding any older copies PyInstaller would otherwise resolve from `PATH`.
- Excludes heavy unused packages (`torch`, `matplotlib`, `pandas`, `scipy`, `IPython`), `console=False` (windowed bootloader — no console flash), icon `app/static/icon.ico` generated from `app/static/icon.png`. **Do not exclude `PIL`** (pystray needs Pillow).
- Size note: output folder is ~2.5–2.7 GB mostly due to `nvidia-cudnn`/`cublas` CUDA DLLs + PyTorch-free CTranslate2/onnxruntime/AV wheels. Never commit `dist/` or `build/` to git (`.gitignore` excludes them). To publish on GitHub, zip `dist\Goldcut\` (or use 7z for better compression of already-packed DLLs) and attach as a **GitHub Release asset**.

## 5. Packaging for GitHub Release (binary artifact checklist)

1. Build on clean checkout with bundled ffmpeg present (`scripts/get_ffmpeg.py` ran without warnings in PyInstaller output).
2. Smoke test frozen exe on a separate port without opening window:
   ```bat
   dist\Goldcut\Goldcut.exe --no-window --port 8945
   ```
   Check `http://127.0.0.1:8945/api/ping` and `/api/settings` (`prompt_version` matches `rating.PROMPT_VERSION`, `ffmpeg` path non-empty under `_internal/tools/ffmpeg/bin`), then stop process.
3. Zip the whole `dist/Goldcut` directory → attach to Release (plus release notes with system requirements: Win10/11 x64, WebView2 Runtime, optional NVIDIA GPU + Hugging Face download on first run).

## 6. Troubleshooting table

| Symptom | Likely cause & fix |
|---|---|
| `Не найден ffmpeg` / `MediaError` | `tools/ffmpeg/bin` missing and no ffmpeg on PATH → run `python scripts/get_ffmpeg.py` or `winget install Gyan.FFmpeg` |
| NVENC fails / falls back to libx264 (or driver error) | System PATH ffmpeg is 9.x while GPU driver <610 → ensure bundled 7.1.1 exists in `tools/ffmpeg/bin` (`app/media.py` prefers it over PATH) |
| Whisper loads on CPU / slow transcription | CUDA DLLs not found or VRAM busy → `nvidia-*` wheels installed in same venv? `transcribe._register_cuda_dlls` runs before first `WhisperModel` import. VRAM full (parallel >3 on 8 GB card, shared GPU memory) → lower «Параллельных файлов» to 1–3 in `#/dev` (the UI warns when above 3) |
| WhisperModel crashes or `OSError` loading model | First-run HF model not downloaded yet / offline → run once online; corporate proxy blocking huggingface.co → set HF mirror env var in user env |
| Frozen exe exits silently with 0xc0000005 in `MSVCP140.dll` while loading Whisper model | Build picked an old `msvcp140.dll` from `PATH` (e.g. JDK 17's 14.27) → rebuild with current `app.spec` (pins System32 VC++ runtime, `--verify-build` rejects < 14.40) and make sure the build PC has the VC++ 2015-2022 x64 Redistributable installed; native crash stack (if caught) is in `data/logs/crash.log` |
| `DeepSeek недоступен` / scores `–` on scenes | LLM key missing or invalid for a hosted provider, wrong model name, or base URL mismatch → Settings → check provider and address, click «Обновить список моделей» / «Проверить подключение». For a local OpenAI-compatible server, select «Свой» and enter its base URL (usually ending in `/v1`); no key is needed unless that server requires one. After fixing prompt/model, click «Оценить заново» for already-rated videos |
| Editor rebuild button disabled with reason | Another batch rendering, current batch still `analyzing`/`pending` files, source deleted and `clips_ready=false` (missing cached clips for a piece) — hover button / read note line under stats |
| Editor timeline blank or cut lines gone after refresh | Editor edits are intentionally in-memory until rebuilt — check `scenes.json` on disk via rebuild or reload state; unsaved cuts reset by design |
| `PyInstaller` fails with PermissionError on `dist\Goldcut` | `Goldcut.exe` still running (or AV scanning folder) → close from tray «Выйти» / task manager and re-run `build.bat` |
| Console windows flashing from ffmpeg | Never call `subprocess` without `media._flags()` / `creationflags=CREATE_NO_WINDOW` from frozen windowed exe — check new code follows this |


## 7. Building the GitHub Release installer (`GoldcutSetup.exe`)

Run from the repo root:

```bat
build_installer.bat               :: builds app via build.bat, then compiles installer
build_installer.bat --skip-build  :: packages existing dist/Goldcut without rebuilding app
```

- Uses Inno Setup 6: auto-detects `ISCC.exe` in per-user and system install folders or installs it via `winget install JRSoftware.InnoSetup`. Compiles to a temporary `release\GoldcutSetup.build*.exe` first and renames it to `GoldcutSetup.exe` on success, avoiding antivirus/file-handle locks on the final name during Inno Setup's `EndUpdateResource` step (leaves any previous installer intact if compilation fails).
- Output: `release/GoldcutSetup.exe` (LZMA2/max compressed). `release/` and `installer/Output/` are gitignored — attach the file to GitHub Releases rather than committing it to git.
- `installer/Goldcut.iss` settings worth knowing:
  - `PrivilegesRequired=lowest` and default `DefaultDirName={localappdata}\Programs\Goldcut` so the app can write `data/` and `output/` next to `Goldcut.exe` without admin elevation (user can pick another folder in wizard).
  - `[Files]` `Excludes` keeps `.env`, `.env.*`, `data` and `output` out of the installer even if present in `dist/Goldcut` — never remove this guard.
  - `CurStepChanged(ssPostInstall)` checks WebView2 Evergreen registry keys (`{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}`) and if missing downloads Microsoft's official bootstrapper (`LinkId=2124703`) and runs `/silent /install`; shows a bilingual note if offline.
  - Installer UI has English and Russian languages; `[Run]` offers launching Goldcut when setup finishes. Uninstalling leaves user-created `data/` and `output/` intact.
