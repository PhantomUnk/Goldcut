import json
import math
import os
import re
import shutil
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import batches, chapters, cleanup, db, dialogs, editor, logs, media, notify, paths, pipeline, rating, scenes as scenes_mod, settings
from .batches import read_output_meta, refresh_batch_status
from .media import find_tool
from .worker import worker

_ops_lock = threading.RLock()


def fmt_bytes(n) -> str:
    n = float(n or 0)
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if n < 1024 or unit == "ГБ":
            return f"{n:.0f} {unit}" if unit == "Б" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} ГБ"


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    paths.TMP_DIR.mkdir(parents=True, exist_ok=True)
    paths.WORK_DIR.mkdir(parents=True, exist_ok=True)
    worker.start()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=str(paths.static_dir())), name="static")


def get_batch(batch_id: int) -> dict:
    b = db.query_one("SELECT * FROM batches WHERE id=?", (batch_id,))
    if not b:
        raise HTTPException(404, "Видео не найдено")
    return b


def get_file(batch_id: int, file_id: int) -> dict:
    f = db.query_one("SELECT * FROM files WHERE id=? AND batch_id=?", (file_id, batch_id))
    if not f:
        raise HTTPException(404, "Файл не найден")
    return f


def enqueue_select(batch_id: int, resegment: bool = False, reset_user: bool = False,
                   reapply_ratings: bool = False):
    with _ops_lock:
        _enqueue_select(batch_id, resegment, reset_user, reapply_ratings)


def _enqueue_select(batch_id: int, resegment: bool = False, reset_user: bool = False,
                    reapply_ratings: bool = False):
    with db.tx() as c:
        row = c.execute("SELECT status, pending_task FROM batches WHERE id=?", (batch_id,)).fetchone()
        if not row or row["status"] == "archived":
            return
        old = {}
        if row["pending_task"]:
            try:
                parsed = json.loads(row["pending_task"])
                if isinstance(parsed, dict):
                    old = parsed
            except Exception:
                old = {}
        flags = {
            "resegment": bool(old.get("resegment")) or bool(resegment),
            "reset_user": bool(old.get("reset_user")) or bool(reset_user),
            "reapply_ratings": bool(old.get("reapply_ratings")) or bool(reapply_ratings),
        }
        task = json.dumps({**flags, "rev": os.urandom(8).hex()}, ensure_ascii=False)
        if row["status"] == "rendering":
            c.execute("UPDATE batches SET pending_task=? WHERE id=?", (task, batch_id))
        else:
            detail = "Пересборка сцен" if flags["resegment"] else "Подбор сцен"
            c.execute(
                "UPDATE batches SET stage='select', stage_detail=?, progress=0, pending_task=? WHERE id=?",
                (detail, task, batch_id),
            )
    worker.enqueue("select", batch_id=batch_id, task=task, **flags)


def build_batch_state(batch_id: int) -> dict:
    b = get_batch(batch_id)
    files = db.query("SELECT * FROM files WHERE batch_id=? ORDER BY order_idx, id", (batch_id,))
    file_ids = [f["id"] for f in files]
    scene_rows = []
    if file_ids:
        marks = ",".join("?" * len(file_ids))
        scene_rows = db.query(f"SELECT * FROM scenes WHERE file_id IN ({marks}) ORDER BY file_id, idx", file_ids)

    scenes_by_file = {fid: [] for fid in file_ids}
    for sc in scene_rows:
        sc["keep"] = bool(sc["keep_user"] if sc["keep_user"] is not None else sc["keep_auto"])
        scenes_by_file[sc["file_id"]].append(sc)

    app_s = settings.get_app_settings()
    hook_cfg = app_s.get("hook_trim") or {}
    per_file = {}
    total_sel, total_clips = 0.0, 0
    for f in files:
        seld = [
            {
                "id": sc["id"], "start": sc["start_sec"], "end": sc["end_sec"], "duration": sc["duration"],
                "title": sc.get("title") or "", "summary": sc.get("summary") or "",
                "hook": sc.get("hook"), "hook_start": sc.get("hook_start"), "hook_end": sc.get("hook_end"),
                "type": sc.get("type"), "score": sc.get("score"),
            }
            for sc in scenes_by_file.get(f["id"], []) if sc["keep"]
        ]
        try:
            clips = scenes_mod.selected_clips(seld, hook_cfg)
        except Exception:
            clips = []
        sel = sum(float(c["duration"]) for c in clips)
        per_file[f["id"]] = {"selected_seconds": round(sel, 2), "clips": len(clips), "selected_minutes": round(sel / 60, 2)}
        total_sel += sel
        total_clips += len(clips)
    eff_sec, target_info = pipeline.effective_target(b, scene_rows, app_s)

    bset = settings.batch_settings(b)
    fallback_gains = (bset.get("sound") or {}).get("gains_db") or []
    no_voice_files = []
    track_counts = set()
    for f in files:
        f["tracks"] = batches.file_tracks(f)
        f["roles"] = batches.file_roles(f)
        f["gains"] = batches.file_gains(f, fallback=fallback_gains)
        f["has_voice"] = "voice" in f["roles"]
        if not f["has_voice"]:
            no_voice_files.append(f["id"])
        track_counts.add(len(f["tracks"]))
    gains_shared = len(track_counts) <= 1
    analyze_targets = [f for f in files if f["status"] in ("configured", "error", "cancelled")]
    analyze_block = ""
    if b["status"] == "archived":
        analyze_block = "Видео в архиве: исходники удалены"
    elif b["status"] == "rendering":
        analyze_block = "Идёт сборка"
    elif b.get("stage") == "select":
        analyze_block = "Идёт подбор сцен"
    elif not files:
        analyze_block = "Сначала добавьте файлы"
    elif any(f["status"] in ("pending", "analyzing") for f in files):
        analyze_block = "Анализ уже идёт"
    elif not analyze_targets:
        analyze_block = "Нет файлов, ожидающих анализа"
    else:
        for f in analyze_targets:
            if int(f.get("audio_tracks") or 0) < 1:
                analyze_block = f"Файл «{f['name']}»: не найдены аудиодорожки"
                break
            if not f["has_voice"]:
                analyze_block = f"Файл «{f['name']}»: назначьте хотя бы одну дорожку «Голос»"
                break
    can_analyze = not analyze_block and bool(analyze_targets)

    can_render, reason = render_check(b, files, total_clips)
    out_meta = read_output_meta(b)
    if out_meta:
        out_meta["clips_bytes"] = editor.dir_size(editor.clips_dir(batch_id))
        out_meta["prev_exists"] = (Path(b["output_dir"]) / "final.prev.mp4").exists()
    llm = settings.llm_config()
    state = {
        "batch": {
            **b,
            "settings": bset,
        },
        "files": files,
        "scenes": scene_rows,
        "totals": {
            "selected_seconds": total_sel,
            "selected_minutes": round(total_sel / 60, 2),
            "target_minutes": round(eff_sec / 60, 2),
            "target_mode": b.get("target_mode") or "manual",
            "target_info": target_info,
            "clips": total_clips,
            "per_file": per_file,
        },
        "output": out_meta,
        "events": db.query("SELECT * FROM events WHERE batch_id=? ORDER BY id DESC LIMIT 20", (batch_id,)),
        "has_key": bool(llm["key"]) or not llm.get("key_required", True),
        "can_render": can_render,
        "render_block_reason": reason,
        "can_analyze": can_analyze,
        "analyze_block_reason": analyze_block,
        "gains_shared": gains_shared,
        "no_voice_files": no_voice_files,
    }
    return state


