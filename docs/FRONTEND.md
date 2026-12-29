# Frontend Architecture (`app/static/` — vanilla HTML/CSS/JS, no build step)

Loaded by pywebview WebView2 from `http://127.0.0.1:<port>/`. `index.html` sets the Goldcut document title and header brand, loads `/static/icon.ico` as the favicon, `/static/style.css`, and one classic script `/static/app.js` (not `type="module"`). Top-level `function` declarations and `const` bindings share one global script scope; `window.NR` exposes a small debug/test API.

## 1. File responsibilities & code map inside `app.js`

`app.js` is organized into sections (search by section comment banner `// ---------- ... ----------`):

| Section / area | Main symbols & purpose |
|---|---|
| API & formatting helpers | `api(method, url, body)` (fetch JSON, throws `Error(detail)` on non-2xx), `fmtDur`, `fmtSize`, `fmtTime`, `fmtMin`, `esc()` (**escape every dynamic string before `innerHTML`**) |
| Icons & constants | `ICONS` map (inline SVG paths, rendered by `ic(name, size)`), `THEMES` (10 ids: `ember`, `paper`, `midnight`, `daylight`, `nord`, `frost`, `moss`, `sage`, `plum`, `blush`), `LAYOUTS` (`stack`, `console`, `film`), `SCALES` (`0.9, 1.0, 1.1, 1.25`), `LANGS` |
| I18N & settings state | `I18N = {ru: {...}, en: {...}}` (444 keys each), `t(key, params?)` replaces `{param}` placeholders, `LANG`, `APP` (client cache of UI settings + presets/mbps/render_speed), `applyTheme`, `setTheme`, `applyLayout`, `setLang` |
| UI primitives | Custom dropdown (`ddButton`, `ddSet`, `ddBind`, `ddCloseAll`) — replaces native `<select>` look; `openModal(title, html, onMount)` (mounts into `#modal-root`, closes on Esc, backdrop click or `[data-close]`; `onMount(modalEl, closeFn)`); `confirmModal(title, text)` → Promise<bool>; toast `toast(msg, kind)` |
| Global tooltip system | Elements with `data-tip` (and optional `data-tip-head`) get one shared floating `.g-tip` card after ~380 ms hover delay (`showGTip`, `hideTip`). CSS sets `.g-tip .st-text { white-space: pre-line; }` so `\n` in tooltips renders line breaks |
| Shell & routing | `renderChrome()` builds top nav (`Видео / Редактор / Настройки`, theme/lang quick controls); `parseHash()` → `route = {name, id?}`; `refreshRoute()` (hashchange handler) dispatches: |
| Hash route table | `#/` or empty → `name='videos'` → `renderBatches()`; `#/batch/<id>` → `name='batch'` → `openBatch(id)`; `#/editor` or `#/editor/<id>` → `name='editor'` → `renderEditor(id)`; `#/settings` → `name='settings'` → `renderSettings()`; `#/dev` → `name='dev'` → `renderDev()` |
| Videos list page | `renderBatches()` — list of batches with output badges, delete, create batch form |
| Batch (video detail) page | `openBatch(id)` sets up polling + sub-renderers: `renderFiles(d)` (file list, add/retry/remove allowed while analyzing, per-file status & progress including `cancelled` + retry, move and reverse controls via `POST /api/batches/{id}/files/order`; Explorer drops restore the visible file order; truncated file names reveal the full name and path in the shared scene tooltip), `renderScenes(d)` (scene table with checkboxes, score/type badges, tooltips with hook/features/rating breakdown, filter/sort, autoselect/all/none, «Оценить заново»), `renderTargetMode()` & `renderPresets()` (manual/auto runtime segmented control, quality presets with dynamic size/time estimate using `preset_mbps` and `render_speed`), `renderFab` (floating bottom-left «Собрать итог» button + hover card with clips/runtime/size estimate/progress/cancel; cancel also shown during analysis/select), `renderResult(d)` (final.mp4 path/meta + `.res-actions` buttons: Published toggle, «Перейти в редактор» (`#btn-to-editor`), «Открыть папку»; cleanup modal below; `renderEvents` journal + console viewer). `applyBatchState` shows an analysis/select progress banner with «Отменить анализ» (`[data-cancel-analysis]` → `cancelBatchWork()`); per-file `analyzing → cancelled` transition toasts `notif.analysisCancelled` |
| Settings page | `renderSettings()` — LLM provider selector, API key input (never pre-filled with secret; key optional for the custom OpenAI-compatible provider), model dropdown with «load models» button + custom model entry, base URL, test connection, output folder, Whisper params, theme/layout/scale/language cards, close-to-tray & notifications toggles, cache clear section, button «Режим разработчика» → `#/dev`. For a custom endpoint, model loading starts after the base URL is entered. |
| Developer page | `renderDev()` — `prompt_system` textarea with `isCustom` check vs `s.default_prompt`, badge `#d-prompt-badge` (`встроенный v{v}` via `s.prompt_version` or `свой`), save sends `prompt_system: ''` when textarea equals `default_prompt`; numeric params for rating/transcribe/whisper/features/rerank/hook_trim/auto_target/render/presets; `#d-parallel` segments 1..8 with `#d-parallel-warn` warning when >3; «Сбросить на стандартный» (prompt) and «Сброс дев-параметров» (`POST /api/settings/reset-dev`) |
| Editor module | Starts at `// ---------- editor ----------` (~line 2380) to `// ---------- drop from explorer ----------` (~line 3660). Details below |
| Drag & drop & debug API | Window `dragover`/`drop` handlers (`onFilesDropped` via pywebview file paths bridge or input paths), `window.NR = {state, poll, ed(), onFilesDropped, ...}` used for diagnostics and automated CDP tests |

