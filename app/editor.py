import hashlib
import json
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

from . import db, media, paths

_thumb_locks = {}
_thumb_lock = threading.Lock()
_wave_locks = {}
_wave_lock = threading.Lock()


# ---------- кэш клипов ----------

def clips_dir(batch_id) -> Path:
    return paths.CACHE_DIR / "clips" / str(batch_id)


def thumbs_dir(batch_id) -> Path:
    return paths.CACHE_DIR / "thumbs" / str(batch_id)


def waves_dir(batch_id) -> Path:
    return paths.CACHE_DIR / "waves" / str(batch_id)


def clip_file(batch_id, key: str, kind: str) -> Path:
    ext = "mp4" if kind == "v" else "wav"
    return clips_dir(batch_id) / f"{kind}_{key}.{ext}"


def dir_size(path: Path) -> int:
    total = 0
    try:
        if not path.exists():
            return 0
        for root, _dirs, files in os.walk(path):
            for n in files:
                try:
                    total += os.path.getsize(os.path.join(root, n))
                except OSError:
                    pass
    except Exception:
        pass
    return total


def _enc_cfg(encoder, rcfg):
    if encoder != "nvenc":
        return {}
    rcfg = rcfg or {}
    return {k: rcfg.get(k) for k in ("nvenc_preset", "lookahead", "maxrate", "bufsize")}


