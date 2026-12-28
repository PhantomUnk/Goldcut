def hms(sec: float) -> str:
    sec = max(0, int(round(sec)))
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}"


def _span(group, duration, pad_before, pad_after):
    return (max(0.0, group[0][0] - pad_before), min(float(duration), group[-1][1] + pad_after))


def build_scenes(speech, duration, pause_split=4.0, max_scene=150.0, min_scene=15.0, pad_before=0.4, pad_after=0.8):
    """Крупные сцены: склеиваем речь с паузами < pause_split, длинные делим по паузе, короткие приклеиваем/выбрасываем."""
    duration = float(duration)
    raw = sorted((max(0.0, float(s)), min(duration, float(e))) for s, e in speech if float(e) > float(s))
    if not raw:
        return [{"start": 0.0, "end": round(duration, 3), "duration": round(duration, 3), "speech_seconds": 0.0, "no_speech": True}]

    # объединённая речь (перекрытия двух голосов схлопываем), интервалы остаются раздельными
    speech = []
    for s, e in raw:
        if speech and s <= speech[-1][1]:
            if e > speech[-1][1]:
                speech[-1][1] = e
        else:
            speech.append([s, e])

    groups = []
    for s, e in speech:
        if groups and s - groups[-1][-1][1] < pause_split:
            groups[-1].append([s, e])
        else:
            groups.append([[s, e]])

    split_groups = []
    stack = list(reversed(groups))
    while stack:
        g = stack.pop()
        s0, e0 = _span(g, duration, pad_before, pad_after)
        if e0 - s0 <= max_scene or len(g) < 2:
            split_groups.append(g)
            continue
        center = (s0 + e0) / 2
        cand = []
        for i in range(len(g) - 1):
            gap = g[i + 1][0] - g[i][1]
            if gap >= 0.6:
                mid = (g[i][1] + g[i + 1][0]) / 2
                cand.append((abs(mid - center), -gap, i))
        if not cand:
            split_groups.append(g)
            continue
        cand.sort()
        i = cand[0][2]
        stack.append(g[i + 1:])
        stack.append(g[: i + 1])

    scenes = [list(_span(g, duration, pad_before, pad_after)) for g in split_groups]
    for i in range(len(scenes) - 1):
        if scenes[i + 1][0] < scenes[i][1]:
            mid = (scenes[i][1] + scenes[i + 1][0]) / 2
            scenes[i][1] = mid
            scenes[i + 1][0] = mid

    while scenes:
        short = [i for i, (s, e) in enumerate(scenes) if e - s < min_scene]
        if not short:
            break
        i = min(short, key=lambda k: scenes[k][1] - scenes[k][0])
        best = None
        for j in (i - 1, i + 1):
            if not (0 <= j < len(scenes)):
                continue
            gap = scenes[i][0] - scenes[j][1] if j < i else scenes[j][0] - scenes[i][1]
            if gap > pause_split * 2:
                continue
            merged = (min(scenes[i][0], scenes[j][0]), max(scenes[i][1], scenes[j][1]))
            if merged[1] - merged[0] <= max_scene:
                added = (merged[1] - merged[0]) - (scenes[j][1] - scenes[j][0])
                if best is None or added < best[0]:
                    best = (added, j, merged)
        if best is None:
            scenes.pop(i)
        else:
            _, j, merged = best
            lo, hi = min(i, j), max(i, j)
            scenes[lo:hi + 1] = [list(merged)]

    if not scenes:
        scenes = [[max(0.0, speech[0][0] - pad_before), min(duration, speech[-1][1] + pad_after)]]

    out = []
    for s, e in sorted(scenes):
        s = max(0.0, s)
        e = min(duration, e)
        if e <= s:
            continue
        speech_sec = sum(max(0.0, min(se, e) - max(ss, s)) for ss, se in speech)
        out.append(
            {
                "start": round(s, 3),
                "end": round(e, 3),
                "duration": round(e - s, 3),
                "speech_seconds": round(speech_sec, 2),
                "no_speech": False,
            }
        )
    return out


