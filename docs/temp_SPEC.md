# Temporary Spec · Per-track roles (Voice / App / Ignore)

Status legend: `[ ]` todo, `[x]` done.

## Goal

Replace the rigid `full3` / `simple` mode scheme with explicit per-file, per-track roles:

- **Voice** (`voice`) - transcribed separately; can be assigned to multiple tracks.
- **App** (`app`) - mixed into the result only, kept quieter than voices by `game_offset_db`.
- **Ignore** (`ignore`) - excluded from analysis, features and render.

One local English commit on `main` (no push). Old `full3` / `simple` rows are **not migrated** (owner deletes them manually); code must tolerate them without crashing.

## Decisions

- Adding files probes media only and stores per-track metadata; it does **not** start analysis. Analysis starts manually via the «Начать анализ» button.
- Default roles: 1 audio track -> track 0 Voice; 2+ tracks -> track 0 Voice, all others App. No metadata guessing.
- Validation: a file with no Voice track (empty roles or all Ignore) blocks analysis and render with a clear message.
- Multiple Voice tracks: each is transcribed separately; speaker labels are `Голос` for one Voice and `Голос 1`, `Голос 2`, ... for several. Overlap feature considers any pair of Voice tracks (time covered by >= 2 voice tracks).
- Role change after analysis (file status not `configured`): warn in UI; after confirmation reset analysis state (scenes, ratings cache, work dir, batch clip cache) and auto-restart analysis.
- Gain sliders: if all files in the batch have the same audio track count -> shared sliders; if counts differ -> per-file sliders grouped and labelled `имяфайла.расширение`. Slider count equals the file's audio track count. Ignore-track sliders stay visible but disabled/dimmed.
- Roles/gains are stored per file (`files.roles_json`, `files.gains_json`) so mixed track counts within one batch render correctly.
- Legacy files without `roles_json` derive effective roles from old `mode`: `full3` -> tracks 0 and 1 Voice, track 2 App; `simple` / other -> track 0 Voice, remaining App. Legacy `mode=full3` transcripts (`transcript_voice1/2.json`, speakers `Я`/`Друг`) remain readable; legacy `simple` (`transcript.json`, speaker `Голос`) remains readable.
- UI role names: ru `Голос` / `Звук` / `Игнор`, en `Voice` / `App` / `Ignore`.
- No UI em dash; I18N ru/en parity with matching placeholders; use CSS variables and tooltips (`data-tip`).

## Data model

New columns on `files` (both `db.SCHEMA` and `db._ensure_columns`):

- `tracks_json TEXT NOT NULL DEFAULT '[]'` - list of probed audio track metadata (`index`, `codec`, `channels`, `channel_layout`, `language`, `title`, `bit_rate` as available; `index` = ffmpeg audio stream ordinal 0..n-1).
- `roles_json TEXT NOT NULL DEFAULT '[]'` - list aligned with tracks: `"voice" | "app" | "ignore"`.
- `gains_json TEXT NOT NULL DEFAULT '[]'` - list of floats (dB, clamped ±12 in UI) aligned with tracks.

New file status `configured` = added/probed, waiting for manual analysis. `pending` means queued for analysis (explicitly started); `recover()` still resumes interrupted `analyzing`/`pending` only.

Batch status derivation (`refresh_batch_status`):

- no files -> `draft`
- any file `pending`/`analyzing` -> `analyzing`
- all files `configured` (or only configured + none analyzed) -> `draft`
- otherwise -> `review` (non-active states like ready/error/cancelled)

`scenes.json` keeps `params.sound` (`fade_seconds`, `game_offset_db`, `loudnorm_i`, `gains_db` shared snapshot) and clip signatures include active track list + roles-derived gains.

## API

- `POST /api/batches/{id}/files` - insert rows as `configured`, probe each with `media.probe` (store metadata columns, roles/gains defaults). Never enqueue analysis. Keep batch draft/review/etc. via `refresh_batch_status`.
- `POST /api/batches/{id}/analyze` - start manual analysis for all non-active non-ready files (`configured`, `error`, `cancelled`); validate every file has >=1 Voice and track metadata; set targets to `pending`, batch `analyzing`, enqueue `analyze`; returns state. 400 with clear message when nothing to analyze or validation fails.
- `PATCH /api/batches/{id}/files/{file_id}/tracks` - update roles and/or gains for one file. Roles length must equal track count; allowed values only. If roles change after analysis: require `confirm: true` (409 otherwise with confirmation text), reset file analysis (delete scenes, work dir, batch clip cache for file? batch clips cleared) and auto-enqueue analysis (set `pending`, batch `analyzing`). Gains-only updates just save. Reject while rendering or file active (`pending`/`analyzing`). Returns state.
- `PATCH /api/batches/{id}/gains` - shared mode: `{gains_db: [...]}` when all files have same track count -> save clamped array on every file + batch settings sound; per-file mode: `{gains: {file_id: [...]}}` -> validate lengths, save per file. Reject while rendering or active analysis? Allow when done/archived? rejected on archived/rendering. Returns state.
- `POST /api/batches/{id}/files/{file_id}/retry` - validate Voice roles, set `pending`, enqueue (used for error/cancelled/ready re-analysis; role validation applies).
- `build_batch_state` adds per-file parsed `tracks`, `roles`, `gains`; batch-level `gains_shared` bool, `no_voice_files` list, `can_analyze`/`analyze_block_reason`.
- `render_check` blocks if rendering/archived/select/no files/active analysis/pending configured?/no ready/no clips/no Voice in any file.
- `cancel` treats pending/analyzing only; configured files are untouched.