def make_clip_sig(f, start, end, fps, cq, encoder, fade, gains, tracks, vf, color_tags, rcfg) -> str:
    payload = {
        "v": 3,
        "fid": f.get("id"),
        "size": int(f.get("size") or 0),
        "mtime": round(float(f.get("mtime") or 0), 2),
        "s": round(float(start), 3),
        "e": round(float(end), 3),
        "fps": round(float(fps), 4),
        "cq": int(cq),
        "enc": encoder,
        "fade": round(float(fade), 3),
        "g": [round(float(x), 2) for x in gains],
        "tracks": [int(x) for x in tracks],
        "vf": vf or "",
        "ct": color_tags or {},
        "cfg": _enc_cfg(encoder, rcfg),
    }
    return hashlib.sha1(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def make_piece_sig(base_key, in_s, out_s, fps, cq, encoder, rcfg) -> str:
    payload = {
        "p": 1,
        "base": base_key,
        "in": round(float(in_s), 3),
        "out": round(float(out_s), 3),
        "fps": round(float(fps), 4),
        "cq": int(cq),
        "enc": encoder,
        "cfg": _enc_cfg(encoder, rcfg),
    }
    return "p" + hashlib.sha1(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:15]


def cut_piece(base_v, base_a, in_s, out_s, fps, cq, encoder, rcfg, out_v, out_a, cancel_event=None) -> float:
    """Вырезает кусок из кэшированного клипа: видео перекодируется тем же кодировщиком, звук режется по сэмплам."""
    media.check_cancel(cancel_event)
    ffmpeg = media.require_tool("ffmpeg")
    n0 = max(0, int(round(float(in_s) * fps)))
    n1 = max(n0 + 1, int(round(float(out_s) * fps)))
    n = n1 - n0
    ss = n0 / fps
    dur = n / fps
    enc = media.encoder_args(int(cq), encoder, rcfg)
    media.run(
        [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostats", "-y", "-ss", f"{ss:.6f}", "-i", str(base_v),
         "-frames:v", str(n), "-an", *enc, str(out_v)],
        timeout=7200,
        cancel_event=cancel_event,
    )
    media.check_cancel(cancel_event)
    media.run(
        [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostats", "-y", "-ss", f"{ss:.6f}", "-t", f"{dur:.6f}",
         "-i", str(base_a), "-c:a", "pcm_f32le", "-ar", "48000", str(out_a)],
        timeout=3600,
        cancel_event=cancel_event,
    )
    if not out_v.exists() or not out_a.exists():
        raise media.MediaError("Не удалось нарезать кусок клипа")
    return dur


def prune_clips(batch_id, keep_keys):
    keep = {k for k in keep_keys if k}
    d = clips_dir(batch_id)
    if not d.exists():
        return
    for p in d.iterdir():
        try:
            if not p.is_file():
                continue
            name = p.name
            if name[:2] in ("v_", "a_") and "." in name:
                key = name[2:].rsplit(".", 1)[0]
                if key not in keep:
                    p.unlink()
            elif ".tmp" in name:
                p.unlink()
        except Exception:
            pass


def clear_derived(batch_id):
    for d in (thumbs_dir(batch_id), waves_dir(batch_id)):
        shutil.rmtree(d, ignore_errors=True)


def replace_retry(src, dst, tries: int = 60, delay: float = 0.25):
    """os.replace с ретраями: на Windows файл может быть ещё открыт (плеер, антивирус)."""
    last = None
    for _ in range(max(1, tries)):
        try:
            os.replace(src, dst)
            return
        except PermissionError as e:
            last = e
            time.sleep(delay)
    raise last


# ---------- состояние редактора ----------

def _load_batch_final(batch):
    d = batch.get("output_dir") if batch else None
    if not d:
        return None, None, None
    out_dir = Path(d)
    final = out_dir / "final.mp4"
    if not final.exists():
        return out_dir, None, None
    sj = out_dir / "scenes.json"
    meta = {}
    if sj.exists():
        try:
            meta = json.loads(sj.read_text("utf-8"))
        except Exception:
            meta = {}
    return out_dir, final, meta


def _source_ok(f) -> bool:
    if not f:
        return False
    try:
        p = Path(f["path"])
        if not p.is_file():
            return False
        st = p.stat()
        return st.st_size == f["size"] and abs(st.st_mtime - f["mtime"]) <= 1.5
    except Exception:
        return False


def busy_reason(b) -> str:
    if not b:
        return "Видео не найдено"
    if b["status"] == "rendering":
        return "Идёт сборка"
    other = db.query_one("SELECT id FROM batches WHERE status='rendering' AND id<>?", (b["id"],))
    if other:
        return "Идёт сборка другого видео"
    files = db.query("SELECT status FROM files WHERE batch_id=?", (b["id"],))
    if any(f["status"] in ("pending", "analyzing") for f in files):
        return "Идёт анализ файлов"
    return ""


def editor_state(batch_id: int) -> dict:
    b = db.query_one("SELECT * FROM batches WHERE id=?", (batch_id,))
    if not b:
        raise LookupError("Видео не найдено")
    out_dir, final, meta = _load_batch_final(b)
    if out_dir is None or final is None or meta is None:
        raise LookupError("Итог ещё не собран")
    st = final.stat()
    clips = [dict(c) for c in (meta.get("clips") or [])]
    for i, c in enumerate(clips):
        c["i"] = i
        c["uid"] = c.get("clip_key") or f"i:{i}"
        c.setdefault("trimmed", False)

    files = db.query("SELECT * FROM files WHERE batch_id=? ORDER BY order_idx, id", (batch_id,))
    files_by_id = {f["id"]: f for f in files}

    def cache_ok(c):
        k = c.get("clip_key")
        if not k:
            return False
        v = clip_file(batch_id, k, "v")
        a = clip_file(batch_id, k, "a")
        return v.exists() and a.exists() and v.stat().st_size > 0 and a.stat().st_size > 0

    clips_ready = all(cache_ok(c) for c in clips) if clips else True
    in_final = set()
    for c in clips:
        for sid in c.get("scene_ids") or []:
            in_final.add(sid)

    excluded = []
    ready_ids = [f["id"] for f in files if f["status"] == "ready"]
    if ready_ids:
        marks = ",".join("?" * len(ready_ids))
        rows = db.query(f"SELECT * FROM scenes WHERE file_id IN ({marks}) ORDER BY file_id, idx", ready_ids)
        for sc in rows:
            if sc["id"] in in_final:
                continue
            f = files_by_id.get(sc["file_id"]) or {}
            keep = sc["keep_user"] if sc["keep_user"] is not None else sc["keep_auto"]
            excluded.append(
                {
                    "id": sc["id"],
                    "idx": sc["idx"],
                    "file_id": sc["file_id"],
                    "file": f.get("name") or "",
                    "start_sec": sc["start_sec"],
                    "end_sec": sc["end_sec"],
                    "duration": sc["duration"],
                    "title": sc.get("title") or "",
                    "summary": sc.get("summary") or "",
                    "type": sc.get("type"),
                    "score": sc.get("score"),
                    "keep": bool(keep),
                }
            )

    files_ok = {str(f["id"]): _source_ok(f) for f in files}
    reason = busy_reason(b)
    return {
        "batch": {
            "id": b["id"],
            "name": b["name"],
            "status": b["status"],
            "quality_preset": b["quality_preset"],
            "archived": b["status"] == "archived",
            "output_dir": b["output_dir"],
        },
        "output": {
            "video": str(final),
            "size": st.st_size,
            "mtime": st.st_mtime,
            "duration": round(float(meta.get("total_duration") or 0), 3),
        },
        "clips": clips,
        "params": meta.get("params") or {},
        "excluded": excluded,
        "files_ok": files_ok,
        "files_order": {str(f["id"]): i for i, f in enumerate(files)},
        "clips_ready": clips_ready,
        "prev_exists": (out_dir / "final.prev.mp4").exists(),
        "rendering": b["status"] == "rendering",
        "stage": b.get("stage") or "",
        "stage_detail": b.get("stage_detail") or "",
        "progress": b.get("progress") or 0,
        "error": b.get("error"),
        "can_render": not reason,
        "block_reason": reason,
        "thumb_t": int(st.st_mtime),
        "wave_t": int(st.st_mtime),
    }


# ---------- миниатюры ----------

def thumb_for(batch_id: int, idx: int, t: int = 0):
    b = db.query_one("SELECT * FROM batches WHERE id=?", (batch_id,))
    out_dir, final, meta = _load_batch_final(b)
    if out_dir is None or final is None or meta is None:
        return None
    mt = int(final.stat().st_mtime)
    if t and int(t) != mt:
        return None
    clips = meta.get("clips") or []
    if idx < 0 or idx >= len(clips):
        return None
    p = thumbs_dir(batch_id) / f"{mt}_{int(idx)}.jpg"
    if p.exists() and p.stat().st_size > 0:
        return p
    with _thumb_lock:
        lock = _thumb_locks.setdefault(str(p), threading.Lock())
    with lock:
        if p.exists() and p.stat().st_size > 0:
            return p
        c = clips[idx]
        tpos = float(c.get("final_start") or 0) + min(1.0, max(0.0, float(c.get("duration") or 0) * 0.5))
        ffmpeg = media.require_tool("ffmpeg")
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
        except Exception:
            return None
        tmpj = p.with_name(f"{p.stem}.tmp{int(time.time() * 1000)}.jpg")
        try:
            r = subprocess.run(
                [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{tpos:.3f}", "-i", str(final),
                 "-frames:v", "1", "-vf", "scale=192:-2", "-q:v", "5", str(tmpj)],
                capture_output=True, timeout=120, **media._flags(),
            )
        except Exception:
            return None
        if r.returncode != 0 or not tmpj.exists():
            try:
                tmpj.unlink(missing_ok=True)
            except Exception:
                pass
            return None
        try:
            os.replace(tmpj, p)
        except Exception:
            return tmpj if tmpj.exists() else None
        return p


# ---------- волна ----------

def wave_peaks(batch_id: int):
    b = db.query_one("SELECT * FROM batches WHERE id=?", (batch_id,))
    out_dir, final, meta = _load_batch_final(b)
    if out_dir is None or final is None or meta is None:
        return None
    mt = int(final.stat().st_mtime)
    wf = waves_dir(batch_id) / f"{mt}.json"
    if wf.exists():
        try:
            return json.loads(wf.read_text("utf-8"))
        except Exception:
            pass
    with _wave_lock:
        lock = _wave_locks.setdefault(str(batch_id), threading.Lock())
    with lock:
        if wf.exists():
            try:
                return json.loads(wf.read_text("utf-8"))
            except Exception:
                pass
        ffmpeg = media.require_tool("ffmpeg")
        sr = 4000
        try:
            r = subprocess.run(
                [ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(final), "-vn", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
                capture_output=True, timeout=1800, **media._flags(),
            )
        except Exception:
            return None
        if r.returncode != 0 or not r.stdout:
            return None
        raw = r.stdout
        bucket = int(sr * 0.1)
        peaks = []
        try:
            import numpy as np

            arr = np.frombuffer(raw[: len(raw) // 2 * 2], dtype=np.int16)
            m = len(arr) // bucket
            chunk = 20000
            for start in range(0, m, chunk):
                seg = arr[start * bucket: min(m, start + chunk) * bucket].astype("float32")
                seg = np.abs(seg).reshape(-1, bucket).max(axis=1)
                peaks.extend(int(x) for x in np.clip(seg / 32768.0 * 255.0, 0, 255).astype("uint8").tolist())
        except ImportError:
            import array

            arr = array.array("h")
            arr.frombytes(raw[: len(raw) // 2 * 2])
            m = len(arr) // bucket
            for i in range(m):
                seg = arr[i * bucket:(i + 1) * bucket]
                peaks.append(min(255, int(max(max(seg), -min(seg)) / 32768.0 * 255)))
        data = {"step": 0.1, "duration": round(len(raw) / 2 / sr, 2), "peaks": peaks}
        try:
            wf.parent.mkdir(parents=True, exist_ok=True)
            wf.write_text(json.dumps(data), "utf-8")
        except Exception:
            pass
        return data
