import re

MIN_CHAPTER_SEC = 10.0
MIN_CHAPTERS = 3
MAX_TITLE_LEN = 100
FALLBACK_TITLE = "Сцена"


def format_time(sec: float) -> str:
    total = int(max(0.0, float(sec or 0.0)))
    h = total // 3600
    m = (total % 3600) // 60
    s = total % 60
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def _clean_title(raw) -> str:
    txt = re.sub(r"\s+", " ", str(raw or "")).strip()
    if len(txt) > MAX_TITLE_LEN:
        txt = txt[: MAX_TITLE_LEN - 1].rstrip() + "…"
    return txt


def build_chapters(meta: dict) -> dict:
    out = {
        "ok": False,
        "reason": "no_scenes",
        "chapters": [],
        "text": "",
        "count": 0,
        "min_seconds": MIN_CHAPTER_SEC,
        "min_chapters": MIN_CHAPTERS,
    }
    raw_clips = meta.get("clips") if isinstance(meta, dict) else None
    if not isinstance(raw_clips, list):
        return out

    clips = []
    for c in raw_clips:
        if not isinstance(c, dict):
            continue
        try:
            start = max(0.0, float(c.get("final_start") or 0.0))
            dur = float(c.get("duration") or 0.0)
        except (TypeError, ValueError):
            continue
        if dur <= 0.0:
            continue
        clips.append((start, dur, _clean_title(c.get("title"))))
    if not clips:
        return out
    clips.sort(key=lambda x: x[0])

    total = 0.0
    if isinstance(meta, dict):
        try:
            total = max(0.0, float(meta.get("total_duration") or 0.0))
        except (TypeError, ValueError):
            total = 0.0
    total = max(total, max(s + d for s, d, _ in clips))

    # Merge consecutive pieces of the same scene (editor cuts keep the same title).
    groups = []
    for idx, (start, dur, title) in enumerate(clips):
        title = title or f"{FALLBACK_TITLE} {idx + 1}"
        if groups and groups[-1]["title"].casefold() == title.casefold():
            groups[-1]["end"] = max(groups[-1]["end"], start + dur)
            continue
        groups.append({"start": start, "end": start + dur, "title": title})

    # First chapter is always 0:00.
    kept = [{"start": 0.0, "title": groups[0]["title"]}]
    for g in groups[1:]:
        # Short pieces are merged into the previous chapter.
        if g["end"] - g["start"] < MIN_CHAPTER_SEC:
            continue
        # Previous chapter must stay at least 10 seconds long.
        if g["start"] - kept[-1]["start"] < MIN_CHAPTER_SEC:
            continue
        if g["title"].casefold() == kept[-1]["title"].casefold():
            continue
        kept.append({"start": g["start"], "title": g["title"]})

    # The last chapter must also last at least 10 seconds until the video ends.
    while len(kept) > 1 and total - kept[-1]["start"] < MIN_CHAPTER_SEC - 1e-6:
        kept.pop()

    chapters = [
        {"time": format_time(ch["start"]), "start": round(ch["start"], 3), "title": ch["title"]}
        for ch in kept
    ]
    out["chapters"] = chapters
    out["count"] = len(chapters)
    if len(chapters) < MIN_CHAPTERS:
        out["reason"] = "need_3_chapters"
        return out
    if total < MIN_CHAPTER_SEC:
        out["reason"] = "too_short"
        return out
    out["ok"] = True
    out["reason"] = None
    out["text"] = "\n".join(f"{c['time']} {c['title']}" for c in chapters)
    return out
