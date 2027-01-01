# Goldcut — Architecture & Project Map

> App and binary name: **Goldcut**. This file is the entry point for engineers and AI agents. Related references:
> [docs/API.md](docs/API.md) · [docs/DATA_MODEL.md](docs/DATA_MODEL.md) · [docs/FRONTEND.md](docs/FRONTEND.md) · [docs/BUILDING.md](docs/BUILDING.md)

## 1. What the app does

Desktop Windows app (pywebview/WebView2 native frameless window, **no external browser**, FastAPI + uvicorn on `127.0.0.1`, SQLite, vanilla HTML/CSS/JS with zero build step and zero CDN). It takes long gaming recordings with one or more audio tracks, assigns each track a role (Voice: transcribed and included in the mix; App: mixed quieter than voices by `game_offset_db`; Ignore: excluded from analysis, features and render), transcribes speech locally with faster-whisper (CUDA GPU with CPU fallback), splits into 15-150 s scenes, rates scenes with an LLM (DeepSeek / OpenAI / Anthropic / OpenRouter / custom OpenAI-compatible), lets the owner review selection and edit the cut, renders one `final.mp4` into `output/<Batch>/`, and after explicit confirmation moves source videos to the Windows Recycle Bin.

## 2. Process & runtime topology

Everything runs in **one Python process** (`run.py` → `app/__main__.main()`). A Windows named mutex prevents a second app process from starting:

```text
Main OS thread          pywebview WebView2 window (frameless, custom JS header bridge JsApi), tray icon callbacks
└─ Daemon thread uvicorn  FastAPI app from app/server.py on http://127.0.0.1:<port> (first free from 8765, or --port)
   ├─ worker._loop (thread "worker")
   │   └─ ThreadPoolExecutor ("analyze") for analyze tasks, parallel 1..8 from transcribe.parallel (default 2; >3 warns about VRAM)
   │      (each slot has its own Whisper model slot or falls back to shared model lock + CPU)
   └─ Scheduled serial jobs on worker thread: rate, render, editor_render (never parallel renders)
Tray icon (pystray in its own thread when enabled) + toast/balloon notifications via notify.set_sender callback.
```

**Critical rule:** HTTP handlers in `server.py` never run heavy analysis or rendering inline — they only mutate SQLite and enqueue jobs via `worker.enqueue(kind, payload)` and return. Durable state lives in **SQLite**, never only in Python memory. Frontend learns state by polling (1.2 s interval) and HTTP JSON.

## 3. Module dependency graph (acyclic at top level)

Top-level internal imports form a strict DAG. `scripts/check_project.py` fails CI/dev checks if any top-level import cycle is introduced.

```mermaid
flowchart BT
  paths["paths.py"]
  db["db.py"] --> paths
  logs["logs.py"] --> paths
  media["media.py"] --> paths
  settings["settings.py"] --> db
  chapters["chapters.py (pure YouTube chapters)"] 
  batches["batches.py"] --> db
  batches --> chapters
  editor["editor.py"] --> media
  editor --> db
  transcribe["transcribe.py"]
  scenes["scenes.py (pure algorithms)"]
  features["features.py (pure audio/motion)"]
  cleanup["cleanup.py (Recycle Bin ctypes)"]
  notify["notify.py"] --> settings
  tray["tray.py"] --> settings
  dialogsmod["dialogs.py"]
  rating["rating.py (LLM clients, prompt v6, cache)"] --> batches
  rating --> settings
  rating --> scenes
  pipeline["pipeline.py (segmentation, features, autoselect)"] --> rating
  pipeline --> batches
  worker["worker.py (jobs: analyze/rate/render/editor_render)"] --> pipeline
  worker --> rating
  worker --> editor
  worker --> media
  worker --> batches
  server["server.py (FastAPI routes only)"] --> worker
  server --> editor
  server --> pipeline
  server --> rating
  server --> batches
  entry["__main__.py (entry, uvicorn lifecycle, WebView2, tray)"] --> server
  entry --> settings
```

