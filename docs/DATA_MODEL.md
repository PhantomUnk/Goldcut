# Data Model — SQLite, Disk Layout, Caches & Client Storage

## 1. SQLite database (`data/app.db`)

Connection rules in `app/db.py`:
- Path resolved dynamically as `paths.DB_PATH` on every `_connect()` call (so tests can monkeypatch `paths` safely).
- `PRAGMA foreign_keys = ON` on every connection; `sqlite3.Row` factory (dict-like rows; code converts via `dict(row)` or dict access).
- Per-operation connection context manager commits on success, rolls back on exception, closes via context (`with _lock, _connect() as c` in `init_db`; `db.tx()` for multi-statement transactions). A module-level `threading.RLock` serializes writes/helpers. Timeout 30 s.
- Schema bootstrap: `db.init_db()` executes `SCHEMA` (`CREATE TABLE IF NOT EXISTS ...`) then `_ensure_columns(c)` (idempotent `PRAGMA table_info` + `ALTER TABLE ADD COLUMN` migrations). Adding a new column: add it to `SCHEMA` **and** to `_ensure_columns` so existing DBs upgrade cleanly.

### Tables and columns

`batches` — one video project ("Видео"):

| Column | Type / default | Meaning |
|---|---|---|
| `id` | INTEGER PK AUTOINCREMENT | Batch id (used in routes and `#/batch/<id>`) |
| `name` | TEXT NN `''` | Display name (defaults to first file stem on first files add) |
| `status` | TEXT NN `'draft'` | `draft` / `analyzing` / `review` / `rendering` / `done` / `uploaded` / `archived` |
| `settings_json` | TEXT NN `'{}'` | Per-batch settings overrides JSON (sound gains, scene params, etc.; see `settings.batch_settings`) |
| `target_minutes` | REAL NN `15` | Target final runtime in minutes (0 = keep everything); ignored when `target_mode='auto'` |
| `target_mode` | TEXT NN `'manual'` | Added by `_ensure_columns`: `manual` or `auto` (auto budget via `scenes.auto_target`) |
| `quality_preset` | TEXT NN `'quality'` | Preset id (`quality` / `balance` / `size` — mapped via `settings.quality_presets` CQ) |
| `stage`, `stage_detail`, `progress` | TEXT `''`, TEXT `''`, REAL `0` | Current job stage code, human-readable stage text, 0–100 progress. Selection/resegment jobs use `stage='select'` (banner + disabled scene actions in UI) |
| `pending_task` | TEXT NN `''` | Migration-added (`_ensure_columns`): JSON of latest pending/running background scene job (`{resegment, reset_user, reapply_ratings, rev}`); flags of overlapping requests are OR-merged, `rev` supersedes stale queued jobs, used by `Worker.recover` |
| `error` | TEXT NULL | Last fatal batch-level error message |
| `created_at`, `updated_at` | REAL | Unix timestamps (`db.now()`) |
| `uploaded_at` | REAL NULL | Timestamp when user marked «Опубликовано» (Published) |
| `upload_url` | TEXT NULL | Optional URL saved alongside Published mark |
| `archived_at`, `freed_bytes` | REAL / INTEGER NULL | Set by source cleanup (recycle bin); `freed_bytes` includes dropped clip cache when requested |
| `output_dir` | TEXT NULL | Absolute path of output folder (`output/<Batch name>` by default) |

`files` — source video file inside a batch (cascade-deleted with batch):