def adjust_boundaries(scenes, segments, duration, max_shift: float = 2.5, pad_before: float = 0.4, pad_after: float = 0.8):
    """Сдвигает границы сцен к началу/концу фраз Whisper, если разрез пришёлся на середину фразы."""
    out = [dict(sc) for sc in scenes]
    segs = sorted((float(a), float(b)) for a, b in segments if b > a)
    for sc in out:
        if sc.get("no_speech"):
            continue
        s0, e0 = float(sc["start"]), float(sc["end"])
        s, e = s0, e0
        for a, b in segs:
            if a < s < b - 0.25 and (s - a) <= max_shift and (b - a) <= 20.0:
                s = max(0.0, a - pad_before)
                break
        for a, b in segs:
            if a + 0.25 < e < b and (b - e) <= max_shift and (b - a) <= 20.0:
                e = min(float(duration), b + pad_after)
                break
        sc["start"], sc["end"] = round(s, 3), round(e, 3)
        sc["duration"] = round(e - s, 3)
    out.sort(key=lambda x: x["start"])
    for i in range(len(out) - 1):
        if out[i]["end"] > out[i + 1]["start"]:
            mid = round((out[i]["end"] + out[i + 1]["start"]) / 2.0, 3)
            out[i]["end"] = mid
            out[i]["duration"] = round(mid - out[i]["start"], 3)
            out[i + 1]["start"] = mid
            out[i + 1]["duration"] = round(out[i + 1]["end"] - mid, 3)
    return out


