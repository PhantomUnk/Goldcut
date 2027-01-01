import hashlib
import json
import re
import threading
import urllib.error
import urllib.request

from . import batches, db, media, paths, scenes as scenes_mod, settings

ANTHROPIC_VERSION = "2023-06-01"


class RatingError(Exception):
    pass


def cache_path(file_id: int):
    return batches.workdir(file_id) / "ratings_cache.json"


def load_cache(file_id: int) -> dict:
    p = cache_path(file_id)
    if p.exists():
        try:
            return json.loads(p.read_text("utf-8"))
        except Exception:
            pass
    return {}


def save_cache(file_id: int, cache: dict):
    try:
        cache_path(file_id).write_text(json.dumps(cache, ensure_ascii=False, indent=1), "utf-8")
    except Exception:
        pass


def load_transcripts(file_id: int, f: dict = None) -> list:
    wd = batches.workdir(file_id)
    f = f or db.query_one("SELECT * FROM files WHERE id=?", (file_id,)) or {}
    out = []
    for speaker, name in batches.transcript_specs(f):
        p = wd / name
        if p.exists():
            try:
                data = json.loads(p.read_text("utf-8"))
                out.append((speaker, data.get("segments") or []))
            except Exception:
                pass
    return out


def scene_text(start: float, end: float, transcripts: list) -> str:
    lines = []
    for speaker, segs in transcripts:
        for s in segs:
            if s.get("end", 0) > start and s.get("start", 0) < end and s.get("text"):
                lines.append(f"{scenes_mod.hms(s['start'])} {speaker}: {s['text'].strip()}")
    return "\n".join(lines) if lines else "(речи нет)"


def scene_key(model: str, text: str, prompt_hash: str) -> str:
    return hashlib.sha1(f"{prompt_hash}|{model}|{text}".encode("utf-8")).hexdigest()[:20]


CANON_TYPES = ("funny", "action", "chatter", "story", "routine", "tech", "unclear")
_TYPE_ALIASES = {
    "смешно": "funny", "funny": "funny", "юмор": "funny", "смешное": "funny",
    "экшен": "action", "action": "action", "действие": "action", "напряжение": "action", "action-packed": "action",
    "общение": "chatter", "chatter": "chatter", "болтовня": "chatter", "talk": "chatter", "chat": "chatter", "dialogue": "chatter",
    "сюжет": "story", "story": "story", "plot": "story", "сюжетное": "story",
    "бытовуха": "routine", "routine": "routine", "быт": "routine", "рутина": "routine", "grind": "routine", "boring": "routine",
    "техника": "tech", "tech": "tech", "техническое": "tech", "technical": "tech", "settings": "tech",
    "неясно": "unclear", "unclear": "unclear", "непонятно": "unclear", "unknown": "unclear", "other": "unclear", "другое": "unclear",
}


def normalize_type(value: str) -> str:
    v = (value or "").strip().lower()
    return _TYPE_ALIASES.get(v, "unclear")


PROMPT_VERSION = 6