| Column | Type / default | Meaning |
|---|---|---|
| `id` | INTEGER PK | File id (`data/work/<file_id>/` named after it) |
| `batch_id` | INTEGER NN FK→batches(id) ON DELETE CASCADE | Parent batch |
| `path` | TEXT NN | Absolute source video path (owner source — never moved/copied by app) |
| `name` | TEXT NN | Filename with extension (`Path(path).name`) |
| `size` | INTEGER NN `0`, `mtime` REAL NN `0` | Source size in bytes & mtime at insert; used for change/cache validation |
| `duration` | REAL NULL, `fps` REAL NULL, `width`/`height` INTEGER NULL, `audio_tracks` INTEGER NULL | Populated by synchronous ffprobe in `add_files` (and refreshed by worker `analyze_file`) |
| `tracks_json` | TEXT NN `'[]'` | Migration-added: probed audio track metadata list (`index`, `codec`, `channels`, `channel_layout`, `language`, `title`, `bit_rate`), aligned with track ordinal `0..n-1` |
| `roles_json` | TEXT NN `'[]'` | Migration-added: per-track roles aligned with `tracks_json`: `voice` (transcribed, in mix), `app` (mix only, quieter by `game_offset_db`), `ignore` (excluded from analysis/features/render). Missing/invalid JSON derives roles from legacy `mode`: `full3` → 0,1 Voice + 2 App; other/legacy → default (track 0 Voice, rest App) |
| `gains_json` | TEXT NN `'[]'` | Migration-added: per-track gain sliders in dB (clamped ±12 in UI/API), aligned with tracks |
| `mode` | TEXT NULL | Legacy marker: `full3` (mic/Discord/game) or `simple`; new analyses store `roles` (roles drive everything, old rows are not migrated) |
| `status` | TEXT NN `'pending'` | `configured` → `pending` → `analyzing` → `ready`, `error` or `cancelled`. `configured` = added/probed and waiting for manual «Начать анализ» (`recover` never starts it). Interrupted `analyzing` reset to `pending` on restart; if `stage='rate'` it is re-queued as a `rate` job instead of full `analyze`. User cancel during full analysis marks pending/analyzing files `cancelled` and clears their scenes; retry starts them again from cached workdir files. Cancel of rating-only returns files to `ready` |
| `stage`, `stage_detail`, `progress` | stage text, detail text (`_ensure_columns`), 0–100 float | Per-file analysis stage shown in UI |
| `error` | TEXT NULL | Fatal analysis error |
| `rating_error` | TEXT NULL | Non-fatal LLM rating error (file still becomes `ready` with `score=NULL` scenes) |
| `order_idx` | INTEGER NN `0` | Order within batch — new files are appended in drop/pick order in `add_files`; changed manually via `POST /api/batches/{id}/files/order`; also used by editor rebuild ordering |
| `created_at` | REAL NN | Insert timestamp |

`scenes` — scene segment belonging to a file (cascade-deleted with file):

| Column | Type / default | Meaning |
|---|---|---|
| `id` | INTEGER PK | Scene id (used in `keep_user` toggle, `ED.added` scene ids, API `scene_ids`) |
| `file_id` | INTEGER NN FK→files(id) ON DELETE CASCADE | Parent file |
| `idx` | INTEGER NN | 0-based index in file (0-based internally; UI displays `idx + 1`) |
| `start_sec`, `end_sec`, `duration` | REAL NN | Source-time boundaries (seconds) and length |
| `score` | REAL NULL | Final score used by UI/autoselect: `clamp(score_llm + feature_bonus, 0, 10)` rounded to 0.1 |
| `score_llm` | REAL NULL | Raw LLM score before audio feature bonus (migration-added) |
| `type` | TEXT NULL | Canonical type code `funny` / `action` / `chatter` / `story` / `routine` / `tech` / `unclear` (`normalize_type` maps RU/en aliases) |
| `title`, `summary` | TEXT NULL | Title 3–6 words in scene speech language; 1–2 sentence summary explaining the moment/joke |
| `keep_auto` | INTEGER NN `0` | Auto-selection decision (0/1) computed by `scenes.auto_select` / `pipeline.apply_autoselect`; `auto_select` budgets effective clip durations including `hook_trim` |
| `keep_user` | INTEGER NULL | Explicit user override (`1` keep, `0` drop, `NULL` = follow `keep_auto`). Effective keep = `keep_user if keep_user is not None else keep_auto` |
| `hook` | TEXT NULL | Verbatim punchline quote returned by LLM (migration-added) |
| `hook_start`, `hook_end` | REAL NULL | Matched source timestamps of hook (`match_hook` finds quote in file transcript segments) |
| `features_json` | TEXT NULL | JSON dict of per-scene feature values used to compute audio/feature bonus |