**Layering rules that keep this clean:**
- `batches.py` is the lowest shared domain helper module (file workdir path, `file_scenes`, `refresh_batch_status`, `read_output_meta`). Put shared DB/domain helpers needed by both worker and server there (or in another low-level module such as `chapters.py`) — **never** have `worker.py` or `rating.py` import `server.py`.
- `pipeline.py` may call `rating.py` (`rating` never imports `pipeline` — it uses `batches.workdir`/`batches.file_scenes`).
- Pure algorithmic modules (`scenes.py`, `features.py`, `media.py`) have no knowledge of HTTP, pywebview, or worker queues.
- `server.py` imports `app` (FastAPI instance) and exposes `app`; `__main__.py` imports `from .server import app` lazily inside `main()` and wraps it in `uvicorn.Config` / `uvicorn.Server` (daemon thread named `uvicorn`, stopped via `server.should_exit = True`).

## 4. File map (every source file and what it owns)

### Backend (`app/`)

| File | Responsibility | Key exports / entry points | Internal imports |
|---|---|---|---|
| `__init__.py` | Empty package marker | — | — |
| `__main__.py` | CLI (`--no-window`, `--port`, `--verify-build [--verify-out file.json]`, checks bundled `msvcp140.dll`/`vcruntime140*.dll` versions), single-instance Windows mutex, single uvicorn thread, pywebview frameless window & `JsApi` bridge, custom window drag/resize/maximize, tray wiring, shutdown (`cancel_event`, `should_exit`), `logs.install()` | `main`, `JsApi`, `find_port`, `wait_server`, `_file_version` | `settings`, `notify`, `tray`, `paths` (+ lazy `logs`, `dialogs`, `server`, `worker`) |
| `paths.py` | Frozen vs dev path resolution (`is_frozen`, `app_dir` = exe dir when frozen else repo root, `static_dir` = `_MEIPASS/app/static` when frozen), constants `DATA_DIR`, `WORK_DIR`, `TMP_DIR`, `CACHE_DIR`, `DB_PATH`, `ENV_PATH`, `DEFAULT_OUTPUT_DIR` | `app_dir`, `static_dir`, path constants | none |
| `db.py` | Thin SQLite layer: `SCHEMA` DDL, `_ensure_columns` additive migrations (`ALTER TABLE`), per-op connection (`sqlite3.Row`, `PRAGMA foreign_keys=ON`, commit/rollback), global `RLock` | `init_db`, `tx`, `query`, `query_one`, `execute`, `log_event`, `now` | `paths` (+ lazy `logs`) |
| `batches.py` | Shared domain helpers (no FastAPI): file workdir, scene rows by file, derived batch status from file statuses (incl. `configured`), output meta from `final.mp4` + `scenes.json` (including computed YouTube chapters), per-track role/gain helpers (`VALID_ROLES`, defaults, legacy `full3`/`simple` fallback roles, gains fallback, Voice labels, `transcript_specs` for new and legacy transcript filenames) | `workdir`, `file_scenes`, `refresh_batch_status`, `read_output_meta`, `file_tracks`, `file_roles`, `file_gains`, `active_tracks`, `voice_tracks`, `voice_labels`, `transcript_specs` | `chapters`, `db`, `paths` |
| `chapters.py` | Pure YouTube chapters builder from `scenes.json` final-timeline clips: merges consecutive same-title pieces, skips pieces shorter than 10 s, forces first chapter `0:00`, requires ≥3 chapters each ≥10 s, `m:ss`/`h:mm:ss` formatting and paste-ready text | `build_chapters`, `format_time` | none |
| `settings.py` | Defaults & migrations (`settings_version` 3), `prompt_system` hash cleanup (`clean_custom_prompt`), `.env` read/write (`provider_key`, `save_provider_key`), LLM provider configs and required-key policy (`provider_key_required`), `llm_config`, presets/Mbps/render speed | `get_app_settings`, `save_app_settings`, `clean_custom_prompt`, `llm_config`, `LLM_PROVIDERS` | `db`, `paths` |
| `scenes.py` | Pure scene math: build 15–150 s scenes from VAD/words, phrase boundary snap (`adjust_boundaries`), quiet shift for loud game audio (`shift_boundaries_to_quiet`), `auto_select` (fast greedy with precomputed word sets + exact merged-clip/hook-trim marginal durations), `auto_target` (runtime budget from score gaps/threshold/share), `selected_clips` (hook window trimming), `hms` | `build_scenes`, `adjust_boundaries`, `shift_boundaries_to_quiet`, `auto_select`, `auto_target`, `selected_clips` | none |
| `features.py` | Audio & video features per scene from cached envelopes: laughter regex, voice overlap, loud speech windows, game loudness, optional 1 fps frame motion; `prepare_scene_context` precomputes medians/segment lists; `feature_bonus` | `wav_env_db`, `motion_env`, `prepare_scene_context`, `scene_features`, `feature_bonus` | none (numpy/lazy) |
| `transcribe.py` | faster-whisper wrapper: CUDA DLL registration from `nvidia/*/bin`, slot model cache `(slot, name)`, shared fallback model under lock (GPU → CPU, cancellable lock wait), `transcribe` with `vad_filter`; checks `cancel_event` around model load and every segment and re-raises `media.Cancelled` | `transcribe`, `vad_intervals` | `media` |
| `media.py` | ffmpeg/ffprobe discovery & subprocess wrapper (`CREATE_NO_WINDOW`, list args, never shell): `run`/`_run_capture` polls `cancel_event` and kills child on cancellation, `probe` (with per-track `audio_meta`: codec, channels, layout, language, title, bitrate), `extract_wav`, `extract_mix_indices_wav`/`extract_mix_wav`, `measure_lufs`, NVENC/libx264 encoder args, color tags, `render_clip(src, start, end, fps, n_frames, tracks, gains_db, ...)` mixing explicit active source tracks, concat lists, 2-pass `loudnorm` `assemble_final`; shared `Cancelled`, `CancelToken`, `check_cancel`, `cancellable_sleep` | `find_tool`, `require_tool`, `run`, `probe`, `render_clip`, `assemble_final`, `MediaError`, `Cancelled`, `CancelToken`, `check_cancel`, `cancellable_sleep` | `paths` |
| `pipeline.py` | Analysis assembly: load speech/transcripts/feature context from workdir, `replace_scenes` in DB tx, `compute_features`, `effective_target` (manual vs auto runtime), `apply_autoselect` (passes `hook_trim` config so target matches final clips), `resegment_batch` (re-cut scenes from cached transcripts/features without re-running Whisper + re-apply cached ratings; optional progress callback + `reset_user`) | `load_speech`, `replace_scenes`, `compute_features`, `effective_target`, `apply_autoselect`, `resegment_batch` | `batches` (`workdir`, `file_scenes`), `db`, `rating`, `scenes`, `settings` |
| `rating.py` | Prompt v6 (`PROMPT_VERSION = 6`, speaker labels `Голос` / `Голос 1..N`), LLM clients (OpenAI-compatible `/chat/completions` with `json_object`, Anthropic `/messages`), retries on 429/5xx/network, timeouts, per-file rating cache `ratings_cache.json` keyed by prompt+model+text hash, role/legacy-aware `load_transcripts` via `batches.transcript_specs`, response parsing (`normalize_type`, `parse_response`), `match_hook` verbatim quote matching, `rate_file`, `apply_cached_ratings`, `rerank_batch` (2nd-pass cross-scene adjustment), `list_models`, `test_connection`; custom OpenAI-compatible endpoints can omit auth keys | `default_system_prompt`, `get_system_prompt`, `rate_file`, `apply_cached_ratings`, `rerank_batch`, `match_hook`, `list_models`, `test_connection`, `RatingError` | `batches`, `db`, `paths`, `scenes`, `settings` (lazy `features`) |
| `editor.py` | Editor backend & clip cache: `make_clip_sig` / `make_piece_sig` content-addressed keys, `cut_piece` (video re-encode same encoder/CQ + sample-exact audio cut, cancellable), `prune_clips`, `editor_state` (clips on old timeline, excluded scenes, `files_order`, `files_ok`, `clips_ready`, `busy_reason`), `thumb_for` (cached 192px jpg), `wave_peaks` (4 kHz mono s16le → 0.1 s max buckets 0–255, numpy or stdlib fallback) | `editor_state`, `make_clip_sig`, `make_piece_sig`, `cut_piece`, `prune_clips`, `thumb_for`, `wave_peaks`, `dir_size` | `db`, `media`, `paths` |
| `worker.py` | Background jobs, recovery on restart (`recover` requeues `pending`, resets interrupted `analyzing`/`rendering`, requeues `batches.pending_task` as `select`; `configured` files are never auto-started), job queue `("analyze" | "rate" | "select" | "render" | "editor_render", payload)`, per-operation cancellable tokens scoped by batch/file (`enqueue`, `cancel_scope`, `active_kinds`; global `cancel_event` for shutdown), `_maybe_rerank`, role-based analysis (per-Voice `voice_<i>.wav` / `transcript_v<i>.json`, mixed App `game.wav`, role fingerprint cache invalidation), `_file_lufs`/`_file_audio_args` per-file active tracks and gains (Voice -20 dB, App -20 - `game_offset_db`, plus slider, clamp ±30), Whisper parallel pool, rating, rating/select/render/editor jobs propagate token into media/rating/pipeline/editor and clean up cancelled or deleted rows without DB resurrection, render to `data/tmp` then atomic replace into `output/` + `scenes.json` + clip cache writes | singleton `worker` (`Worker`) | `batches` (`refresh_batch_status`, role helpers), `db`, `editor`, `features`, `media`, `notify`, `paths`, `pipeline`, `rating`, `scenes`, `settings`, `transcribe` |
| `cleanup.py` | Windows Recycle Bin deletion via `ctypes` `SHFileOperationW` with `FOF_ALLOWUNDO` (never hard-deletes owner sources) | `recycle_files` | none |
| `server.py` | FastAPI `app`, lifespan (`db.init_db`, dirs, `worker.start`), static mount, HTTP endpoints (see `docs/API.md`) incl. probe-only `add_files` (`configured`), manual `POST .../analyze`, per-file roles/gains `PATCH .../files/{id}/tracks` (confirm+restart resets analysis) and `PATCH .../gains` (shared or per-file), `enqueue_select` for background scene rebuild/autoselect with batch `stage='select'` + progress, Range streaming for `final.mp4` with Windows share flags so replace works during playback, `editor_render` request validation, settings serialization & PUT patch rules, chapters endpoints | `app`, `build_batch_state`, `render_check`, `enqueue_select`, `settings_payload` | `batches`, `chapters`, `cleanup`, `db`, `dialogs`, `editor`, `logs`, `media`, `notify`, `paths`, `pipeline`, `rating`, `scenes`, `settings`, `worker` |
| `dialogs.py` | Native file open dialog (pywebview window binding or tkinter fallback) | `set_window`, `pick_files` | none |
| `notify.py` | Notification abstraction with `set_sender(fn)` callback (tray balloon / toast) + event templates from settings | `notify`, `set_sender`, `fmt_size` | `settings` |
| `tray.py` | pystray tray icon + custom tkinter popup menu (accent/theme aware) with Open / Quit actions and simple canvas line icons, `start`/`stop`/`notify` | `Tray` | `settings` |
| `logs.py` | Global console log ring buffer + JSONL file `data/logs/console.log`, tees `stdout`/`stderr`, hooks `sys.excepthook`/`threading.excepthook`, `logging` handler, `faulthandler` native crash stack to `data/logs/crash.log`; `tail(after, limit, errors)` | `install`, `log`, `tail`, `log_path`, `crash_path` | `paths` |

