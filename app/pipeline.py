import json

from . import db, media, rating, scenes as scenes_mod, settings
from .batches import file_scenes, workdir


def load_speech(file_id: int):
    p = workdir(file_id) / "vad.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text("utf-8")).get("speech") or []
    except Exception:
        return None


def replace_scenes(file_id: int, scene_list: list, features_list=None):
    with db.tx() as c:
        c.execute("DELETE FROM scenes WHERE file_id=?", (file_id,))
        for i, sc in enumerate(scene_list):
            feats = None
            if features_list is not None and i < len(features_list) and features_list[i] is not None:
                feats = json.dumps(features_list[i], ensure_ascii=False)
            c.execute(
                "INSERT INTO scenes(file_id, idx, start_sec, end_sec, duration, keep_auto, features_json) VALUES(?,?,?,?,?,0,?)",
                (file_id, i, sc["start"], sc["end"], sc["duration"], feats),
            )


def load_feature_context(file_id: int):
    """Кэшированные данные файла для расчёта признаков сцен (транскрипты, VAD, огибающие громкости, движение)."""
    wd = workdir(file_id)
    f = db.query_one("SELECT * FROM files WHERE id=?", (file_id,)) or {}
    transcripts = []
    names = [("Я", "transcript_voice1.json"), ("Друг", "transcript_voice2.json")] if f.get("mode") == "full3" else [("Голос", "transcript.json")]
    for sp, name in names:
        p = wd / name
        if p.exists():
            try:
                transcripts.append((sp, json.loads(p.read_text("utf-8")).get("segments") or []))
            except Exception:
                pass
    vad = {}
    vp = wd / "vad.json"
    if vp.exists():
        try:
            vad = json.loads(vp.read_text("utf-8"))
        except Exception:
            vad = {}
    voice_envs = []
    vep = wd / "voice_env.json"
    if vep.exists():
        try:
            voice_envs = json.loads(vep.read_text("utf-8")).get("voices") or []
        except Exception:
            voice_envs = []
    game_db = None
    gep = wd / "game_env.json"
    if gep.exists():
        try:
            game_db = json.loads(gep.read_text("utf-8")).get("db")
        except Exception:
            game_db = None
    motion_vals = None
    motion_fps = 1.0
    mp = wd / "motion_env.json"
    if mp.exists():
        try:
            mj = json.loads(mp.read_text("utf-8"))
            motion_vals = mj.get("vals")
            motion_fps = float(mj.get("fps") or 1.0)
        except Exception:
            motion_vals = None
    return {
        "transcripts": transcripts,
        "vad": vad,
        "voice_envs": voice_envs,
        "game_db": game_db,
        "motion_vals": motion_vals,
        "motion_fps": motion_fps,
    }


def compute_features(scene_list, ctx) -> list:
    try:
        from . import features as feat_mod

        prep = feat_mod.prepare_scene_context(
            ctx["transcripts"], ctx["vad"].get("per_track"), ctx["voice_envs"],
            ctx["game_db"], ctx["motion_vals"], ctx["motion_fps"],
        )
        return [
            feat_mod.scene_features(
                sc, ctx["transcripts"], ctx["vad"].get("per_track"), ctx["voice_envs"],
                ctx["game_db"], ctx["motion_vals"], ctx["motion_fps"], prep=prep,
            )
            for sc in scene_list
        ]
    except Exception:
        return [None] * len(scene_list)


def effective_target(batch: dict, scene_rows: list, app_s=None):
    """(секунды, инфо) цели с учётом режима manual/auto."""
    app_s = app_s or settings.get_app_settings()
    if (batch.get("target_mode") or "manual") == "auto":
        sec, info = scenes_mod.auto_target(scene_rows, app_s.get("auto_target") or {})
        return sec, {"mode": "auto", **info}
    mins = float(batch.get("target_minutes") or 0)
    return mins * 60.0, {"mode": "manual", "minutes": round(mins, 2), "threshold": None}