`settings` — key/value table (`key TEXT PK`, `value TEXT NOT NULL`): single important row `key = 'app'` containing merged app settings JSON. `events` — `id INTEGER PK`, `batch_id INTEGER NULL`, `ts REAL`, `level TEXT` (`info`/`warn`/`error`), `message TEXT` — batch event journal (`db.log_event`, also mirrored into global console log with `#batch_id` prefix via `db.py` lazy `logs` import).

### Batch status state machine

- `refresh_batch_status(batch_id)` in `batches.py` derives status from `files` statuses **only if** current batch status is not `rendering` and not `archived`: no files → `draft`; any file `pending` or `analyzing` → `analyzing`; all files `configured` → `draft`; otherwise → `review`. (`configured` files alone keep the batch in `draft` and are never auto-started on restart; once files are analyzed or retried it becomes `review` with `stale: true` output meta until re-rendered.)
- `render` / `editor_render` jobs set `status='rendering'`. Success → `done` (or editor rebuild restores/sets `done` and resets `uploaded_at`/`upload_url`/`status='uploaded'` to `done`). Cancel/error → restores `review`/previous status (editor job saves `prev` in job payload; render restores `review`). `mark_uploaded` → `uploaded`; `cleanup_batch` → `archived`. Deleting a batch is allowed while `analyzing`/`rendering`: worker tokens are cancelled first and in-flight jobs skip DB writes / log / notification when rows are gone.

## 2. App settings JSON (`settings` row `key='app'`)

Built by `settings.default_app_settings()`, deep-merged with stored JSON (`_deep_merge`), then `_migrate_settings`:
- Identity/UI: `settings_version` (currently `4`), `theme` (`gold`), `layout` (`console` — one of `stack`, `console`, `film`), `ui_language` (`auto` resolved to `ru`/`en` from Windows UI language on first run, then `ru` or `en`), `ui_scale` (`1.0`), `window` (`{w:1020, h:680}`).
- LLM: `llm_provider` (`deepseek` | `openai` | `anthropic` | `openrouter` | `custom` — see `settings.LLM_PROVIDERS`), `llm_model`, `llm_base_url`, `prompt_system` (`""` = built-in prompt v6 with `Голос`/`Голос 1..N` wording; cleaned by `clean_custom_prompt` if SHA1 matches legacy v3/v4/v5 defaults via `LEGACY_PROMPT_SHA1S`). The custom OpenAI-compatible provider can use a local endpoint such as `http://localhost:5001/v1` without an API key; if a key is supplied, it is still stored in `.env`.
- Whisper/transcription: `whisper_model` (`large-v3-turbo`), `whisper_fallback_model` (`medium`), plus nested `transcribe` (`parallel` 1–8, default 2, `language`, `beam_size`, `vad_filter`, model overrides per `DEV_SETTING_KEYS`).
- Selection/scene parameters: `target_minutes` (default app-level 15.0), `quality_preset` (`quality`), `scene` (`DEFAULT_SCENE`), `features` (`enabled`, `motion` default False, `strength` default 2.0), `rerank` (`enabled` True), `hook_trim` (`enabled`, `min_scene_sec` 110, `window_sec` 90, `min_clip_sec` 55), `auto_target` (`share` 0.33, `min_minutes` 15, `max_minutes` 120, `threshold` 6, `gap_min` 0.75), `sound` (`gains_db`, `fade_seconds`, `game_offset_db`, `loudnorm_i`).
- Render/presets: `render` (`nvenc_preset`, `lookahead`, `maxrate`, `bufsize`, `audio_bitrate` — see `DEFAULT_RENDER`), `presets` (`cq` and `mbps` per quality/balance/size; `mbps` defaults calibrated to 20/14/9 Mbps in `settings_version` 3 migration).
- App behavior: `output_dir` (`""` → `paths.DEFAULT_OUTPUT_DIR`), `close_to_tray` (True), `notifications` (True), `tutorial_done` (False on a fresh install with no `settings` row; an existing stored settings JSON missing the key is migrated to True so existing users are not shown the tutorial; `reset_dev_settings` leaves it untouched).