### Frontend (`app/static/`)

| File | Role |
|---|---|
| `index.html` | Minimal static shell: Goldcut title and header brand, favicon `icon.ico`, `style.css`, topbar/nav containers, `#view` mount node, `#modal-root`, global tooltip node, `<script src="/static/app.js">` (classic script, globals in one scope) |
| `app.js` (~3.6k lines) | Entire SPA: `I18N` (ru/en), `THEMES` (12), `LAYOUTS` (`stack`/`console`/`film`), `ICONS`, router + hash pages, batch page & polling, scene review/autoselect, result card & cleanup modal, settings & `#/dev` pages, editor module with separate video and waveform loading indicators, custom dropdowns (`dd*`), global tooltip (`data-tip` / `data-tip-head`), `openModal`/`confirmModal`, first-run tutorial (`openTutorial`, persisted `tutorial_done`), `window.NR` debug/test hooks |
| `style.css` | Hand-written CSS with CSS custom properties per `[data-theme]`, layout variants via `[data-layout]`, editor track/chips/cuts/markers styles. Some round-2 overrides appended at end of file (win by equal-specificity order). Uses CRLF line endings — prefer single-line edits or appended rules |
| `icon.png` | Brand icon source supplied for Goldcut |
| `icon.ico` | App, executable and tray icon (generated from `icon.png` by `scripts/make_icon.py`) |