def default_system_prompt() -> str:
    return """Ты монтажёр нарезки лучших моментов для компании друзей. Это не публичный YouTube-канал, а ролик для пересмотра компанией: нужны моменты, которые хочется пересматривать и пересылать друг другу. На входе сцены из расшифровки речи с таймкодами: «Я» — автор записи, «Друг» — собеседник в Дискорде, «Голос» — единственная дорожка речи, «Голос 1», «Голос 2»... — несколько дорожек речи (например, микрофон и Дискорд). Экрана и игрового звука ты не видишь, судишь только по разговору и смыслу.

Шкала 0-10. Главное: разбрасывай оценки, не ставь всем подряд 5-7. Ориентир распределения: примерно половина сцен заслуживает 0-4, обычная живая игра 5-6, действительно хорошие моменты 7-8, а 9-10 редкие топ-моменты сессии (их должно быть мало).
- 9-10: момент, который вспоминают через месяц: истерический смех всей компании, безумное совпадение, эпичный клатч или фейл, фраза-легенда.
- 7-8: отличная шутка с реакцией, остроумный подкол или спор, сильный драматический/напряжённый момент, неожиданный поворот с яркой реакцией.
- 5-6: нормальный живой диалог, забавная мелочь или интересное игровое событие без wow-эффекта.
- 3-4: проходная бытовуха: добыча ресурсов, крафт, инвентарь, бег по карте, согласование «где ты / куда идём / подожди», повтор одной и той же шутки, натянутый разговор без панчлайна.
- 0-2: мусор для зрителя: молчание, обрывки фраз, шум, технические проблемы («не слышно», «как включить»), бессвязный набор слов.

Правила оценки:
- Мат, крик и повторы вроде «блять» сами по себе НЕ делают сцену смешной: оценивай за смысл, подкол, абсурдность или событие, а не за громкость эмоции.
- Панчлайн важнее разгона: если вся сцена — скучный разгон ради одной фразы в конце, оценивай по сумме (максимум 5-6), но обязательно найди эту фразу в hook.
- Не наказывай за ошибки распознавания речи и опечатки: восстанавливай смысл по контексту и соседним репликам.
- Не выдумывай события на экране, которых не следует из речи. Если из текста совершенно непонятно, что происходит, ставь 4-5 и type unclear.
- Если в сцене повторяется одна и та же шутка или одно и то же действие по кругу, снижай оценку.

Поля ответа:
- title: цепляющий короткий заголовок 3-6 слов на языке речи сцены (по-русски для русской речи, по-английски для английской и т.д.). Конкретно о сути момента («Спор про гравитацию закончился бедой»), без «Сцена 5» и «Игровой момент».
- summary: 1-2 живых предложения на языке речи сцены: кто что сказал или сделал и в чём шутка или соль момента, чтобы по списку было сразу понятно, почему момент хорош.
- hook: дословная непрерывная цитата из расшифровки ЭТОЙ сцены (4-14 слов, без таймкодов, многоточий, имени говорящего и перефразировок): самая смешная фраза или панчлайн, с которой стоит начать клип. Если яркой фразы нет, пустая строка.
- type (строго латиницей): funny (шутка/юмор/смех), action (экшен/опасность/бой/напряжение), chatter (болтовня/спор/диалог без главной шутки), story (история/объяснение/разбор случая), routine (бытовуха/крафт/беготня/координация), tech (настройки/баги/техника/звук), unclear (непонятно).

Ответ — строго один JSON-объект, по одному элементу на каждую запрошенную сцену:
{"scenes": [{"id": 1, "score": 7.5, "type": "funny", "title": "...", "summary": "...", "hook": "..."}]}
Дробные оценки (например 6.5 или 7.5) разрешены. Поле id — номер запрошенной сцены."""


def get_system_prompt() -> str:
    s = settings.get_app_settings()
    custom = (s.get("prompt_system") or "").strip()
    if custom:
        return custom
    return default_system_prompt()


def _prompt_hash(prompt: str) -> str:
    return hashlib.sha1(prompt.encode("utf-8")).hexdigest()[:10]


def get_rating_cfg() -> dict:
    s = settings.get_app_settings()
    r = s.get("rating") or {}
    try:
        temperature = max(0.0, min(2.0, float(r.get("temperature", 0.3))))
    except (TypeError, ValueError):
        temperature = 0.3
    try:
        max_tokens = max(256, min(200000, int(r.get("max_tokens", 12000))))
    except (TypeError, ValueError):
        max_tokens = 12000
    try:
        batch_size = max(1, min(60, int(r.get("batch_size", 12))))
    except (TypeError, ValueError):
        batch_size = 12
    return {"temperature": temperature, "max_tokens": max_tokens, "batch_size": batch_size}


# ---------- HTTP ----------

def _http_json(req, timeout=600, cancel_event=None):
    if cancel_event is not None:
        media.check_cancel(cancel_event)
        box = {}

        def fetch():
            try:
                box["data"] = _http_json(req, timeout=timeout)
            except BaseException as e:
                box["err"] = e

        t = threading.Thread(target=fetch, daemon=True)
        t.start()
        while t.is_alive():
            media.check_cancel(cancel_event)
            t.join(0.1)
        if "err" in box:
            raise box["err"]
        media.check_cancel(cancel_event)
        return box.get("data")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode("utf-8", "replace")
    try:
        return json.loads(raw)
    except Exception:
        raise RatingError("сервер вернул не-JSON ответ")


