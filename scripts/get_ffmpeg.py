"""Installs FFmpeg 7.1.1 ffmpeg.exe + ffprobe.exe into tools/ffmpeg/bin (or --dest).

Offline copy from an existing folder/zip: python scripts/get_ffmpeg.py --from path/to/ffmpeg
Download pinned FFmpeg 7.1.1 from GitHub:  python scripts/get_ffmpeg.py
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

DEFAULT_URL = (
    "https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/"
    "autobuild-2025-08-31-13-00/ffmpeg-n7.1.1-57-g1b48158a23-win64-gpl-7.1.zip"
)


def _flags():
    return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if sys.platform == "win32" else {}


def _copy_bins(src_bin: Path, dst_bin: Path):
    dst_bin.mkdir(parents=True, exist_ok=True)
    for name in ("ffmpeg.exe", "ffprobe.exe"):
        src = src_bin / name
        if not src.is_file():
            raise RuntimeError(f"Missing {src}")
        tmp = dst_bin / (name + ".tmp")
        shutil.copy2(src, tmp)
        os.replace(tmp, dst_bin / name)


def _from_local(src: Path, dst_bin: Path):
    td_path = Path(tempfile.mkdtemp(prefix="nr_ffmpeg_"))
    try:
        if src.is_dir():
            matches = [p.parent for p in src.rglob("ffmpeg.exe") if (p.parent / "ffprobe.exe").is_file()]
            if not matches:
                raise RuntimeError(f"ffmpeg.exe + ffprobe.exe not found under {src}")
            _copy_bins(matches[0], dst_bin)
        elif src.is_file() and src.suffix.lower() == ".zip":
            with zipfile.ZipFile(src) as zf:
                names = [n for n in zf.namelist() if n.replace("\\", "/").endswith(("/bin/ffmpeg.exe", "/bin/ffprobe.exe"))]
                if len(names) != 2:
                    raise RuntimeError("Zip must contain */bin/ffmpeg.exe and */bin/ffprobe.exe")
                zf.extractall(td_path)
            exes = list(td_path.rglob("ffmpeg.exe"))
            _copy_bins(exes[0].parent, dst_bin)
        else:
            raise RuntimeError(f"--from expects a directory or .zip file, got {src}")
    finally:
        shutil.rmtree(td_path, ignore_errors=True)


def _from_url(url: str, dst_bin: Path):
    td_path = Path(tempfile.mkdtemp(prefix="nr_ffmpeg_"))
    try:
        archive = td_path / "ffmpeg.zip"
        print(f"Downloading {url} ...")
        try:
            with urllib.request.urlopen(url, timeout=60) as r, open(archive, "wb") as f:
                shutil.copyfileobj(r, f, length=1024 * 1024)
        except urllib.error.URLError as e:
            curl = shutil.which("curl")
            if not curl:
                raise RuntimeError(f"Python download failed ({e}); download manually in browser and run with --from <zip>") from e
            print(f"urllib failed ({e}); retrying with system curl ...")
            subprocess.run([curl, "-fL", "--retry", "3", "--connect-timeout", "30", "-o", str(archive), url], check=True)
        with zipfile.ZipFile(archive) as zf:
            names = [n for n in zf.namelist() if n.replace("\\", "/").endswith(("/bin/ffmpeg.exe", "/bin/ffprobe.exe"))]
            if len(names) != 2:
                raise RuntimeError("Downloaded archive does not contain ffmpeg.exe and ffprobe.exe under bin/")
            zf.extractall(td_path)
        _copy_bins(next(td_path.rglob("ffmpeg.exe")).parent, dst_bin)
    finally:
        shutil.rmtree(td_path, ignore_errors=True)


def main():
    root = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--from", dest="src", default=None, help="Local FFmpeg folder or .zip archive to copy from")
    ap.add_argument("--url", default=DEFAULT_URL, help="URL of ffmpeg-7.1.1-full_build.zip")
    ap.add_argument("--dest", default=str(root / "tools" / "ffmpeg"), help="Destination folder containing bin/")
    ap.add_argument("--force", action="store_true", help="Overwrite existing binaries")
    args = ap.parse_args()

    dst_bin = Path(args.dest).resolve() / "bin"
    if not args.force and (dst_bin / "ffmpeg.exe").is_file() and (dst_bin / "ffprobe.exe").is_file():
        print(f"Already installed in {dst_bin} (use --force to overwrite)")
        return 0

    src = Path(args.src) if args.src else None
    if src is not None:
        _from_local(src, dst_bin)
    else:
        _from_url(args.url, dst_bin)

    for exe in ("ffmpeg.exe", "ffprobe.exe"):
        r = subprocess.run([str(dst_bin / exe), "-version"], capture_output=True, timeout=30, **_flags())
        if r.returncode != 0:
            raise RuntimeError(f"{exe} failed to run after install")
    first = subprocess.run([str(dst_bin / "ffmpeg.exe"), "-version"], capture_output=True, text=True, timeout=30, **_flags()).stdout.splitlines()[0]
    print(f"Installed FFmpeg into {dst_bin}: {first}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
