# HTTP API Reference (FastAPI in `app/server.py`)

Base URL in dev/prod: `http://127.0.0.1:<port>` (default first free port from 8765). All request bodies are JSON (`Content-Type: application/json`). Error responses are FastAPI `HTTPException` → `{"detail": "<message>"}` with status 4xx/5xx. Frontend helper `api(method, url, body)` throws `Error(detail || message || "HTTP <status>")` on `!res.ok`.

There is **no WebSocket/SSE push**. The frontend polls:
- batch page: `GET /api/batches/{id}/state` every **1200 ms** (`pollBatch` timer in `app.js`),
- editor while rebuilding: `GET /api/batches/{id}/editor` every **1200 ms** (`edStartPoll`),
- console viewer: `GET /api/logs?after=<id>&limit=...&errors=0|1` while log `<details>` block is open.

## Meta & app shell

| Method | Path | Handler | Notes |
|---|---|---|---|
| GET | `/` | `index` | Returns `FileResponse` of `index.html` (static assets mounted at `/static/...`) |
| GET | `/api/ping` | `ping` | Liveness check (`{"ok": true}` style); used by `__main__.wait_server` |
| POST | `/api/pick-files` | `pick_files` | Opens native file dialog via `dialogs.pick_files()` (or JS bridge in WebView); returns picked video paths |
| GET | `/api/logs` | `get_logs` | Query `after` (last event id), `limit`, `errors` (only errors flag); returns buffered global console logs (`app/logs.py`) |
| POST | `/api/logs/open` | `open_logs` | Opens `data/logs/console.log` in OS default app |

## Batches (videos)