### Root, scripts & docs

| Path | Purpose |
|---|---|
| `run.py` | PyInstaller script entry (`from app.__main__ import main; main()`) |
| `start.bat` | Dev launcher (`.venv\Scripts\python.exe -m app %*`, falls back to `python` on PATH) |
| `build.bat` | Self-bootstrapping PyInstaller wrapper: refuses to build while `%APP_NAME%.exe` is running, creates `.venv` (via `py -3.13` or `python`) if missing, verifies all required imports and installs `requirements-dev.txt` on failure, ensures `tools/ffmpeg` (via `scripts/get_ffmpeg.py`), preserves/restores `dist/<APP_NAME>/{data,output,.env}` across `--clean` build, and finally runs `<APP_NAME>.exe --verify-build` (imports `webview`, `faster_whisper`, etc. inside frozen exe and checks ffmpeg + static files). `%APP_NAME%` defaults to `Goldcut` in this repo |
| `app.spec` | PyInstaller `onedir` windowed spec: output name from env `APP_NAME` (`Goldcut` set in this repo), site-packages from `sys.prefix`, strict `collect_all` (fails build if a required package is missing instead of skipping it) for faster_whisper/ctranslate2/onnxruntime/webview/pythonnet/clr_loader/av/tokenizers/huggingface_hub, `nvidia/*/bin` DLLs, `*.libs`, `tools/ffmpeg/bin/*.exe`, current System32 `msvcp140*`/`vcruntime140*`/`concrt140` runtime DLLs overriding any older copies from PATH |
| `requirements.txt` / `requirements-dev.txt` | Pinned runtime deps (incl. CUDA cu12 wheels & pythonnet) and dev/build extras (`pyinstaller`) |
| `.env.example` | Template for `.env` keys (empty values; real `.env` gitignored) |
| `scripts/check_project.py` | Offline health gate: Python/spec AST syntax, top-level import DAG acyclicity, `node --check app.js`, I18N ru/en key parity + `{placeholder}` parity + no `—` in UI strings, no CDN URLs, `.env.example` keys empty |
| `scripts/get_ffmpeg.py` | Installs `ffmpeg.exe` + `ffprobe.exe` (FFmpeg 7.1.1) into `tools/ffmpeg/bin` from pinned GitHub release zip (with `curl` fallback on Python TLS issues) or `--from <dir|zip>` offline copy; verifies binaries by running `-version` |
| `build_installer.bat` / `installer/Goldcut.iss` | Release installer pipeline: runs `build.bat` (`--skip-build` reuses `dist/Goldcut`), finds or winget-installs Inno Setup 6, compiles `installer/Goldcut.iss` into `release/GoldcutSetup.exe` (per-user install into user-chosen folder, shortcuts, WebView2 auto-install, explicit exclusion of `.env`/`data`/`output` from package) |
| `scripts/make_icon.py` | Regenerates `app/static/icon.ico` from `app/static/icon.png` (Pillow) |
| `docs/API.md`, `docs/DATA_MODEL.md`, `docs/FRONTEND.md`, `docs/BUILDING.md` | Deep-dive references linked at top of this file |