def _call_openai(creds: dict, messages: list, cfg: dict, json_mode: bool, cancel_event=None) -> str:
    body = {
        "model": creds["model"],
        "messages": messages,
        "temperature": cfg["temperature"],
        "max_tokens": cfg["max_tokens"],
        "stream": False,
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    headers = {"Content-Type": "application/json"}
    if creds.get("key"):
        headers["Authorization"] = f"Bearer {creds['key']}"
    req = urllib.request.Request(
        creds["base_url"] + "/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers=headers,
    )
    data = _http_json(req, cancel_event=cancel_event)
    try:
        return data["choices"][0]["message"]["content"] or ""
    except Exception:
        raise RatingError("неожиданный формат ответа API")


def _call_anthropic(creds: dict, messages: list, cfg: dict, cancel_event=None) -> str:
    system = "\n\n".join(m["content"] for m in messages if m.get("role") == "system")
    chat = [{"role": "assistant" if m.get("role") == "assistant" else "user", "content": m.get("content", "")} for m in messages if m.get("role") != "system"]
    body = {
        "model": creds["model"],
        "max_tokens": cfg["max_tokens"],
        "temperature": cfg["temperature"],
        "messages": chat,
    }
    if system:
        body["system"] = system
    req = urllib.request.Request(
        creds["base_url"] + "/messages",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-api-key": creds["key"],
            "anthropic-version": ANTHROPIC_VERSION,
        },
    )
    data = _http_json(req, cancel_event=cancel_event)
    parts = data.get("content") or []
    txt = "".join(p.get("text", "") for p in parts if isinstance(p, dict) and p.get("type") == "text")
    if not txt:
        raise RatingError("неожиданный формат ответа API")
    return txt


def ask(creds: dict, messages: list, cfg: dict, cancel_event=None) -> str:
    json_mode = True
    last_err = ""
    api = creds.get("api") or "openai"
    for attempt in range(4):
        media.check_cancel(cancel_event)
        try:
            if api == "anthropic":
                return _call_anthropic(creds, messages, cfg, cancel_event=cancel_event)
            return _call_openai(creds, messages, cfg, json_mode, cancel_event=cancel_event)
        except media.Cancelled:
            raise
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                detail = e.read().decode("utf-8", "replace")[:300]
            except Exception:
                pass
            if e.code in (401, 403):
                raise RatingError(f"{creds.get('label', 'API')} отклонил ключ (HTTP {e.code})")
            if e.code == 400 and json_mode and api == "openai":
                json_mode = False
                continue
            if e.code in (429, 500, 502, 503, 504):
                last_err = f"HTTP {e.code}"
                media.cancellable_sleep(3 * (attempt + 1), cancel_event)
                continue
            raise RatingError(f"ошибка API {e.code}: {detail}")
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            last_err = f"сеть: {e}"
            media.cancellable_sleep(3 * (attempt + 1), cancel_event)
        except RatingError:
            raise
    raise RatingError(f"API не отвечает ({last_err})")


def parse_response(txt: str) -> dict:
    m = re.search(r"\{.*\}", txt or "", re.S)
    if not m:
        return {}
    try:
        data = json.loads(m.group(0))
    except Exception:
        return {}
    out = {}
    for it in data.get("scenes") or []:
        try:
            out[int(it["id"])] = {
                "score": round(max(0.0, min(10.0, float(it["score"]))), 1),
                "type": normalize_type(str(it.get("type", ""))),
                "title": str(it.get("title", "")).strip()[:120],
                "summary": str(it.get("summary", "")).strip()[:300],
                "hook": str(it.get("hook", "") or "").strip()[:200],
            }
        except Exception:
            continue
    return out


def _norm_text(x: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\wа-яёa-z0-9 ]+", " ", (x or "").lower().replace("ё", "е"))).strip()


def match_hook(hook: str, transcripts: list, s: float, e: float):
    """Ищет цитату hook в сегментах сцены; возвращает (start, end) или None."""
    h = _norm_text(hook)
    if len(h) < 4:
        return None
    items = []
    for _sp, segs in transcripts:
        for sg in segs:
            if sg.get("end", 0) > s and sg.get("start", 0) < e and sg.get("text"):
                items.append(sg)
    items.sort(key=lambda x: x.get("start", 0))
    words = []
    for sg in items:
        for w in _norm_text(sg.get("text", "")).split():
            words.append((w, float(sg["start"]), float(sg["end"])))
    if not words:
        return None
    seq = " ".join(w for w, _, _ in words)
    idx = seq.find(h)
    if idx < 0:
        h4 = " ".join(h.split()[:4])
        if len(h4) < 4:
            return None
        idx = seq.find(h4)
        if idx < 0:
            return None
        h = h4
    w0 = seq[:idx].count(" ")
    w1 = min(len(words) - 1, w0 + h.count(" "))
    return round(words[w0][1], 3), round(words[w1][2], 3)


