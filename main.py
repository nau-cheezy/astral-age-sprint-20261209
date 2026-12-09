#!/usr/bin/env python3
"""Astral Age Sprint: One Minute of Star Magic -- make.fun entry.

The bounty description talks about a vertical MP4 video, but the
competition's own resolution/template and gate (read from
GET /api/competitions/<slug> on 2026-12-09) say the program writes ONE
image to /output/entry.png: a whole PNG or JPEG, at most 1 MiB and
1024x1024 px, and the judge sees "a sheet of 8 stills taken from the
video at equal spacing, in time order, left to right along the top row
and then left to right along the bottom row".  An entry that fails the
gate is never judged, so this program follows the gate: it writes a
1024x1024 PNG contact sheet of 8 distinct vertical stills (256x512
each) telling one 60-second story -- a hooded traveller who appears in
the first still and returns in every later one, under nebula skies,
chrome geometry and glowing sigils.

Everything is drawn procedurally in pure Python (standard library
only, no network, no external assets, no fonts): gradient skies, value
noise nebulae, stars, chrome polyhedra, sigil rings and a hooded
traveller silhouette.  The run is deterministic: fixed seeds, no clock,
no network, no unordered iteration.  Running it twice produces the
same file byte for byte.

Run:  python3 main.py
Writes: $MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png)
        and prints its path.
"""

import math
import os
import random
import struct
import sys
import zlib
from pathlib import Path

SW, SH = 256, 512          # one still: vertical, like a phone frame
COLS, ROWS = 4, 2          # sheet layout: top row left->right, then bottom
W, H = SW * COLS, SH * ROWS  # 1024 x 1024
SEED = 20261209


def clamp255(v):
    v = int(v)
    return 0 if v < 0 else (255 if v > 255 else v)


def lerp(a, b, t):
    return a + (b - a) * t


# ---------------------------------------------------------------- PNG out

def _crc(chunk_type, data):
    return zlib.crc32(chunk_type + data) & 0xFFFFFFFF


def _chunk(chunk_type, data):
    return (struct.pack(">I", len(data)) + chunk_type + data
            + struct.pack(">I", _crc(chunk_type, data)))


def write_png(path, w, h, px):
    """Write RGB bytes as a PNG.  Row 0 uses filter None, the rest use
    filter Up (previous row), which compresses smooth airbrush gradients
    well.  Deterministic: same pixels -> same bytes."""
    raw = bytearray()
    stride = w * 3
    prev = bytes(stride)
    for y in range(h):
        row = px[y * stride:(y + 1) * stride]
        if y == 0:
            raw.append(0)
            raw += row
        else:
            raw.append(2)
            raw += bytes((a - b) & 0xFF for a, b in zip(row, prev))
        prev = row
    png = bytearray(b"\x89PNG\r\n\x1a\n")
    png += _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += _chunk(b"IEND", b"")
    Path(path).write_bytes(bytes(png))


# ---------------------------------------------------------------- canvas

