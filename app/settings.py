import copy
import ctypes
import hashlib
import json
import locale
import os
from pathlib import Path

from . import db, paths

PRESET_KEYS = ("quality", "balance", "size")
PRESET_LABELS = {"quality": "Качество", "balance": "Баланс", "size": "Размер"}

DEFAULT_SCENE = {
    "pause_split": 4.0,
    "max_scene": 150.0,
    "min_scene": 15.0,
    "pad_before": 0.4,
    "pad_after": 0.8,
}
DEFAULT_SOUND = {
    "gains_db": [0.0, 0.0, 0.0],
    "fade_seconds": 0.1,
    "game_offset_db": 8.0,
    "loudnorm_i": -16.0,
}
DEFAULT_RATING = {"temperature": 0.3, "max_tokens": 12000, "batch_size": 12}
DEFAULT_TRANSCRIBE = {"language": "auto", "beam_size": 5, "vad_filter": True, "parallel": 2}
DEFAULT_RENDER = {"nvenc_preset": "p6", "lookahead": 32, "maxrate": "80M", "bufsize": "160M", "audio_bitrate": "256k"}
DEFAULT_PRESETS = {
    "cq": {"quality": 23, "balance": 26, "size": 30},
    "mbps": {"quality": 20, "balance": 14, "size": 9},
    "render_speed": 3.2,
}
OLD_DEFAULT_MBPS = {"quality": 28.0, "balance": 20.0, "size": 13.0}
# sha1 дефолтных промптов v3/v4: если пользователь когда-то сохранил их как «свой», отпускаем на актуальный дефолт
LEGACY_PROMPT_SHA1S = {
    "31d9ffaa60b1d6a1afc2152c9afb10ae5a6bdae4",
    "16a9a7b2ae571b0f6a5ba694127c3f35bb9c2c95",
    "268fce69d195501bc39bf0a6c42258d59b71ddce",
}


def clean_custom_prompt(text: str) -> str:
    txt = str(text or "").strip()
    if txt and hashlib.sha1(txt.encode("utf-8")).hexdigest() in LEGACY_PROMPT_SHA1S:
        return ""
    return str(text or "")[:20000]


DEV_SETTING_KEYS = (
    "prompt_system", "rating", "transcribe", "whisper_model", "whisper_fallback_model",
    "presets", "render", "features", "rerank", "hook_trim", "auto_target",
    "target_minutes", "scene", "sound",
)
DEFAULT_FEATURES = {"enabled": True, "motion": False, "strength": 2.0}
DEFAULT_RERANK = {"enabled": True}
DEFAULT_HOOK_TRIM = {"enabled": True, "min_scene_sec": 110.0, "window_sec": 90.0, "min_clip_sec": 55.0}
DEFAULT_AUTO_TARGET = {"share": 0.33, "min_minutes": 15.0, "max_minutes": 120.0, "threshold": 6.0, "gap_min": 0.75}
LLM_PROVIDERS = {
    "deepseek": {"label": "DeepSeek", "base_url": "https://api.deepseek.com", "key_env": "DEEPSEEK_API_KEY", "api": "openai"},
    "openai": {"label": "OpenAI", "base_url": "https://api.openai.com/v1", "key_env": "OPENAI_API_KEY", "api": "openai"},
    "anthropic": {"label": "Anthropic (Claude)", "base_url": "https://api.anthropic.com/v1", "key_env": "ANTHROPIC_API_KEY", "api": "anthropic"},
    "openrouter": {"label": "OpenRouter", "base_url": "https://openrouter.ai/api/v1", "key_env": "OPENROUTER_API_KEY", "api": "openai"},
    "custom": {"label": "Свой (OpenAI-совместимый)", "base_url": "", "key_env": "CUSTOM_API_KEY", "api": "openai", "key_required": False},
}
THEMES = ("gold", "gold-light", "ember", "paper", "midnight", "daylight", "nord", "frost", "moss", "sage", "plum", "blush")
LAYOUTS = ("stack", "console", "film")


# ---------- .env ----------

def _read_env_file() -> dict:
    data = {}
    if paths.ENV_PATH.exists():
        for line in paths.ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            data[k.strip()] = v.strip().strip('"').strip("'")
    return data


def env_get(key: str, default: str = "") -> str:
    val = _read_env_file().get(key)
    if val:
        return val
    return os.environ.get(key, default)


def _write_env_value(key: str, value: str):
    lines = paths.ENV_PATH.read_text(encoding="utf-8").splitlines() if paths.ENV_PATH.exists() else []
    out, replaced = [], False
    for line in lines:
        if line.strip().startswith(key + "="):
            out.append(f"{key}={value}")
            replaced = True
        else:
            out.append(line)
    if not replaced:
        if out and out[-1].strip():
            out.append("")
        out.append(f"{key}={value}")
    paths.ENV_PATH.write_text("\n".join(out) + "\n", encoding="utf-8")


def provider_key(provider: str) -> str:
    meta = LLM_PROVIDERS.get(provider) or LLM_PROVIDERS["deepseek"]
    return env_get(meta["key_env"])