def render_check(b: dict, files: list[dict], clips: int):
    if b["status"] == "rendering":
        return False, "Идёт сборка"
    if b["status"] == "archived":
        return False, "Исходники удалены в архив"
    if b.get("stage") == "select":
        return False, "Идёт подбор сцен"
    if not files:
        return False, "Сначала добавьте файлы"
    if any(f["status"] in ("pending", "analyzing") for f in files):
        return False, "Идёт анализ файлов"
    for f in files:
        if f["status"] in ("configured", "ready"):
            if int(f.get("audio_tracks") or 0) < 1:
                return False, f"Файл «{f['name']}»: не найдены аудиодорожки"
            if not batches.has_voice(f):
                return False, f"Файл «{f['name']}»: назначьте хотя бы одну дорожку «Голос»"
    if any(f["status"] == "configured" for f in files):
        return False, "Есть файлы, ожидающие анализа · нажмите «Начать анализ»"
    if not any(f["status"] == "ready" for f in files):
        return False, "Нет файлов, готовых к сборке"
    if clips == 0:
        return False, "Не выбрано ни одной сцены"
    return True, ""


# ---------- страницы и служебное ----------


@app.get("/")
def index():
    return FileResponse(paths.static_dir() / "index.html")


@app.get("/api/ping")
def ping():
    return {"ok": True}


# ---------- партии ----------


@app.get("/api/batches")
def list_batches():
    batches = db.query("SELECT * FROM batches ORDER BY id DESC")
    out = []
    for b in batches:
        files = db.query("SELECT status, duration FROM files WHERE batch_id=?", (b["id"],))
        out_dur, out_size = None, None
        if b.get("output_dir"):
            d = Path(b["output_dir"])
            v = d / "final.mp4"
            if v.exists():
                out_size = v.stat().st_size
                sj = d / "scenes.json"
                if sj.exists():
                    try:
                        out_dur = json.loads(sj.read_text(encoding="utf-8")).get("total_duration")
                    except Exception:
                        pass
        out.append(
            {
                **b,
                "files_count": len(files),
                "source_seconds": sum(f["duration"] or 0 for f in files),
                "files_ready": sum(1 for f in files if f["status"] == "ready"),
                "files_error": sum(1 for f in files if f["status"] == "error"),
                "output_size": out_size,
                "output_duration": out_dur,
            }
        )
    return {"batches": out}


@app.post("/api/batches")
def create_batch(payload: dict = Body(default={})):
    app_s = settings.get_app_settings()
    name = str(payload.get("name") or "").strip()
    t = db.now()
    bid = db.execute(
        "INSERT INTO batches(name, status, settings_json, target_minutes, quality_preset, target_mode, created_at, updated_at) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (
            name,
            "draft",
            json.dumps(settings.default_batch_settings(app_s), ensure_ascii=False),
            float(app_s.get("target_minutes", 15)),
            app_s.get("quality_preset", "quality"),
            "auto" if payload.get("target_mode") == "auto" else "manual",
            t,
            t,
        ),
    )
    return {"id": bid}


@app.get("/api/batches/{batch_id}/state")
def batch_state(batch_id: int):
    get_batch(batch_id)
    return build_batch_state(batch_id)


@app.patch("/api/batches/{batch_id}")
def patch_batch(batch_id: int, payload: dict = Body(...)):
    b = get_batch(batch_id)
    cur = settings.batch_settings(b)
    new_name, new_target, new_q = b["name"], float(b["target_minutes"]), b["quality_preset"]
    new_tmode = b.get("target_mode") or "manual"
    scene_changed = False
    target_changed = False

    if "target_mode" in payload:
        tm = str(payload.get("target_mode") or "manual")
        if tm not in ("manual", "auto"):
            raise HTTPException(400, "Неизвестный режим хронометража")
        if tm != new_tmode:
            new_tmode = tm
            target_changed = True

    if "name" in payload:
        new_name = str(payload["name"] or "").strip()
    if "target_minutes" in payload:
        try:
            new_target = max(0.0, float(payload["target_minutes"]))
        except (TypeError, ValueError):
            raise HTTPException(400, "Некорректная целевая длительность")
        if abs(new_target - float(b["target_minutes"])) > 1e-9:
            target_changed = True
    if "quality_preset" in payload:
        if payload["quality_preset"] not in settings.quality_presets():
            raise HTTPException(400, "Неизвестный пресет качества")
        new_q = payload["quality_preset"]
    if isinstance(payload.get("settings"), dict):
        s = payload["settings"]
        if isinstance(s.get("scene"), dict):
            for k in settings.DEFAULT_SCENE:
                if k in s["scene"]:
                    try:
                        v = float(s["scene"][k])
                    except (TypeError, ValueError):
                        raise HTTPException(400, f"Некорректное значение «{k}»")
                    if v < 0 or (v == 0 and k != "min_scene"):
                        raise HTTPException(400, f"Значение «{k}» должно быть больше нуля")
                    if abs(v - cur["scene"][k]) > 1e-9:
                        scene_changed = True
                    cur["scene"][k] = v
        if isinstance(s.get("sound"), dict):
            so = s["sound"]
            if "gains_db" in so and isinstance(so["gains_db"], list):
                try:
                    cur["sound"]["gains_db"] = [max(-12.0, min(12.0, float(x))) for x in so["gains_db"]]
                except (TypeError, ValueError):
                    raise HTTPException(400, "Некорректные громкости дорожек")
            for k in ("fade_seconds", "game_offset_db", "loudnorm_i"):
                if k in so:
                    try:
                        cur["sound"][k] = float(so[k])
                    except (TypeError, ValueError):
                        raise HTTPException(400, f"Некорректное значение «{k}»")

    db.execute(
        "UPDATE batches SET name=?, target_minutes=?, quality_preset=?, target_mode=?, settings_json=?, updated_at=? WHERE id=?",
        (new_name, new_target, new_q, new_tmode, json.dumps(cur, ensure_ascii=False), db.now(), batch_id),
    )
    if scene_changed or target_changed:
        enqueue_select(batch_id, resegment=bool(scene_changed), reset_user=bool(target_changed))
    return build_batch_state(batch_id)


@app.delete("/api/batches/{batch_id}")
def delete_batch(batch_id: int):
    with _ops_lock:
        b = get_batch(batch_id)
        worker.cancel_scope(batch_id=batch_id)
        files = db.query("SELECT id FROM files WHERE batch_id=?", (batch_id,))
        db.execute("DELETE FROM batches WHERE id=?", (batch_id,))
        db.execute("DELETE FROM events WHERE batch_id=?", (batch_id,))
        for f in files:
            shutil.rmtree(paths.WORK_DIR / str(f["id"]), ignore_errors=True)
        shutil.rmtree(editor.clips_dir(batch_id), ignore_errors=True)
        editor.clear_derived(batch_id)
        try:
            for pat in (f"render_{batch_id}_*", f"edit_{batch_id}_*"):
                for d in paths.TMP_DIR.glob(pat):
                    shutil.rmtree(d, ignore_errors=True)
        except Exception:
            pass
    return {"ok": True}


# ---------- файлы ----------


@app.post("/api/batches/{batch_id}/files")
def add_files(batch_id: int, payload: dict = Body(...)):
    with _ops_lock:
        return _add_files(batch_id, payload)


