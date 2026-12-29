import json
from pathlib import Path

from . import chapters, db, paths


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
    else:
        new = "review"
    if new != b["status"]:
        db.execute("UPDATE batches SET status=?, updated_at=? WHERE id=?", (new, db.now(), batch_id))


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