def provider_key_required(provider: str) -> bool:
    meta = LLM_PROVIDERS.get(provider) or LLM_PROVIDERS["deepseek"]
    return bool(meta.get("key_required", True))


def save_provider_key(provider: str, value: str):
    meta = LLM_PROVIDERS.get(provider) or LLM_PROVIDERS["deepseek"]
    _write_env_value(meta["key_env"], value.strip())


def deepseek_key() -> str:
    return provider_key("deepseek")


def save_deepseek_key(value: str):
    save_provider_key("deepseek", value)


# ---------- app settings ----------

def system_ui_lang() -> str:
    try:
        langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        return "ru" if (langid & 0x3FF) == 0x19 else "en"
    except Exception:
        pass
    try:
        loc = (locale.getlocale()[0] or os.environ.get("LANG") or "").lower()
        return "ru" if loc.startswith("ru") else "en"
    except Exception:
        return "en"


def default_app_settings() -> dict:
    env = _read_env_file()
    return {
        "settings_version": 4,
        "theme": "gold",
        "layout": "console",
        "ui_language": system_ui_lang(),
        "ui_scale": 1.0,
        "llm_provider": "deepseek",
        "llm_model": env.get("DEEPSEEK_MODEL") or "deepseek-flash",
        "llm_base_url": env.get("DEEPSEEK_BASE_URL") or "https://api.deepseek.com",
        "whisper_model": "large-v3-turbo",
        "whisper_fallback_model": "medium",
        "output_dir": "",
        "target_minutes": 15.0,
        "quality_preset": "quality",
        "scene": copy.deepcopy(DEFAULT_SCENE),
        "sound": copy.deepcopy(DEFAULT_SOUND),
        "window": {"w": 1020, "h": 680},
        "rating": copy.deepcopy(DEFAULT_RATING),
        "transcribe": copy.deepcopy(DEFAULT_TRANSCRIBE),
        "render": copy.deepcopy(DEFAULT_RENDER),
        "presets": copy.deepcopy(DEFAULT_PRESETS),
        "features": copy.deepcopy(DEFAULT_FEATURES),
        "rerank": copy.deepcopy(DEFAULT_RERANK),
        "hook_trim": copy.deepcopy(DEFAULT_HOOK_TRIM),
        "auto_target": copy.deepcopy(DEFAULT_AUTO_TARGET),
        "prompt_system": "",
        "close_to_tray": True,
        "notifications": True,
        "tutorial_done": False,
    }


def _deep_merge(base: dict, patch: dict) -> dict:
    for k, v in patch.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _deep_merge(base[k], v)
        else:
            base[k] = v
    return base


def _migrate_settings(s: dict) -> dict:
    # v2: язык расшифровки по умолчанию auto, убрана «игра» и легаси-ключ language
    if int(s.get("settings_version") or 1) < 2:
        tcfg = s.setdefault("transcribe", {})
        if tcfg.get("language") in (None, "", "ru"):
            tcfg["language"] = "auto"
        s["settings_version"] = 2
    if int(s.get("settings_version") or 1) < 3:
        # эталонные битрейты пресетов откалиброваны по реальному рендеру NVENC (CQ 23/26/30)
        mb = (s.get("presets") or {}).setdefault("mbps", {})
        for k, old_v in OLD_DEFAULT_MBPS.items():
            try:
                if abs(float(mb.get(k, 0)) - old_v) < 0.01:
                    mb[k] = DEFAULT_PRESETS["mbps"][k]
            except (TypeError, ValueError):
                mb[k] = DEFAULT_PRESETS["mbps"][k]
        s["settings_version"] = 3
    if int(s.get("settings_version") or 1) < 4:
        # v4: новая тема по умолчанию — тёмное золото вместо прежнего ember
        if s.get("theme") == "ember":
            s["theme"] = "gold"
        s["settings_version"] = 4
    if s.get("prompt_system"):
        s["prompt_system"] = clean_custom_prompt(s["prompt_system"])
    s.pop("game", None)
    s.pop("language", None)
    # старые ключи DeepSeek -> общий LLM
    if "deepseek_model" in s:
        if s.get("llm_provider", "deepseek") == "deepseek":
            s["llm_model"] = s.get("llm_model") or "deepseek-flash"
        s.pop("deepseek_model", None)
    if "deepseek_base_url" in s:
        if s.get("llm_provider", "deepseek") == "deepseek":
            s["llm_base_url"] = s.get("llm_base_url") or "https://api.deepseek.com"
        s.pop("deepseek_base_url", None)
    # темы: старые dark/light -> ember/paper
    if s.get("theme") == "dark":
        s["theme"] = "ember"
    elif s.get("theme") == "light":
        s["theme"] = "paper"
    if s.get("theme") not in THEMES:
        s["theme"] = "gold"
    if s.get("layout") not in LAYOUTS:
        s["layout"] = "stack"
    if s.get("llm_provider") not in LLM_PROVIDERS:
        s["llm_provider"] = "deepseek"
    try:
        s["ui_scale"] = min(1.5, max(0.75, float(s.get("ui_scale") or 1.0)))
    except (TypeError, ValueError):
        s["ui_scale"] = 1.0
    # старое окно по умолчанию 1400x900 больше не нужно
    if isinstance(s.get("window"), dict) and s["window"].get("w") == 1400 and s["window"].get("h") == 900:
        s["window"] = {"w": 1020, "h": 680}
    # пресеты: убедиться, что все ключи есть
    pr = s.setdefault("presets", {})
    for grp in ("cq", "mbps"):
        d = pr.setdefault(grp, {})
        for k in PRESET_KEYS:
            if k not in d:
                d[k] = DEFAULT_PRESETS[grp][k]
    if "render_speed" not in pr:
        pr["render_speed"] = DEFAULT_PRESETS["render_speed"]
    for key, dflt in (("features", DEFAULT_FEATURES), ("rerank", DEFAULT_RERANK), ("hook_trim", DEFAULT_HOOK_TRIM), ("auto_target", DEFAULT_AUTO_TARGET)):
        cur = s.setdefault(key, {})
        for k, v in dflt.items():
            cur.setdefault(k, v)
    return s