def _add_files(batch_id: int, payload: dict):
    b = get_batch(batch_id)
    if b["status"] == "archived":
        raise HTTPException(400, "Видео в архиве: исходники удалены")
    raw_paths = payload.get("paths")
    if not isinstance(raw_paths, list):
        raise HTTPException(400, "paths должен быть списком")
    existing = db.query("SELECT path FROM files WHERE batch_id=?", (batch_id,))
    known = {os.path.normcase(os.path.abspath(f["path"])) for f in existing}
    last = db.query_one("SELECT COALESCE(MAX(order_idx), -1) AS m FROM files WHERE batch_id=?", (batch_id,))
    next_ord = int(last["m"]) + 1
    added, skipped = [], []
    t = db.now()
    fallback_gains = (settings.batch_settings(b).get("sound") or {}).get("gains_db") or []
    first_stem = None
    for raw in raw_paths:
        if not isinstance(raw, str) or not raw.strip():
            continue
        try:
            p = Path(raw.strip().strip('"')).expanduser().resolve()
        except Exception:
            skipped.append({"path": str(raw), "reason": "некорректный путь"})
            continue
        if not p.is_file():
            skipped.append({"path": str(p), "reason": "файл не найден"})
            continue
        key = os.path.normcase(str(p))
        if key in known:
            skipped.append({"path": str(p), "reason": "уже в партии"})
            continue
        known.add(key)
        try:
            info = media.probe(p)
        except Exception:
            skipped.append({"path": str(p), "reason": "ошибка чтения файла"})
            continue
        n_audio = int(info.get("audio_tracks") or 0)
        if n_audio < 1:
            skipped.append({"path": str(p), "reason": "нет аудиодорожек"})
            continue
        tracks_meta = info.get("audio_meta") or [{"index": i} for i in range(n_audio)]
        roles = batches.default_roles(n_audio)
        gains = []
        for i in range(n_audio):
            try:
                gains.append(max(-12.0, min(12.0, float(fallback_gains[i]))))
            except (IndexError, TypeError, ValueError):
                gains.append(0.0)
        st = p.stat()
        fid = db.execute(
            "INSERT INTO files(batch_id, path, name, size, mtime, duration, fps, width, height, audio_tracks, "
            "tracks_json, roles_json, gains_json, status, order_idx, created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                batch_id, str(p), p.name, st.st_size, st.st_mtime,
                info.get("duration"), info.get("fps"), info.get("width"), info.get("height"), n_audio,
                json.dumps(tracks_meta, ensure_ascii=False),
                json.dumps(roles, ensure_ascii=False),
                json.dumps(gains, ensure_ascii=False),
                "configured", next_ord, t,
            ),
        )
        next_ord += 1
        added.append(fid)
        if first_stem is None:
            first_stem = p.stem

    if added:
        new_name = b["name"] or first_stem or ""
        db.execute(
            "UPDATE batches SET name=?, updated_at=? WHERE id=?",
            (new_name, db.now(), batch_id),
        )
        refresh_batch_status(batch_id)
        db.log_event(batch_id, f"Добавлено файлов: {len(added)}")

    state = build_batch_state(batch_id)
    return {
        "added": [f for f in state["files"] if f["id"] in added],
        "skipped": skipped,
        "state": state,
    }


def _clamp_gains(raw, n_tracks: int) -> list:
    if not isinstance(raw, list) or len(raw) != n_tracks:
        raise HTTPException(400, f"Нужно указать громкость для каждой дорожки: {n_tracks}")
    out = []
    for x in raw:
        try:
            v = float(x)
        except (TypeError, ValueError):
            raise HTTPException(400, "Некорректная громкость дорожки")
        if not math.isfinite(v):
            raise HTTPException(400, "Некорректная громкость дорожки")
        out.append(max(-12.0, min(12.0, v)))
    return out


@app.post("/api/batches/{batch_id}/analyze")
def analyze_batch(batch_id: int):
    with _ops_lock:
        b = get_batch(batch_id)
        if b["status"] == "archived":
            raise HTTPException(400, "Видео в архиве: исходники удалены")
        if b["status"] == "rendering":
            raise HTTPException(400, "Идёт сборка")
        if b.get("stage") == "select":
            raise HTTPException(400, "Идёт подбор сцен")
        files = db.query("SELECT * FROM files WHERE batch_id=? ORDER BY order_idx, id", (batch_id,))
        if not files:
            raise HTTPException(400, "Сначала добавьте файлы")
        if any(f["status"] in ("pending", "analyzing") for f in files):
            raise HTTPException(400, "Анализ уже идёт")
        targets = [f for f in files if f["status"] in ("configured", "error", "cancelled")]
        if not targets:
            raise HTTPException(400, "Нет файлов, ожидающих анализа")
        for f in targets:
            if int(f.get("audio_tracks") or 0) < 1:
                raise HTTPException(400, f"Файл «{f['name']}»: не найдены аудиодорожки")
            if "voice" not in batches.file_roles(f):
                raise HTTPException(400, f"Файл «{f['name']}»: назначьте хотя бы одну дорожку «Голос»")
        for f in targets:
            db.execute(
                "UPDATE files SET status='pending', stage='', stage_detail='', progress=0, error=NULL, rating_error=NULL WHERE id=?",
                (f["id"],),
            )
        db.execute(
            "UPDATE batches SET status='analyzing', stage='', stage_detail='', progress=0, error=NULL, updated_at=? WHERE id=?",
            (db.now(), batch_id),
        )
        for f in targets:
            worker.enqueue("analyze", file_id=f["id"], batch_id=batch_id)
        db.log_event(batch_id, f"Запущен анализ файлов: {len(targets)}")
        return build_batch_state(batch_id)


@app.patch("/api/batches/{batch_id}/files/{file_id}/tracks")
def update_file_tracks(batch_id: int, file_id: int, payload: dict = Body(...)):
    with _ops_lock:
        b = get_batch(batch_id)
        f = get_file(batch_id, file_id)
        if b["status"] == "archived":
            raise HTTPException(400, "Видео в архиве: исходники удалены")
        if b["status"] == "rendering":
            raise HTTPException(400, "Идёт сборка")
        if b.get("stage") == "select":
            raise HTTPException(400, "Идёт подбор сцен")
        if f["status"] in ("pending", "analyzing"):
            raise HTTPException(400, "Файл уже анализируется")
        n = int(f.get("audio_tracks") or 0)
        if n < 1:
            raise HTTPException(400, "У файла не определены аудиодорожки")
        old_roles = batches.file_roles(f)
        fallback_gains = (settings.batch_settings(b).get("sound") or {}).get("gains_db") or []
        old_gains = batches.file_gains(f, fallback=fallback_gains)
        new_roles = list(old_roles)
        if payload.get("roles") is not None:
            raw = payload.get("roles")
            if not isinstance(raw, list) or len(raw) != n:
                raise HTTPException(400, f"Роли должны быть указаны для всех дорожек: {n}")
            new_roles = []
            for r in raw:
                if r not in batches.VALID_ROLES:
                    raise HTTPException(400, "Некорректная роль дорожки")
                new_roles.append(r)
        new_gains = list(old_gains)
        if payload.get("gains") is not None:
            new_gains = _clamp_gains(payload.get("gains"), n)
        roles_changed = new_roles != old_roles
        was_analyzed = f["status"] != "configured"
        if roles_changed and was_analyzed and not payload.get("confirm"):
            raise HTTPException(409, "Смена ролей после анализа перезапустит анализ файла · подтвердите действие")
        db.execute(
            "UPDATE files SET roles_json=?, gains_json=? WHERE id=?",
            (json.dumps(new_roles, ensure_ascii=False), json.dumps(new_gains, ensure_ascii=False), file_id),
        )
        if roles_changed and was_analyzed:
            shutil.rmtree(paths.WORK_DIR / str(file_id), ignore_errors=True)
            shutil.rmtree(editor.clips_dir(batch_id), ignore_errors=True)
            editor.clear_derived(batch_id)
            db.execute("DELETE FROM scenes WHERE file_id=?", (file_id,))
            db.execute(
                "UPDATE files SET status='pending', stage='', stage_detail='', progress=0, error=NULL, "
                "rating_error=NULL, mode=NULL WHERE id=?",
                (file_id,),
            )
            db.execute(
                "UPDATE batches SET status='analyzing', stage='', stage_detail='', progress=0, error=NULL, updated_at=? WHERE id=?",
                (db.now(), batch_id),
            )
            worker.enqueue("analyze", file_id=file_id, batch_id=batch_id)
            db.log_event(batch_id, f"Роли дорожек изменены · анализ перезапущен: {f['name']}")
        else:
            db.execute("UPDATE batches SET updated_at=? WHERE id=?", (db.now(), batch_id))
            if roles_changed:
                db.log_event(batch_id, f"Роли дорожек изменены: {f['name']}")
        return build_batch_state(batch_id)


