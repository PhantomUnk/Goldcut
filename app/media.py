import json
import os
import re
import shutil
import subprocess
import sys
import time
from fractions import Fraction
from pathlib import Path

from . import paths


class MediaError(Exception):
    pass


class Cancelled(Exception):
    pass


class CancelToken:
    def __init__(self, *events):
        self._events = [e for e in events if e is not None]

    def is_set(self) -> bool:
        return any(e.is_set() for e in self._events)


def check_cancel(cancel_event):
    if cancel_event is not None and cancel_event.is_set():
        raise Cancelled()


def cancellable_sleep(seconds: float, cancel_event=None):
    if cancel_event is None:
        time.sleep(seconds)
        return
    end = time.monotonic() + max(0.0, float(seconds))
    while True:
        check_cancel(cancel_event)
        left = end - time.monotonic()
        if left <= 0:
            return
        time.sleep(min(0.1, left))


_encoder = None
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def _flags():
    return {"creationflags": CREATE_NO_WINDOW} if CREATE_NO_WINDOW else {}


def find_tool(name: str) -> str:
    # сначала встроенный ffmpeg (7.1.1: его NVENC работает с драйвером 581; ffmpeg 9.x из PATH требует драйвер 610+)
    dirs = []
    if getattr(sys, "frozen", False):
        dirs.append(Path(getattr(sys, "_MEIPASS", "")) / "tools" / "ffmpeg" / "bin")
    dirs.append(paths.APP_DIR / "tools" / "ffmpeg" / "bin")
    for d in dirs:
        for ext in (".exe", ""):
            cand = d / (name + ext)
            if cand.is_file():
                return str(cand)
    return shutil.which(name) or ""


def require_tool(name: str) -> str:
    p = find_tool(name)
    if not p:
        raise MediaError(f"Не найден {name}. Установите FFmpeg и добавьте его в PATH.")
    return p


def _kill_proc(proc):
    try:
        proc.kill()
    except Exception:
        pass
    try:
        proc.communicate(timeout=5)
    except Exception:
        try:
            proc.wait(timeout=5)
        except Exception:
            pass


def _run_capture(cmd, timeout=None, cancel_event=None):
    args = [str(c) for c in cmd]
    if cancel_event is None:
        return subprocess.run(args, capture_output=True, timeout=timeout, **_flags())
    check_cancel(cancel_event)
    proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **_flags())
    deadline = time.monotonic() + timeout if timeout else None
    try:
        while True:
            check_cancel(cancel_event)
            wait = 0.2
            if deadline is not None:
                left = deadline - time.monotonic()
                if left <= 0:
                    raise subprocess.TimeoutExpired(args, timeout)
                wait = min(wait, left)
            try:
                out, err = proc.communicate(timeout=wait)
                return subprocess.CompletedProcess(args, proc.returncode, out, err)
            except subprocess.TimeoutExpired:
                continue
    except subprocess.TimeoutExpired:
        _kill_proc(proc)
        raise
    except BaseException:
        _kill_proc(proc)
        raise


def run(cmd, timeout=None, check=True, cancel_event=None):
    r = _run_capture(cmd, timeout=timeout, cancel_event=cancel_event)
    if check and r.returncode != 0:
        err = r.stderr.decode("utf-8", "replace").strip()
        raise MediaError(f"{Path(str(cmd[0])).stem}: {(err[-600:] or 'ошибка выполнения')}")
    return r


def parse_fps(text: str) -> float:
    try:
        if "/" in text:
            a, b = text.split("/", 1)
            return float(a) / float(b) if float(b) else 0.0
        return float(text)
    except Exception:
        return 0.0


def probe(path, cancel_event=None) -> dict:
    ffprobe = require_tool("ffprobe")
    try:
        r = run([ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)], timeout=120, cancel_event=cancel_event)
    except subprocess.TimeoutExpired:
        raise MediaError("ffprobe не успел прочитать файл (таймаут)")
    except MediaError:
        raise MediaError("Не удалось прочитать видеофайл · он повреждён или не является видео")
    try:
        data = json.loads(r.stdout.decode("utf-8", "replace"))
    except Exception:
        raise MediaError("ffprobe вернул нечитаемый ответ")
    streams = data.get("streams", [])
    video = None
    for s in streams:
        if s.get("codec_type") == "video" and not (s.get("disposition") or {}).get("attached_pic"):
            video = s
            break
    audio = [s for s in streams if s.get("codec_type") == "audio"]
    if not video:
        raise MediaError("В файле нет видеодорожки")
    fmt = data.get("format", {})
    try:
        duration = float(fmt.get("duration") or video.get("duration") or 0)
    except (TypeError, ValueError):
        duration = 0.0
    if duration <= 0:
        raise MediaError("Не удалось определить длительность файла")
    fps = parse_fps(video.get("avg_frame_rate") or "") or parse_fps(video.get("r_frame_rate") or "")
    color_tags = {}
    for key in ("color_range", "color_space", "color_transfer", "color_primaries"):
        val = video.get(key)
        if val and val != "unknown":
            color_tags[key] = val
    audio_meta = []
    for i, a in enumerate(audio):
        tags = a.get("tags") or {}
        try:
            bit_rate = int(a.get("bit_rate") or 0)
        except (TypeError, ValueError):
            bit_rate = 0
        audio_meta.append(
            {
                "index": i,
                "codec": a.get("codec_name") or "",
                "channels": int(a.get("channels") or 0),
                "channel_layout": a.get("channel_layout") or "",
                "language": str(tags.get("language") or ""),
                "title": str(tags.get("title") or ""),
                "bit_rate": bit_rate,
            }
        )
    return {
        "duration": duration,
        "fps": round(fps, 4),
        "width": int(video.get("width") or 0),
        "height": int(video.get("height") or 0),
        "video_codec": video.get("codec_name"),
        "pix_fmt": video.get("pix_fmt"),
        "audio_tracks": len(audio),
        "audio_codecs": [a.get("codec_name") for a in audio],
        "audio_meta": audio_meta,
        "color_tags": color_tags,
    }