| Method | Path | Handler | Body / params | Purpose |
|---|---|---|---|---|
| GET | `/api/batches` | `list_batches` | — | List batches for selector; items include `output_size`, `output_duration` when output exists |
| POST | `/api/batches` | `create_batch` | `{name?, target_mode?}` | Create batch row (`draft`), returns batch payload/id |
| GET | `/api/batches/{batch_id}/state` | `batch_state` | — | Full UI snapshot via `build_batch_state`: `batch` (settings, status, stage, progress, target, output meta), `files` (with parsed `tracks`/`roles`/`gains`, `has_voice`, per-file scenes + `keep` effective flag), totals, render feasibility/checks (`can_render`, `render_block_reason`), analysis readiness (`can_analyze`, `analyze_block_reason`, `no_voice_files`, `gains_shared`), cleanup info; when `final.mp4` + `scenes.json` exist, `output.chapters` holds the YouTube chapters result (`ok`, `reason`, `chapters`, `text`, `count`, `min_seconds`, `min_chapters`) |
| PATCH | `/api/batches/{batch_id}` | `patch_batch` | `{name?, target_minutes?, quality_preset?, target_mode?, settings?}` | Update batch params. `settings` holds `sound` (`fade_seconds`, `gains_db` shared fallback snapshot, clamped ±12) and scene/selection params. Per-track gains are saved through `PATCH .../gains`. Changing scene params and/or target queues a background `select` job (`resegment=scene_changed`, `reset_user=target_changed`) with batch `stage='select'`, progress and `pending_task`; returns immediately |
| DELETE | `/api/batches/{batch_id}` | `delete_batch` | — | Allowed in any status (including `analyzing`/`rendering`): cancels active worker tokens first, deletes batch/files/scenes/events, workdirs, clip/thumb/wave caches and temp render dirs. In-flight jobs stop without recreating rows. **Never touches source videos or `output/`** |
| POST | `/api/batches/{batch_id}/files` | `add_files` | `{paths: [str]}` | Validates file exists & dedupes by normalized abs path, probes each file synchronously via `media.probe` (skips with reason `ошибка чтения файла` / `нет аудиодорожек` when probe fails or no audio), inserts `configured` rows with probed metadata (`duration/fps/width/height/audio_tracks`, `tracks_json`), default roles (`default_roles`: 1 track -> Voice, 2+ -> track 0 Voice, others App), gains defaulted from batch `sound.gains_db` padded/clamped ±12, appends to `order_idx` in given order, sets default batch name from first file stem, refreshes batch status. **Never enqueues analysis.** Returns `{added, skipped: [{path, reason}], state}` |
| POST | `/api/batches/{batch_id}/analyze` | `analyze_batch` | — | Manual start of analysis for all non-active non-ready files (`configured`, `error`, `cancelled`). Validates every target has audio tracks and at least one `voice` role (400 with filename otherwise; 400 if nothing to analyze or analysis/rendering/selection active). Marks targets `pending`, batch `analyzing`, enqueues `analyze` jobs; returns fresh batch state |
| PATCH | `/api/batches/{batch_id}/files/{file_id}/tracks` | `update_file_tracks` | `{roles?: [...], gains?: [...], confirm?: bool}` | Update per-track roles (`voice`/`app`/`ignore`) and/or gains (clamped ±12) for one file. Lists must match the file's track count. Changing roles on an already analyzed file (`status != configured`) requires `confirm: true` (409 otherwise): resets scenes/ratings/workdir/batch clip cache, marks file `pending`, batch `analyzing`, enqueues `analyze`. Rejected while batch is `rendering`/`archived`/select or file is `pending`/`analyzing`. Returns fresh batch state |
| PATCH | `/api/batches/{batch_id}/gains` | `update_batch_gains` | `{gains_db: [...]}` or `{gains: {file_id: [...]}}` | Shared mode `gains_db` requires all batch files have the same track count; saves clamped values to every file's `gains_json` + batch `settings.sound.gains_db`. Per-file mode `gains` updates each listed batch file (list length must equal its track count). Rejected while batch is `rendering`/`archived` or any file is `pending`/`analyzing`. Returns fresh batch state |
| POST | `/api/batches/{batch_id}/files/order` | `reorder_files` | `{order: [file_id]}` | Sets `order_idx` for every file of the batch per `order` (must list all batch file ids exactly once). Blocked in `rendering`/`archived`. Returns full batch state |
| DELETE | `/api/batches/{batch_id}/files/{file_id}` | `delete_file` | — | Allowed while the file is `pending`/`analyzing` (also `configured`/`cancelled`/`ready`/`error`) in draft/review/analyzing batches: cancels that file's worker token, removes file row + cached `data/work/<file_id>` dir (source file untouched). Still blocked in `rendering`/`archived`/`done`/`uploaded` |
| POST | `/api/batches/{batch_id}/files/{file_id}/retry` | `retry_file` | — | Re-analyze / re-segment file after validating it has audio tracks and at least one `voice` role (400 otherwise); ↻ action rebuilds from cached Whisper transcripts without full re-transcribe where possible |
| POST | `/api/batches/{batch_id}/autoselect` | `batch_autoselect` | — | Queue background auto-selection to target runtime (`select` job, `reset_user=true`); progress reported via batch `stage='select'` / `progress` / `stage_detail` |
| POST | `/api/batches/{batch_id}/all` | `batch_all` | `{keep: bool}` | Set `keep_user` to 1/0 for all scenes of batch (Keep all / Unselect all) |
| PATCH | `/api/scenes/{scene_id}` | `patch_scene` | `{keep_user: bool\|null}` | Toggle individual scene selection (`null` resets to auto) |
| POST | `/api/batches/{batch_id}/rate` | `batch_rate` | `{file_id?, force?, unscored?}` | Enqueue `rate` job (rate all ready files or one file; `force` clears LLM cache). `unscored: true` ignores `file_id`/`force` and rates only ready files with scenes where `score IS NULL`, keeping existing scores, selection and rerank untouched; returns state without enqueue when nothing is unscored. Requires API key only when the configured provider requires one (custom OpenAI-compatible provider may work without a key) |
| POST | `/api/batches/{batch_id}/render` | `start_render` | — | Validate `render_check` (blocks rendering/archived/select/active analysis/configured files/no audio/no Voice/no ready files/no selected scenes), set `rendering` state and enqueue `render` job. Returns `block_reason` / error if busy or nothing selected |
| POST | `/api/batches/{batch_id}/cancel` | `cancel_render` | — | Cancel active batch work via per-operation worker tokens. `rendering`: aborts render/editor render (job restores `review`/previous status). Analysis/rating/select: stops queued/running analyze, rate and select jobs; full-analysis files become `cancelled`, rating-only files return to `ready`, batch select stage/progress/`pending_task` are cleared. Returns fresh batch state; 400 if nothing to cancel |
| POST | `/api/batches/{batch_id}/uploaded` | `mark_uploaded` | `{url?}` | Mark batch `uploaded` (UI label «Опубликовано» / Published) with `uploaded_at`, optional `upload_url` |
| POST | `/api/batches/{batch_id}/cleanup` | `cleanup_batch` | `{confirm: true, drop_clips?: bool}` | Requires `confirm=true`. Moves source files to Windows Recycle Bin (`cleanup.recycle_files`), optionally deletes cached clips, marks batch `archived` (`archived_at`, `freed_bytes`) |
| GET | `/api/batches/{batch_id}/chapters` | `get_chapters` | — | YouTube chapters computed from final `scenes.json` (`chapters.build_chapters`): `{ok, reason, chapters: [{time, start, title}], text, count, min_seconds, min_chapters}`. 404 if no final output; `ok=false` with `reason` (`need_3_chapters`/`no_scenes`) when rules are not met |
| POST | `/api/batches/{batch_id}/chapters/save` | `save_chapters` | — | Writes paste-ready `chapters.txt` next to `final.mp4` (`{ok, path, count, text}`). 404 without output, 400 when fewer than 3 valid chapters |
| POST | `/api/batches/{batch_id}/open-folder` | `open_folder` | — | Open output folder in Windows Explorer (`os.startfile` / explorer) |
| GET | `/api/batches/{batch_id}/final.mp4` | `final_video` | HTTP Range supported | Streams `output/final.mp4` with `video/mp4`, `Accept-Ranges: bytes`, range responses; on Windows opened with share flags (`FILE_SHARE_READ \| FILE_SHARE_WRITE \| FILE_SHARE_DELETE`) so rebuild can replace file while `<video>` plays it |

