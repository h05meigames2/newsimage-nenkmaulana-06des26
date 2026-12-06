#!/usr/bin/env python3
"""THE SUNDAY LEDGER - one-page newspaper front page for 6 December 2026.

Writes a single 1024x1024 PNG summing up the world news of Sunday
6 December 2026 (UTC), in the style of a newspaper front page: one lead
story, six smaller stories, and an "In Brief" strip. Every story names
its source and its date on the page.

Self-contained and deterministic:
  * Pure Python 3 standard library only (json, struct, zlib, sys, os).
  * No network, no clock, no randomness, no files outside this repo:
    it reads only news.json and font.bin from its own directory.
  * font.bin is a bitmap font rendered at build time from the DejaVu
    fonts (see tools/make_font.py); the program renders text from it.
  * The PNG encoder is written here (zlib, fixed level); two runs of
    this program produce byte-identical output.

Usage:  python3 main.py [output.png]
  Default output: /output/entry.png when /output exists (the make.fun
  harness), otherwise ./entry.png in the current directory.
"""
import json
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
WIDTH, HEIGHT = 1024, 1024

# ---------------------------------------------------------------- palette
PAPER = (247, 242, 231)
INK = (22, 22, 22)
RED = (163, 22, 33)
NAVY = (31, 58, 95)
GREY = (96, 90, 80)
RULE = (178, 170, 152)
SKY = (168, 196, 224)
SKY_PALE = (214, 228, 240)
SEA = (46, 96, 140)
SEA_DARK = (28, 64, 100)
SAND = (222, 196, 148)
GOLD = (212, 175, 55)

# ---------------------------------------------------------------- font.bin
# Format written by tools/make_font.py ("NBF1"): magic, face count, then
# per face: name, pixel size, first char, glyph count; per glyph (chars
# 32..126): left, top, width, height, advance, then 2-bit grayscale
# bitmap bytes, row-major, 4 pixels per byte. `top` is relative to the
# text baseline (negative above it).


class Font:
    def __init__(self, data, offset):
        name_len = data[offset]
        offset += 1
        self.name = data[offset:offset + name_len].decode("ascii")
        offset += name_len
        self.px, first, count = struct.unpack_from(">HBB", data, offset)
        offset += 4
        self.glyphs = {}
        for code in range(first, first + count):
            left, top, w, h, adv = struct.unpack_from(">bbBBB", data, offset)
            offset += 5
            nbytes = (w * h + 3) // 4
            bits = data[offset:offset + nbytes]
            offset += nbytes
            self.glyphs[code] = (left, top, w, h, adv, bits)
        self.end = offset

    def text_width(self, text):
        return sum(self.glyphs[ord(c)][4] for c in text if ord(c) in self.glyphs)

    def wrap(self, text, max_width):
        """Greedy word wrap; returns a list of lines (never empty)."""
        words = text.split(" ")
        lines, cur = [], ""
        for word in words:
            trial = word if not cur else cur + " " + word
            if self.text_width(trial) <= max_width or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
        return lines or [""]


def load_fonts(path):
    data = open(path, "rb").read()
    assert data[:4] == b"NBF1", "bad font.bin magic"
    nfaces = data[4]
    offset = 5
    faces = {}
    for _ in range(nfaces):
        face = Font(data, offset)
        faces[face.name] = face
        offset = face.end
    return faces


# ---------------------------------------------------------------- canvas