def apply_autoselect(batch_id: int, reset_user: bool = False, file_id=None, progress_cb=None, cancel_event=None):
    """Авто-отбор под цель партии (ручную или авто): лучшие сцены со всех файлов с учётом разнообразия."""
    media.check_cancel(cancel_event)
    b = db.query_one("SELECT * FROM batches WHERE id=?", (batch_id,))
    if not b:
        return
    files = db.query("SELECT id, status FROM files WHERE batch_id=? ORDER BY order_idx, id", (batch_id,))
    ready = [f for f in files if f["status"] == "ready"]
    if file_id is not None:
        ready = [f for f in ready if f["id"] == file_id]
    per_file = {}
    all_scenes = []
    for f in ready:
        media.check_cancel(cancel_event)
        scs = file_scenes(f["id"])
        if scs:
            per_file[f["id"]] = scs
            all_scenes.extend(scs)
    if not all_scenes:
        return
    app_s = settings.get_app_settings()
    target_sec, _info = effective_target(b, all_scenes, app_s)
    chosen = scenes_mod.auto_select(
        all_scenes, max(0.0, target_sec) / 60.0, hook_cfg=app_s.get("hook_trim"), progress_cb=progress_cb, cancel_event=cancel_event
    )
    media.check_cancel(cancel_event)
    keep_by_id = {sc["id"]: keep for sc, keep in zip(all_scenes, chosen)}
    with db.tx() as c:
        for scs in per_file.values():
            for sc in scs:
                keep = 1 if keep_by_id.get(sc["id"]) else 0
                if reset_user:
                    c.execute("UPDATE scenes SET keep_auto=?, keep_user=NULL WHERE id=?", (keep, sc["id"]))
                else:
                    c.execute("UPDATE scenes SET keep_auto=? WHERE id=?", (keep, sc["id"]))


def resegment_batch(batch_id: int, reset_user: bool = False, progress_cb=None, cancel_event=None):
    media.check_cancel(cancel_event)
    b = db.query_one("SELECT * FROM batches WHERE id=?", (batch_id,))
    if not b:
        return
    sp = settings.batch_settings(b)["scene"]
    files = db.query("SELECT * FROM files WHERE batch_id=? AND status='ready'", (batch_id,))
    total = max(1, len(files))
    done = 0
    for i, f in enumerate(files):
        media.check_cancel(cancel_event)
        if progress_cb:
            try:
                progress_cb(0.85 * i / total, f"Пересборка сцен: файл {i + 1} из {len(files)}")
            except Exception:
                pass
        speech = load_speech(f["id"])
        if speech is None or not f.get("duration"):
            continue
        scene_list = scenes_mod.build_scenes(
            speech,
            f["duration"],
            pause_split=sp["pause_split"],
            max_scene=sp["max_scene"],
            min_scene=sp["min_scene"],
            pad_before=sp["pad_before"],
            pad_after=sp["pad_after"],
        )
        ctx = load_feature_context(f["id"])
        segs = [sg for _sp, segs_ in ctx["transcripts"] for sg in segs_]
        scene_list = scenes_mod.adjust_boundaries(scene_list, [(x.get("start", 0), x.get("end", 0)) for x in segs], f["duration"])
        scene_list = scenes_mod.shift_boundaries_to_quiet(scene_list, ctx["game_db"])
        media.check_cancel(cancel_event)
        feats = compute_features(scene_list, ctx)
        media.check_cancel(cancel_event)
        replace_scenes(f["id"], scene_list, feats)
        rating.apply_cached_ratings(f["id"], cancel_event=cancel_event)
        done += 1
    def pick_progress(frac):
        if progress_cb:
            try:
                progress_cb(0.85 + 0.15 * frac, "Авто-отбор сцен")
            except Exception:
                pass

    media.check_cancel(cancel_event)
    if progress_cb:
        pick_progress(0)
    apply_autoselect(batch_id, reset_user=reset_user, progress_cb=pick_progress if progress_cb else None, cancel_event=cancel_event)
    if done:
        db.log_event(batch_id, f"Сцены пересчитаны по новым параметрам (файлов: {done})")
