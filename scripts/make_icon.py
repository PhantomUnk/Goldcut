"""Создание app/static/icon.ico из фирменного PNG."""
from pathlib import Path

from PIL import Image


def main():
    root = Path(__file__).resolve().parent.parent
    source = root / "app" / "static" / "icon.png"
    out = root / "app" / "static" / "icon.ico"
    with Image.open(source) as image:
        image.convert("RGBA").save(
            out,
            format="ICO",
            sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
        )
    print(f"icon written: {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