def shift_boundaries_to_quiet(scenes, env_db, step: float = 0.5, loud_margin: float = 6.0,
                              max_shift: float = 3.0, min_len: float = 6.0):
    """Не резать на громком месте: сдвигает границу к ближайшей тихой точке в пределах max_shift секунд."""
    if not env_db:
        return scenes
    vals = [float(v) for v in env_db if v > -70]
    if len(vals) < 10:
        return scenes
    vals.sort()
    med = vals[len(vals) // 2]
    thresh = med + loud_margin

    def level(t):
        i = min(len(env_db) - 1, max(0, int(t / step)))
        return float(env_db[i])

    out = [dict(sc) for sc in scenes]
    for i, sc in enumerate(out):
        if sc.get("no_speech"):
            continue
        s, e = float(sc["start"]), float(sc["end"])
        lo_bound = (out[i - 1]["end"] + 0.05) if i > 0 else 0.0
        hi_bound = (out[i + 1]["start"] - 0.05) if i + 1 < len(out) else 10 ** 9
        if level(s) > thresh:
            off = 0.5
            while off <= max_shift + 1e-6:
                found = None
                for o in (-off, off):
                    c = s + o
                    if lo_bound <= c <= min(e - min_len, s + max_shift) and level(c) <= thresh:
                        found = c
                        break
                if found is not None:
                    s = found
                    break
                off += 0.5
        if level(e) > thresh:
            off = 0.5
            while off <= max_shift + 1e-6:
                found = None
                for o in (-off, off):
                    c = e + o
                    if max(s + min_len, e - max_shift) <= c <= hi_bound and level(c) <= thresh:
                        found = c
                        break
                if found is not None:
                    e = found
                    break
                off += 0.5
        sc["start"], sc["end"] = round(s, 3), round(e, 3)
        sc["duration"] = round(e - s, 3)
    return out


def _words(text: str) -> set:
    return {w for w in str(text or "").lower().replace("ё", "е").split() if len(w) > 2}


def _jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / max(1, len(a | b))


def auto_select(scenes, target_minutes, diverse: bool = True) -> list:
    """Жадный отбор лучших сцен под цель: оценка + штраф за однообразие/дубли. Без оценок ничего не выбирает."""
    target = max(0.0, float(target_minutes)) * 60.0
    if target <= 0:
        return [True] * len(scenes)
    sel = [False] * len(scenes)
    remaining = [i for i, sc in enumerate(scenes) if sc.get("score") is not None]
    type_count = {}
    picked_words = []
    total = 0.0
    skip_types = {"", "неясно", "unclear"}
    while remaining:
        best_i, best_eff = None, -1e9
        for i in remaining:
            sc = scenes[i]
            eff = float(sc["score"])
            if diverse:
                t = sc.get("type") or ""
                cnt = type_count.get(t, 0)
                if t not in skip_types and cnt >= 2:
                    eff -= 0.35 * (cnt - 1)
                w = _words((sc.get("title") or "") + " " + (sc.get("summary") or ""))
                if w and any(_jaccard(w, pw) >= 0.8 for pw in picked_words):
                    eff -= 2.0
            if eff > best_eff:
                best_eff, best_i = eff, i
        remaining.remove(best_i)
        sc = scenes[best_i]
        d = float(sc["duration"])
        if abs(total + d - target) < abs(total - target) - 1e-9:
            sel[best_i] = True
            total += d
            t = sc.get("type") or ""
            type_count[t] = type_count.get(t, 0) + 1
            w = _words((sc.get("title") or "") + " " + (sc.get("summary") or ""))
            if w:
                picked_words.append(w)
    return sel


def auto_target(scenes, cfg: dict):
    """Авто-хронометраж: (секунды, инфо). Логика: естественный разрыв оценок -> порог -> доля материала, с границами min/max."""
    cfg = cfg or {}
    try:
        share = max(0.05, min(0.9, float(cfg.get("share", 0.33))))
        min_s = max(60.0, float(cfg.get("min_minutes", 15.0)) * 60.0)
        max_s = max(min_s, float(cfg.get("max_minutes", 120.0)) * 60.0)
        thr_default = float(cfg.get("threshold", 6.0))
        gap_min = float(cfg.get("gap_min", 0.75))
    except (TypeError, ValueError):
        share, min_s, max_s, thr_default, gap_min = 0.33, 900.0, 7200.0, 6.0, 0.75
    total = sum(float(sc["duration"]) for sc in scenes)
    if total <= 0:
        return 0.0, {"how": "empty", "minutes": 0.0, "threshold": None}
    budget = min(max_s, max(min_s, total * share))
    scored = [sc for sc in scenes if sc.get("score") is not None]
    if not scored:
        chosen = min(total, budget)
        return chosen, {"how": "share", "minutes": round(chosen / 60, 1), "threshold": None}
    uniq = sorted({round(float(sc["score"]), 1) for sc in scored}, reverse=True)
    chosen, how, thr = None, "share", None
    if len(uniq) >= 2:
        best_gap, cut = 0.0, None
        for a, b in zip(uniq, uniq[1:]):
            if a - b > best_gap:
                best_gap, cut = a - b, a
        if cut is not None and best_gap >= gap_min:
            dur = sum(float(sc["duration"]) for sc in scored if round(float(sc["score"]), 1) >= cut)
            if min_s <= dur <= max_s and dur <= total * 0.75:
                chosen, how, thr = dur, "gap", cut
    if chosen is None:
        dur_def = sum(float(sc["duration"]) for sc in scored if float(sc["score"]) >= thr_default)
        if min_s <= dur_def <= max_s and dur_def >= budget * 0.5:
            chosen, how, thr = dur_def, "threshold", thr_default
    if chosen is None:
        chosen, how = budget, "share"
    chosen = min(max(min_s, chosen), total, max_s) if total >= min_s else total
    return chosen, {"how": how, "minutes": round(chosen / 60, 1), "threshold": thr}


def selected_clips(selected_scenes, hook_cfg=None) -> list:
    """Клипы из выбранных сцен: склейка соседних (разрыв <= 1с) и обрезка длинных клипов вокруг hook."""
    clips = []
    for sc in sorted(selected_scenes, key=lambda x: float(x["start"])):
        if clips and sc["start"] - clips[-1]["end"] <= 1.0:
            c = clips[-1]
            c["end"] = max(c["end"], float(sc["end"]))
            c["scene_ids"].append(sc.get("id"))
            if not c["title"] and sc.get("title"):
                c["title"] = sc["title"]
            if not c.get("summary") and sc.get("summary"):
                c["summary"] = sc["summary"]
            if c.get("hook_start") is None and sc.get("hook_start") is not None:
                c["hook"], c["hook_start"], c["hook_end"] = sc.get("hook"), sc.get("hook_start"), sc.get("hook_end")
        else:
            clips.append(
                {
                    "start": float(sc["start"]),
                    "end": float(sc["end"]),
                    "title": sc.get("title") or "",
                    "summary": sc.get("summary") or "",
                    "hook": sc.get("hook"),
                    "hook_start": sc.get("hook_start"),
                    "hook_end": sc.get("hook_end"),
                    "scene_ids": [sc.get("id")],
                }
            )
    for c in clips:
        c["duration"] = round(c["end"] - c["start"], 3)
        c["trimmed"] = False
    cfg = hook_cfg or {}
    if not cfg.get("enabled"):
        return clips
    try:
        min_scene = float(cfg.get("min_scene_sec", 110.0))
        window = float(cfg.get("window_sec", 90.0))
        min_clip = float(cfg.get("min_clip_sec", 55.0))
    except (TypeError, ValueError):
        return clips
    out = []
    for c in clips:
        if c["duration"] <= min_scene or c.get("hook_start") is None:
            out.append(c)
            continue
        hs = float(c["hook_start"])
        he = float(c.get("hook_end") or hs)
        center = (hs + he) / 2.0
        half = max(window, min_clip) / 2.0
        ns = max(c["start"], center - half)
        ne = min(c["end"], center + half)
        if ne - ns < min_clip:
            need = min_clip - (ne - ns)
            ns = max(c["start"], ns - need / 2.0)
            ne = min(c["end"], ne + need / 2.0)
            if ne - ns < min_clip:
                if ns <= c["start"] + 1e-6:
                    ne = min(c["end"], ns + min_clip)
                elif ne >= c["end"] - 1e-6:
                    ns = max(c["start"], ne - min_clip)
        if ne - ns >= 20.0 and ne - ns < c["duration"]:
            c["start"], c["end"] = round(ns, 3), round(ne, 3)
            c["duration"] = round(ne - ns, 3)
            c["trimmed"] = True
        out.append(c)
    return out