def _apply_scene_rating(curs, sc: dict, r: dict, transcripts, strength: float, update_hook: bool = True):
    base = float(r.get("score", 5.0))
    feats = None
    if sc.get("features_json"):
        try:
            feats = json.loads(sc["features_json"])
        except Exception:
            feats = None
    bonus = 0.0
    if feats and strength > 0:
        try:
            from . import features as feat_mod

            bonus, _lvl = feat_mod.feature_bonus(feats, strength)
        except Exception:
            bonus = 0.0
    final = round(max(0.0, min(10.0, base + bonus)), 1)
    hook = r.get("hook") or ""
    hs = he = None
    if hook:
        m = match_hook(hook, transcripts, float(sc["start_sec"]), float(sc["end_sec"]))
        if m:
            hs, he = m
    curs.execute(
        "UPDATE scenes SET score=?, score_llm=?, type=?, title=?, summary=?, hook=?, hook_start=?, hook_end=? WHERE id=?",
        (final, base, r.get("type"), r.get("title"), r.get("summary"), hook or None, hs, he, sc["id"]),
    )


def _request_batch(creds, sys_prompt, cfg, scs, texts, keys, ids, cache, cancel_event=None) -> dict:
    parts = []
    ctx = []
    first = ids[0]
    for j in range(max(0, first - 2), first):
        r = cache.get(keys[j])
        if r and r.get("summary"):
            ctx.append(f"Сцена {j + 1}: {r['summary']}")
    if ctx:
        parts.append("Для контекста · о чём были предыдущие сцены (их оценивать не нужно):\n" + "\n".join(ctx))
    for k in ids:
        sc = scs[k]
        parts.append(
            f"### СЦЕНА {k + 1} ({scenes_mod.hms(sc['start_sec'])}–{scenes_mod.hms(sc['end_sec'])}, {sc['duration']:.0f} с)\n{texts[k]}"
        )
    parts.append("Верни JSON с оценкой для каждой сцены: " + ", ".join(str(k + 1) for k in ids) + ".")
    messages = [{"role": "system", "content": sys_prompt}, {"role": "user", "content": "\n\n".join(parts)}]
    return parse_response(ask(creds, messages, cfg, cancel_event=cancel_event))


def rate_file(file_id: int, force: bool = False, progress_cb=None, cancel_event=None, only_unscored: bool = False):
    """Оценивает сцены файла. Возвращает текст ошибки или None."""
    media.check_cancel(cancel_event)
    dbf = db.query_one("SELECT * FROM files WHERE id=?", (file_id,))
    if not dbf:
        return "Файл не найден"
    creds = settings.llm_config()
    if creds.get("key_required", True) and not creds["key"]:
        return f"Ключ {creds['label']} не задан · оценки сцен не получены. Укажите ключ в настройках и нажмите «Оценить сцены»."
    if not creds["base_url"]:
        return "Не указан адрес API (base URL) в настройках."
    scs = batches.file_scenes(file_id)
    if only_unscored:
        scs = [sc for sc in scs if sc.get("score") is None]
    if not scs:
        return None
    cfg = get_rating_cfg()
    sys_prompt = get_system_prompt()
    p_hash = _prompt_hash(sys_prompt)
    transcripts = load_transcripts(file_id, dbf)
    texts = [scene_text(sc["start_sec"], sc["end_sec"], transcripts) for sc in scs]
    cache = load_cache(file_id)
    keys = [scene_key(creds["model"], t, p_hash) for t in texts]
    if force:
        for k in keys:
            cache.pop(k, None)
    pending = [i for i in range(len(scs)) if keys[i] not in cache]
    total = len(pending)
    done = 0
    batch_size = cfg["batch_size"]

    def report():
        if progress_cb and total:
            progress_cb(done / total)

    report()
    error = None
    for b0 in range(0, len(pending), batch_size):
        media.check_cancel(cancel_event)
        ids = pending[b0:b0 + batch_size]
        try:
            res = _request_batch(creds, sys_prompt, cfg, scs, texts, keys, ids, cache, cancel_event=cancel_event)
        except RatingError as e:
            error = f"Оценка сцен не удалась: {e}"
            break
        media.check_cancel(cancel_event)
        for k in ids:
            if (k + 1) in res:
                cache[keys[k]] = res[k + 1]
        missing = [k for k in ids if keys[k] not in cache]
        if missing:
            try:
                res2 = _request_batch(creds, sys_prompt, cfg, scs, texts, keys, missing, cache, cancel_event=cancel_event)
            except RatingError:
                res2 = {}
            for k in missing:
                if (k + 1) in res2:
                    cache[keys[k]] = res2[k + 1]
        save_cache(file_id, cache)
        still = [k for k in ids if keys[k] not in cache]
        if still:
            error = f"Модель вернула неполный ответ (не оценено сцен: {len(still)}) · нажмите «Оценить сцены» ещё раз"
            break
        done += len(ids)
        report()

    media.check_cancel(cancel_event)
    strength = float((settings.get_app_settings().get("features") or {}).get("strength", 2.0) or 0.0)
    with db.tx() as c:
        for sc, k in zip(scs, keys):
            r = cache.get(k)
            if r:
                _apply_scene_rating(c, sc, r, transcripts, strength)
    save_cache(file_id, cache)
    if progress_cb:
        progress_cb(1.0)
    return error