## 5. End-to-end flows

### 5.1 Analysis flow (`worker.enqueue("analyze", {file_id, batch_id})`)

1. Explorer drops are reversed in `window.NR.onFilesDropped` to restore the visible file order reported by the Windows shell. `add_files` (`POST /api/batches/{id}/files`) validates paths exist, dedupes by normalized abs path, probes each file synchronously via `media.probe` (skips failures / files with no audio tracks with a reason in `skipped`), inserts `configured` rows with probed metadata (`duration/fps/width/height/audio_tracks`, `tracks_json`), default roles (`1 track -> Voice`, `2+ -> track 0 Voice, others App`) and padded/clamped batch fallback gains, appends them to the end of `order_idx`, sets batch name from first file stem and refreshes batch status. **Analysis is never auto-started.** The frontend lets the owner edit per-track roles/gains and start it manually via «Начать анализ» (`POST /api/batches/{id}/analyze`), which validates every `configured`/`error`/`cancelled` target has audio tracks and at least one Voice role, sets targets `pending`, batch `analyzing`, and enqueues `analyze` jobs via `worker.enqueue('analyze', file_id=..., batch_id=...)`. Manual and full reverse reordering use `POST /api/batches/{id}/files/order` to rewrite `order_idx` for all batch files.
2. Worker `analyze_file` (`worker.py`):
   - `probe` via ffprobe → `probe.json` (duration, fps, resolution, audio `audio_meta`, color tags), resolves effective per-track roles (`roles_json`, falling back to legacy `mode` mapping for old rows), errors clearly if no Voice track, stores `mode='roles'`, `tracks_json`, `roles_json`, `gains_json`; `signature.json` includes `size` + `mtime` + roles fingerprint so a role change invalidates cached workdir artifacts.
   - Extracts 16 kHz mono PCM wav per Voice track (`voice_<i>.wav`) via ffmpeg; mixes all App tracks into `game.wav` for the game loudness envelope. Ignore tracks are skipped everywhere.
   - Transcribes via `transcribe.transcribe` with thread slot (`slot` per thread from `_slot_for_thread`); on CUDA VRAM failure falls back to shared GPU/CPU model under lock.
   - Builds VAD intervals per Voice track (`vad_intervals`) → `vad.json` (`speech` union + `per_track`), `build_scenes` into 15–150 s chunks (`scenes.py`); one Voice track uses speaker label `Голос`, multiple use `Голос 1`, `Голос 2`, ... (legacy rows keep `Я`/`Друг` or `Голос`).
   - `pipeline.compute_features` (laughter/overlap/loudness/game envelope/motion) → `game_env.json` / `voice_env.json` / `motion_env.json` caches, `replace_scenes` replaces `scenes` rows in one transaction. With multiple Voice tracks, voice overlap is the union of pairwise VAD intersections (time covered by at least two Voice tracks).
   - `rating.rate_file` (skips cleanly with `rating_error` warning when a required API key is missing — analysis still succeeds with `score = NULL`; custom OpenAI-compatible endpoints may work without a key). `score_llm` = raw LLM score, `score` = clamped `LLM + feature_bonus`, hook fields (`hook`, `hook_start`, `hook_end`) matched via `match_hook`.
   - `pipeline.apply_autoselect(batch_id)` sets `keep_auto` under target runtime; `keep_user` (owner overrides) is preserved unless explicitly reset.
   - When all files in batch are ready: `_maybe_rerank` runs `rating.rerank_batch` once per unique input hash (`_rerank_<batch>.json` cache), then `refresh_batch_status` sets `batches.status = 'review'`.

