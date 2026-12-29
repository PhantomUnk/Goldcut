import math
import re
import subprocess
import wave
from statistics import median

from . import media

STEP = 0.5
LAUGH_RE = re.compile(r"(ахах|аха|хаха|ха-ха|хех|кек|лол|ору|ржу|ржач|смех|lol|lmao|rofl|ahah|haha|hehe|xd)", re.I)

# (ключ признака, вес, преобразование)
FEATURE_WEIGHTS = (
    ("laughs", 1.2, "log"),
    ("overlap", 0.9, "lin"),
    ("loud_voice", 0.7, "lin"),
    ("game_loud", 0.7, "lin"),
    ("game_peak", 0.5, "lin"),
    ("motion", 0.8, "lin"),
)


def wav_env_db(wav_path, step: float = STEP, cancel_event=None) -> list:
    """RMS в дБ по окнам step секунд (16 кГц mono s16 wav)."""
    import numpy as np

    media.check_cancel(cancel_event)
    with wave.open(str(wav_path), "rb") as w:
        rate = w.getframerate()
        raw = w.readframes(w.getnframes())
    x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    size = max(1, int(round(rate * step)))
    count = max(1, int(math.ceil(len(x) / size)))
    out = []
    for i in range(count):
        if i % 50 == 0:
            media.check_cancel(cancel_event)
        part = x[i * size:(i + 1) * size]
        if len(part) == 0:
            out.append(-90.0)
        else:
            rms = float(np.sqrt(np.mean(part * part)))
            out.append(round(20.0 * math.log10(max(rms, 1e-6)), 2))
    return out


def motion_env(ffmpeg: str, src, fps: float = 1.0, width: int = 160, height: int = 90,
               progress_cb=None, total_duration=None, flags=None, cancel_event=None) -> list:
    """Средняя разница соседних кадров (серый, уменьшенный) на частоте fps."""
    import numpy as np

    media.check_cancel(cancel_event)
    frame_bytes = width * height
    cmd = [ffmpeg, "-v", "error", "-i", str(src), "-vf", f"fps={fps},scale={width}:{height},format=gray", "-f", "rawvideo", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **(flags or {}))
    prev = None
    vals = []
    idx = 0
    try:
        while True:
            media.check_cancel(cancel_event)
            chunk = proc.stdout.read(frame_bytes)
            if len(chunk) != frame_bytes:
                break
            cur = np.frombuffer(chunk, dtype=np.uint8).astype(np.int16)
            if prev is not None:
                vals.append(round(float(np.mean(np.abs(cur - prev))), 2))
            prev = cur
            idx += 1
            if progress_cb and total_duration and idx % 30 == 0:
                progress_cb(min(1.0, idx / max(1.0, fps * total_duration)))
    finally:
        if proc.poll() is None:
            try:
                proc.kill()
            except Exception:
                pass
        try:
            proc.stdout.close()
        except Exception:
            pass
        try:
            proc.wait(timeout=10)
        except Exception:
            pass
    return vals


def _inter_len(iv1, iv2, s, e):
    a1 = [(max(s, x), min(e, y)) for x, y in iv1 if y > s and x < e]
    a2 = [(max(s, x), min(e, y)) for x, y in iv2 if y > s and x < e]
    tot = 0.0
    for x1, y1 in a1:
        for x2, y2 in a2:
            lo = max(x1, x2)
            hi = min(y1, y2)
            if hi > lo:
                tot += hi - lo
    return tot


def _multi_overlap_len(per_track, s, e):
    spans = []
    for i in range(len(per_track)):
        for j in range(i + 1, len(per_track)):
            a1 = [(max(s, x), min(e, y)) for x, y in (per_track[i] or []) if y > s and x < e]
            a2 = [(max(s, x), min(e, y)) for x, y in (per_track[j] or []) if y > s and x < e]
            for x1, y1 in a1:
                for x2, y2 in a2:
                    lo, hi = max(x1, x2), min(y1, y2)
                    if hi > lo:
                        spans.append((lo, hi))
    if not spans:
        return 0.0
    spans.sort()
    total = 0.0
    cur_s, cur_e = spans[0]
    for lo, hi in spans[1:]:
        if lo <= cur_e:
            cur_e = max(cur_e, hi)
        else:
            total += cur_e - cur_s
            cur_s, cur_e = lo, hi
    return total + cur_e - cur_s