def apply_cached_ratings(file_id: int, cancel_event=None):
    """После пересборки сцен: подставить оценки из кэша по тексту сцены (с учётом фич и hook)."""
    media.check_cancel(cancel_event)
    dbf = db.query_one("SELECT * FROM files WHERE id=?", (file_id,))
    if not dbf:
        return
    cache = load_cache(file_id)
    if not cache:
        return
    scs = batches.file_scenes(file_id)
    if not scs:
        return
    creds = settings.llm_config()
    p_hash = _prompt_hash(get_system_prompt())
    transcripts = load_transcripts(file_id, dbf)
    media.check_cancel(cancel_event)
    strength = float((settings.get_app_settings().get("features") or {}).get("strength", 2.0) or 0.0)
    with db.tx() as c:
        for sc in scs:
            media.check_cancel(cancel_event)
            text = scene_text(sc["start_sec"], sc["end_sec"], transcripts)
            r = cache.get(scene_key(creds["model"], text, p_hash))
            if r:
                _apply_scene_rating(c, sc, r, transcripts, strength)


RERANK_PROMPT = """Ты главный монтажёр нарезки игровой сессии. Ниже все сцены сессии с текущими оценками (0-10), типами и пересказами. Пересмотри оценки ЦЕЛИКОМ по сессии, чтобы отбор лучших моментов стал точнее:
- поднимай недооценённые яркие сцены (шутки, реакции, напряжение, события) и сцены, которые выбиваются из ряда,
- опускай переоценённые, проходные и повторяющиеся однотипные сцены,
- сохраняй относительный порядок: сцены должны быть сопоставимы между собой, даже если пришли из разных файлов.
Меняй оценку только там, где это действительно нужно (обычно 10-35% сцен). Оценки в пределах 0-10, шаг 0.5.
Ответь строго JSON: {"adjust": [{"id": 123, "score": 7.5}]}."""


