"""Генерация app/static/icon.ico без сторонних библиотек (numpy + zlib)."""
import struct
import zlib
from pathlib import Path

import numpy as np


def make_rgba(size: int) -> np.ndarray:
    ss = 4 if size <= 64 else 2
    s = size * ss
    ys, xs = np.mgrid[0:s, 0:s].astype(np.float32)
    x = (xs + 0.5) / s
    y = (ys + 0.5) / s

    # скруглённый квадрат
    m = 0.07
    r = 0.2
    cx, cy = 0.5, 0.5
    hw = 0.5 - m
    dx = np.abs(x - cx)
    dy = np.abs(y - cy)
    qx = np.maximum(dx - (hw - r), 0)
    qy = np.maximum(dy - (hw - r), 0)
    inside = (dx <= hw) & (dy <= hw) & (qx * qx + qy * qy <= r * r)

    # треугольник «play»
    ax, ay = 0.385, 0.30
    bx, by = 0.385, 0.70
    cx2, cy2 = 0.735, 0.50
    def edge(px, py, x1, y1, x2, y2):
        return (px - x1) * (y2 - y1) - (py - y1) * (x2 - x1)
    e1 = edge(x, y, ax, ay, bx, by)
    e2 = edge(x, y, bx, by, cx2, cy2)
    e3 = edge(x, y, cx2, cy2, ax, ay)
    tri = ((e1 >= 0) & (e2 >= 0) & (e3 >= 0)) | ((e1 <= 0) & (e2 <= 0) & (e3 <= 0))

    img = np.zeros((s, s, 4), dtype=np.float32)
    img[inside] = (0x4C, 0x9A, 0xFF, 0xFF)
    img[inside & tri] = (0xFF, 0xFF, 0xFF, 0xFF)
    # лёгкая тень-обводка снизу
    img[inside & ~tri & (y > 0.82)] *= 0.9

    # downsample
    img = img.reshape(size, ss, size, ss, 4).mean(axis=(1, 3))
    return np.clip(img, 0, 255).astype(np.uint8)


def png_bytes(rgba: np.ndarray) -> bytes:
    h, w, _ = rgba.shape
    raw = b"".join(b"\x00" + rgba[y].tobytes() for y in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def main():
    sizes = [16, 24, 32, 48, 64, 128, 256]
    blobs = [(sz, png_bytes(make_rgba(sz))) for sz in sizes]
    out = Path(__file__).resolve().parent.parent / "app" / "static" / "icon.ico"
    header = struct.pack("<HHH", 0, 1, len(blobs))
    offset = 6 + 16 * len(blobs)
    entries = b""
    data = b""
    for sz, blob in blobs:
        entries += struct.pack("<BBBBHHII", sz % 256, sz % 256, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
        data += blob
    out.write_bytes(header + entries + data)
    print(f"icon written: {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