## Analysis pipeline

- Roles are resolved from `roles_json`, falling back to legacy `mode` mapping. Ignore tracks skipped entirely.
- Voice tracks: extract mono 16 kHz wav per source track (`voice_{i}.wav`), transcribe separately (`transcript_v{i}.json`), VAD per Voice track (ordered by source track index), union speech segments; speaker labels ordered with transcripts.
- App tracks: mixed envelope for game loudness (`game.wav` from all App tracks, `game_env.json`); if no App tracks, `game_db = None`. Multiple App tracks mixed into one wav.
- Voice envelopes: `voice_env.json` aligned with Voice tracks.
- Features: `scene_features` overlap across any pair of Voice tracks when >=2 Voice tracks; loud_voice/game features unchanged semantics.
- `rating.load_transcripts` and `pipeline.load_feature_context` support new role-based files and legacy rows; legacy full3 speakers stay `Я`/`Друг`, simple stays `Голос`.
- Prompt default updated to describe `Голос`/`Голос 1..N` voices; bump `PROMPT_VERSION` to 6; add old default prompt hash to `LEGACY_PROMPT_SHA1S`.

## Render & editor

- `media.render_clip(src, start, end, fps, n_frames, tracks, gains_db, cq, out_video, out_wav, fade, encoder, ...)`: explicit ordered source track indices `tracks` and aligned `gains_db`; output mixes only active tracks (Voice + App), each with `aformat` + `volume`, `amix normalize=0`.
- Worker helpers resolve per-file active tracks and gains:
  - lufs key/signature includes source size/mtime + active track indices; measure only active tracks.
  - target: Voice `-20.0`, App `-20.0 - game_offset`; add per-track slider; clamp ±30.
  - legacy rows without `gains_json` fall back to batch `sound.gains_db` padded by track index.
- `editor.make_clip_sig` v3 includes explicit `tracks` + `gains` (roles reflected through tracks/targets); update both render paths (`render_job`, `editor_render_job`).
- `editor.busy_reason` must consider `configured`? (no, configured is idle).

## Frontend

- I18N ru/en: role names, track metadata, «Начать анализ», validation/confirm strings, tooltips; no em dash.
- Files panel:
  - per file: probed metadata line; per-track rows with track number/label, metadata summary (codec, channels, language, title), compact custom role dropdown styled like settings (Голос/Звук/Игнор), gain slider (shared or per-file location handled by gains panel split).
  - pre-analysis state `fstatus.configured` ("Готов к анализу"/"Ready to analyze"): show "Начать анализ" button (batch-level in files panel header or panel action) enabled only when validation passes; disabled with reason when no Voice. Show inline warning for file with no Voice.
  - role change on analyzed file (`status !== 'configured'` and not active/ready? specifically any non-configured): confirm modal warning; on confirm PATCH with `confirm: true` (backend auto-restarts analysis).
  - keep remove/move/reverse/retry/reanalyze.
- Gains panel:
  - dynamic sliders count from tracks. If all files same track count -> one shared grid (`s.sound.gains_db` or first file's gains), labels `Голос 1`/`Звук 2`... or track-aware labels; edits apply to all files via `/gains`.
  - if counts differ -> groups per file labelled `name.ext`, each with N sliders using that file's gains; edits PATCH `/gains` `{gains:{fid:[...]}}`.
  - Ignore-role track sliders disabled and visually dimmed.
  - Ensure unchanged settings saves don't clobber per-file gains: only send gains through dedicated `/gains` endpoint, not `PATCH /api/batches` settings.
- `applyBatchState` signatures include roles/gains/tracks/status/configured to re-render files and gains; `blockReason` includes no-Voice and configured/unanalyzed blocks matching backend; `renderFab` shows start-analysis availability only where useful.
- `style.css` append-only rules using theme variables; check dark + `paper`.

## Docs

Update `ARCHITECTURE.md`, `docs/API.md`, `docs/DATA_MODEL.md`, `docs/FRONTEND.md` for roles, status, endpoints, probe metadata, render/analysis changes.

## Verification checklist

- [x] Spec written.
- [x] DB schema + migrations (`tracks_json`, `roles_json`, `gains_json`, default status handling).
- [x] `media.probe` track metadata + `render_clip` explicit tracks/gains.
- [x] Shared role helpers (validate/defaults/effective roles/labels/active tracks) in low-level module (`batches.py`).
- [x] `settings.py` gains handling (no 3-track clamp; defaults).
- [x] `server.py`: add probe-only + configured, analyze endpoint, track PATCH with confirm/restart, gains PATCH, retry, state fields, render_check, cancel, batch settings gains clamp.
- [x] `worker.py`: recover skip configured/resume started; role-based analyze_file; multi-voice transcripts/VAD/features; app envelope; `_file_lufs` active tracks; `render_job` + `editor_render_job` per-file gains/tracks; scenes.json sound.
- [x] `pipeline.py` / `rating.py` / `features.py`: role-based loaders, labels, multi-voice overlap, prompt v6 + legacy hash.
- [x] `editor.py`: clip sig v3 tracks/gains.
- [x] Frontend: I18N, files role UI, validation/start analysis, role-change confirm+restart, gains shared/per-file dynamic, signatures, blockReason, CSS.
- [x] Docs updated.
- [x] `scripts/check_project.py` passes.
- [x] Isolated tests pass (temp paths, no real data/LLM, mocked LLM): migrations, defaults, probe metadata, add no-auto-analyze, validation, roles/gains endpoints, role change confirm/reset, render_check, multi-voice analysis/render helper/sig, legacy recovery.
- [x] Single English commit on local `main`, no push.