def rerank_batch(batch_id: int, force: bool = False, cancel_event=None):
    """Второй проход: LLM видит все сцены партии и корректирует оценки относительно друг друга."""
    media.check_cancel(cancel_event)
    app_s = settings.get_app_settings()
    if not (app_s.get("rerank") or {}).get("enabled", True):
        return None
    creds = settings.llm_config()
    if creds.get("key_required", True) and not creds["key"]:
        return "Ключ не задан"
    files = db.query("SELECT * FROM files WHERE batch_id=? AND status='ready' ORDER BY order_idx, id", (batch_id,))

    def _rows():
        out = []
        for ff in files:
            for sc in batches.file_scenes(ff["id"]):
                if sc.get("score") is not None:
                    out.append(sc)
        out.sort(key=lambda x: (x["file_id"], x["idx"]))
        return out

    def _payload(rs):
        ls = []
        for sc in rs:
            ls.append(
                f"id={sc['id']} | {scenes_mod.hms(sc['start_sec'])}-{scenes_mod.hms(sc['end_sec'])} | {sc['duration']:.0f}s | оценка {sc['score']:.1f} | {sc.get('type') or ''} | {sc.get('title') or ''} :: {sc.get('summary') or ''}"
            )
        return "\n".join(ls)

    def _key(rows_):
        return hashlib.sha1(f"{RERANK_PROMPT}|{creds['model']}|{_payload(rows_)}".encode("utf-8")).hexdigest()[:20]

    rows = _rows()
    if len(rows) < 4:
        return None
    cfg = get_rating_cfg()
    cache_p = paths.WORK_DIR / f"_rerank_{batch_id}.json"
    key = _key(rows)
    if not force and cache_p.exists():
        try:
            cached = json.loads(cache_p.read_text("utf-8"))
            if cached.get("key") == key:
                adjust_c = cached.get("adjust") or {}
                if adjust_c:
                    _apply_adjust(adjust_c)
                return None
            if cached.get("result_key") == key:
                return None
        except Exception:
            pass
    payload = _payload(rows)
    messages = [
        {"role": "system", "content": RERANK_PROMPT},
        {"role": "user", "content": payload + "\n\nВерни JSON с полем adjust для сцен, чью оценку меняешь."},
    ]
    try:
        txt = ask(creds, messages, cfg, cancel_event=cancel_event)
    except RatingError as e:
        return f"Переранжирование не удалось: {e}"
    media.check_cancel(cancel_event)
    m = re.search(r"\{.*\}", txt or "", re.S)
    adjust = {}
    if m:
        try:
            data = json.loads(m.group(0))
            for it in data.get("adjust") or []:
                try:
                    adjust[str(int(it["id"]))] = round(max(0.0, min(10.0, float(it["score"]))), 1)
                except Exception:
                    continue
        except Exception:
            adjust = {}
    media.check_cancel(cancel_event)
    if adjust:
        _apply_adjust(adjust)
        if db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
            db.log_event(batch_id, f"Монтажёр пересмотрел оценки: изменено сцен: {len(adjust)}")
    try:
        result_key = _key(_rows())
        cache_p.write_text(json.dumps({"key": key, "adjust": adjust, "result_key": result_key}, ensure_ascii=False), "utf-8")
    except Exception:
        pass
    return None


def _apply_adjust(adjust: dict):
    with db.tx() as c:
        for sid, val in adjust.items():
            c.execute("UPDATE scenes SET score=? WHERE id=?", (float(val), int(sid)))


# ---------- список моделей / проверка ключа ----------

def _models_request(provider: str, base_url: str, key: str):
    meta = settings.LLM_PROVIDERS.get(provider) or settings.LLM_PROVIDERS["deepseek"]
    base = (base_url or meta["base_url"] or "").rstrip("/")
    if not base:
        raise RatingError("не указан адрес API (base URL)")
    if not key and settings.provider_key_required(provider):
        raise RatingError("ключ не задан")
    if meta["api"] == "anthropic":
        headers = {"anthropic-version": ANTHROPIC_VERSION}
        if key:
            headers["x-api-key"] = key
        req = urllib.request.Request(base + "/models?limit=100", headers=headers)
    else:
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        req = urllib.request.Request(base + "/models", headers=headers)
    try:
        data = _http_json(req, timeout=40)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise RatingError(f"ключ отклонён (HTTP {e.code})")
        detail = ""
        try:
            detail = e.read().decode("utf-8", "replace")[:200]
        except Exception:
            pass
        raise RatingError(f"HTTP {e.code}: {detail}")
    except RatingError:
        raise
    except Exception as e:
        raise RatingError(f"сеть: {e}")
    ids = []
    for m in data.get("data") or []:
        if isinstance(m, dict) and m.get("id"):
            ids.append(str(m["id"]))
    return ids


def list_models(provider: str, base_url: str, key: str) -> list:
    ids = sorted(set(_models_request(provider, base_url, key)))
    if provider == "openai":
        chat = [m for m in ids if re.match(r"^(gpt-|o\d|chatgpt-|ft:gpt)", m) and not re.search(r"audio|realtime|image|tts|transcribe|moderation|search|embedding|dall|sora", m)]
        if chat:
            ids = chat
    return ids


def test_connection(provider: str, base_url: str, key: str, model: str):
    try:
        ids = _models_request(provider, base_url, key)
    except RatingError as e:
        return False, str(e)
    ids = sorted(set(ids))
    subject = "ключ принят" if key else "подключение работает"
    if model and ids and model not in ids:
        sample = ", ".join(ids[:6]) + ("…" if len(ids) > 6 else "")
        return True, f"{subject}, но модели «{model}» нет в списке (доступны: {sample})"
    return True, f"{subject}, модель {model or '-'} (моделей доступно: {len(ids)})"