## Editor tab endpoints

| Method | Path | Handler | Body / query | Purpose |
|---|---|---|---|---|
| GET | `/api/batches/{id}/editor` | `editor_get` | — | `editor.editor_state`: `batch`, `output` (`video`, `size`, `mtime`, `duration`), `clips` (each with `i`, `uid` = `clip_key` or `"i:<idx>"`, `final_start`, `duration`, `clip_key`, `scene_ids`, `title`, `source_start`), `params` (render params from `scenes.json`), `excluded` scenes (`id`, `file_id`, `start_sec`, `end_sec`, `duration`, `title`, `score`, `keep`), `files_ok` (`{file_id_str: bool}` source unchanged size+mtime), `files_order` (`{file_id_str: index}` in `order_idx, id` order), `clips_ready`, `prev_exists`, `rendering`, `stage`, `progress`, `error`, `can_render`, `block_reason`, `thumb_t`, `wave_t` |
| POST | `/api/batches/{id}/editor/render` | `editor_start_render` | `{segments: [{uid, in, out}], add: [scene_id], save_prev?: boolean}` | Validates `busy_reason` (blocks 400 while busy/rendering/analyzing or source missing for `add`); normalizes segments to `{uid, in, out}` (`uid` from `uid`/`key` or `"i:<i>"`, `in >= 0`), `add` to ints; 400 if both empty or `save_prev` is not a boolean. `save_prev` defaults to `true`: keep the current `final.mp4` as `final.prev.mp4`; `false`: overwrite `final.mp4` directly and delete any stale `final.prev.mp4` after success. Saves `prev` status, sets batch `rendering`, enqueues `editor_render` with `payload={segments, add, prev, save_prev}` and returns `editor.editor_state` (with `rendering=true`) |
| GET | `/api/batches/{id}/editor/thumb` | `editor_thumb` | Query `i` (clip index), `t` (`thumb_t` mtime token) | Cached 192px JPEG for clip midpoint (`editor.thumb_for`), generated via ffmpeg from `final.mp4` |
| GET | `/api/batches/{id}/editor/wave` | `editor_wave` | — | `{step: 0.1, duration, peaks: [0..255 ints]}` waveform peaks cached in `data/cache/waves/<batch_id>/<final_mtime>.json` |

## Cache management

