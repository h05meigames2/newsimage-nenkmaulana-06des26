#!/usr/bin/env python3
"""Build-time only: render glyph bitmaps from system DejaVu fonts into
font.bin, a compact 2-bit-grayscale bitmap font shipped in the repo.

This script is NOT imported or run by main.py. It runs once here, on the
build machine, using Pillow + the system DejaVu fonts (DejaVu license:
free redistribution with attribution, see README.md). The entry program
itself is pure Python stdlib and reads only font.bin + news.json from
its own repository directory, so it runs with no network and no files
outside the repo.

font.bin format ("NBF1"):
  magic 4 bytes, u8 face_count
  per face: u8 name_len, name bytes, u16 px, u8 first=32, u8 count=95
  per glyph (chars 32..126 in order): i8 left, i8 top, u8 width, u8 height,
    u8 advance, then bitmap bytes, 2 bits per pixel, row-major, 4 px/byte,
    level = alpha // 85 (0..3). top is the glyph's top edge relative to the
    text baseline (negative = above baseline).
"""
import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FACES = [
    ("serif-bold-54", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 54),
    ("serif-bold-33", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 33),
    ("serif-bold-21", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 21),
    ("serif-15", "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", 15),
    ("serif-14", "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", 14),
    ("sans-bold-12", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 12),
    ("sans-bold-11", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 11),
    ("sans-12", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12),
]

CHARS = [chr(c) for c in range(32, 127)]  # printable ASCII only


def render_glyph(font, ch):
    """Return (left, top, width, height, advance, packed 2-bit bitmap)."""
    advance = int(round(font.getlength(ch)))
    # Anchor "ls": origin at left edge of baseline.
    bbox = font.getbbox(ch, anchor="ls")
    if bbox is None:
        return 0, 0, 0, 0, advance, b""
    left, top, right, bottom = bbox
    width, height = right - left, bottom - top
    if width <= 0 or height <= 0:
        return left, top, 0, 0, advance, b""
    mask = font.getmask(ch, mode="L", anchor="ls")
    # Draw the glyph onto a scratch image with anchor "ls" (origin on the
    # baseline) so pixel (gx, gy) in glyph-local coords (bbox space) sits at
    # image pixel (gx - left + 1, gy - top + 1).
    img = Image.new("L", (width + 2, height + 2), 0)
    d = ImageDraw.Draw(img)
    d.text((1 - left, 1 - top), ch, font=font, fill=255, anchor="ls")
    px = img.load()
    out = bytearray()
    acc = 0
    nbits = 0
    for y in range(top, bottom):
        for x in range(left, right):
            level = min(3, px[x - left + 1, y - top + 1] // 64)
            acc = (acc << 2) | level
            nbits += 2
            if nbits == 8:
                out.append(acc)
                acc = 0
                nbits = 0
    if nbits:
        out.append(acc << (8 - nbits))
    return left, top, width, height, advance, bytes(out)


def main():
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("font.bin")
    blob = bytearray(b"NBF1")
    blob.append(len(FACES))
    total_glyphs = 0
    for name, path, px in FACES:
        font = ImageFont.truetype(path, px)
        name_b = name.encode("ascii")
        blob.append(len(name_b))
        blob += name_b
        blob += struct.pack(">HBB", px, 32, len(CHARS))
        for ch in CHARS:
            left, top, w, h, adv, data = render_glyph(font, ch)
            blob += struct.pack(">bbBBB", left, top, w, h, adv)
            blob += data
            total_glyphs += 1
    out_path.write_bytes(bytes(blob))
    print(f"wrote {out_path} ({len(blob)} bytes, {len(FACES)} faces, "
          f"{total_glyphs} glyphs)")


if __name__ == "__main__":
    main()
