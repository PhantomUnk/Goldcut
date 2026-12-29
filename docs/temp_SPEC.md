# Temporary Spec · 4 features (working document)

Status legend: `[ ]` todo, `[x]` done.

> Note: `rating.max_tokens` / `dev.maxTokens` stays **unchanged** (explicit owner decision).

## Commit plan (local `main`, English commits, no push)

1. `Allow parallel transcription up to 8` - feature 1
2. `Add fullscreen mode to editor` - feature 2
3. `Add first-run onboarding tutorial` - feature 3
4. `Export YouTube chapters from final cut` - feature 4

---

## Feature 1 · Parallel transcription up to 8

### Requirements
- Default stays **2**.
- Hard cap removed from 3 -> **8** (worker clamp, server clamp, dev UI choices).
- Setting lives only on the developer page (`#/dev`, `#d-parallel`).
- If selected value **> 3**, show a clear warning in the dev UI (VRAM may not be enough; no auto VRAM detection).
- User hardware reference: RTX 4060 Ti 8 GB.

### Implementation
- [x] `app/worker.py`: `start()` and `set_parallel()` clamp `1..8`.
- [x] `app/server.py`: `_clean_transcribe()` clamp `parallel` `1..8`.
- [x] `app/static/app.js`: dev page parallel seg buttons `1..8`; warning element shown when active > 3; save sends parsed value.
- [x] `app/static/app.js`: i18n strings in both `ru` and `en` (no em dash, matching placeholders).
- [x] Docs: `ARCHITECTURE.md`, `docs/API.md`, `docs/DATA_MODEL.md` / `docs/FRONTEND.md` as needed.
- [x] `scripts/check_project.py` passes.
- [x] Isolated backend smoke test (clamp 8, default 2, >8 clamped, <1 clamped).
- [x] Commit 1.

---

## Feature 2 · Editor fullscreen + Ctrl+~ hotkey

### Requirements
- Button near time/mode controls in the editor controls bar, distinct expand icon + tooltip (`data-tip`).
- Expands the video fullscreen (native Fullscreen API `requestFullscreen()` on `.ed-video-wrap`, CSS fallback overlay class if unsupported/rejected).
- All existing editor hotkeys stay active in fullscreen: `Space`, `S`, `Delete`, arrows, `J`/`L`, `M`, undo/redo (`Ctrl+Z` / `Ctrl+Y` / `Ctrl+Shift+Z`), `Esc`.
- `Ctrl+~` toggles enter/exit fullscreen by `e.code === 'Backquote'` (works with any keyboard layout). `Esc` also exits (native behavior / handler).
- Button icon/state syncs with `fullscreenchange`.
- `edLeave()` cleans up fullscreen state/listeners.

### Implementation
- [x] `app/static/app.js`: editor HTML button `#ed-fullscreen` (near `#ed-time` / `#ed-mode`), icon in `ICONS` or inline svg.
- [x] `app/static/app.js`: `edToggleFullscreen()`/`edExitFullscreen()`, fullscreen state, `fullscreenchange` listener; keydown handler checks `e.ctrlKey && e.code === 'Backquote'` before returning early (and handles `Escape`).
- [x] `app/static/app.js`: i18n `ed.*` strings ru/en for tooltip.
- [x] `app/static/style.css`: fullscreen video wrapper styles, button active state, CSS fallback overlay class (CRLF-safe append).
- [x] `app/static/app.js`: `window.NR.ed()` exposes fullscreen flag if useful.
- [x] Docs: `docs/FRONTEND.md` (+ `ARCHITECTURE.md` if editor flows listed).
- [x] `scripts/check_project.py` passes.
- [x] Isolated/manual verification & commit 2.

---

## Feature 3 · First-run onboarding tutorial

### Requirements
- Modal with step slider (progress), Back / Next / Skip; one-click Skip.
- Shown only on **first launch**; existing users (already have settings) missing the flag are treated as already seen (not bothered).
- Fresh install (`no stored settings row`) shows tutorial.
- 5-6 short steps covering: what Goldcut is, API key, creating a batch / dropping files, analysis, scenes/review, render, editor, publish/chapters, safe cleanup. (6 steps planned, combining sensibly.)
- Step for API key includes button "Open settings" that closes the tutorial (or jumps) and navigates to `#/settings`, then highlights the `#s-key` API key field.
- Next alone advances; no step requires a completion action.
- Language follows interface language `ru`/`en` (both locales in `I18N`, matching placeholders, no em dash).
- Arrow keys `ArrowLeft`/`ArrowRight` navigate; `Esc`/Skip closes; `Enter` maybe Next (optional).
- Persist `tutorial_done` flag in SQLite app settings; add to defaults / settings payload (`tutorial_done` in `GET /api/settings`, saved via `PUT /api/settings`).
- Default theme only is fine.