def prepare_scene_context(transcripts, vad_per_track, voice_envs, game_db, motion_vals,
                          motion_fps: float = 1.0, step: float = STEP) -> dict:
    voices = []
    for env in voice_envs or []:
        if not env:
            continue
        vals = [v for v in env if v > -70]
        if vals:
            voices.append((env, median(vals) + 6.0))
    game = None
    if game_db:
        vals = [v for v in game_db if v > -70]
        if vals:
            gmed = median(vals)
            game = (game_db, gmed, gmed + 6.0)
    segs = [
        (float(sg.get("start", 0) or 0), float(sg.get("end", 0) or 0), sg.get("text", "") or "")
        for _, tr in transcripts or []
        for sg in tr or []
    ]
    return {"voices": voices, "game": game, "segs": segs, "step": step}


def scene_features(scene, transcripts, vad_per_track, voice_envs, game_db, motion_vals,
                   motion_fps: float = 1.0, step: float = STEP, prep: dict = None) -> dict:
    s, e = float(scene["start"]), float(scene["end"])
    d = max(e - s, 0.1)
    if prep is None:
        prep = prepare_scene_context(transcripts, vad_per_track, voice_envs, game_db, motion_vals, motion_fps, step)
    step = prep.get("step") or STEP
    feats = {}
    if vad_per_track and len(vad_per_track) >= 2:
        feats["overlap"] = round(min(1.0, _multi_overlap_len(vad_per_track, s, e) / d), 3)
    text = " ".join(txt for a, b, txt in prep["segs"] if b > s and a < e)
    feats["laughs"] = len(LAUGH_RE.findall(text))
    voices = prep["voices"]
    if voices:
        loud = cnt = 0
        for env, th in voices:
            i0 = int(s / step)
            i1 = min(len(env), int(math.ceil(e / step)))
            for v in env[i0:i1]:
                cnt += 1
                if v > th:
                    loud += 1
        if cnt:
            feats["loud_voice"] = round(min(1.0, (loud / cnt) / 0.30), 3)
    game = prep["game"]
    if game:
        gdb, gmed, th = game
        i0 = int(s / step)
        i1 = min(len(gdb), int(math.ceil(e / step)))
        seg = gdb[i0:i1]
        if seg:
            loud = sum(1 for v in seg if v > th)
            feats["game_loud"] = round(min(1.0, (loud / len(seg)) / 0.30), 3)
            feats["game_peak"] = round(min(1.0, max(0.0, (max(seg) - gmed)) / 12.0), 3)
    if motion_vals is not None:
        i0 = int(s * motion_fps)
        i1 = min(len(motion_vals), int(math.ceil(e * motion_fps)))
        seg = motion_vals[i0:i1]
        if seg:
            feats["motion"] = round(min(1.0, (sum(seg) / len(seg)) / 12.0), 3)
    return feats


def feature_bonus(feats, strength: float = 2.0):
    """Бонус к оценке LLM: (bonus, средний уровень активности 0..1)."""
    if not feats:
        return 0.0, 0.0
    parts = []
    for key, w, mode in FEATURE_WEIGHTS:
        if key not in feats or feats[key] is None:
            continue
        try:
            v = float(feats[key])
        except (TypeError, ValueError):
            continue
        if mode == "log":
            v = min(1.0, math.log1p(max(0.0, v)) / math.log(4))
        else:
            v = min(1.0, max(0.0, v))
        parts.append((v, w))
    if not parts:
        return 0.0, 0.0
    wsum = sum(w for _, w in parts)
    avg = sum(v * w for v, w in parts) / wsum
    st = max(0.0, float(strength or 0.0))
    bonus = (avg - 0.40) * st
    return round(max(-1.5, min(1.5, bonus)), 2), round(avg, 3)