## 2. Polling & lifecycle rules

- Global batch poll: `pollTimer = setInterval(pollBatch, 1200)` started by `openBatch`; cleared when leaving the batch route (route guard inside `pollBatch` also prevents writing into a stale DOM after navigation).
- Background selection/resegment (`batch.stage === 'select'`, not `rendering`): `applyBatchState` shows a progress banner with `stage_detail`/`progress`, `updateSummary` mirrors progress in `#set-saved`, `renderScenes` disables autoselect/all/checkbox actions, and `blockReason` prevents rendering until selection finishes.
- Editor render poll: `ED.renderPoll` (`setInterval` 1200 ms in `edStartPoll`, `edStopPoll` clears). While `st.rendering` it refreshes progress bar/stage; when `wasRendering` turns false it re-fetches full `/editor` state, calls `edApplyState` (rebuilds model from new `final.mp4`/`scenes.json`, reloads video `src` with `?t=<mtime>` cache-buster, reloads wave and thumbs via `thumb_t`/`wave_t` tokens) and toasts completion/error/cancelled.
- Editor media loading: `edApplyState` starts the video and waveform independently. `loadeddata`/`error` update the video overlay; `edLoadWave` keeps a visible waveform status until the peak request completes or fails.
- Always use `edLeave()` (called when leaving editor route) to remove `document` `keydown` listener (`ED.keyHandler`), window `resize` listener, rAF loop (`ED.raf`), poll timers and pause/clear `<video>` `src` — otherwise global hotkeys leak into other pages.

- Console (`bindConsole`) loads log rows when expanded and supports error filtering, copying and opening the log file. The summary shows only the Console label.

## 3. Editor module deep dive (`ED` model)