@app.patch("/api/batches/{batch_id}/gains")
def update_batch_gains(batch_id: int, payload: dict = Body(...)):
    with _ops_lock:
        b = get_batch(batch_id)
        if b["status"] == "archived":
            raise HTTPException(400, "Видео в архиве: исходники удалены")
        if b["status"] == "rendering":
            raise HTTPException(400, "Идёт сборка")
        files = db.query("SELECT * FROM files WHERE batch_id=? ORDER BY order_idx, id", (batch_id,))
        if any(f["status"] in ("pending", "analyzing") for f in files):
            raise HTTPException(400, "Идёт анализ файлов")
        if isinstance(payload.get("gains"), dict):
            by_id = {str(f["id"]): f for f in files}
            updates = []
            for key, raw in payload["gains"].items():
                f = by_id.get(str(key))
                if not f:
                    raise HTTPException(400, f"Файл {key} не найден в этой партии")
                n = int(f.get("audio_tracks") or 0)
                updates.append((f["id"], _clamp_gains(raw, n)))
            for fid, vals in updates:
                db.execute("UPDATE files SET gains_json=? WHERE id=?", (json.dumps(vals, ensure_ascii=False), fid))
            db.execute("UPDATE batches SET updated_at=? WHERE id=?", (db.now(), batch_id))
        elif "gains_db" in payload:
            raw = payload.get("gains_db")
            if not isinstance(raw, list):
                raise HTTPException(400, "gains_db должен быть списком")
            counts = {int(f.get("audio_tracks") or 0) for f in files}
            if len(counts) > 1:
                raise HTTPException(400, "У файлов разное число дорожек · задайте громкость для каждого файла")
            if files:
                vals = _clamp_gains(raw, next(iter(counts)))
                for f in files:
                    db.execute("UPDATE files SET gains_json=? WHERE id=?", (json.dumps(vals, ensure_ascii=False), f["id"]))
            else:
                vals = _clamp_gains(raw, len(raw))
            cur = settings.batch_settings(b)
            cur["sound"]["gains_db"] = vals
            db.execute(
                "UPDATE batches SET settings_json=?, updated_at=? WHERE id=?",
                (json.dumps(cur, ensure_ascii=False), db.now(), batch_id),
            )
        else:
            raise HTTPException(400, "Нужно указать gains или gains_db")
        return build_batch_state(batch_id)


@app.post("/api/batches/{batch_id}/files/order")
def reorder_files(batch_id: int, payload: dict = Body(...)):
    b = get_batch(batch_id)
    if b["status"] in ("rendering", "archived"):
        raise HTTPException(400, "Недоступно в этом статусе видео")
    raw = payload.get("order")
    if not isinstance(raw, list) or not raw:
        raise HTTPException(400, "order должен быть списком id файлов")
    try:
        ids = [int(x) for x in raw]
    except Exception:
        raise HTTPException(400, "order должен содержать id файлов")
    existing = [f["id"] for f in db.query("SELECT id FROM files WHERE batch_id=?", (batch_id,))]
    if len(ids) != len(set(ids)) or set(ids) != set(existing):
        raise HTTPException(400, "order должен содержать все файлы видео")
    for i, fid in enumerate(ids):
        db.execute("UPDATE files SET order_idx=? WHERE id=? AND batch_id=?", (i, fid, batch_id))
    db.execute("UPDATE batches SET updated_at=? WHERE id=?", (db.now(), batch_id))
    db.log_event(batch_id, "Порядок файлов изменён")
    return build_batch_state(batch_id)


@app.delete("/api/batches/{batch_id}/files/{file_id}")
def delete_file(batch_id: int, file_id: int):
    with _ops_lock:
        b = get_batch(batch_id)
        f = get_file(batch_id, file_id)
        if b["status"] in ("rendering", "archived"):
            raise HTTPException(400, "Нельзя удалять файлы во время сборки или в архиве")
        if b["status"] in ("done", "uploaded"):
            raise HTTPException(400, "Итог уже собран · дособерите видео или удалите его из истории")
        worker.cancel_scope(file_id=file_id)
        db.execute("DELETE FROM files WHERE id=?", (file_id,))
        shutil.rmtree(paths.WORK_DIR / str(file_id), ignore_errors=True)
        db.execute("UPDATE batches SET updated_at=? WHERE id=?", (db.now(), batch_id))
        refresh_batch_status(batch_id)
        db.log_event(batch_id, f"Файл убран из партии: {f['name']}")
    return build_batch_state(batch_id)


@app.post("/api/batches/{batch_id}/files/{file_id}/retry")
def retry_file(batch_id: int, file_id: int):
    with _ops_lock:
        return _retry_file(batch_id, file_id)


def _retry_file(batch_id: int, file_id: int):
    b = get_batch(batch_id)
    f = get_file(batch_id, file_id)
    if b["status"] == "archived":
        raise HTTPException(400, "Видео в архиве: исходники удалены")
    if f["status"] == "analyzing":
        raise HTTPException(400, "Файл уже анализируется")
    if int(f.get("audio_tracks") or 0) < 1:
        raise HTTPException(400, f"Файл «{f['name']}»: не найдены аудиодорожки")
    if "voice" not in batches.file_roles(f):
        raise HTTPException(400, f"Файл «{f['name']}»: назначьте хотя бы одну дорожку «Голос»")
    db.execute(
        "UPDATE files SET status='pending', stage='', stage_detail='', progress=0, error=NULL, rating_error=NULL WHERE id=?",
        (file_id,),
    )
    if b["status"] in ("draft", "review", "done", "uploaded"):
        db.execute("UPDATE batches SET status='analyzing', updated_at=? WHERE id=?", (db.now(), batch_id))
    worker.enqueue("analyze", file_id=file_id, batch_id=batch_id)
    db.log_event(batch_id, f"Повторный анализ: {f['name']}")
    return build_batch_state(batch_id)


# ---------- сцены ----------


@app.patch("/api/scenes/{scene_id}")
def patch_scene(scene_id: int, payload: dict = Body(...)):
    sc = db.query_one("SELECT * FROM scenes WHERE id=?", (scene_id,))
    if not sc:
        raise HTTPException(404, "Сцена не найдена")
    f = db.query_one("SELECT * FROM files WHERE id=?", (sc["file_id"],))
    if not f:
        raise HTTPException(404, "Файл сцены не найден")
    b = get_batch(f["batch_id"])
    if b["status"] == "rendering":
        raise HTTPException(400, "Идёт сборка · дождитесь завершения или отмените её")
    if b["status"] == "archived":
        raise HTTPException(400, "Видео в архиве")
    if "keep_user" in payload:
        val = payload["keep_user"]
        if val is None:
            db.execute("UPDATE scenes SET keep_user=NULL WHERE id=?", (scene_id,))
        else:
            db.execute("UPDATE scenes SET keep_user=? WHERE id=?", (1 if val else 0, scene_id))
        db.execute("UPDATE batches SET updated_at=? WHERE id=?", (db.now(), f["batch_id"]))
    return build_batch_state(f["batch_id"])


@app.post("/api/batches/{batch_id}/autoselect")
def batch_autoselect(batch_id: int):
    b = get_batch(batch_id)
    if b["status"] in ("rendering", "archived"):
        raise HTTPException(400, "Недоступно в этом статусе видео")
    enqueue_select(batch_id, resegment=False, reset_user=True)
    db.execute("UPDATE batches SET updated_at=? WHERE id=?", (db.now(), batch_id))
    return build_batch_state(batch_id)


@app.post("/api/batches/{batch_id}/all")
def batch_all(batch_id: int, payload: dict = Body(default={})):
    b = get_batch(batch_id)
    if b["status"] in ("rendering", "archived"):
        raise HTTPException(400, "Недоступно в этом статусе видео")
    keep = 1 if payload.get("keep") else 0
    db.execute(
        "UPDATE scenes SET keep_user=? WHERE file_id IN (SELECT id FROM files WHERE batch_id=?)",
        (keep, batch_id),
    )
    db.execute("UPDATE batches SET updated_at=? WHERE id=?", (db.now(), batch_id))
    return build_batch_state(batch_id)


@app.post("/api/batches/{batch_id}/rate")
def batch_rate(batch_id: int, payload: dict = Body(default={})):
    with _ops_lock:
        return _batch_rate(batch_id, payload)