def extract_wav(src, track: int, out_wav, cancel_event=None):
    ffmpeg = require_tool("ffmpeg")
    run(
        [ffmpeg, "-y", "-v", "error", "-i", str(src), "-map", f"0:a:{track}", "-vn",
         "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(out_wav)],
        timeout=3600,
        cancel_event=cancel_event,
    )


def extract_mix_indices_wav(src, indices, out_wav, cancel_event=None):
    indices = list(indices)
    if not indices:
        raise MediaError("Не выбрано ни одной аудиодорожки")
    if len(indices) == 1:
        extract_wav(src, indices[0], out_wav, cancel_event=cancel_event)
        return
    ffmpeg = require_tool("ffmpeg")
    inputs = "".join(f"[0:a:{i}]" for i in indices)
    fl = f"{inputs}amix=inputs={len(indices)}:normalize=1[a]"
    run(
        [ffmpeg, "-y", "-v", "error", "-i", str(src), "-filter_complex", fl, "-map", "[a]",
         "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(out_wav)],
        timeout=3600,
        cancel_event=cancel_event,
    )


def extract_mix_wav(src, n_tracks: int, out_wav, cancel_event=None):
    extract_mix_indices_wav(src, range(n_tracks), out_wav, cancel_event=cancel_event)


def measure_lufs(src, track: int, cancel_event=None):
    ffmpeg = require_tool("ffmpeg")
    r = _run_capture(
        [ffmpeg, "-hide_banner", "-nostats", "-i", str(src), "-map", f"0:a:{track}", "-vn",
         "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
        cancel_event=cancel_event,
    )
    text = r.stderr.decode("utf-8", "replace")
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", text)
    return float(m[-1]) if m else None


# ---------- рендер ----------


def probe_encoder() -> str:
    global _encoder
    if _encoder:
        return _encoder
    ffmpeg = require_tool("ffmpeg")
    try:
        r = subprocess.run(
            [ffmpeg, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=256x256:d=0.1:r=30",
             "-c:v", "h264_nvenc", "-f", "null", "-"],
            capture_output=True, timeout=60, **_flags(),
        )
        _encoder = "nvenc" if r.returncode == 0 else "x264"
    except Exception:
        _encoder = "x264"
    return _encoder


def encoder_args(cq: int, encoder: str, cfg: dict | None = None) -> list:
    cfg = cfg or {}
    if encoder == "nvenc":
        preset = str(cfg.get("nvenc_preset") or "p6")
        if not re.fullmatch(r"p[1-7]|slow|medium|fast|hp|hq|bd|ll|llhq|llhp|lossless", preset):
            preset = "p6"
        try:
            lookahead = max(0, min(64, int(cfg.get("lookahead", 32))))
        except (TypeError, ValueError):
            lookahead = 32
        maxrate = str(cfg.get("maxrate") or "80M")
        if not re.fullmatch(r"\d+[kKmM]?", maxrate):
            maxrate = "80M"
        bufsize = str(cfg.get("bufsize") or "160M")
        if not re.fullmatch(r"\d+[kKmM]?", bufsize):
            bufsize = "160M"
        return [
            "-c:v", "h264_nvenc", "-preset", preset, "-tune", "hq", "-rc", "vbr", "-cq", str(cq),
            "-b:v", "0", "-maxrate", maxrate, "-bufsize", bufsize, "-spatial-aq", "1", "-temporal-aq", "1",
            "-rc-lookahead", str(lookahead), "-pix_fmt", "yuv420p",
        ]
    return ["-c:v", "libx264", "-preset", "medium", "-crf", str(max(0, cq - 6)), "-pix_fmt", "yuv420p"]


def color_args(tags: dict) -> list:
    out = []
    for key, opt in (
        ("color_range", "-color_range"),
        ("color_space", "-colorspace"),
        ("color_transfer", "-color_trc"),
        ("color_primaries", "-color_primaries"),
    ):
        if tags and tags.get(key):
            out += [opt, tags[key]]
    return out


def render_clip(src, start, end, fps, n_frames, tracks, gains_db, cq, out_video, out_wav,
                fade, encoder, color_tags=None, vf=None, progress_cb=None, cancel_event=None, render_cfg=None):
    check_cancel(cancel_event)
    ffmpeg = require_tool("ffmpeg")
    ss = float(Fraction(int(start * fps)) / fps)
    dur = float(Fraction(int(n_frames)) / fps)
    fade = max(0.0, min(fade, dur / 3))
    tracks = [int(i) for i in tracks]
    if not tracks:
        raise MediaError("Не выбрано ни одной активной аудиодорожки")
    parts = []
    for j, src_i in enumerate(tracks):
        g = float(gains_db[j]) if j < len(gains_db) else 0.0
        parts.append(f"[0:a:{src_i}]aformat=sample_rates=48000:channel_layouts=stereo,volume={g:.2f}dB[t{j}]")
    mix_in = "".join(f"[t{j}]" for j in range(len(tracks)))
    fl = ";".join(parts) + (
        f";{mix_in}amix=inputs={len(tracks)}:normalize=0:duration=longest,"
        f"afade=t=in:d={fade:.3f},afade=t=out:st={max(0.0, dur - fade):.4f}:d={fade:.3f}[a]"
    )
    enc = encoder_args(cq, encoder, render_cfg) + color_args(color_tags)
    cmd = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-nostats", "-progress", "pipe:1", "-y",
        "-ss", f"{ss:.6f}", "-i", str(src), "-filter_complex", fl,
    ]
    if vf:
        cmd += ["-map", "0:v:0", "-vf", vf]
    else:
        cmd += ["-map", "0:v:0"]
    cmd += ["-frames:v", str(int(n_frames)), *enc, str(out_video),
            "-map", "[a]", "-t", f"{dur:.6f}", "-c:a", "pcm_f32le", "-ar", "48000", str(out_wav)]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", **_flags())
    tail = []
    last_pct = -1.0
    try:
        for line in proc.stdout:
            line = line.strip()
            if cancel_event is not None and cancel_event.is_set():
                proc.kill()
                proc.wait()
                raise Cancelled()
            if line.startswith("out_time_us=") or line.startswith("out_time_ms="):
                try:
                    us = int(line.split("=", 1)[1])
                    pct = max(0.0, min(1.0, us / 1e6 / max(dur, 0.001)))
                    if progress_cb and pct - last_pct >= 0.02:
                        last_pct = pct
                        progress_cb(pct)
                except ValueError:
                    pass
            elif line:
                tail.append(line)
                if len(tail) > 40:
                    tail.pop(0)
        code = proc.wait()
    finally:
        if proc.poll() is None:
            proc.kill()
    check_cancel(cancel_event)
    if code != 0:
        raise MediaError("ffmpeg: " + " | ".join(tail[-4:])[:500])
    if not out_video.exists() or not out_wav.exists():
        raise MediaError("ffmpeg не создал видео/аудио клипа")


def write_concat_list(items, path):
    lines = []
    for f, dur in items:
        fp = str(Path(f).resolve()).replace("\\", "/").replace("'", "'\\''")
        lines.append(f"file '{fp}'\nduration {dur:.6f}\n")
    Path(path).write_text("".join(lines), encoding="utf-8")


def concat_audio(wav_items, out_wav, list_path, cancel_event=None):
    check_cancel(cancel_event)
    ffmpeg = require_tool("ffmpeg")
    write_concat_list(wav_items, list_path)
    run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
         "-i", str(list_path), "-c", "copy", str(out_wav)], timeout=3600, cancel_event=cancel_event)