**Secrets (API keys) are NOT stored in this JSON.** `save_app_settings` explicitly strips `deepseek_api_key` and `llm_api_key` (and server `put_settings` handles keys separately) and writes provider keys via `_write_env_value` to `.env` next to app/exe:
- `DEEPSEEK_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENROUTER_API_KEY`, `CUSTOM_API_KEY` (mapped per provider in `settings.LLM_PROVIDERS[key_env]`).
- Legacy/default env fallbacks read by `default_app_settings`: `DEEPSEEK_MODEL`, `DEEPSEEK_BASE_URL`.
- `.env` is gitignored. `GET /api/settings` returns only boolean flags (`provider_keys`, `llm_key_set`), never secret values.

## 3. Filesystem layout & workdir artifacts

Paths (dev): `<project>/data/...`, `<project>/output/...`. Frozen exe: paths relative to **exe directory** (`paths.app_dir()`), not `_MEIPASS` (bundled read-only resources like `app/static` and `tools/ffmpeg` are under `_internal`/`sys._MEIPASS`).

```text
data/
  app.db                                  SQLite DB (default rollback journal mode)
  work/
    _rerank_<batch_id>.json               2nd-pass LLM rerank cache (input hash + result)
    <file_id>/                            Per-file analysis cache & workdir
      probe.json                          ffprobe metadata incl. color_tags and audio_meta
      signature.json                      {size, mtime, roles} for transcript reuse
      voice_<i>.wav                       16 kHz mono wav per Voice track index (legacy full3 used voice1/voice2.wav, simple analysis.wav)
      game.wav                            Mixed App-track audio wav (LUFS/game envelope use; only when App tracks exist)
      transcript_v<i>.json                Per Voice track transcript: {segments: [{start,end,text}], ...} (legacy full3: transcript_voice1/2.json, simple: transcript.json)
      vad.json                            VAD speech intervals {speech: [...], per_track: [[...], ...]}
      game_env.json, voice_env.json       Loudness envelopes (game / voice dB envelopes) for feature bonus
      motion_env.json                     Optional 1 fps motion values (only if features.motion enabled)
      lufs.json                           Measured per-track LUFS (`I:` ebur128)
      ratings_cache.json                  Per-file LLM rating cache
  cache/
    clips/<batch_id>/v_<sig>.mp4          Encoded clip video cache (no audio)
    clips/<batch_id>/a_<sig>.wav          Matching clip mixed audio wav (f32 48 kHz stereo)
    thumbs/<batch_id>/<final_mtime>_<i>.jpg   Editor block thumbnails (192 px wide, keyed by final.mp4 mtime int)
    waves/<batch_id>/<final_mtime>.json   Waveform peaks cache (0.1 s buckets)
  tmp/                                    Ephemeral render scratch (`render_<batch_id>_<ts>/`, `edit_<batch_id>_*`); deleted in finally; cleaned by /api/cache/clear
  logs/
    console.log                           JSON-lines global console log (ring buffer in memory + file trim)
output/<BatchName>/                       (root configurable via settings.output_dir)
  final.mp4                               Final assembled video
  final.prev.mp4                          Previous final kept by an editor rebuild when save_prev=true; removed after a successful rebuild with save_prev=false
  scenes.json                             Manifest of last assembled final (see below)
  chapters.txt                            Optional paste-ready YouTube chapters (`timecode title` lines), written on demand by `POST /api/batches/{id}/chapters/save`
```

### `output/<Batch>/scenes.json` schema (written by current `render_job` / `editor_render_job`)