### Selection follow-up: changing batch target/scene params (`PATCH /api/batches/{id}`), pressing «Авто-отбор», or changing global features/`auto_target`/`hook_trim` in settings queues a `select` worker job (durable via `batches.pending_task`). The job updates `batches.stage='select'` + `progress` + `stage_detail` while running; the UI shows a progress banner and disables scene actions, calls `pipeline.resegment_batch` and/or `pipeline.apply_autoselect` (`auto_select` accounts for `hook_trim` clip durations), then clears the stage and lets polling pick up the new selection. `render_check` blocks rendering until selection finishes.

### 5.2 Full render (`worker.enqueue("render", {batch_id})`)

`worker.render_job` builds plan from ready files + selected scenes (`keep_user` fallback `keep_auto`, hook window trimming via `scenes.selected_clips`), validates each contributing file has a Voice track, resolves per-file active tracks (Voice+App) and role-derived gains (`_file_audio_args`: Voice target -20 dB, App target -20 - `game_offset_db`, plus per-track gain slider, clamped ±30), renders clips with NVENC (or x264 fallback) into `data/tmp/render_<batch_id>_<ts>/` using content-addressed `editor.make_clip_sig` v3 (`tracks` + `gains`; `data/cache/clips/<batch>/v_<key>.mp4` + `a_<key>.wav` - cached clips reused without re-encoding), concats video stream-copy + mixed audio concat, runs 2-pass `loudnorm` (`loudnorm_i`), encodes AAC 256k (`audio_bitrate` param) with `+faststart`, replaces `output/<Batch>/final.mp4` atomically via `replace_retry`, writes `scenes.json` (`clips` with `clip_key`, `final_start`, `source_start/end`, `duration`, `scene_ids`, `title`, `score`, plus `params` for re-renders and editor cuts), prunes stale cached clips and clears derived thumbs/waves, updates `batches.status` (`done` or previous `uploaded` semantics) and logs event. Temp render dir removed in `finally`; owner source videos are never modified or deleted by render.

### 5.3 Editor model & editor render (`editor_render`)

