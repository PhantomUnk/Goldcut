import json
from pathlib import Path

from . import chapters, db, paths

VALID_ROLES = ("voice", "app", "ignore")


def workdir(file_id: int) -> Path:
    return paths.WORK_DIR / str(file_id)


def file_scenes(file_id: int) -> list:
    return db.query("SELECT * FROM scenes WHERE file_id=? ORDER BY idx", (file_id,))


def refresh_batch_status(batch_id: int):
    b = db.query_one("SELECT * FROM batches WHERE id=?", (batch_id,))
    if not b or b["status"] in ("rendering", "archived"):
        return
    files = db.query("SELECT status FROM files WHERE batch_id=?", (batch_id,))
    if not files:
        new = "draft"
    elif any(f["status"] in ("pending", "analyzing") for f in files):
        new = "analyzing"
    elif all(f["status"] == "configured" for f in files):
        new = "draft"
    else:
        new = "review"
    if new != b["status"]:
        db.execute("UPDATE batches SET status=?, updated_at=? WHERE id=?", (new, db.now(), batch_id))


def _json_list(raw):
    if isinstance(raw, list):
        return raw
    try:
        data = json.loads(raw or "[]")
        return data if isinstance(data, list) else []
    except Exception:
        return []


def default_roles(n_tracks: int) -> list:
    n = max(0, int(n_tracks or 0))
    if n == 0:
        return []
    if n == 1:
        return ["voice"]
    return ["voice"] + ["app"] * (n - 1)


def file_tracks(f: dict) -> list:
    tracks = _json_list(f.get("tracks_json"))
    n = int(f.get("audio_tracks") or 0)
    if tracks and len(tracks) >= n:
        return tracks[:n] if n else tracks
    count = max(n, len(tracks))
    if tracks:
        out = list(tracks)
        for i in range(len(out), count):
            out.append({"index": i})
        return out
    return [{"index": i} for i in range(count)]


def legacy_roles(f: dict, n_tracks: int) -> list:
    n = max(0, int(n_tracks or 0))
    mode = f.get("mode") or ""
    if mode == "full3":
        out = []
        for i in range(n):
            out.append("voice" if i < 2 else ("app" if i == 2 else "ignore"))
        return out
    return default_roles(n)


def file_roles(f: dict) -> list:
    n = int(f.get("audio_tracks") or 0)
    stored = _json_list(f.get("roles_json"))
    if len(stored) == n and all(r in VALID_ROLES for r in stored):
        return stored
    return legacy_roles(f, n)


def has_voice(f: dict) -> bool:
    return "voice" in file_roles(f)


def voice_tracks(f: dict) -> list:
    return [i for i, r in enumerate(file_roles(f)) if r == "voice"]


def active_tracks(f: dict) -> list:
    return [i for i, r in enumerate(file_roles(f)) if r in ("voice", "app")]


def file_gains(f: dict, fallback=None) -> list:
    n = int(f.get("audio_tracks") or 0)
    stored = _json_list(f.get("gains_json"))
    if len(stored) == n:
        try:
            return [float(x) for x in stored]
        except (TypeError, ValueError):
            pass
    out = []
    fb = fallback if isinstance(fallback, list) else []
    for i in range(n):
        if i < len(fb):
            try:
                out.append(float(fb[i]))
            except (TypeError, ValueError):
                out.append(0.0)
        else:
            out.append(0.0)
    return out


def voice_labels(roles: list) -> list:
    count = sum(1 for r in roles if r == "voice")
    if count <= 1:
        return ["Голос" if count else ""]
    return [f"Голос {i + 1}" for i in range(count)]


def has_legacy_roles(f: dict) -> bool:
    n = int(f.get("audio_tracks") or 0)
    stored = _json_list(f.get("roles_json"))
    return not (len(stored) == n and all(r in VALID_ROLES for r in stored))


def is_legacy_full3(f: dict) -> bool:
    return has_legacy_roles(f) and (f.get("mode") or "") == "full3"


def is_legacy_simple(f: dict) -> bool:
    return has_legacy_roles(f) and (f.get("mode") or "") != "full3"


def transcript_specs(f: dict) -> list:
    """[(speaker label, transcript filename)] for a file's voice tracks."""
    mode = f.get("mode") or ""
    if mode == "roles":
        idxs = voice_tracks(f)
        labels = voice_labels(file_roles(f))
        return [(labels[k], f"transcript_v{i}.json") for k, i in enumerate(idxs)]
    if mode == "full3":
        return [("Я", "transcript_voice1.json"), ("Друг", "transcript_voice2.json")]
    return [("Голос", "transcript.json")]


def read_output_meta(batch: dict):
    out_dir = batch.get("output_dir")
    if not out_dir:
        return None
    d = Path(out_dir)
    video = d / "final.mp4"
    if not video.exists():
        return None
    meta = {
        "dir": str(d),
        "video": str(video),
        "size": video.stat().st_size,
        "mtime": video.stat().st_mtime,
    }
    sj = d / "scenes.json"
    if sj.exists():
        try:
            data = json.loads(sj.read_text(encoding="utf-8"))
            meta.update({"duration": data.get("total_duration"), "chapters": chapters.build_chapters(data)})
        except Exception:
            pass
    meta["stale"] = batch["status"] in ("analyzing", "review", "rendering")
    return meta