def _batch_rate(batch_id: int, payload: dict):
    b = get_batch(batch_id)
    if b["status"] in ("rendering", "archived"):
        raise HTTPException(400, "Недоступно в этом статусе видео")
    llm = settings.llm_config()
    if llm.get("key_required", True) and not llm["key"]:
        raise HTTPException(400, f"Ключ {llm['label']} не задан · укажите его в настройках")
    unscored = bool(payload.get("unscored", False))
    file_id = payload.get("file_id")
    file_id = int(file_id) if file_id and not unscored else None
    force = bool(payload.get("force", False)) and not unscored
    ready = db.query("SELECT * FROM files WHERE batch_id=? AND status='ready'", (batch_id,))
    if unscored:
        identified = {
            r["file_id"]
            for r in db.query(
                "SELECT DISTINCT file_id FROM scenes WHERE score IS NULL AND file_id IN (SELECT id FROM files WHERE batch_id=? AND status='ready')",
                (batch_id,),
            )
        }
        targets = [f for f in ready if f["id"] in identified]
        if not targets:
            return build_batch_state(batch_id)
    else:
        targets = [f for f in ready if file_id is None or f["id"] == file_id]
        if not targets:
            raise HTTPException(400, "Нет готовых файлов для оценки")
    for f in targets:
        db.execute(
            "UPDATE files SET status='analyzing', stage='rate', stage_detail='Оценка сцен', progress=0, rating_error=NULL WHERE id=?",
            (f["id"],),
        )
    refresh_batch_status(batch_id)
    worker.enqueue("rate", batch_id=batch_id, file_id=file_id, force=force, only_unscored=unscored)
    return build_batch_state(batch_id)


# ---------- сборка итога ----------


@app.post("/api/batches/{batch_id}/render")
def start_render(batch_id: int):
    with _ops_lock:
        get_batch(batch_id)
        state = build_batch_state(batch_id)
        if not state["can_render"]:
            raise HTTPException(400, state["render_block_reason"] or "Сборка сейчас невозможна")
        db.execute(
            "UPDATE batches SET status='rendering', stage='', stage_detail='', progress=0, error=NULL, updated_at=? WHERE id=?",
            (db.now(), batch_id),
        )
        worker.enqueue("render", batch_id=batch_id)
        db.log_event(batch_id, "Запущена сборка итога")
    return build_batch_state(batch_id)


@app.post("/api/batches/{batch_id}/cancel")
def cancel_render(batch_id: int):
    with _ops_lock:
        b = get_batch(batch_id)
        kinds = worker.active_kinds(batch_id)
        has_files = bool(
            db.query_one("SELECT 1 FROM files WHERE batch_id=? AND status IN ('pending','analyzing')", (batch_id,))
        )
        active = b["status"] == "rendering" or bool(kinds) or has_files or (
            b["stage"] == "select" and b["status"] != "archived"
        )
        if not active or b["status"] == "archived":
            raise HTTPException(400, "Сейчас нечего отменять")
        worker.cancel_scope(batch_id=batch_id)
        if b["status"] == "rendering":
            return build_batch_state(batch_id)
        rate_files = bool(
            db.query_one(
                "SELECT 1 FROM files WHERE batch_id=? AND status='analyzing' AND stage='rate'",
                (batch_id,),
            )
        )
        rated_only = rate_files and "analyze" not in kinds and kinds <= {"rate", "select"}
        if rated_only:
            db.execute(
                "UPDATE files SET status='ready', stage='', stage_detail='', progress=100 "
                "WHERE batch_id=? AND status='analyzing' AND stage='rate'",
                (batch_id,),
            )
            db.log_event(batch_id, "Оценка сцен отменена", "warn")
        else:
            db.execute(
                "UPDATE files SET status='cancelled', stage='', stage_detail='', progress=0, error=NULL, rating_error=NULL "
                "WHERE batch_id=? AND status IN ('pending','analyzing')",
                (batch_id,),
            )
            db.execute(
                "DELETE FROM scenes WHERE file_id IN (SELECT id FROM files WHERE batch_id=? AND status='cancelled')",
                (batch_id,),
            )
            if has_files or "analyze" in kinds:
                db.log_event(batch_id, "Анализ отменён", "warn")
            else:
                db.log_event(batch_id, "Подбор сцен отменён", "warn")
        db.execute(
            "UPDATE batches SET stage='', stage_detail='', progress=0, pending_task='', updated_at=? "
            "WHERE id=? AND status<>'rendering'",
            (db.now(), batch_id),
        )
        refresh_batch_status(batch_id)
    return build_batch_state(batch_id)


# ---------- результат, заливка, папка ----------


@app.post("/api/batches/{batch_id}/uploaded")
def mark_uploaded(batch_id: int, payload: dict = Body(default={})):
    b = get_batch(batch_id)
    if b["status"] != "done":
        raise HTTPException(400, "Отметить опубликованным можно только готовый итог")
    url = str(payload.get("url") or "").strip() or None
    now = db.now()
    db.execute(
        "UPDATE batches SET status='uploaded', uploaded_at=?, upload_url=?, updated_at=? WHERE id=?",
        (now, url, now, batch_id),
    )
    db.log_event(batch_id, "Отмечено как опубликованное")
    return build_batch_state(batch_id)


@app.post("/api/batches/{batch_id}/cleanup")
def cleanup_batch(batch_id: int, payload: dict = Body(default={})):
    b = get_batch(batch_id)
    if b["status"] not in ("done", "uploaded"):
        raise HTTPException(400, "Удалить исходники можно только у собранной партии")
    if not payload.get("confirm"):
        raise HTTPException(400, "Нужно подтверждение удаления")
    files = db.query("SELECT * FROM files WHERE batch_id=?", (batch_id,))
    uniq = []
    seen = set()
    for f in files:
        key = os.path.normcase(f["path"])
        if key not in seen:
            seen.add(key)
            uniq.append(f["path"])
    results = cleanup.recycle_files(uniq)
    ok_paths = {os.path.normcase(r["path"]) for r in results if r["ok"]}
    failed = [r for r in results if not r["ok"]]
    freed = sum((f["size"] or 0) for f in files if os.path.normcase(f["path"]) in ok_paths)
    drop_clips = bool(payload.get("drop_clips"))
    clips_bytes = 0
    if drop_clips:
        clips_bytes = (
            editor.dir_size(editor.clips_dir(batch_id))
            + editor.dir_size(editor.thumbs_dir(batch_id))
            + editor.dir_size(editor.waves_dir(batch_id))
        )
        shutil.rmtree(editor.clips_dir(batch_id), ignore_errors=True)
        shutil.rmtree(editor.thumbs_dir(batch_id), ignore_errors=True)
        shutil.rmtree(editor.waves_dir(batch_id), ignore_errors=True)
        freed += clips_bytes
    # временные wav и остатки рендера
    for f in files:
        wd = paths.WORK_DIR / str(f["id"])
        if wd.exists():
            for p in wd.glob("*.wav"):
                try:
                    p.unlink()
                except Exception:
                    pass
    for p in paths.TMP_DIR.glob(f"render_{batch_id}_*"):
        shutil.rmtree(p, ignore_errors=True)
    for p in paths.TMP_DIR.glob(f"edit_{batch_id}_*"):
        shutil.rmtree(p, ignore_errors=True)
    if failed:
        names = "; ".join(f"{Path(r['path']).name} ({r.get('error')})" for r in failed)
        db.log_event(batch_id, f"Не удалось удалить в корзину: {names}", "error")
        raise HTTPException(500, f"Не удалось удалить в корзину: {names}")
    now = db.now()
    db.execute(
        "UPDATE batches SET status='archived', archived_at=?, freed_bytes=?, stage='', stage_detail='', progress=0, "
        "error=NULL, updated_at=? WHERE id=?",
        (now, freed, now, batch_id),
    )
    msg = f"Исходники удалены в корзину, освобождено {fmt_bytes(freed)}"
    if drop_clips and clips_bytes:
        msg += f" (включая клипы кэша {fmt_bytes(clips_bytes)})"
    db.log_event(batch_id, msg)
    notify.notify("cleanup_done", size=freed)
    return build_batch_state(batch_id)