Frontend edits are **non-destructive overlays on the current `final.mp4` time axis** (`c.final_start`..`c.final_start + c.duration`):
- `ED.clips[c].parts = [{a, b, on}]` with `a,b` relative to `c.final_start`. `ED.disabled` collects off intervals; Draft preview mode (`ED.mode = 'draft'`) skips them via `edSkipTime` in the rAF loop. `ED.added` is a Set of scene ids from "Outside final".
- Rebuild (`POST .../editor/render` `{segments: [{uid, in, out, on: true}], add: [scene_id, ...], save_prev?: boolean}`) enqueues `editor_render`; `save_prev` defaults to `true` (keep current final as `final.prev.mp4`), while `false` atomically replaces `final.mp4` and removes stale `final.prev.mp4` after success.
- `worker.editor_render_job` cuts enabled `in/out` pieces from cached clips (`editor.cut_piece`) or full cached clips without re-encoding, renders added scenes from source using the same per-file active tracks/role-derived gains and `make_clip_sig` v3 (only if source `_source_ok` size+mtime still matches), sorts pieces by `(files_order[file_id], source_start, is_added)` - **not** frontend list order - concats, loudnorms and swaps `final.mp4` (`_apply_editor_final`: `final.prev.mp4` backup when `save_prev=true`, direct atomic replacement with prev cleanup when `save_prev=false`), syncs scene `keep_user` checkboxes with the new final, resets `uploaded` status, rewrites `scenes.json`. Frontend displays white schematic added blocks on timeline using `files_order` from `editor_state` so the placeholder location matches this sort order.

### 5.4 Cleanup flow (`POST /api/batches/{id}/cleanup`)

Requires `confirm: true`. Computes source files + optional `data/cache/clips/<batch>` (`drop_clips`), shows size in modal beforehand (`cleanup` preview info comes from `build_batch_state`/client). Moves source videos to **Windows Recycle Bin only** (`cleanup.recycle_files`), never hard-unlinks them. Marks batch `archived` (`archived_at`, `freed_bytes`). Archived batches can still be opened in Editor as long as cached clips exist (`editor.busy_reason` / `clips_ready` checks; missing cache disables rebuild with a clear note). Workdir wavs/transcripts cleanup rules are handled in `server.cleanup_batch` / `worker`.

## 6. Invariants & safety rules (must never break)

1. **Owner source files are sacred:** never modify, move, rename or hard-delete source videos. Never copy sources into the project directory. Only deletion path is Recycle Bin after explicit UI confirmation (`confirm=true`).
2. **Secrets:** live only in `.env` next to app/exe (gitignored) or loaded into `llm_config`; never logged, never returned raw to the frontend (settings payload returns booleans `keys` for providers, not secret strings), never printed in tests/reports.
3. **Subprocess calls:** always list of args, `shell=False`, `creationflags=CREATE_NO_WINDOW` on Windows (`media._flags()` or explicit flags in `editor.py`/`features.py`).
4. **ffmpeg:** prefer bundled `tools/ffmpeg/bin` (7.1.1 — its NVENC works with NVIDIA driver 581; ffmpeg 9.x requires driver ≥610). Lookup order: bundled (frozen `_MEIPASS/tools/ffmpeg/bin` or `APP_DIR/tools/ffmpeg/bin`) → `PATH` (`shutil.which`).
5. **UI rules:** strings via `I18N` (`ru` and `en` both, exact `{placeholder}` names), **no em dash `—` anywhere in UI strings** (use `·`, `-` or `:`), `esc()` on all dynamic text inserted into `innerHTML`, no CDN/external fonts/scripts, tooltips via `data-tip`/`data-tip-head`.
6. **Worker vs HTTP:** HTTP handlers only touch SQLite/queue; state must survive process restart (`Worker.recover()` runs on `start()`). Renders never run concurrently with other renders; analysis uses bounded thread pool (1–8 slots, default 2) with separate Whisper model instances or shared lock.

## 7. Verifying changes

Run the offline gate after any code edit (from repo root):

```bash
.venv/Scripts/python.exe scripts/check_project.py
```

It checks Python/spec syntax, zero top-level import cycles, JS syntax (`node --check` when Node available), I18N ru/en key and placeholder parity + em-dash ban, absence of CDN assets, and empty keys in `.env.example`. It does not touch `data/` or network.

For backend or editor changes, also run the app against a **temporary copied DB and temporary `paths`** (monkeypatch `paths.DATA_DIR`, `paths.DB_PATH`, `paths.WORK_DIR`, `paths.TMP_DIR`, `paths.CACHE_DIR`, `paths.ENV_PATH`, disable `worker.start`) rather than against real user data or by clicking render on real batches.