### Core state fields (`const ED = {...}`)
- Identity/state: `batchId`, `state` (raw response of `GET .../editor`), `clips` (array of clip objects), `total` (timeline length in seconds — max of sum of clip durations and `output.duration`), `mode` (`'final'` or `'draft'`), `pps` (pixels per second zoom).
- Playback: `playhead` (seconds on current `final.mp4` time axis — **the timeline coordinate system is the OLD `final.mp4`**, not compressed post-delete time), `playing`, `speed` (default 1, `ED_SPEEDS = [0.25, 0.5, 0.75, 1, 2, 2.5, 3, 4]`), `curCi` (clip index under playhead, `-2` forces first highlight).
- Selection: `selected = {ci, pi}` or `null`. `edUpdatePlayhead` recomputes `selected` via `edPartAtTime(playhead)` on scrub/seek/playback, which is why `Delete` always hits the piece under the playhead.
- Edits: `clips[i].parts = [{a, b, on}]` (relative to `c.final_start`; initially single part `{a:0, b:duration, on:true}`); `added` (Set of excluded scene ids); `disabled` (sorted flat array `[absStart, absEnd]` recomputed by `edRecompute()`).
- History: `undoStack` and `redoStack` (arrays, max 100 snapshots via `edPushUndo()`). Snapshot shape: `{parts: {uid: [[a,b,on], ...]}, added: [...], selected}`. `uid` = `c.clip_key || "i:" + i` (`c.uid` in model) — stable across clips array order.
- Cuts/markers/adds rendering cache: `cutEls` (array `{el, t, near}` for cheap `.near` toggling without DOM rebuild on every frame), `markers` (`[{id, t, label, color}]`, loaded/saved in `localStorage` key `nr_ed_marks_<batchId>`).
- UI bookkeeping: `thumbsT`, `wave`, `waveLoading`/`waveError`, `waveLoadId`, `waveTop`, `videoLoading`/`videoError`, `renderMtime`, `renderPoll`, `busy`, `drag`, `excludedOpen`, `marksDocHandler`. Separate indicators show video loading and waveform generation.

