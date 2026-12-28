import os
import sys
import threading
import wave
from pathlib import Path

from . import media

_dll_handles = []
_dll_ready = False
_load_lock = threading.Lock()
_slot_lock = threading.Lock()
_models = {}
_shared_lock = threading.Lock()


def _register_cuda_dlls():
    global _dll_ready
    if _dll_ready:
        return
    nvidia_root = Path(sys.prefix) / "Lib" / "site-packages" / "nvidia"
    if getattr(sys, "frozen", False):
        cand = Path(getattr(sys, "_MEIPASS", "")) / "nvidia"
        if cand.exists():
            nvidia_root = cand
    for bin_dir in nvidia_root.glob("*/bin"):
        os.environ["PATH"] = str(bin_dir) + os.pathsep + os.environ.get("PATH", "")
        try:
            _dll_handles.append(os.add_dll_directory(str(bin_dir)))
        except Exception:
            pass
    _dll_ready = True


def _load_slot_model(slot: int, name: str, fallback: str, allow_cpu: bool = True):
    _register_cuda_dlls()
    with _slot_lock:
        cached = _models.get((slot, name))
    if cached is not None:
        return name, cached
    from faster_whisper import WhisperModel

    force_cpu = os.environ.get("NAREZ_FORCE_CPU") == "1"
    candidates = [] if force_cpu else [(name, "cuda", "float16")]
    if fallback and fallback != name and not force_cpu:
        candidates.append((fallback, "cuda", "float16"))
    if allow_cpu:
        candidates.append((name, "cpu", "int8"))
        if fallback and fallback != name:
            candidates.append((fallback, "cpu", "int8"))
    with _load_lock:
        with _slot_lock:
            cached = _models.get((slot, name))
        if cached is not None:
            return name, cached
        last = None
        for nm, dev, ct in candidates:
            try:
                model = WhisperModel(nm, device=dev, compute_type=ct)
                used = nm
                break
            except Exception as e:
                last = e
                continue
        else:
            raise last
        with _slot_lock:
            _models[(slot, name)] = model
            _models[(slot, used)] = model
        return used, model


def _run(model, used_name, wav_path, language, beam_size, vad_filter, progress_cb, cancel_event=None) -> dict:
    media.check_cancel(cancel_event)
    segments, info = model.transcribe(
        str(wav_path), language=language, vad_filter=vad_filter, word_timestamps=False, beam_size=beam_size
    )
    out = []
    duration = float(info.duration or 0) or 1.0
    try:
        for seg in segments:
            media.check_cancel(cancel_event)
            text = seg.text.strip()
            if text:
                out.append({"start": round(float(seg.start), 3), "end": round(float(seg.end), 3), "text": text})
            if progress_cb:
                progress_cb(min(1.0, max(0.0, float(seg.end) / duration)))
    finally:
        close = getattr(segments, "close", None)
        if close:
            try:
                close()
            except Exception:
                pass
    media.check_cancel(cancel_event)
    if progress_cb:
        progress_cb(1.0)
    return {"model": used_name, "language": getattr(info, "language", None) or language or "auto", "duration": float(info.duration or 0), "segments": out}


def transcribe(wav_path, model_name: str, fallback_model: str, language="auto", beam_size: int = 5,
               vad_filter: bool = True, progress_cb=None, slot: int = 0, cancel_event=None) -> dict:
    """slot > 0 · отдельная копия модели на GPU (параллельно); при нехватке VRAM/отсутствии GPU · общая модель под локом (GPU или CPU)."""
    slot = max(0, int(slot or 0))
    media.check_cancel(cancel_event)
    if not language or str(language).lower() == "auto":
        language = None
    if slot > 0:
        try:
            used, model = _load_slot_model(slot, model_name, fallback_model, allow_cpu=False)
            media.check_cancel(cancel_event)
            return _run(model, used, wav_path, language, beam_size, vad_filter, progress_cb, cancel_event=cancel_event)
        except media.Cancelled:
            raise
        except Exception:
            pass
    while True:
        media.check_cancel(cancel_event)
        if _shared_lock.acquire(timeout=0.2):
            break
    try:
        used, model = _load_slot_model(0, model_name, fallback_model, allow_cpu=True)
        media.check_cancel(cancel_event)
        return _run(model, used, wav_path, language, beam_size, vad_filter, progress_cb, cancel_event=cancel_event)
    finally:
        _shared_lock.release()


def _load_wav_f32(path):
    import numpy as np

    with wave.open(str(path), "rb") as w:
        if w.getframerate() != 16000:
            raise RuntimeError(f"{Path(path).name}: ожидалась частота 16000 Гц")
        raw = w.readframes(w.getnframes())
    return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0


def vad_intervals(wav_path, threshold: float = 0.5, cancel_event=None) -> list:
    media.check_cancel(cancel_event)
    _register_cuda_dlls()
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    audio = _load_wav_f32(wav_path)
    media.check_cancel(cancel_event)
    sr = 16000
    opts = VadOptions(
        threshold=threshold,
        min_speech_duration_ms=250,
        min_silence_duration_ms=300,
        speech_pad_ms=100,
    )
    chunks = get_speech_timestamps(audio, opts)
    media.check_cancel(cancel_event)
    return [[round(c["start"] / sr, 3), round(c["end"] / sr, 3)] for c in chunks]