class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bg) * (w * h)

    def _idx(self, x, y):
        return (y * self.w + x) * 3

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = self._idx(x, y)
            self.px[i:i + 3] = bytes(color)

    def blend(self, x, y, color, alpha):
        """alpha 0..255; 255 = fully opaque."""
        if alpha <= 0 or not (0 <= x < self.w and 0 <= y < self.h):
            return
        i = self._idx(x, y)
        if alpha >= 255:
            self.px[i:i + 3] = bytes(color)
            return
        inv = 255 - alpha
        for k in range(3):
            self.px[i + k] = (color[k] * alpha + self.px[i + k] * inv) // 255

    def rect(self, x, y, w, h, color):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        row = bytes(color) * (x1 - x0)
        for yy in range(y0, y1):
            i = self._idx(x0, yy)
            self.px[i:i + len(row)] = row

    def hline(self, x, y, w, color):
        self.rect(x, y, w, 1, color)

    def vline(self, x, y, h, color):
        self.rect(x, y, 1, h, color)

    def line(self, x0, y0, x1, y1, color):
        """Bresenham line."""
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.set(x0, y0, color)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def disc(self, cx, cy, r, color):
        for yy in range(cy - r, cy + r + 1):
            half = int((r * r - (yy - cy) ** 2) ** 0.5) if abs(yy - cy) <= r else -1
            if half >= 0:
                self.rect(cx - half, yy, 2 * half + 1, 1, color)

    def triangle(self, x0, y0, x1, y1, x2, y2, color):
        """Filled triangle via scanline fill."""
        pts = sorted([(x0, y0), (x1, y1), (x2, y2)], key=lambda p: p[1])
        (ax, ay), (bx, by), (cx, cy) = pts
        for y in range(ay, cy + 1):
            xs = []
            for (px0, py0, px1, py1) in ((ax, ay, bx, by), (bx, by, cx, cy),
                                         (ax, ay, cx, cy)):
                if py0 == py1:
                    continue
                if min(py0, py1) <= y <= max(py0, py1):
                    t = (y - py0) / (py1 - py0)
                    xs.append(int(px0 + t * (px1 - px0)))
            if len(xs) >= 2:
                self.rect(min(xs), y, max(xs) - min(xs) + 1, 1, color)

    def text(self, face, x, baseline_y, string, color):
        cx = x
        for ch in string:
            g = face.glyphs.get(ord(ch))
            if g is None:
                continue
            left, top, w, h, adv, bits = g
            for row in range(h):
                for col in range(w):
                    bitpos = (row * w + col) * 2
                    level = (bits[bitpos // 8] >> (6 - (bitpos % 8))) & 3
                    if level:
                        self.blend(cx + left + col, baseline_y + top + row,
                                   color, level * 85)
            cx += adv
        return cx

    def text_centered(self, face, cx, baseline_y, string, color):
        self.text(face, cx - face.text_width(string) // 2, baseline_y,
                  string, color)


# ---------------------------------------------------------------- PNG out

def write_png(canvas, path):
    raw = bytearray()
    stride = canvas.w * 3
    for y in range(canvas.h):
        raw.append(0)  # filter: none
        raw += canvas.px[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        return out + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", canvas.w, canvas.h, 8, 2,
                                      0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ---------------------------------------------------------------- scenes
# Small geometric illustrations, one per story. All coordinates are
# fixed; nothing random, so the page is identical on every run.

def scene_flag(cv, x, y, w, h):
    cv.rect(x, y, w, h, SKY_PALE)
    cv.disc(x + w - 52, y + 42, 26, (240, 214, 130))
    # flag on a pole, upper left
    fx, fy, fw, fh = x + 24, y + 26, w - 120, 118
    cv.rect(fx - 5, fy - 8, 4, fh + 70, INK)
    for i in range(13):
        cv.rect(fx, fy + i * (fh // 13), fw, fh // 13 + 1,
                RED if i % 2 == 0 else (250, 250, 248))
    cv.rect(fx, fy, fw * 2 // 5, fh * 7 // 13, NAVY)
    for r in range(5):
        for c in range(6):
            cv.disc(fx + 10 + c * 13, fy + 9 + r * 11, 2, (250, 250, 248))
    # courthouse silhouette along the bottom
    by = y + h - 58
    cv.rect(x, by, w, 58, (52, 52, 58))
    cv.triangle(x + w // 2 - 90, by - 26, x + w // 2 + 90, by - 26,
                x + w // 2, by - 52, (52, 52, 58))
    for i in range(5):
        cv.rect(x + w // 2 - 84 + i * 34, by - 22, 10, 80, (38, 38, 44))
    cv.rect(x + w // 2 - 96, by - 28, 192, 5, (38, 38, 44))


def scene_sea(cv, x, y, w, h):
    cv.rect(x, y, w, h, SKY)
    cv.disc(x + w - 34, y + 26, 18, (245, 222, 140))
    for i in range(3):
        cv.rect(x, y + 26 + i * 12, w, 3, (235, 240, 245))
    cv.rect(x, y + h // 2, w, h - h // 2, SEA)
    cv.rect(x, y + h // 2, w, 3, SEA_DARK)
    # jet silhouette
    jx, jy = x + w // 2, y + h // 2 - 16
    cv.triangle(jx - 46, jy + 10, jx + 10, jy, jx - 46, jy - 2, (40, 44, 50))
    cv.triangle(jx - 8, jy - 2, jx + 34, jy + 2, jx - 8, jy + 8, (40, 44, 50))
    cv.rect(jx - 46, jy + 8, 58, 3, (40, 44, 50))
    cv.line(jx - 52, jy + 12, jx - 84, jy + 16, (235, 240, 245))
    cv.line(jx - 52, jy + 14, jx - 80, jy + 20, (235, 240, 245))
    for i in range(4):
        cv.rect(x + 12 + i * 26, y + h - 14, 16, 2, (200, 220, 235))


def scene_factory(cv, x, y, w, h):
    cv.rect(x, y, w, h, (24, 34, 56))
    for i, (sx, sy) in enumerate([(14, 10), (44, 18), (86, 8), (120, 16),
                                  (160, 9), (196, 18), (230, 11), (268, 17)]):
        cv.disc(x + sx, y + sy, 1, (240, 240, 230))
    # chimneys with smoke
    cv.rect(x + 18, y + 22, 12, h - 22, (58, 58, 64))
    cv.rect(x + 40, y + 12, 12, h - 12, (58, 58, 64))
    cv.disc(x + 24, y + 16, 7, (150, 150, 155))
    cv.disc(x + 34, y + 8, 6, (150, 150, 155))
    cv.disc(x + 46, y + 6, 6, (150, 150, 155))
    # plant block
    cv.rect(x + 62, y + h - 34, w - 62, 34, (44, 44, 50))
    cv.rect(x + 62, y + h - 42, w - 62, 8, (38, 38, 44))
    for i in range(6):
        cv.rect(x + 72 + i * 34, y + h - 28, 12, 10, (232, 190, 80))
    cv.disc(x + w - 26, y + 20, 12, (235, 225, 190))


def scene_storm(cv, x, y, w, h):
    cv.rect(x, y, w, h, (196, 200, 205))
    for cx in (x + 40, x + 110, x + 190, x + 250):
        cv.disc(cx, y + 22, 26, (120, 126, 134))
        cv.disc(cx + 22, y + 28, 20, (120, 126, 134))
    cv.rect(x, y + 40, w, 6, (120, 126, 134))
    # rain
    for i in range(14):
        rx = x + 10 + i * 22
        cv.line(rx, y + 52, rx - 6, y + 72, (90, 110, 140))
    # tents on the ground
    gy = y + h - 26
    cv.rect(x, y + h - 26, w, 26, (176, 150, 110))
    for i, tx in enumerate((x + 16, x + 96, x + 176, x + 244)):
        cv.triangle(tx, gy, tx + 52, gy, tx + 26, gy - 30,
                    (214, 196, 160) if i % 2 == 0 else (196, 176, 138))
        cv.line(tx + 26, gy - 30, tx + 26, gy, (120, 100, 70))


def scene_tunnel(cv, x, y, w, h):
    cv.rect(x, y, w, h, (146, 120, 92))
    cv.rect(x, y, w, 10, (120, 98, 74))
    # tunnel mouth: dark arch, sized to the band
    mw = min(120, w - 40)
    mx = x + (w - mw) // 2
    r = min(mw // 2, h - 12)
    cv.rect(mx, y + 8, mw, h - 16, (30, 28, 28))
    cv.disc(mx + mw // 2, y + 8, r, (30, 28, 28))
    cv.rect(mx - 5, y + 6, mw + 10, 4, (90, 84, 78))
    # flames at the mouth
    fy = y + h - 10
    for fx, fh in ((mx + 14, 12), (mx + mw // 2 - 5, 16), (mx + mw - 26, 11)):
        cv.triangle(fx, fy, fx + 11, fy, fx + 5, fy - fh, (238, 120, 30))
        cv.triangle(fx + 2, fy, fx + 9, fy, fx + 5, fy - fh + 6, (250, 200, 60))
    # road
    cv.rect(x, y + h - 8, w, 8, (52, 52, 56))
    cv.rect(x, y + h - 5, w, 2, (230, 200, 90))


def scene_paris(cv, x, y, w, h):
    cv.rect(x, y, w, h, SKY_PALE)
    cv.disc(x + w - 36, y + 24, 16, (245, 222, 140))
    # Eiffel tower silhouette
    tx = x + w // 2
    base = y + h - 8
    cv.line(tx - 34, base, tx - 4, y + 8, INK)
    cv.line(tx + 34, base, tx + 4, y + 8, INK)
    cv.line(tx - 24, base - 22, tx + 24, base - 22, INK)
    cv.line(tx - 15, base - 44, tx + 15, base - 44, INK)
    cv.line(tx - 2, y + 8, tx + 2, y + 8, INK)
    cv.rect(tx - 3, y + 4, 6, 10, INK)
    # rooftops
    cv.rect(x, base - 6, 46, 6, (90, 80, 74))
    cv.rect(x + w - 46, base - 6, 46, 6, (90, 80, 74))
    # passport + stamp, lower right
    cv.rect(x + w - 62, y + h - 44, 44, 30, NAVY)
    cv.rect(x + w - 62, y + h - 44, 44, 30, NAVY)
    cv.disc(x + w - 40, y + h - 29, 9, GOLD)
    cv.disc(x + w - 40, y + h - 29, 5, NAVY)


def scene_beach(cv, x, y, w, h):
    cv.rect(x, y, w, h, SKY)
    cv.disc(x + 34, y + 22, 18, (245, 222, 140))
    cv.rect(x, y + h // 2, w, h - h // 2 - 22, SEA)
    cv.rect(x, y + h - 22, w, 22, SAND)
    # waves
    for wy in (y + h // 2 + 6, y + h // 2 + 14):
        for i in range(5):
            cv.rect(x + 8 + i * 60, wy, 40, 2, (215, 232, 242))
    # surfboard on a wave
    cv.line(x + 150, y + h // 2 + 8, x + 196, y + h // 2 - 6, (200, 60, 50))
    cv.rect(x + 170, y + h // 2 - 10, 4, 10, INK)


SCENES = {
    "flag": scene_flag, "sea": scene_sea, "factory": scene_factory,
    "storm": scene_storm, "tunnel": scene_tunnel, "paris": scene_paris,
    "beach": scene_beach,
}


# ---------------------------------------------------------------- layout

def draw_rule(cv, x, y, w, thick=1, color=INK):
    cv.rect(x, y, w, thick, color)


def render(data, fonts):
    cv = Canvas(WIDTH, HEIGHT, PAPER)
    serif54 = fonts["serif-bold-54"]
    serif33 = fonts["serif-bold-33"]
    serif21 = fonts["serif-bold-21"]
    serif15 = fonts["serif-15"]
    serif14 = fonts["serif-14"]
    sans12 = fonts["sans-bold-12"]
    sans11 = fonts["sans-bold-11"]
    sans12r = fonts["sans-12"]
    M = 30  # margin
    W = WIDTH - 2 * M

    # ---- masthead
    draw_rule(cv, M, 22, W, 3)
    draw_rule(cv, M, 28, W, 1)
    cv.text_centered(serif54, WIDTH // 2, 88, data["paper"], INK)
    cv.text(sans11, M, 112, data["date_line"], INK)
    right = data["edition_note"].upper()
    cv.text(sans11, WIDTH - M - sans11.text_width(right), 112, right, INK)
    draw_rule(cv, M, 124, W, 4)
    draw_rule(cv, M, 131, W, 1)

    # ---- lead story
    lead = data["lead"]
    lx, ly = M, 146
    lw = 560
    cv.text(sans12, lx, ly + 14, lead["kicker"], RED)
    y = ly + 26
    for line in serif33.wrap(lead["headline"], lw):
        y += 40
        cv.text(serif33, lx, y, line, INK)
    y += 12
    for para in lead["body"]:
        for line in serif15.wrap(para, lw):
            y += 21
            cv.text(serif15, lx, y, line, INK)
        y += 8
    y += 4
    cv.text(sans12r, lx, y, "%s  -  %s" % (lead["source"], lead["date"]), GREY)
    # lead illustration, right of the text
    ix, iw = lx + lw + 24, WIDTH - M - (lx + lw + 24)
    ih = 260
    SCENES[lead["scene"]](cv, ix, ly, iw, ih)
    cv.rect(ix, ly, iw, 2, INK)
    cv.rect(ix, ly + ih - 2, iw, 2, INK)
    cv.rect(ix, ly, 2, ih, INK)
    cv.rect(ix + iw - 2, ly, 2, ih, INK)

    # ---- story grid: 2 rows x 3 columns
    gy = 430
    draw_rule(cv, M, gy - 10, W, 1, RULE)
    gap = 17
    cw = (W - 2 * gap) // 3
    ch = 212
    for idx, st in enumerate(data["stories"]):
        row, col = divmod(idx, 3)
        cx = M + col * (cw + gap)
        cy = gy + row * (ch + 14)
        # scene band
        sh = 48
        SCENES[st["scene"]](cv, cx, cy, cw, sh)
        cv.rect(cx, cy + sh, cw, 1, RULE)
        # kicker baseline cy+62; headline lines +24; body lines +17;
        # source baseline cy+206: body (max 4 lines) ends by cy+188.
        ty = cy + sh + 14
        cv.text(sans12, cx, ty, st["kicker"], RED)
        ty += 4
        for line in serif21.wrap(st["headline"], cw)[:2]:
            ty += 24
            cv.text(serif21, cx, ty, line, INK)
        ty += 6
        for line in serif14.wrap(st["body"], cw)[:4]:
            ty += 17
            cv.text(serif14, cx, ty, line, INK)
        cv.text(sans11, cx, cy + ch - 6,
                "%s  -  %s" % (st["source"], st["date"]), GREY)
        if col < 2:
            cv.vline(cx + cw + gap // 2, cy, ch, RULE)
    draw_rule(cv, M, gy + 2 * ch + 14, W, 1, RULE)

    # ---- in brief
    by = gy + 2 * ch + 14 + 26
    cv.text(sans12, M, by, "IN BRIEF", RED)
    by += 10
    bw = (W - 2 * gap) // 3
    for i, item in enumerate(data["in_brief"]):
        bx = M + i * (bw + gap)
        cv.rect(bx, by + 4, 7, 7, RED)
        text = "%s  -  %s, %s" % (item["text"], item["source"], item["date"])
        yy = by
        for line in serif14.wrap(text, bw - 16)[:3]:
            yy += 17
            cv.text(serif14, bx + 16, yy, line, INK)

    # ---- footer
    fy = HEIGHT - 30
    draw_rule(cv, M, fy - 8, W, 1, RULE)
    cv.text_centered(sans11, WIDTH // 2, fy + 10, data["footer"], GREY)
    return cv


def main(argv):
    with open(os.path.join(HERE, "news.json"), encoding="utf-8") as f:
        data = json.load(f)
    fonts = load_fonts(os.path.join(HERE, "font.bin"))
    cv = render(data, fonts)
    if len(argv) > 1:
        out = argv[1]
    elif os.path.isdir("/output"):
        out = "/output/entry.png"
    else:
        out = "entry.png"
    parent = os.path.dirname(out)
    if parent:
        os.makedirs(parent, exist_ok=True)
    size = write_png(cv, out)
    print("Wrote %s (%dx%d, %d bytes)" % (out, WIDTH, HEIGHT, size))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
