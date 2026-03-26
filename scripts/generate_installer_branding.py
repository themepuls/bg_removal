#!/usr/bin/env python3
"""Generate BMP assets for Inno Setup wizard (164x314 + 55x58). Run from repo root."""

from __future__ import annotations

import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "build", "windows", "branding")


def _gradient(w: int, h: int, top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    img = Image.new("RGB", (w, h))
    px = img.load()
    for y in range(h):
        t = y / max(h - 1, 1)
        r = int(top[0] + (bottom[0] - top[0]) * t)
        g = int(top[1] + (bottom[1] - top[1]) * t)
        b = int(top[2] + (bottom[2] - top[2]) * t)
        for x in range(w):
            px[x, y] = (r, g, b)
    return img


def _font(size: int):
    for path in (
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        if path and os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    # Match web UI: light slate → indigo accent
    top = (0xEE, 0xF2, 0xF7)
    bot = (0x43, 0x38, 0xCA)

    large = _gradient(164, 314, top, bot)
    draw = ImageDraw.Draw(large)
    font = _font(22)
    sub = _font(13)
    draw.text((14, 110), "Background", fill=(255, 255, 255), font=font)
    draw.text((14, 142), "Removal", fill=(255, 255, 255), font=font)
    draw.text((14, 188), "Local AI cutout", fill=(0xE0, 0xE7, 0xFF), font=sub)

    small = _gradient(55, 58, top, bot)
    sdraw = ImageDraw.Draw(small)
    sdraw.rounded_rectangle([10, 14, 44, 44], radius=6, fill=(255, 255, 255), outline=(255, 255, 255))

    large_path = os.path.join(OUT, "wizard-large.bmp")
    small_path = os.path.join(OUT, "wizard-small.bmp")
    large.save(large_path, "BMP")
    small.save(small_path, "BMP")
    print("Wrote:", large_path, small_path)


if __name__ == "__main__":
    main()