def get_app_settings() -> dict:
    s = default_app_settings()
    row = db.query_one("SELECT value FROM settings WHERE key='app'")
    if row:
        try:
            stored = json.loads(row["value"])
        except Exception:
            stored = {}
        _deep_merge(s, stored)
        if "tutorial_done" not in stored:
            s["tutorial_done"] = True
        if "settings_version" not in stored:
            s["settings_version"] = 3
    return _migrate_settings(s)


def save_app_settings(patch: dict) -> dict:
    s = get_app_settings()
    clean = {k: v for k, v in patch.items() if k not in ("deepseek_api_key", "llm_api_key")}
    _deep_merge(s, clean)
    _migrate_settings(s)
    db.execute(
        "INSERT INTO settings(key, value) VALUES('app', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (json.dumps(s, ensure_ascii=False),),
    )
    return s


def reset_dev_settings() -> dict:
    """Сбрасывает только параметры меню разработчика; тема, язык, ключи и данные не трогаются."""
    s = get_app_settings()
    d = default_app_settings()
    for k in DEV_SETTING_KEYS:
        s[k] = copy.deepcopy(d[k])
    s["settings_version"] = d["settings_version"]
    db.execute(
        "INSERT INTO settings(key, value) VALUES('app', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (json.dumps(s, ensure_ascii=False),),
    )
    return s


def default_batch_settings(app=None) -> dict:
    app = app or get_app_settings()
    return {"scene": copy.deepcopy(app["scene"]), "sound": copy.deepcopy(app["sound"])}


def batch_settings(batch: dict) -> dict:
    base = {"scene": copy.deepcopy(DEFAULT_SCENE), "sound": copy.deepcopy(DEFAULT_SOUND)}
    try:
        stored = json.loads(batch.get("settings_json") or "{}")
    except Exception:
        stored = {}
    for sec in ("scene", "sound"):
        if isinstance(stored.get(sec), dict):
            base[sec].update(stored[sec])
    return base


def output_root() -> Path:
    s = get_app_settings()
    d = (s.get("output_dir") or "").strip()
    return Path(d).expanduser() if d else paths.DEFAULT_OUTPUT_DIR


# ---------- LLM ----------

def llm_config() -> dict:
    s = get_app_settings()
    prov = s.get("llm_provider") if s.get("llm_provider") in LLM_PROVIDERS else "deepseek"
    meta = LLM_PROVIDERS[prov]
    base = (s.get("llm_base_url") or meta["base_url"] or "").rstrip("/")
    return {
        "provider": prov,
        "label": meta["label"],
        "api": meta["api"],
        "key": provider_key(prov),
        "key_required": provider_key_required(prov),
        "base_url": base,
        "model": s.get("llm_model") or "",
    }


# ---------- пресеты качества ----------

def quality_presets() -> dict:
    s = get_app_settings()
    cq = (s.get("presets") or {}).get("cq") or {}
    out = {}
    for k in PRESET_KEYS:
        try:
            v = int(cq.get(k, DEFAULT_PRESETS["cq"][k]))
        except (TypeError, ValueError):
            v = DEFAULT_PRESETS["cq"][k]
        out[k] = {"label": PRESET_LABELS[k], "cq": max(0, min(51, v))}
    return out


def preset_mbps() -> dict:
    s = get_app_settings()
    mb = (s.get("presets") or {}).get("mbps") or {}
    out = {}
    for k in PRESET_KEYS:
        try:
            out[k] = max(0.1, float(mb.get(k, DEFAULT_PRESETS["mbps"][k])))
        except (TypeError, ValueError):
            out[k] = DEFAULT_PRESETS["mbps"][k]
    return out


def render_speed() -> float:
    s = get_app_settings()
    try:
        return max(0.5, float((s.get("presets") or {}).get("render_speed", DEFAULT_PRESETS["render_speed"])))
    except (TypeError, ValueError):
        return DEFAULT_PRESETS["render_speed"]