def measure_loudnorm(wav_path, target_i: float = -16.0, cancel_event=None) -> dict:
    check_cancel(cancel_event)
    ffmpeg = require_tool("ffmpeg")
    r = _run_capture(
        [ffmpeg, "-hide_banner", "-nostats", "-i", str(wav_path), "-af",
         f"loudnorm=I={target_i}:TP=-2:LRA=11:print_format=json", "-f", "null", "-"],
        cancel_event=cancel_event,
    )
    text = r.stderr.decode("utf-8", "replace")
    m = re.search(r'\{[^{}]*"input_i"[^{}]*\}', text, re.S)
    if not m:
        raise MediaError("Не удалось измерить громкость финального микса")
    return json.loads(m.group(0))


def assemble_final(video_items, mix_wav, out_path, list_path, loudnorm_json: dict, target_i: float = -16.0, audio_bitrate: str = "256k", cancel_event=None):
    check_cancel(cancel_event)
    ffmpeg = require_tool("ffmpeg")
    if not re.fullmatch(r"\d+[kK]?", str(audio_bitrate)):
        audio_bitrate = "256k"
    write_concat_list(video_items, list_path)
    af = (
        "loudnorm=I={I}:TP=-2:LRA=11:measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}:"
        "measured_thresh={input_thresh}:offset={target_offset}:linear=true,aresample=48000"
    ).format(I=target_i, **loudnorm_json)
    run(
        [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(list_path),
         "-i", str(mix_wav), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-af", af,
         "-c:a", "aac", "-b:a", audio_bitrate, "-movflags", "+faststart", "-shortest", str(out_path)],
        timeout=7200,
        cancel_event=cancel_event,
    )