```jsonc
{
  "batch": "Batch name",
  "generated_at": 1735000000.0,
  "total_duration": 1234.567,
  "clips": [
    {
      "clip_key": "<16-hex make_clip_sig>", // absent in very old/demo outputs; editor falls back to uid = "i:<idx>"
      "file": "<file name>",
      "file_id": 1,
      "source_start": 120.5, "source_end": 180.2,
      "final_start": 0.0, "duration": 59.7,
      "title": "...", "summary": "...", "score": 7.5,
      "scene_ids": [12, 13]
    }
  ],
  "params": {
    "fps": 60.0, "mixed": false, "ref_w": 1920, "ref_h": 1080,
    "cq": 23, "encoder": "nvenc", "audio_bitrate": "256k", "loudnorm_i": -16,
    "render": {"nvenc_preset": "...", "lookahead": ..., "maxrate": "...", "bufsize": "..."},
    "sound": {"gains_db": [0, 0, 0], "fade_seconds": ..., "game_offset_db": ..., "loudnorm_i": -16} // gains_db is the shared fallback snapshot; actual per-file gains live in files.gains_json
  }
}
```
YouTube chapters are not stored in `scenes.json`: `chapters.build_chapters()` derives them on read from `total_duration` and each clip's `final_start` / `duration` / `title` (consecutive same-title editor pieces are merged, pieces shorter than 10 s are skipped/absorbed into the previous chapter, the first chapter is always `0:00`, and fewer than 3 valid chapters makes export unavailable). `batches.read_output_meta()` attaches the computed result as `output.chapters` / `/api/batches/{id}/chapters`.

`editor.editor_state` tolerates missing keys via `.get(...)` defaults (older demo manifests without `clip_key` or `params` still open in editor; pieces can be rebuilt only for clips with valid cache or sources).

## 4. Content-addressed cache keys (why cache never serves stale video)

- Source identity: `(size, mtime)` stored in `files` and checked by `editor._source_ok` (`abs(st_mtime - f.mtime) <= 1.5` tolerance). Transcript reuse additionally checks `data/work/<file_id>/signature.json`.
- Clip cache key `editor.make_clip_sig` (SHA1[:16] over sorted JSON payload `"v": 3`):
  `fid`, `size`, `mtime`, `s` (source start rounded 0.001), `e`, `fps`, `cq`, `enc` (encoder), `fade`, `g` (track gains rounded 0.01), `tracks` (ordered active source track indices), `vf`, `ct` (color tags), `cfg` (`nvenc_preset`, `lookahead`, `maxrate`, `bufsize` for nvenc). Role changes alter `tracks` and/or `g`, so the cache misses and re-encodes.
  If any visual/audio/render parameter changes, key changes → cache miss → re-encode. Files on disk named `v_<key>.mp4` and `a_<key>.wav` (`editor.clip_file`).
- Piece signature `editor.make_piece_sig` (`"p" + sha1[:15]`): wraps base clip key + piece `in`/`out` + fps/cq/encoder/cfg.
- LLM rating cache key `rating.scene_key(model, text, prompt_hash)` = `sha1(f"{prompt_hash}|{model}|{text}")[:20]` where `text` = scene transcript lines formatted as `H:MM:SS Speaker: text` (`scene_text`). Changing `prompt_system`, `llm_model`, or scene transcript/time boundaries automatically misses cache and calls LLM — but **existing rows in `scenes` are only overwritten when a rate job runs** («Оценить заново» or initial analysis). `rate_file(..., only_unscored=True)` (batch «Оценить неоценённые») restricts the candidate rows to `score IS NULL`, so already rated scenes and `keep` selection stay untouched. `apply_cached_ratings` only applies already-cached LLM results + recomputed feature bonus after feature/weight changes without network calls.

## 5. Browser/WebView storage

- `localStorage` in WebView2 stores **only editor markers**: key `nr_ed_marks_<batchId>` → JSON array `[{id, t, label, color}]` (t in seconds on `final.mp4` timeline, color from fixed 5-color palette, label ≤ 120 chars). All other preferences (theme, layout, language, scale, LLM settings) persist in SQLite via `/api/settings`, not localStorage.
- Unsaved editor edits (`parts` cuts/toggles, `ED.added`, undo/redo stacks) live only in JS memory (`ED`) and are intentionally discarded on page reload or re-entering the Editor route — only «Пересобрать итог» persists edits into `final.mp4` + `scenes.json`.