### Key functions & flow
- `edModelFromState(st)` builds fresh `ED.clips` with one part per clip; `edRecompute()` rebuilds `ED.disabled`; `edAfterChange()` recomputes disabled intervals and re-renders stats, timeline, list, draft skips — **every mutation path must call `edPushUndo()` BEFORE changing `parts`/`added` and `edAfterChange()` after** (Delete key, double-click part block, chip/row checkboxes, cut `S`, toolbar toggle, add-scene checkbox, reset button all follow this).
- Cutting: `edCutAtPlayhead()` finds clip & part via `edPartAtTime(playhead)`/`edClipAt`, requires interior distance >0.2 s from both edges, replaces part `pi` with two adjacent parts, sets `ED.selected = {ci, pi: pi+1}`.
- Toggling: `edTogglePart(ci, pi)` flips `p.on`; `edToggleClip(ci, on)` sets all parts of clip. Disabled rendering: `.ed-pblock.off` CSS (red hatch + 2 px red inset border + `×` via `::after`) and `.ed-pchip.off` in list. `.ed-pblock.sel` shows selection outline.
- Timeline DOM layers inside `#ed-tl-inner` (order matters for stacking):
  1. `#ed-ruler` (`top:0`, height 22 px) with `#ed-ruler-marks` on top (`z-index:8`, `.ed-mark-pin` flags) and `.ed-markers-lines` vertical dashed lines,
  2. `<canvas id="ed-wave" class="ed-wave-canvas">` positioned over wave band (`top:23px`, height 44 px, outside `#ed-tl-scroll` visually synced in `edDrawWave`),
  3. `#ed-blocks` (`top:68px`, height 68 px) containing `.ed-block` → `.ed-pblock` pieces with `background-image` thumbnails from `/editor/thumb?i=<ci>&t=<thumb_t>`,
  4. `#ed-cuts` (`top:22px`, `bottom:0`, **`z-index:8` above `.ed-playhead` `z-index:7`**, `bottom:36px` when `.has-adds` so lines don't cross white add blocks) with `.ed-cut` (`::before` white 3px bar + `::after` top triangle; `.ed-cut.near` amber `#ffd166` glow when `|playhead - t| < 0.6`),
  5. `#ed-add-layer` (`top:139px`, height 32 px, shown only with `.ed-tl-inner.has-adds`, container height becomes 174 px) with `.ed-add-guide` dashed vertical insertion markers and white `.ed-add-block` blocks (`edRenderAdds`),
  6. `#ed-playhead` (accent 2px line + top triangle).
- Zoom: `ED.pps` clamped between `edMinPps()` (fit width) and `edMaxPps()` (2× fit width or 30 px/s floor); Ctrl+wheel zoom anchors around mouse time (`scrollLeft` adjusted to keep `anchorT` under cursor); `edFitZoom` fits whole final; `edDrawWave` renders canvas peaks scaled to `ED.pps` and `scrollLeft`.
- Playback & preview modes: `edTogglePlay`, `edFrameLoop` (rAF updates playhead from `v.currentTime` and in `draft` mode jumps `v.currentTime` over `edSkipTime(v.currentTime)` intervals), `loadedmetadata` and `edTogglePlay` re-apply `v.playbackRate = ED.speed` (browser resets rate on load in some paths). `edSetSpeed(sp, hud)` clamps 0.25–4 and updates `#ed-speed` label/`.active` + HUD `#ed-speed-hud` (auto-hide 950 ms); `edStepSpeed(±1)` walks `ED_SPEEDS` array indices.
- Navigation: `edJumpScene(dir)` builds sorted deduped stop points `[0, total-0.05, clip starts, internal part boundary starts]`, jumps to next point `> t+0.12` (or previous `< t-0.45` for `dir<0`) and `edSeek`s to `target + 0.02`.
- Hotkeys (`edKeyHandler` on `document`):
  - Ignores events when `route.name !== 'editor'`, a `.modal-backdrop` is open, target is input/textarea/select/contentEditable, or `Alt` held.
  - `Ctrl/Cmd+Z` → undo, `Ctrl+Shift+Z` or `Ctrl+Y` → redo; `Space` play/pause; `S` cut; `Delete`/`Backspace` toggle part under selection/playhead; `ArrowLeft`/`ArrowRight` cut/scene step; `J`/`L` speed down/up; `M` add marker; `Escape` closes markers popover.
  - Marker edit modal inputs handle their own `Enter` (and modal open guard prevents editor hotkeys firing inside modal).
- White added-block placement (`edRenderAdds`): merges enabled parts into `seq` items `{fo, ss, add:0, t0, t1, title}` and added scenes `{fo, ss, add:1, dur, title}`, sorts by `(fo, ss, add)` where `fo` comes from `ED.state.files_order[String(file_id)]` (matches worker rebuild sort!) and finds nearest non-add item after (`posT = next.t0`, or `prev.t1` at end) → draws `.ed-add-guide` at `posT * ED.pps` and `.ed-add-block` near it with non-overlap (`prevRight + 6`) and tooltip noting schematic position.
- Rebuild request (`edDoRender`): collects enabled parts into `segments: [{uid, in: round(a,3), out: round(b,3), on: true}]` and `add: [...ED.added]`, shows `confirmModal`, pauses video & clears `src` (releases file handle before rebuild), `POST .../editor/render`, then starts poll.

## 4. Conventions every agent must follow

1. **Bilingual strings:** add every user-visible string to **both** `I18N.ru` and `I18N.en` with identical `{placeholder}` tokens. Use `t('key', { x })` for dynamic values.
2. **No em dash `—`** in `I18N` values or UI labels/tooltips (use `·`, `-` or `:`). Long dashes in comments are fine but avoid them in code strings too.
3. **Escape dynamic text:** `esc()` for titles, filenames, paths, user labels, provider strings before interpolating into HTML. `esc` also escapes quotes for attribute contexts used with double quotes.
4. **Tooltips on controls:** give new buttons `data-tip="${esc(t('tip...'))}"` and add `tip.*` strings to both locales.
5. **CSS:** reuse `var(--surface)`, `var(--raised)`, `var(--hair)`, `var(--hair-2)`, `var(--text)`, `var(--text-2)`, `var(--muted)`, `var(--accent)`, `var(--accent-soft)`, `var(--danger)` tokens so all 10 themes (5 dark, 5 light) look right. Check disabled/contrast states in a dark theme and `paper` (light theme). `style.css` has CRLF endings and appended overrides at the bottom — check specificity and order.
6. **Verify:** run `.venv/Scripts/python.exe scripts/check_project.py` — it enforces I18N parity, placeholders, em-dash ban and JS syntax automatically.