| Method | Path | Handler | Notes |
|---|---|---|---|
| GET | `/api/cache/info` | `get_cache_info` | Returns sizes (`clips`, `thumbs`, `waves`, `tmp`) in bytes via `editor.dir_size` |
| POST | `/api/cache/clear` | `clear_cache` | Clears clip/thumb/wave caches and `data/tmp` render leftovers. Refuses while any batch `rendering` (protects active renders) |

## Settings, LLM providers & developer mode

| Method | Path | Handler | Body | Purpose |
|---|---|---|---|---|
| GET | `/api/settings` | `get_settings` | — | `settings_payload()`: effective settings + `llm_provider`, `llm_providers` list, `llm_key_set` for active provider, `provider_keys` map (`{provider_id: bool}` — booleans, never raw keys), `providers` metadata, resolved `ffmpeg`/`ffprobe` paths, `quality_presets`, `preset_mbps`, `render_speed`, `default_prompt` (`rating.default_system_prompt()`), `prompt_version` (6), `presets` info; includes persisted app settings such as `tutorial_done` |
| PUT | `/api/settings` | `put_settings` | Partial settings dict (`ui_language`, `theme`, `layout`, `ui_scale`, `prompt_system`, `llm_provider`, `llm_api_key` / `deepseek_api_key`, `rating`, `transcribe`, `presets`, `render`, `features`, `rerank`, `hook_trim`, `auto_target`, `target_minutes`, `scene`, `sound`, `close_to_tray`, `notifications`, `tutorial_done`, etc.) | Merges & saves to SQLite (`settings` row `key='app'`). LLM keys are saved separately into `.env` (`provider_key`/`save_provider_key` → `*_API_KEY` env var per provider) and stripped from SQLite JSON. `prompt_system` passes `clean_custom_prompt`. Side effects: `transcribe.parallel` (clamped 1..8, default 2) → `worker.set_parallel`, `features`/`auto_target`/`hook_trim` changes queue background `select` jobs for existing batches (`reapply_ratings` for features) |
| POST | `/api/settings/reset-dev` | `reset_dev` | — | Resets only `DEV_SETTING_KEYS` (`prompt_system`, `rating`, `transcribe`, `whisper_model`, `whisper_fallback_model`, `presets`, `render`, `features`, `rerank`, `hook_trim`, `auto_target`, `target_minutes`, `scene`, `sound`) to defaults, queues background `select` jobs with cached-rating reapply, and calls `worker.set_parallel`. Theme/language/API keys/batches untouched |
| POST | `/api/llm/models` | `llm_models` | `{provider?, base_url?, key?}` | Fetches available chat model ids from provider API (`rating.list_models`) using the saved key if `key` is omitted. The custom OpenAI-compatible provider may omit a key and sends no `Authorization` header; returns `{ok, models: [...]}` or `{ok: false, error}` |
| POST | `/api/settings/test-llm` | `test_llm` | `{provider?, base_url?, model?, key?}` | Checks the configured API. A custom OpenAI-compatible endpoint may omit a key; returns `{ok, detail}` |
| POST | `/api/settings/test-deepseek` | `test_deepseek` | `{key?}` | Legacy convenience route for DeepSeek check; returns `{ok, detail}` |

## Notes for agents

- `worker.enqueue(kind, **payload)` packs `payload` into `(kind, payload_dict)` on the queue and attaches a per-operation `cancel_event` token scoped to `batch_id`/`file_id` (released when the job finishes); batch routes use `{batch_id}` path param and scene routes use `{scene_id}`. `worker.cancel_scope(batch_id=..., file_id=...)` sets matching tokens; `worker.cancel_event` remains the global shutdown event. Frontend always passes integers from route state.
- Route handlers that mutate selection/cuts never edit `final.mp4` until `POST .../render` or `POST .../editor/render` is called. Disk replacement of `final.mp4` happens atomically in the worker (`replace_retry` with retries for Windows file locks). Editor rebuilds preserve the previous final as `final.prev.mp4` by default (`save_prev=true`) or replace `final.mp4` without a backup when `save_prev=false` (deleting existing `final.prev.mp4` only after a successful replacement); `render_job` from the batch page never creates `final.prev.mp4`.