@app.get("/api/batches/{batch_id}/chapters")
def get_chapters(batch_id: int):
    b = get_batch(batch_id)
    out = read_output_meta(b)
    if not out:
        raise HTTPException(404, "Итог ещё не собран")
    return out.get("chapters") or chapters.build_chapters({})


@app.post("/api/batches/{batch_id}/chapters/save")
def save_chapters(batch_id: int):
    b = get_batch(batch_id)
    out = read_output_meta(b)
    if not out:
        raise HTTPException(404, "Итог ещё не собран")
    ch = out.get("chapters") or {}
    if not ch.get("ok") or not ch.get("text"):
        raise HTTPException(400, "Для глав YouTube нужно минимум 3 главы по 10 секунд")
    path = Path(out["dir"]) / "chapters.txt"
    try:
        path.write_text(ch["text"] + "\n", encoding="utf-8")
    except Exception as e:
        raise HTTPException(500, f"Не удалось сохранить файл: {e}")
    return {"ok": True, "path": str(path), "count": ch.get("count", 0), "text": ch["text"]}


@app.post("/api/batches/{batch_id}/open-folder")
def open_folder(batch_id: int):
    b = get_batch(batch_id)
    d = b.get("output_dir")
    if not d or not Path(d).exists():
        raise HTTPException(400, "Папка результата ещё не создана")
    try:
        os.startfile(str(d))
    except Exception as e:
        raise HTTPException(500, f"Не удалось открыть папку: {e}")
    return {"ok": True}


# ---------- консоль (лог приложения) ----------


@app.get("/api/logs")
def get_logs(after: int = 0, limit: int = 300, errors: int = 0):
    limit = max(1, min(1500, int(limit)))
    return logs.tail(after=max(0, int(after)), limit=limit, errors_only=bool(errors))


@app.post("/api/logs/open")
def open_logs():
    p = logs.log_path()
    if not p.exists():
        raise HTTPException(400, "Лог пока пуст")
    try:
        os.startfile(str(p))
    except Exception as e:
        raise HTTPException(500, f"Не удалось открыть файл лога: {e}")
    return {"ok": True}


# ---------- кэш сборки ----------


def cache_info() -> dict:
    clips = editor.dir_size(paths.CACHE_DIR / "clips")
    thumbs = editor.dir_size(paths.CACHE_DIR / "thumbs")
    waves = editor.dir_size(paths.CACHE_DIR / "waves")
    tmp = editor.dir_size(paths.TMP_DIR)
    return {"bytes": clips + thumbs + waves + tmp, "clips": clips, "thumbs": thumbs, "waves": waves, "tmp": tmp}


@app.get("/api/cache/info")
def get_cache_info():
    return cache_info()


@app.post("/api/cache/clear")
def clear_cache():
    if db.query_one("SELECT id FROM batches WHERE status='rendering'"):
        raise HTTPException(400, "Идёт сборка · очистите кэш после её завершения")
    for d in (paths.CACHE_DIR, paths.TMP_DIR):
        if d.exists():
            for child in d.iterdir():
                try:
                    if child.is_dir():
                        shutil.rmtree(child, ignore_errors=True)
                    else:
                        child.unlink(missing_ok=True)
                except Exception:
                    pass
    logs.log("info", "Кэш сборки очищен")
    return cache_info()


# ---------- редактор итога ----------


@app.get("/api/batches/{batch_id}/editor")
def editor_get(batch_id: int):
    try:
        return editor.editor_state(batch_id)
    except LookupError as e:
        raise HTTPException(404, str(e))


@app.post("/api/batches/{batch_id}/editor/render")
def editor_start_render(batch_id: int, payload: dict = Body(default={})):
    with _ops_lock:
        return _editor_start_render(batch_id, payload)


def _editor_start_render(batch_id: int, payload: dict):
    b = get_batch(batch_id)
    out_dir = Path(b["output_dir"]) if b.get("output_dir") else None
    if not out_dir or not (out_dir / "final.mp4").exists() or not (out_dir / "scenes.json").exists():
        raise HTTPException(400, "Итог ещё не собран")
    reason = editor.busy_reason(b)
    if reason:
        raise HTTPException(400, reason)
    raw_segs = payload.get("segments")
    if not isinstance(raw_segs, list):
        raise HTTPException(400, "segments должен быть списком")
    segs = []
    for s in raw_segs:
        if not isinstance(s, dict) or s.get("on") is False:
            continue
        uid = s.get("uid") or s.get("key")
        if uid is None and s.get("i") is not None:
            uid = f"i:{s['i']}"
        if uid is None:
            continue
        try:
            in_s = max(0.0, float(s.get("in") or 0))
            out_s = None if s.get("out") is None else float(s.get("out"))
        except (TypeError, ValueError):
            continue
        segs.append({"uid": str(uid), "in": in_s, "out": out_s})
    adds = []
    for x in payload.get("add") or []:
        try:
            adds.append(int(x))
        except (TypeError, ValueError):
            pass
    if not segs and not adds:
        raise HTTPException(400, "Не осталось ни одного куска итога")
    save_prev = payload.get("save_prev", True)
    if not isinstance(save_prev, bool):
        raise HTTPException(400, "save_prev должен быть true или false")
    prev = {"status": b["status"], "uploaded_at": b.get("uploaded_at"), "upload_url": b.get("upload_url")}
    db.execute(
        "UPDATE batches SET status='rendering', stage='', stage_detail='', progress=0, error=NULL, updated_at=? WHERE id=?",
        (db.now(), batch_id),
    )
    worker.enqueue(
        "editor_render",
        batch_id=batch_id,
        payload={"segments": segs, "add": adds, "prev": prev, "save_prev": save_prev},
    )
    db.log_event(batch_id, "Запущена пересборка из редактора")
    return editor.editor_state(batch_id)


def _open_shared_rb(path):
    """Открыть файл на чтение с FILE_SHARE_DELETE, чтобы на Windows его можно было заменить во время воспроизведения."""
    if os.name != "nt":
        return open(path, "rb")
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.windll.kernel32
    k32.CreateFileW.restype = ctypes.c_void_p
    k32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
        wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
    ]
    h = k32.CreateFileW(str(path), 0x80000000, 0x7, None, 3, 0x80, None)
    if not h or h == ctypes.c_void_p(-1).value:
        raise OSError(f"cannot open {path}")
    try:
        import msvcrt

        fd = msvcrt.open_osfhandle(h, os.O_RDONLY | os.O_BINARY)
    except Exception:
        try:
            k32.CloseHandle(ctypes.c_void_p(h))
        except Exception:
            pass
        raise
    return os.fdopen(fd, "rb")


@app.get("/api/batches/{batch_id}/final.mp4")
def final_video(batch_id: int, request: Request):
    b = get_batch(batch_id)
    d = b.get("output_dir")
    p = (Path(d) / "final.mp4") if d else None
    if not p or not p.is_file():
        raise HTTPException(404, "Итог ещё не собран")
    size = p.stat().st_size
    start, end, status_code = 0, size - 1, 200
    rng = request.headers.get("range")
    if rng:
        m = re.match(r"bytes=(\d*)-(\d*)", rng.strip())
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else size - 1
            else:
                tail = int(m.group(2))
                start = max(0, size - tail)
                end = size - 1
            end = min(end, size - 1)
            if start > end or start >= size:
                raise HTTPException(416, "Range Not Satisfiable")
            status_code = 206
    length = end - start + 1
    headers = {"Accept-Ranges": "bytes", "Content-Length": str(length), "Cache-Control": "no-store"}
    if status_code == 206:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"

    def chunk_iter(path=p, s=start, ln=length):
        try:
            fh = _open_shared_rb(path)
        except OSError:
            return
        with fh:
            fh.seek(s)
            rem = ln
            while rem > 0:
                chunk = fh.read(min(1 << 20, rem))
                if not chunk:
                    break
                rem -= len(chunk)
                yield chunk

    return StreamingResponse(chunk_iter(), status_code=status_code, media_type="video/mp4", headers=headers)