### Implementation
- [x] `app/settings.py`: `tutorial_done` default + migration rule: if stored app settings existed before upgrade (i.e. existing installs) treat as done; simplest: `default_app_settings()` has `tutorial_done: False`, but on load of existing settings if key absent -> set `True`; if no settings row at all -> `False` (fresh install). Also freshly saved first-run without key? Need careful logic in `get_app_settings`/`_migrate_settings`.
- [x] `app/server.py`: include `tutorial_done` in `settings_payload()` and `patch` allowlist in `PUT /api/settings`.
- [x] `app/static/app.js`: `I18N` strings `tut.*` ru/en; tutorial overlay/modal renderer with step slider dots/bars, Back/Next/Skip buttons, keyboard handling (arrows, Esc), API step "Open settings" button -> close, navigate `#/settings`, highlight `#s-key` (CSS class for a few seconds, scrollIntoView, focus).
- [x] `app/static/app.js`: after `boot()` loads `GET /api/settings` into `APP`, if `!APP.tutorial_done` open tutorial (only when initial route is main/batches? run after first route render; ensure not shown over editor).
- [x] `app/static/app.js`: when finished/skipped, mark done locally and `PUT /api/settings {tutorial_done: true}` (fire-and-forget with catch).
- [x] `app/static/style.css`: tutorial overlay/modal styles + highlight animation, use CSS variables, works dark/paper (append CRLF-safe).
- [x] Docs: `docs/API.md`, `docs/DATA_MODEL.md`, `docs/FRONTEND.md`, `ARCHITECTURE.md` as needed.
- [x] `scripts/check_project.py` passes.
- [x] Isolated backend smoke test (defaults/payload/PUT) & commit 3.

---

## Feature 4 · YouTube chapters text export

### Requirements (variant A only: paste-ready text, no OAuth/upload)
- Produce paste-ready text of `timecode + title` lines from final `scenes.json` scenes on the **final timeline** (`final_start` of each clip).
- YouTube rules:
  - First chapter must start at `0:00`.
  - At least 3 chapters.
  - Each chapter at least 10 seconds.
- Respect editor cuts / short pieces: merge/skip short pieces sensibly (e.g. merge a clip shorter than 10 s into the previous chapter when possible; first chapter starts at 0:00; if final cut has fewer than 3 valid chapters or is shorter than needed, return/indicate unavailable gracefully).
- Export UI in result section (and/or editor): copy-to-clipboard and save `.txt` file (e.g. `chapters.txt` in output dir or download).
- Implement pure backend helper producing chapters + endpoint(s), UI copy/save buttons with tooltips, i18n ru/en.

### Implementation
- [ ] Add pure helper (e.g. `app/chapters.py` or in `batches.py` — low-level module, no heavy deps) `build_chapters(meta)` / `format_chapters` / `write_chapters`.
- [ ] `app/server.py`: endpoint `GET /api/batches/{id}/chapters` (and `POST .../chapters/file` or include text in state/result payload? Check `read_output_meta`/state payload) — decide simple: include chapters in `/state` result meta if final exists, plus `POST /api/batches/{id}/chapters/save` writes `chapters.txt` to output dir? Or UI copy + save endpoint. Keep consistent and documented.
- [ ] `app/server.py` / `app/batches.py`: read `scenes.json` clips (`final_start`, `duration`, `title`, etc.) and generate chapters.
- [ ] `app/static/app.js`: result section buttons (copy chapters, save chapters .txt) shown when chapters available; i18n `chapters.*` ru/en; tooltips; escape titles.
- [ ] `app/static/style.css` if needed.
- [ ] Docs: `docs/API.md`, `docs/FRONTEND.md`, `docs/DATA_MODEL.md` if new file/output.
- [ ] Tests via isolated DB + synthetic `scenes.json` (first 0:00, >=10 s, >=3, merge/skip, <3 unavailable), commit 4.

---

## Verification checklist (all features)
- [ ] `.venv/Scripts/python.exe scripts/check_project.py` passes.
- [ ] Backend smoke test on isolated temp copy with monkeypatched `paths.*`, `server.worker.start = lambda: None`, mocked LLM, no real user data/secrets; clean temp dirs.
- [ ] Commits on local `main`, English messages, no push.
- [ ] Docs in sync (`ARCHITECTURE.md`, `docs/API.md`, `docs/DATA_MODEL.md`, `docs/FRONTEND.md`).

## Progress log
- [x] Baseline check passed at HEAD `1e5b4b6`.
- [x] Feature 1 committed (parallel transcription up to 8, warning >3).
- [x] Feature 2 committed (editor fullscreen + Ctrl+~).
- [x] Feature 3 committed (first-run onboarding tutorial).
- [ ] Feature 4 committed.
- [ ] Final docs/status update.