class Img:
    """Small software rasterizer over an RGB bytearray."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def _idx(self, x, y):
        return (y * self.w + x) * 3

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = self._idx(x, y)
            self.px[i] = c[0]
            self.px[i + 1] = c[1]
            self.px[i + 2] = c[2]

    def add(self, x, y, c, amt=1.0):
        """Additive blend: glow, stars, sigils."""
        if 0 <= x < self.w and 0 <= y < self.h:
            i = self._idx(x, y)
            self.px[i] = clamp255(self.px[i] + c[0] * amt)
            self.px[i + 1] = clamp255(self.px[i + 1] + c[1] * amt)
            self.px[i + 2] = clamp255(self.px[i + 2] + c[2] * amt)

    def blend(self, x, y, c, alpha):
        """Normal alpha blend, alpha in 0..1."""
        if 0 <= x < self.w and 0 <= y < self.h:
            i = self._idx(x, y)
            a = alpha
            self.px[i] = clamp255(self.px[i] * (1 - a) + c[0] * a)
            self.px[i + 1] = clamp255(self.px[i + 1] * (1 - a) + c[1] * a)
            self.px[i + 2] = clamp255(self.px[i + 2] * (1 - a) + c[2] * a)

    def line(self, x0, y0, x1, y1, c, amt=1.0, additive=False):
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        put = self.add if additive else self.blend
        while True:
            if additive:
                put(x0, y0, c, amt)
            else:
                put(x0, y0, c, amt)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def hspan(self, x0, x1, y, c, alpha=1.0, additive=False):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        put = self.add if additive else self.blend
        for x in range(x0, x1 + 1):
            put(x, y, c, alpha)

    def circle(self, cx, cy, r, c, alpha=1.0, additive=False):
        cx, cy, r = int(cx), int(cy), int(r)
        if r <= 0:
            return
        put = self.add if additive else self.blend
        for dy in range(-r, r + 1):
            dx = math.isqrt(max(0, r * r - dy * dy))
            for x in range(cx - dx, cx + dx + 1):
                put(x, cy + dy, c, alpha)

    def ring(self, cx, cy, r, thick, c, alpha=1.0, additive=True):
        """Outline circle: outer filled disc minus inner filled disc."""
        cx, cy, r = int(cx), int(cy), int(r)
        if r <= 0:
            return
        inner = max(0, r - int(thick))
        put = self.add if additive else self.blend
        for dy in range(-r, r + 1):
            dxo = math.isqrt(max(0, r * r - dy * dy))
            if abs(dy) > inner or inner == 0:
                # Row outside the inner disc: the ring band is solid
                # across, including the centre column (the poles).
                for x in range(cx - dxo, cx + dxo + 1):
                    put(x, cy + dy, c, alpha)
            else:
                dxi = math.isqrt(max(0, inner * inner - dy * dy))
                for x in range(cx - dxo, cx - dxi):
                    put(x, cy + dy, c, alpha)
                for x in range(cx + dxi + 1, cx + dxo + 1):
                    put(x, cy + dy, c, alpha)

    def poly(self, pts, c, alpha=1.0, additive=False):
        """Scanline polygon fill. pts: list of (x, y)."""
        pts = [(int(x), int(y)) for x, y in pts]
        if len(pts) < 3:
            return
        ymin = max(0, min(y for _, y in pts))
        ymax = min(self.h - 1, max(y for _, y in pts))
        put = self.add if additive else self.blend
        n = len(pts)
        for y in range(ymin, ymax + 1):
            xs = []
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if y0 == y1:
                    continue
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                for x in range(int(math.ceil(xs[k])), int(xs[k + 1]) + 1):
                    put(x, y, c, alpha)

    def ellipse_outline(self, cx, cy, rx, ry, c, steps=72, amt=1.0):
        for k in range(steps + 1):
            a = 2 * math.pi * k / steps
            self.add(int(cx + rx * math.cos(a)), int(cy + ry * math.sin(a)),
                     c, amt)

    def paste(self, other, ox, oy):
        for y in range(other.h):
            src = y * other.w * 3
            dst = ((oy + y) * self.w + ox) * 3
            self.px[dst:dst + other.w * 3] = other.px[src:src + other.w * 3]


# ---------------------------------------------------------------- sky

def paint_sky(img, stops, blobs, rng, noise_amp=16.0, vig=0.16):
    """Airbrushed gradient sky + soft nebula blobs + value-noise grain.

    stops: [(pos 0..1, (r,g,b)), ...] top to bottom.
    blobs: [(cx, cy, rx, ry, (r,g,b), strength), ...] in pixels.
    Per-pixel work stays cheap: blob falloff is separable into a column
    term plus a row term, both precomputed per blob.
    """
    w, h = img.w, img.h
    px = img.px
    # Row gradient.
    rows = []
    for y in range(h):
        t = y / max(1, h - 1)
        for k in range(len(stops) - 1):
            p0, c0 = stops[k]
            p1, c1 = stops[k + 1]
            if p0 <= t <= p1:
                f = 0.0 if p1 == p0 else (t - p0) / (p1 - p0)
                rows.append((lerp(c0[0], c1[0], f),
                             lerp(c0[1], c1[1], f),
                             lerp(c0[2], c1[2], f)))
                break
        else:
            rows.append(stops[-1][1])
    # Value-noise grid (nearest lookup: cheap, low amplitude).
    gw, gh = 32, 64
    grid = [rng.random() for _ in range(gw * gh)]
    # Blob separable terms.
    blob_terms = []
    for (cx, cy, rx, ry, col, strength) in blobs:
        col_t = [((x - cx) / rx) ** 2 for x in range(w)]
        row_t = [((y - cy) / ry) ** 2 for y in range(h)]
        blob_terms.append((col_t, row_t, col, strength))
    col_vig = [((x / w - 0.5) * 2) ** 2 for x in range(w)]
    for y in range(h):
        gr, gg, gb = rows[y]
        row_vig = ((y / h - 0.5) * 2) ** 2
        ny = (y * gh) // h
        base = y * w * 3
        for x in range(w):
            nx = (x * gw) // w
            n = (grid[ny * gw + nx] - 0.5) * noise_amp
            r, g, b = gr + n, gg + n, gb + n
            for col_t, row_t, col, strength in blob_terms:
                d = col_t[x] + row_t[y]
                if d < 1.0:
                    f = (1.0 - d) * (1.0 - d) * strength
                    r += col[0] * f
                    g += col[1] * f
                    b += col[2] * f
            v = 1.0 - vig * (col_vig[x] + row_vig)
            i = base + x * 3
            px[i] = clamp255(r * v)
            px[i + 1] = clamp255(g * v)
            px[i + 2] = clamp255(b * v)


def paint_stars(img, rng, count, ymax=None, bright=0.10):
    """Stars: 1px cores, a few with a cross sparkle and a soft halo."""
    w, h = img.w, img.h
    ymax = h if ymax is None else ymax
    for _ in range(count):
        x = rng.randrange(w)
        y = rng.randrange(ymax)
        b = rng.random()
        warm = rng.random() < 0.25
        c = (255, 225, 190) if warm else ((200, 225, 255) if rng.random() < 0.5
                                          else (255, 255, 255))
        if b < bright:
            img.circle(x, y, 3, c, alpha=0.10, additive=True)
            img.line(x - 4, y, x + 4, y, c, amt=0.75, additive=True)
            img.line(x, y - 4, x, y + 4, c, amt=0.75, additive=True)
            img.set(x, y, (255, 255, 255))
        elif b < 0.45:
            img.add(x, y, c, 0.85)
            img.add(x + 1, y, c, 0.35)
        else:
            img.add(x, y, c, 0.5)


def ground_ridge(img, rng, ybase, jag, c, edge=None):
    """Dark silhouette ridge along the bottom of a still."""
    w, h = img.w, img.h
    pts = [(-4, h + 4), (-4, ybase + rng.randint(-jag, jag))]
    x = 0
    while x < w:
        pts.append((x, ybase + rng.randint(-jag, jag)))
        x += rng.randint(18, 42)
    pts.append((w + 4, ybase + rng.randint(-jag, jag)))
    pts.append((w + 4, h + 4))
    img.poly(pts, c)
    if edge is not None:
        for i in range(len(pts) - 1):
            img.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                     edge, amt=0.5, additive=True)


# ---------------------------------------------------------------- shapes

def chrome_poly(img, pts, light, mid, dark):
    """Faceted chrome shape: mid fill, light facet, bright rim."""
    img.poly(pts, mid)
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    img.poly([pts[0], pts[1], (cx, cy)], light, alpha=0.55)
    img.poly([pts[1], pts[2], (cx, cy)], dark, alpha=0.45)
    n = len(pts)
    for i in range(n):
        img.line(pts[i][0], pts[i][1], pts[(i + 1) % n][0],
                 pts[(i + 1) % n][1], (235, 245, 255), amt=0.9,
                 additive=True)


def crystal(img, cx, cy, wdt, hgt, tint, glow):
    """A standing crystal shard: two-tone diamond + glow at its base."""
    img.circle(cx, cy + hgt // 2, int(wdt * 0.9), glow, alpha=0.10,
               additive=True)
    pts = [(cx, cy - hgt // 2), (cx + wdt // 2, cy + hgt // 6),
           (cx, cy + hgt // 2), (cx - wdt // 2, cy + hgt // 6)]
    img.poly(pts, tint)
    img.poly([(cx, cy - hgt // 2), (cx + wdt // 2, cy + hgt // 6),
              (cx, cy + hgt // 2)], (235, 245, 255), alpha=0.35)
    img.poly([(cx, cy - hgt // 2), (cx - wdt // 2, cy + hgt // 6),
              (cx, cy + hgt // 2)], (10, 12, 30), alpha=0.35)
    for i in range(4):
        img.line(pts[i][0], pts[i][1], pts[(i + 1) % 4][0],
                 pts[(i + 1) % 4][1], (220, 240, 255), amt=0.85,
                 additive=True)


def sigil(img, cx, cy, r, c, spokes=12):
    """Glowing sigil: halo, two rings, radial ticks, inner star."""
    img.circle(cx, cy, int(r * 1.7), c, alpha=0.07, additive=True)
    img.circle(cx, cy, int(r * 1.25), c, alpha=0.10, additive=True)
    img.ring(cx, cy, r, 3, c, alpha=0.9)
    img.ring(cx, cy, int(r * 0.62), 2, c, alpha=0.8)
    for k in range(spokes):
        a = 2 * math.pi * k / spokes
        x0 = cx + int(r * 0.70 * math.cos(a))
        y0 = cy + int(r * 0.70 * math.sin(a))
        x1 = cx + int(r * 0.94 * math.cos(a))
        y1 = cy + int(r * 0.94 * math.sin(a))
        img.line(x0, y0, x1, y1, c, amt=0.8, additive=True)
    star = []
    for k in range(5):
        a = -math.pi / 2 + 2 * math.pi * k / 5
        star.append((cx + int(r * 0.55 * math.cos(a)),
                     cy + int(r * 0.55 * math.sin(a))))
    order = [0, 2, 4, 1, 3, 0]
    for k in range(5):
        img.line(star[order[k]][0], star[order[k]][1],
                 star[order[k + 1]][0], star[order[k + 1]][1],
                 c, amt=0.85, additive=True)
    img.circle(cx, cy, max(2, r // 10), (255, 255, 255), alpha=0.95,
               additive=True)


def planet(img, cx, cy, r, base, band, ring_c):
    """Ringed planet: banded disc + tilted ellipse ring."""
    img.circle(cx, cy, int(r * 1.25), base, alpha=0.12, additive=True)
    img.circle(cx, cy, r, base)
    for k, f in enumerate((-0.55, -0.18, 0.22, 0.58)):
        yy = int(cy + r * f)
        half = math.isqrt(max(0, r * r - int(r * f) ** 2))
        img.hspan(cx - half, cx + half, yy, band, alpha=0.35)
    img.ellipse_outline(cx, cy, int(r * 1.7), int(r * 0.42), ring_c,
                        amt=0.9)
    img.ellipse_outline(cx, cy, int(r * 1.55), int(r * 0.34),
                        (255, 255, 255), amt=0.5)


def aurora(img, rng, colour, x0, x1, top, bottom, waves=3, alpha=0.16):
    """Vertical aurora ribbons: wavy translucent bands."""
    for _ in range(waves):
        cx = rng.randint(x0, x1)
        wd = rng.randint(14, 30)
        ph = rng.random() * 6.28
        pts_l, pts_r = [], []
        for y in range(top, bottom + 1, 16):
            off = int(26 * math.sin(y / 90.0 + ph))
            pts_l.append((cx - wd // 2 + off, y))
            pts_r.append((cx + wd // 2 + off, y))
        img.poly(pts_l + pts_r[::-1], colour, alpha=alpha, additive=True)


# ---------------------------------------------------------------- traveller

def traveller(img, x, y, s, cloak, cloak_dark, rim, glow, staff=True,
              hand=None, tip=None, lean=0.0, boot=None):
    """The hooded traveller: cloak, hood, dark face with two glowing
    eyes, staff with a lit orb.  (x, y) = feet, s = height in pixels.
    Same silhouette in every still, so the judge recognises the
    character returning.  hand/tip override the grip point and the orb
    centre (absolute pixels) so the pose can change per still; lean
    shifts the upper body sideways (fraction of s); boot is the tip
    of one shoe poking out from under the hem."""
    s = float(s)
    top = lean * s
    # Ground shadow: a flat ellipse lying on the ground, not a ball.
    sh_rx = int(0.20 * s)
    sh_ry = max(2, int(0.035 * s))
    for dy in range(-sh_ry, sh_ry + 1):
        dx = int(sh_rx * math.sqrt(max(0.0, 1.0 - (dy / sh_ry) ** 2)))
        img.hspan(x - dx, x + dx, y + 2 + dy, (0, 0, 0), alpha=0.35)
    # Cloak with a wavy hem (top edge leans with the body).
    cloak_pts = [(x - 0.14 * s + top, y - 0.78 * s),
                 (x + 0.14 * s + top, y - 0.78 * s),
                 (x + 0.25 * s, y - 0.10 * s), (x + 0.30 * s, y),
                 (x + 0.10 * s, y - 0.02 * s), (x - 0.08 * s, y),
                 (x - 0.30 * s, y), (x - 0.25 * s, y - 0.10 * s)]
    img.poly(cloak_pts, cloak)
    # Fold lines.
    img.line(x - 0.06 * s, y - 0.72 * s, x - 0.12 * s, y - 0.05 * s,
             cloak_dark, amt=0.7)
    img.line(x + 0.05 * s, y - 0.72 * s, x + 0.13 * s, y - 0.05 * s,
             cloak_dark, amt=0.7)
    # Rim light on the lit side of the cloak.
    img.line(x + 0.14 * s + top, y - 0.78 * s, x + 0.25 * s, y - 0.10 * s,
             rim, amt=0.85, additive=True)
    img.line(x + 0.25 * s, y - 0.10 * s, x + 0.30 * s, y,
             rim, amt=0.7, additive=True)
    # One shoe stepping out from under the hem.
    if boot is not None:
        bx, by = boot
        img.poly([(x + 0.02 * s, y - 0.05 * s), (bx, by - 0.012 * s),
                  (bx + 0.02 * s, by), (x + 0.05 * s, y)],
                 (16, 10, 26))
        img.line(x + 0.02 * s, y - 0.05 * s, bx, by - 0.012 * s,
                 rim, amt=0.5, additive=True)
    # Hood.
    img.circle(x + top, y - 0.86 * s, int(0.155 * s), cloak)
    img.circle(x + 0.02 * s + top, y - 0.87 * s, int(0.10 * s), (6, 5, 14))
    # Hood rim.
    img.ellipse_outline(x + top, y - 0.86 * s, int(0.155 * s),
                        int(0.15 * s), rim, steps=40, amt=0.6)
    # Two glowing eyes in the dark face.
    ex = int(0.038 * s)
    ey = int(y - 0.875 * s)
    img.circle(x - ex + top, ey, 2, glow, alpha=0.95, additive=True)
    img.circle(x + ex + top, ey, 2, glow, alpha=0.95, additive=True)
    if staff:
        if hand is None:
            hx, hy = x + 0.22 * s, y - 0.52 * s
        else:
            hx, hy = hand
        if tip is None:
            tx, ty = x + 0.31 * s, y - 0.99 * s
        else:
            tx, ty = tip
        # Sleeve from the right shoulder to the gripping hand, so the
        # staff no longer floats free of the body.
        shx, shy = x + 0.09 * s + top, y - 0.70 * s
        dx, dy = hx - shx, hy - shy
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln * 0.045 * s, dx / ln * 0.045 * s
        img.poly([(shx + nx, shy + ny), (shx - nx, shy - ny),
                  (hx - nx, hy - ny), (hx + nx, hy + ny)], cloak)
        img.line(shx + nx, shy + ny, hx + nx, hy + ny,
                 rim, amt=0.5, additive=True)
        # Staff: starts just below the hand so it reads as held, and
        # ends in the lit orb.
        ux, uy = tx - hx, ty - hy
        ul = math.hypot(ux, uy) or 1.0
        img.line(hx - ux / ul * 0.06 * s, hy - uy / ul * 0.06 * s,
                 tx, ty, (52, 38, 26), amt=1.0)
        img.circle(tx, ty, int(0.13 * s), glow, alpha=0.12, additive=True)
        img.circle(tx, ty, int(0.055 * s), glow, alpha=0.9, additive=True)
        img.circle(tx, ty, max(2, int(0.025 * s)), (255, 255, 255),
                   alpha=0.95, additive=True)
        # A small bright point at the gripping hand.
        img.circle(hx, hy, max(2, int(0.022 * s)), glow, alpha=0.95,
                   additive=True)
        img.circle(hx, hy, 1, (255, 255, 255), alpha=0.9, additive=True)


def frame(img, c=(8, 8, 18)):
    """Thin dark frame inside the still so the 8 shots read separately."""
    for x in range(img.w):
        img.set(x, 0, c)
        img.set(x, 1, c)
        img.set(x, img.h - 1, c)
        img.set(x, img.h - 2, c)
    for y in range(img.h):
        img.set(0, y, c)
        img.set(1, y, c)
        img.set(img.w - 1, y, c)
        img.set(img.w - 2, y, c)


# ---------------------------------------------------------------- the 8 stills
# Times are 1/16, 3/16, ... 15/16 through a 60-second pilot, in order.

def still_1(rng):
    """t=1/16 -- Arrival. Big opening: traveller on a ridge under a
    ringed planet, a huge nebula, a faint sigil ring in the sky."""
    c = Img(SW, SH)
    paint_sky(c, [(0.0, (16, 8, 38)), (0.55, (66, 26, 96)),
                  (1.0, (150, 52, 100))],
              [(70, 130, 130, 90, (190, 60, 140), 0.55),
               (200, 90, 110, 80, (40, 160, 190), 0.45),
               (128, 330, 150, 110, (220, 90, 120), 0.35)], rng)
    paint_stars(c, rng, 210)
    sigil(c, 60, 120, 46, (120, 220, 255), spokes=8)
    planet(c, 180, 118, 42, (196, 150, 210), (120, 90, 140),
           (240, 220, 255))
    ground_ridge(c, rng, 430, 14, (10, 6, 22), edge=(150, 90, 140))
    traveller(c, 128, 452, 205, (24, 16, 48), (12, 8, 26),
              (255, 170, 220), (140, 230, 255))
    frame(c)
    return c


def still_2(rng):
    """t=3/16 -- Crystal path. The traveller walks between neon
    crystals; chrome tetrahedra float overhead."""
    c = Img(SW, SH)
    paint_sky(c, [(0.0, (4, 26, 44)), (0.6, (10, 74, 96)),
                  (1.0, (16, 120, 120))],
              [(60, 150, 120, 90, (0, 190, 190), 0.5),
               (210, 300, 130, 100, (60, 120, 220), 0.4),
               (128, 80, 100, 70, (150, 60, 190), 0.3)], rng)
    paint_stars(c, rng, 260)
    chrome_poly(c, [(150, 96), (178, 128), (138, 138)], (230, 245, 255),
                (140, 160, 190), (40, 52, 80))
    chrome_poly(c, [(52, 150), (78, 176), (40, 186)], (230, 245, 255),
                (140, 160, 190), (40, 52, 80))
    chrome_poly(c, [(205, 190), (226, 214), (196, 220)], (230, 245, 255),
                (140, 160, 190), (40, 52, 80))
    crystal(c, 34, 420, 30, 110, (0, 200, 210), (0, 220, 220))
    crystal(c, 222, 428, 26, 92, (90, 190, 255), (60, 160, 255))
    crystal(c, 196, 452, 20, 66, (190, 90, 220), (180, 80, 220))
    ground_ridge(c, rng, 448, 12, (6, 14, 24), edge=(0, 200, 200))
    traveller(c, 118, 462, 150, (16, 26, 52), (8, 14, 30),
              (120, 240, 255), (120, 240, 255))
    frame(c)
    return c


def still_3(rng):
    """t=5/16 -- The sigil ignites. Close on the traveller raising the
    staff; a big gold sigil burns in front of them."""
    c = Img(SW, SH)
    paint_sky(c, [(0.0, (20, 8, 44)), (0.6, (72, 22, 92)),
                  (1.0, (140, 60, 60))],
              [(128, 120, 140, 100, (220, 120, 60), 0.5),
               (40, 320, 110, 90, (150, 50, 160), 0.4),
               (220, 380, 120, 90, (230, 90, 90), 0.3)], rng)
    paint_stars(c, rng, 150)
    sigil(c, 168, 250, 74, (255, 200, 90), spokes=16)
    for _ in range(26):
        a = rng.random() * 6.28
        rr = rng.randint(20, 95)
        x = int(168 + rr * math.cos(a))
        y = int(250 + rr * math.sin(a) * 0.8)
        c.add(x, y, (255, 210, 110), 0.8)
    ground_ridge(c, rng, 452, 10, (12, 6, 20), edge=(255, 190, 100))
    # Staff raised: the orb ends just under the gold sigil's centre,
    # so orb and sigil core read as one light instead of two dots.
    traveller(c, 92, 470, 245, (26, 16, 50), (12, 8, 26),
              (255, 205, 130), (255, 210, 120),
              hand=(150, 296), tip=(170, 258))
    frame(c)
    return c


def still_4(rng):
    """t=7/16 -- The portal. Concentric rings open in the sky; the
    traveller steps toward the light, chrome shards orbiting."""
    c = Img(SW, SH)
    paint_sky(c, [(0.0, (24, 6, 52)), (0.55, (96, 24, 110)),
                  (1.0, (190, 70, 90))],
              [(128, 200, 130, 100, (255, 110, 160), 0.55),
               (60, 90, 100, 70, (90, 120, 255), 0.4),
               (210, 380, 130, 90, (255, 170, 80), 0.35)], rng)
    paint_stars(c, rng, 190)
    px, py = 128, 210
    c.circle(px, py, 118, (255, 120, 170), alpha=0.10, additive=True)
    c.ring(px, py, 96, 4, (255, 150, 200), alpha=0.9)
    c.ring(px, py, 72, 3, (255, 210, 130), alpha=0.85)
    c.ring(px, py, 48, 3, (160, 230, 255), alpha=0.85)
    for k in range(12):
        a = 2 * math.pi * k / 12
        c.line(px + int(50 * math.cos(a)), py + int(50 * math.sin(a)),
               px + int(94 * math.cos(a)), py + int(94 * math.sin(a)),
               (255, 190, 220), amt=0.7, additive=True)
    c.circle(px, py, 26, (255, 240, 220), alpha=0.9, additive=True)
    c.circle(px, py, 12, (255, 255, 255), alpha=0.95, additive=True)
    chrome_poly(c, [(52, 120), (72, 142), (44, 148)], (230, 245, 255),
                (150, 150, 190), (50, 48, 80))
    chrome_poly(c, [(208, 300), (228, 322), (200, 328)], (230, 245, 255),
                (150, 150, 190), (50, 48, 80))
    ground_ridge(c, rng, 448, 12, (12, 6, 24), edge=(255, 140, 180))
    # Leaning toward the portal, one shoe stepping out under the hem.
    traveller(c, 82, 462, 112, (24, 14, 48), (12, 8, 26),
              (255, 170, 210), (255, 210, 140), lean=0.08,
              boot=(106, 462))
    # A streak of light from the traveller's feet up to the portal.
    c.poly([(86, 458), (98, 452), (122, 314), (112, 318)],
           (255, 170, 200), alpha=0.14, additive=True)
    c.line(92, 452, 118, 314, (255, 220, 230), amt=0.6, additive=True)
    c.line(96, 456, 122, 318, (255, 180, 210), amt=0.4, additive=True)
    frame(c)
    return c


def still_5(rng):
    """t=9/16 -- Star corridor. Through the portal: a floating chrome
    temple, a bridge of light, the traveller crossing."""
    c = Img(SW, SH)
    paint_sky(c, [(0.0, (4, 10, 48)), (0.6, (12, 40, 110)),
                  (1.0, (30, 90, 140))],
              [(80, 140, 120, 90, (60, 120, 255), 0.5),
               (200, 320, 130, 100, (0, 180, 220), 0.4),
               (128, 60, 100, 70, (140, 80, 220), 0.3)], rng)
    paint_stars(c, rng, 320)
    # Floating chrome temple: dome first so the roof overlaps it.
    c.circle(128, 122, 16, (200, 230, 255), alpha=0.9, additive=True)
    c.circle(128, 122, 8, (255, 255, 255), alpha=0.95, additive=True)
    chrome_poly(c, [(88, 150), (168, 150), (156, 196), (100, 196)],
                (225, 240, 255), (140, 165, 200), (45, 55, 85))
    chrome_poly(c, [(104, 118), (152, 118), (144, 150), (112, 150)],
                (225, 240, 255), (150, 170, 205), (50, 60, 90))
    for wx in (104, 128, 152):
        c.circle(wx, 172, 3, (255, 220, 140), alpha=0.95, additive=True)
    # Soft glow under the temple.
    c.circle(128, 205, 40, (140, 210, 255), alpha=0.10, additive=True)
    sigil(c, 208, 90, 30, (120, 220, 255), spokes=8)
    ground_ridge(c, rng, 448, 12, (6, 10, 28), edge=(120, 200, 255))
    # Path of light: wide in the near foreground, narrowing up to the
    # silver temple, so the traveller walks through the portal.
    c.poly([(112, 202), (144, 202), (170, 472), (86, 472)],
           (140, 220, 255), alpha=0.12, additive=True)
    c.line(112, 202, 86, 472, (200, 235, 255), amt=0.5, additive=True)
    c.line(144, 202, 170, 472, (200, 235, 255), amt=0.5, additive=True)
    c.line(128, 205, 128, 470, (220, 245, 255), amt=0.55,
           additive=True)
    # The near rim of the portal ring, repeated across the foreground.
    for rr, amt in ((130, 0.8), (140, 0.45)):
        pts = []
        for k in range(19):
            a = math.radians(235 + 70 * k / 18)
            pts.append((128 + rr * math.cos(a), 560 + rr * math.sin(a)))
        for i in range(len(pts) - 1):
            c.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                   (255, 150, 200), amt=amt, additive=True)
    traveller(c, 128, 458, 122, (18, 20, 54), (10, 12, 30),
              (150, 225, 255), (140, 230, 255), boot=(140, 458))
    frame(c)
    return c


def still_6(rng):
    """t=11/16 -- The monolith. A giant crystal slab carved with
    sigils; the traveller stands small before it."""
    c = Img(SW, SH)
    paint_sky(c, [(0.0, (30, 8, 52)), (0.55, (100, 30, 100)),
                  (1.0, (190, 80, 110))],
              [(70, 130, 120, 90, (230, 90, 150), 0.5),
               (200, 300, 130, 100, (255, 170, 90), 0.4),
               (128, 70, 100, 70, (120, 90, 230), 0.3)], rng)
    paint_stars(c, rng, 200)
    # The monolith.
    mono = [(108, 110), (148, 110), (160, 400), (96, 400)]
    c.poly(mono, (96, 60, 140))
    c.poly([(108, 110), (128, 110), (128, 400), (96, 400)],
           (150, 110, 190), alpha=0.6)
    c.poly([(128, 110), (148, 110), (160, 400), (128, 400)],
           (40, 24, 66), alpha=0.6)
    for i in range(4):
        c.line(mono[i][0], mono[i][1], mono[(i + 1) % 4][0],
               mono[(i + 1) % 4][1], (240, 200, 255), amt=0.9,
               additive=True)
    sigil(c, 128, 210, 34, (255, 210, 140), spokes=10)
    sigil(c, 128, 310, 22, (170, 230, 255), spokes=8)
    c.circle(128, 400, 46, (255, 190, 120), alpha=0.10, additive=True)
    crystal(c, 52, 440, 24, 80, (230, 120, 190), (230, 100, 180))
    crystal(c, 206, 446, 20, 64, (255, 190, 110), (255, 170, 90))
    ground_ridge(c, rng, 452, 10, (14, 7, 26), edge=(240, 170, 200))
    traveller(c, 78, 466, 128, (26, 16, 52), (12, 8, 28),
              (255, 190, 220), (255, 210, 140))
    # A short bright arc joining the lower sigil to the staff orb.
    arc = []
    for k in range(9):
        t = k / 8
        bx = (1 - t) ** 2 * 128 + 2 * (1 - t) * t * 130 + t * t * 118
        by = (1 - t) ** 2 * 330 + 2 * (1 - t) * t * 344 + t * t * 339
        arc.append((bx, by))
    for i in range(len(arc) - 1):
        c.line(arc[i][0], arc[i][1], arc[i + 1][0], arc[i + 1][1],
               (255, 220, 140), amt=0.9, additive=True)
    c.circle(124, 338, 6, (255, 220, 140), alpha=0.15, additive=True)
    frame(c)
    return c


def still_7(rng):
    """t=13/16 -- The sky erupts. Aurora ribbons, spiral sigils, the
    traveller lifts the orb and the sky answers. The climax."""
    c = Img(SW, SH)
    paint_sky(c, [(0.0, (8, 20, 52)), (0.5, (30, 70, 120)),
                  (1.0, (120, 60, 130))],
              [(70, 150, 130, 90, (60, 220, 160), 0.5),
               (200, 120, 120, 80, (150, 90, 240), 0.45),
               (128, 350, 150, 100, (255, 110, 170), 0.35)], rng)
    paint_stars(c, rng, 240)
    aurora(c, rng, (80, 255, 170), 10, 246, 30, 380, waves=3)
    aurora(c, rng, (170, 120, 255), 10, 246, 60, 420, waves=2)
    sigil(c, 196, 130, 40, (140, 255, 190), spokes=12)
    sigil(c, 58, 220, 28, (200, 160, 255), spokes=8)
    ground_ridge(c, rng, 448, 12, (8, 10, 26), edge=(110, 255, 180))
    # Staff raised high above the hood; the orb is the burst centre.
    traveller(c, 128, 460, 168, (22, 18, 52), (12, 10, 28),
              (150, 255, 200), (180, 255, 200),
              hand=(172, 330), tip=(188, 252))
    ox, oy = 188, 252
    # A strong streak of light leaves the orb and curves up toward
    # the middle of the top edge (it lands as the star in still 8).
    streak = []
    for k in range(25):
        t = k / 24
        bx = (1 - t) ** 2 * 188 + 2 * (1 - t) * t * 212 + t * t * 128
        by = (1 - t) ** 2 * 252 + 2 * (1 - t) * t * 110 + t * t * 36
        streak.append((bx, by))
    for i in range(len(streak) - 1):
        c.line(streak[i][0], streak[i][1], streak[i + 1][0],
               streak[i + 1][1], (200, 255, 220), amt=0.9,
               additive=True)
    for (gx, gy) in (streak[6], streak[12], streak[18]):
        c.circle(gx, gy, 8, (190, 255, 210), alpha=0.12, additive=True)
    # Burst of light above the raised orb.
    c.circle(ox, oy, 60, (190, 255, 210), alpha=0.12, additive=True)
    c.circle(ox, oy, 30, (220, 255, 230), alpha=0.18, additive=True)
    for k in range(10):
        a = 2 * math.pi * k / 10 + 0.3
        ex = ox + int(52 * math.cos(a))
        ey = oy + int(52 * math.sin(a))
        # Keep rays off the face: skip any ray ending near the hood.
        if math.hypot(ex - 128, ey - 315) < 42:
            continue
        c.line(ox + int(14 * math.cos(a)), oy + int(14 * math.sin(a)),
               ex, ey, (200, 255, 220), amt=0.7, additive=True)
    frame(c)
    return c


def still_8(rng):
    """t=15/16 -- Star magic. Wide dawn shot: the traveller small on
    the ridge under one huge bright star, cloak billowing -- the same
    silhouette as the opening, bookending the pilot."""
    c = Img(SW, SH)
    paint_sky(c, [(0.0, (24, 14, 64)), (0.5, (110, 50, 120)),
                  (1.0, (250, 150, 120))],
              [(128, 110, 140, 90, (255, 200, 140), 0.55),
               (60, 260, 120, 90, (255, 130, 160), 0.4),
               (210, 300, 120, 90, (140, 120, 230), 0.35)], rng)
    paint_stars(c, rng, 170)
    # The one huge bright star.
    sx, sy = 128, 118
    c.circle(sx, sy, 46, (255, 230, 170), alpha=0.12, additive=True)
    c.circle(sx, sy, 22, (255, 240, 200), alpha=0.25, additive=True)
    c.line(sx - 34, sy, sx + 34, sy, (255, 245, 215), amt=0.9,
           additive=True)
    c.line(sx, sy - 34, sx, sy + 34, (255, 245, 215), amt=0.9,
           additive=True)
    c.circle(sx, sy, 7, (255, 255, 255), alpha=0.95, additive=True)
    sigil(c, 52, 300, 26, (255, 200, 150), spokes=8)
    crystal(c, 216, 430, 22, 70, (255, 170, 140), (255, 160, 120))
    ground_ridge(c, rng, 446, 14, (16, 10, 30), edge=(255, 190, 150))
    # Staff lowered: the spell is done. The streak from the orb
    # curves up and ends in the great star.
    traveller(c, 118, 462, 122, (28, 18, 54), (14, 10, 30),
              (255, 205, 160), (255, 230, 170),
              hand=(140, 412), tip=(148, 370))
    streak = []
    for k in range(29):
        t = k / 28
        bx = (1 - t) ** 2 * 148 + 2 * (1 - t) * t * 205 + t * t * 128
        by = (1 - t) ** 2 * 370 + 2 * (1 - t) * t * 250 + t * t * 118
        streak.append((bx, by))
    for i in range(len(streak) - 1):
        c.line(streak[i][0], streak[i][1], streak[i + 1][0],
               streak[i + 1][1], (255, 240, 200), amt=0.85,
               additive=True)
    for (gx, gy) in (streak[7], streak[14], streak[21]):
        c.circle(gx, gy, 7, (255, 230, 170), alpha=0.12, additive=True)
    frame(c)
    return c


STILLS = [still_1, still_2, still_3, still_4,
          still_5, still_6, still_7, still_8]


# ---------------------------------------------------------------- main

def build_sheet():
    """Render the 8 stills and lay them out 4 across, 2 down, in time
    order: top row left->right, then bottom row left->right."""
    sheet = Img(W, H)
    for i, fn in enumerate(STILLS):
        rng = random.Random(SEED + i)
        still = fn(rng)
        sheet.paste(still, (i % COLS) * SW, (i // COLS) * SH)
    return sheet


def main():
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        sheet = build_sheet()
        out_path = out_dir / "entry.png"
        write_png(out_path, W, H, sheet.px)
        try:
            os.chmod(out_path, 0o644)
        except OSError:
            pass  # fs that allows writing but blocks chmod: file is fine
        data = out_path.read_bytes()
        if len(data) > 1048576:
            print(f"error: entry.png is {len(data)} bytes, over the "
                  "1 MiB gate", file=sys.stderr)
            return 1
        if len(data) < 8 or data[:8] != b"\x89PNG\r\n\x1a\n":
            print("error: entry.png is not a whole PNG", file=sys.stderr)
            return 1
        w, h = struct.unpack(">II", data[16:24])
        if (w, h) != (W, H):
            print(f"error: entry.png is {w}x{h}, expected {W}x{H}",
                  file=sys.stderr)
            return 1
    except OSError as exc:
        print(f"error: cannot write output: {exc}", file=sys.stderr)
        return 1
    print(f"wrote {out_path} ({len(data)} bytes, {W}x{H})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