@app.get("/api/batches/{batch_id}/editor/thumb")
def editor_thumb(batch_id: int, i: int, t: int = 0):
    p = editor.thumb_for(batch_id, int(i), int(t))
    if not p:
        raise HTTPException(404, "Миниатюра недоступна")
    return FileResponse(p, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


@app.get("/api/batches/{batch_id}/editor/wave")
def editor_wave(batch_id: int, t: int = 0):
    data = editor.wave_peaks(batch_id)
    if not data:
        raise HTTPException(404, "Волна недоступна")
    return data


# ---------- диалоги, настройки ----------


@app.post("/api/pick-files")
def pick_files():
    try:
        res = dialogs.pick_files()
    except Exception as e:
        raise HTTPException(500, f"Не удалось открыть диалог: {e}")
    return {"paths": res}


def settings_payload() -> dict:
    s = settings.get_app_settings()
    keys = {p_id: bool(settings.provider_key(p_id)) for p_id in settings.LLM_PROVIDERS}
    prov = s.get("llm_provider") if s.get("llm_provider") in settings.LLM_PROVIDERS else "deepseek"
    return {
        **s,
        "llm_key_set": keys.get(prov, False),
        "provider_keys": keys,
        "providers": {
            k: {"label": v["label"], "base_url": v["base_url"], "api": v["api"], "key_required": v.get("key_required", True)}
            for k, v in settings.LLM_PROVIDERS.items()
        },
        "ffmpeg": find_tool("ffmpeg"),
        "ffprobe": find_tool("ffprobe"),
        "quality_presets": settings.quality_presets(),
        "preset_mbps": settings.preset_mbps(),
        "render_speed": settings.render_speed(),
        "default_prompt": rating.default_system_prompt(),
        "prompt_version": rating.PROMPT_VERSION,
    }


def _clamp_float(v, lo, hi, default):
    try:
        return max(lo, min(hi, float(v)))
    except (TypeError, ValueError):
        return default


def _clean_rating(d):
    base = dict(settings.DEFAULT_RATING)
    if isinstance(d, dict):
        base["temperature"] = _clamp_float(d.get("temperature", base["temperature"]), 0.0, 2.0, base["temperature"])
        base["max_tokens"] = int(_clamp_float(d.get("max_tokens", base["max_tokens"]), 256, 200000, base["max_tokens"]))
        base["batch_size"] = int(_clamp_float(d.get("batch_size", base["batch_size"]), 1, 60, base["batch_size"]))
    return base


def _clean_transcribe(d):
    base = dict(settings.DEFAULT_TRANSCRIBE)
    if isinstance(d, dict):
        base["language"] = (str(d.get("language", base["language"]) or "auto").strip()[:12]) or "auto"
        base["beam_size"] = int(_clamp_float(d.get("beam_size", base["beam_size"]), 1, 10, base["beam_size"]))
        base["vad_filter"] = bool(d.get("vad_filter", base["vad_filter"]))
        base["parallel"] = int(_clamp_float(d.get("parallel", base["parallel"]), 1, 8, base["parallel"]))
    return base


def _clean_render(d):
    base = dict(settings.DEFAULT_RENDER)
    if isinstance(d, dict):
        preset = str(d.get("nvenc_preset", base["nvenc_preset"]) or "p6")
        base["nvenc_preset"] = preset if re.fullmatch(r"p[1-7]|slow|medium|fast|hp|hq|bd|ll|llhq|llhp|lossless", preset) else "p6"
        base["lookahead"] = int(_clamp_float(d.get("lookahead", base["lookahead"]), 0, 64, base["lookahead"]))
        for k in ("maxrate", "bufsize"):
            v = str(d.get(k, base[k]) or base[k])
            base[k] = v if re.fullmatch(r"\d+[kKmM]?", v) else base[k]
        ab = str(d.get("audio_bitrate", base["audio_bitrate"]) or "256k")
        base["audio_bitrate"] = ab if re.fullmatch(r"\d+[kK]?", ab) else "256k"
    return base


def _clean_features(d):
    base = dict(settings.DEFAULT_FEATURES)
    if isinstance(d, dict):
        base["enabled"] = bool(d.get("enabled", base["enabled"]))
        base["motion"] = bool(d.get("motion", base["motion"]))
        base["strength"] = round(_clamp_float(d.get("strength", base["strength"]), 0.0, 5.0, base["strength"]), 2)
    return base


def _clean_rerank(d):
    base = dict(settings.DEFAULT_RERANK)
    if isinstance(d, dict):
        base["enabled"] = bool(d.get("enabled", base["enabled"]))
    return base


def _clean_hook_trim(d):
    base = dict(settings.DEFAULT_HOOK_TRIM)
    if isinstance(d, dict):
        base["enabled"] = bool(d.get("enabled", base["enabled"]))
        base["min_scene_sec"] = round(_clamp_float(d.get("min_scene_sec", base["min_scene_sec"]), 30.0, 600.0, base["min_scene_sec"]), 1)
        base["window_sec"] = round(_clamp_float(d.get("window_sec", base["window_sec"]), 20.0, 600.0, base["window_sec"]), 1)
        base["min_clip_sec"] = round(_clamp_float(d.get("min_clip_sec", base["min_clip_sec"]), 15.0, 600.0, base["min_clip_sec"]), 1)
    return base


def _clean_auto_target(d):
    base = dict(settings.DEFAULT_AUTO_TARGET)
    if isinstance(d, dict):
        base["share"] = round(_clamp_float(d.get("share", base["share"]), 0.05, 0.9, base["share"]), 2)
        base["min_minutes"] = round(_clamp_float(d.get("min_minutes", base["min_minutes"]), 1.0, 600.0, base["min_minutes"]), 1)
        base["max_minutes"] = round(_clamp_float(d.get("max_minutes", base["max_minutes"]), 1.0, 1440.0, base["max_minutes"]), 1)
        if base["max_minutes"] < base["min_minutes"]:
            base["max_minutes"] = base["min_minutes"]
        base["threshold"] = round(_clamp_float(d.get("threshold", base["threshold"]), 0.0, 10.0, base["threshold"]), 1)
        base["gap_min"] = round(_clamp_float(d.get("gap_min", base["gap_min"]), 0.2, 3.0, base["gap_min"]), 2)
    return base


def _clean_presets(d):
    base = {
        "cq": dict(settings.DEFAULT_PRESETS["cq"]),
        "mbps": dict(settings.DEFAULT_PRESETS["mbps"]),
        "render_speed": settings.DEFAULT_PRESETS["render_speed"],
    }
    if isinstance(d, dict):
        for k in settings.PRESET_KEYS:
            cq = (d.get("cq") or {}).get(k)
            if cq is not None:
                base["cq"][k] = int(_clamp_float(cq, 0, 51, base["cq"][k]))
            mb = (d.get("mbps") or {}).get(k)
            if mb is not None:
                base["mbps"][k] = round(_clamp_float(mb, 0.2, 200, base["mbps"][k]), 2)
        if d.get("render_speed") is not None:
            base["render_speed"] = round(_clamp_float(d.get("render_speed"), 0.3, 20, base["render_speed"]), 2)
    return base


@app.get("/api/settings")
def get_settings():
    return settings_payload()


@app.post("/api/settings/reset-dev")
def reset_dev():
    settings.reset_dev_settings()
    logs.log("info", "Параметры разработчика сброшены к значениям по умолчанию")
    try:
        for b in db.query("SELECT id FROM batches WHERE status IN ('review','done','uploaded')"):
            enqueue_select(b["id"], reapply_ratings=True)
        worker.set_parallel(int((settings.get_app_settings().get("transcribe") or {}).get("parallel", 2)))
    except Exception:
        pass
    return settings_payload()


@app.put("/api/settings")
def put_settings(payload: dict = Body(...)):
    cur = settings.get_app_settings()
    patch = {}
    for k in (
        "whisper_model", "whisper_fallback_model", "output_dir",
        "target_minutes", "quality_preset", "window", "theme", "layout", "ui_language",
        "llm_provider", "llm_model", "llm_base_url", "prompt_system", "close_to_tray", "notifications", "tutorial_done",
    ):
        if k in payload:
            patch[k] = payload[k]

    prov_for_key = payload.get("llm_provider") or cur.get("llm_provider") or "deepseek"
    if isinstance(payload.get("llm_api_key"), str) and payload["llm_api_key"].strip():
        settings.save_provider_key(prov_for_key, payload["llm_api_key"])
    if isinstance(payload.get("deepseek_api_key"), str) and payload["deepseek_api_key"].strip():
        settings.save_deepseek_key(payload["deepseek_api_key"])

    if "llm_provider" in patch:
        if patch["llm_provider"] not in settings.LLM_PROVIDERS:
            raise HTTPException(400, "Неизвестный провайдер")
        if "llm_base_url" not in payload:
            patch["llm_base_url"] = settings.LLM_PROVIDERS[patch["llm_provider"]]["base_url"]
    if "llm_base_url" in patch:
        patch["llm_base_url"] = str(patch["llm_base_url"] or "").strip()[:300]
    if "llm_model" in patch:
        patch["llm_model"] = str(patch["llm_model"] or "").strip()[:200]
    if "theme" in patch and patch["theme"] not in settings.THEMES:
        raise HTTPException(400, "Неизвестная тема")
    if "layout" in patch and patch["layout"] not in settings.LAYOUTS:
        raise HTTPException(400, "Неизвестный вариант интерфейса")
    if "ui_language" in patch and patch["ui_language"] not in ("ru", "en"):
        patch["ui_language"] = "ru"
    if "ui_scale" in payload:
        patch["ui_scale"] = round(_clamp_float(payload["ui_scale"], 0.75, 1.5, 1.0), 2)
    if "target_minutes" in patch:
        patch["target_minutes"] = _clamp_float(patch["target_minutes"], 0.0, 100000.0, 15.0)
    if "quality_preset" in patch and patch["quality_preset"] not in settings.quality_presets():
        raise HTTPException(400, "Неизвестный пресет качества")
    if "prompt_system" in patch:
        patch["prompt_system"] = settings.clean_custom_prompt(patch["prompt_system"])
    for sk in ("close_to_tray", "notifications", "tutorial_done"):
        if sk in patch:
            patch[sk] = bool(patch[sk])
    if "rating" in payload and isinstance(payload.get("rating"), dict):
        patch["rating"] = _clean_rating({**(cur.get("rating") or {}), **payload["rating"]})
    if "transcribe" in payload and isinstance(payload.get("transcribe"), dict):
        patch["transcribe"] = _clean_transcribe({**(cur.get("transcribe") or {}), **payload["transcribe"]})
    if "render" in payload and isinstance(payload.get("render"), dict):
        patch["render"] = _clean_render({**(cur.get("render") or {}), **payload["render"]})
    if "features" in payload and isinstance(payload.get("features"), dict):
        patch["features"] = _clean_features({**(cur.get("features") or {}), **payload["features"]})
    if "rerank" in payload and isinstance(payload.get("rerank"), dict):
        patch["rerank"] = _clean_rerank({**(cur.get("rerank") or {}), **payload["rerank"]})
    if "hook_trim" in payload and isinstance(payload.get("hook_trim"), dict):
        patch["hook_trim"] = _clean_hook_trim({**(cur.get("hook_trim") or {}), **payload["hook_trim"]})
    if "auto_target" in payload and isinstance(payload.get("auto_target"), dict):
        patch["auto_target"] = _clean_auto_target({**(cur.get("auto_target") or {}), **payload["auto_target"]})
    if "presets" in payload and isinstance(payload.get("presets"), dict):
        inc = payload["presets"]
        cp = cur.get("presets") or {}
        merged = {"cq": dict(cp.get("cq") or {}), "mbps": dict(cp.get("mbps") or {}), "render_speed": cp.get("render_speed")}
        for grp in ("cq", "mbps"):
            if isinstance(inc.get(grp), dict):
                merged[grp].update({k: v for k, v in inc[grp].items() if k in settings.PRESET_KEYS})
        if "render_speed" in inc:
            merged["render_speed"] = inc["render_speed"]
        patch["presets"] = _clean_presets(merged)
    if isinstance(patch.get("scene"), dict):
        clean = {}
        for k in settings.DEFAULT_SCENE:
            if k in patch["scene"]:
                clean[k] = max(0.0, float(patch["scene"][k]))
        patch["scene"] = clean
    if isinstance(patch.get("sound"), dict):
        so = patch["sound"]
        clean = {}
        if "gains_db" in so and isinstance(so["gains_db"], list):
            clean["gains_db"] = [max(-12.0, min(12.0, float(x))) for x in so["gains_db"]]
        for k in ("fade_seconds", "game_offset_db", "loudnorm_i"):
            if k in so:
                clean[k] = float(so[k])
        patch["sound"] = clean
    settings.save_app_settings(patch)
    if "features" in patch:
        try:
            for b in db.query("SELECT id FROM batches WHERE status IN ('review','done','uploaded')"):
                enqueue_select(b["id"], reapply_ratings=True)
        except Exception:
            pass
    elif "auto_target" in patch or "hook_trim" in patch:
        try:
            for b in db.query("SELECT id FROM batches WHERE status IN ('review','done','uploaded')"):
                enqueue_select(b["id"])
        except Exception:
            pass
    if isinstance(patch.get("transcribe"), dict) and "parallel" in patch["transcribe"]:
        try:
            worker.set_parallel(patch["transcribe"]["parallel"])
        except Exception:
            pass
    return settings_payload()


@app.post("/api/llm/models")
def llm_models(payload: dict = Body(default={})):
    cur = settings.get_app_settings()
    provider = payload.get("provider") or cur.get("llm_provider") or "deepseek"
    if provider not in settings.LLM_PROVIDERS:
        raise HTTPException(400, "Неизвестный провайдер")
    if payload.get("base_url"):
        base_url = str(payload["base_url"]).strip()
    elif provider == cur.get("llm_provider"):
        base_url = cur.get("llm_base_url") or settings.LLM_PROVIDERS[provider]["base_url"]
    else:
        base_url = settings.LLM_PROVIDERS[provider]["base_url"]
    key = (payload.get("key") or "").strip() or settings.provider_key(provider)
    if not key and settings.provider_key_required(provider):
        return {"ok": False, "error": "ключ не задан", "models": []}
    try:
        return {"ok": True, "models": rating.list_models(provider, base_url, key)}
    except rating.RatingError as e:
        return {"ok": False, "error": str(e), "models": []}


@app.post("/api/settings/test-llm")
def test_llm(payload: dict = Body(default={})):
    cfg = settings.llm_config()
    provider = payload.get("provider") or cfg["provider"]
    if provider not in settings.LLM_PROVIDERS:
        raise HTTPException(400, "Неизвестный провайдер")
    base_url = payload.get("base_url") or (cfg["base_url"] if provider == cfg["provider"] else settings.LLM_PROVIDERS[provider]["base_url"])
    model = payload.get("model") or (cfg["model"] if provider == cfg["provider"] else "")
    key = (payload.get("key") or "").strip() or (cfg["key"] if provider == cfg["provider"] else settings.provider_key(provider))
    ok, detail = rating.test_connection(provider, base_url, key, model)
    return {"ok": ok, "detail": detail}


@app.post("/api/settings/test-deepseek")
def test_deepseek(payload: dict = Body(default={})):
    key = (payload.get("key") or "").strip() or settings.deepseek_key()
    cfg = settings.llm_config()
    model = cfg["model"] if cfg["provider"] == "deepseek" else "deepseek-flash"
    ok, detail = rating.test_connection("deepseek", "https://api.deepseek.com", key, model)
    return {"ok": ok, "detail": detail}
