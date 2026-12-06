#!/usr/bin/env python3
"""One Egg, One Legendary Breakfast.

Renders a 1024x1024 PNG of a plated one-egg breakfast to /output/entry.png.
Pure Python stdlib only (no PIL in the grader): a small software rasteriser
draws the scene pixel by pixel -- wooden table, ceramic plate, one glossy
sunny-side-up egg stretched by sourdough, smoked bacon, avocado, roasted
tomatoes and herbs, with steam and warm morning light.

The dish: one egg, made legendary by plain kitchen staples.
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
OUT = "/output/entry.png"

rng = random.Random(20261206)

# ---------------------------------------------------------------- framebuffer
fb = bytearray(W * H * 3)


def idx(x, y):
    return (y * W + x) * 3


def put(x, y, r, g, b):
    if 0 <= x < W and 0 <= y < H:
        i = idx(x, y)
        fb[i] = r
        fb[i + 1] = g
        fb[i + 2] = b


def blend(x, y, r, g, b, a):
    """Alpha-blend a colour over the pixel (a in 0..1)."""
    if 0 <= x < W and 0 <= y < H and a > 0:
        i = idx(x, y)
        if a >= 1:
            fb[i] = r
            fb[i + 1] = g
            fb[i + 2] = b
        else:
            fb[i] = int(fb[i] + (r - fb[i]) * a)
            fb[i + 1] = int(fb[i + 1] + (g - fb[i + 1]) * a)
            fb[i + 2] = int(fb[i + 2] + (b - fb[i + 2]) * a)


def clamp(v, lo=0, hi=255):
    return lo if v < lo else hi if v > hi else int(v)


def lerp(a, b, t):
    return a + (b - a) * t


# ---------------------------------------------------------------- primitives
def disc(cx, cy, r, c0, c1=None, squash=1.0):
    """Filled disc with a radial gradient (bright centre -> edge colour)."""
    if c1 is None:
        c1 = c0
    r2 = r * r
    x0 = max(0, int(cx - r))
    x1 = min(W - 1, int(cx + r))
    y0 = max(0, int(cy - r * squash))
    y1 = min(H - 1, int(cy + r * squash))
    for y in range(y0, y1 + 1):
        dy = (y - cy) / squash
        dx = math.sqrt(max(0.0, r2 - dy * dy))
        xa = max(x0, int(cx - dx))
        xb = min(x1, int(cx + dx))
        for x in range(xa, xb + 1):
            d = math.sqrt(((x - cx) ** 2) + dy * dy) / r
            t = min(1.0, d)
            put(x, y, clamp(lerp(c0[0], c1[0], t)),
                clamp(lerp(c0[1], c1[1], t)),
                clamp(lerp(c0[2], c1[2], t)))


def soft_disc(cx, cy, r, color, peak=0.55, squash=1.0):
    """Soft translucent disc, alpha fading to zero at the edge."""
    x0 = max(0, int(cx - r))
    x1 = min(W - 1, int(cx + r))
    y0 = max(0, int(cy - r * squash))
    y1 = min(H - 1, int(cy + r * squash))
    for y in range(y0, y1 + 1):
        dy = (y - cy) / squash
        dx = math.sqrt(max(0.0, r * r - dy * dy))
        xa = max(x0, int(cx - dx))
        xb = min(x1, int(cx + dx))
        for x in range(xa, xb + 1):
            d = math.sqrt((x - cx) ** 2 + dy * dy) / r
            a = peak * max(0.0, 1.0 - d * d)
            blend(x, y, color[0], color[1], color[2], a)


def blob(cx, cy, rx, ry, wobble, color, shade=None):
    """Irregular organic blob: radius modulated by a few sine harmonics."""
    x0 = max(0, int(cx - rx - wobble))
    x1 = min(W - 1, int(cx + rx + wobble))
    y0 = max(0, int(cy - ry - wobble))
    y1 = min(H - 1, int(cy + ry + wobble))
    ph1, ph2, ph3 = 0.7, 2.1, 4.4
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            dx = (x - cx) / rx
            dy = (y - cy) / ry
            ang = math.atan2(dy, dx)
            rr = 1.0 + 0.10 * math.sin(3 * ang + ph1) \
                + 0.07 * math.sin(5 * ang + ph2) \
                + 0.05 * math.sin(8 * ang + ph3)
            if dx * dx + dy * dy <= rr * rr:
                if shade is not None:
                    # gentle top-left light: brighten upper-left, dim lower-right
                    t = (dx + dy) * 0.5
                    put(x, y,
                        clamp(color[0] + shade * t),
                        clamp(color[1] + shade * t),
                        clamp(color[2] + shade * t))
                else:
                    put(x, y, color[0], color[1], color[2])


def poly(points, color):
    """Scanline fill of a simple polygon."""
    ys = [p[1] for p in points]
    y0 = max(0, int(min(ys)))
    y1 = min(H - 1, int(max(ys)))
    n = len(points)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, y1p = points[i]
            x2, y2p = points[(i + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                xs.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            xa = max(0, int(xs[k]))
            xb = min(W - 1, int(xs[k + 1]))
            for x in range(xa, xb + 1):
                put(x, y, color[0], color[1], color[2])


def speckle(x0, y0, x1, y1, n, color, alpha=0.5):
    for _ in range(n):
        x = rng.randint(x0, x1)
        y = rng.randint(y0, y1)
        blend(x, y, color[0], color[1], color[2], alpha * rng.random())


# ---------------------------------------------------------------- 5x7 font
# Only the glyphs the caption needs. Each glyph: 7 rows of 5 bits.
FONT = {
    'A': [0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11],
    'B': [0x1E, 0x11, 0x1E, 0x11, 0x11, 0x11, 0x1E],
    'C': [0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E],
    'D': [0x1E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1E],
    'E': [0x1F, 0x10, 0x1E, 0x10, 0x10, 0x10, 0x1F],
    'F': [0x1F, 0x10, 0x1E, 0x10, 0x10, 0x10, 0x10],
    'G': [0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0F],
    'H': [0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11],
    'I': [0x0E, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E],
    'K': [0x11, 0x12, 0x1C, 0x18, 0x1C, 0x12, 0x11],
    'L': [0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F],
    'M': [0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11],
    'N': [0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11],
    'O': [0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E],
    'R': [0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11],
    'S': [0x0F, 0x10, 0x0E, 0x01, 0x01, 0x11, 0x0E],
    'T': [0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04],
    'U': [0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E],
    'V': [0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04],
    'Y': [0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04],
    ' ': [0, 0, 0, 0, 0, 0, 0],
    '.': [0, 0, 0, 0, 0, 0x0C, 0x0C],
    ',': [0, 0, 0, 0, 0x0C, 0x04, 0x08],
    '-': [0, 0, 0, 0x1F, 0, 0, 0],
}


def draw_text(text, x, y, scale, color):
    cx = x
    for ch in text:
        g = FONT.get(ch.upper(), FONT[' '])
        for row in range(7):
            bits = g[row]
            for col in range(5):
                if bits & (1 << (4 - col)):
                    for dy in range(scale):
                        for dx in range(scale):
                            put(cx + col * scale + dx,
                                y + row * scale + dy,
                                color[0], color[1], color[2])
        cx += 6 * scale


def text_width(text, scale):
    return len(text) * 6 * scale - scale


# ---------------------------------------------------------------- scene
def wooden_table():
    # warm wood: vertical gradient + plank seams + grain streaks
    for y in range(H):
        t = y / H
        r = int(lerp(150, 104, t))
        g = int(lerp(100, 66, t))
        b = int(lerp(58, 36, t))
        for x in range(W):
            put(x, y, r, g, b)
    # plank seams (horizontal boards)
    for py in (170, 342, 514, 686, 858):
        for x in range(W):
            blend(x, py, 60, 34, 16, 0.55)
            blend(x, py + 1, 190, 140, 90, 0.25)
    # grain streaks
    for _ in range(260):
        gx = rng.randint(0, W - 1)
        gy = rng.randint(0, H - 1)
        ln = rng.randint(30, 160)
        dark = rng.random() < 0.6
        for i in range(ln):
            x = gx + i
            y = gy + int(4 * math.sin(i / 22.0))
            if dark:
                blend(x, y, 70, 42, 20, 0.16)
            else:
                blend(x, y, 200, 150, 100, 0.10)
    # warm light from top-left
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            d = math.sqrt(x * x + y * y) / 1450.0
            a = max(0.0, 0.16 * (1.0 - d))
            blend(x, y, 255, 220, 160, a)
            blend(x + 1, y, 255, 220, 160, a)
            blend(x, y + 1, 255, 220, 160, a)
            blend(x + 1, y + 1, 255, 220, 160, a)


def plate(cx, cy, r):
    # drop shadow
    soft_disc(cx + 14, cy + 22, r + 6, (30, 16, 8), peak=0.5, squash=0.96)
    # ceramic body: bright centre, warmer rim
    disc(cx, cy, r, (252, 247, 236), (228, 216, 196), squash=0.96)
    # rim ring
    for ang in range(0, 360):
        a = math.radians(ang)
        x = cx + int((r - 26) * math.cos(a))
        y = cy + int((r - 26) * 0.96 * math.sin(a))
        blend(x, y, 190, 175, 150, 0.5)
        blend(x, y + 1, 190, 175, 150, 0.35)
    # inner well shading (plate dips in the middle)
    soft_disc(cx, cy, r - 60, (200, 185, 160), peak=0.22, squash=0.96)
    # rim highlight top-left
    for ang in range(150, 260):
        a = math.radians(ang)
        x = cx + int((r - 8) * math.cos(a))
        y = cy + int((r - 8) * 0.96 * math.sin(a))
        blend(x, y, 255, 255, 250, 0.5)


def toast(cx, cy, w, h, rot):
    """Golden sourdough triangle, crust outside, soft crumb inside."""
    ca, sa = math.cos(rot), math.sin(rot)
    def rotp(px_, py_):
        return (cx + px_ * ca - py_ * sa, cy + px_ * sa + py_ * ca)
    outer = [rotp(-w / 2, -h / 2), rotp(w / 2, -h / 2), rotp(0, h / 2)]
    poly(outer, (146, 92, 34))
    inner = [rotp(-w / 2 + 12, -h / 2 + 12), rotp(w / 2 - 12, -h / 2 + 12),
             rotp(0, h / 2 - 14)]
    poly(inner, (222, 178, 105))
    # crumb speckle
    for _ in range(90):
        t = rng.random()
        u = rng.random()
        px_ = -w / 2 + 14 + u * (w - 28) * (1 - t * 0.5)
        py_ = -h / 2 + 14 + t * (h - 28)
        x, y = rotp(px_, py_)
        blend(int(x), int(y), 170, 120, 60, 0.35)
    # butter gloss
    soft_disc(int(cx - w * 0.08), int(cy - h * 0.05), 26, (255, 230, 140),
              peak=0.5)


def bacon(cx, cy, length, rot):
    """One wavy smoked-bacon strip."""
    ca, sa = math.cos(rot), math.sin(rot)
    top, bot = [], []
    for i in range(33):
        t = i / 32
        lx = -length / 2 + t * length
        wave = 9 * math.sin(t * math.pi * 2.4)
        top.append((cx + lx * ca - (wave - 13) * sa,
                    cy + lx * sa + (wave - 13) * ca))
        bot.append((cx + lx * ca - (wave + 13) * sa,
                    cy + lx * sa + (wave + 13) * ca))
    poly(top + bot[::-1], (168, 62, 36))
    # fat streak: one continuous wavy band down the middle of the strip
    mid_top, mid_bot = [], []
    for i in range(33):
        t = i / 32
        lx = -length / 2 + t * length
        wave = 9 * math.sin(t * math.pi * 2.4)
        mid_top.append((cx + lx * ca - (wave - 3.5) * sa,
                        cy + lx * sa + (wave - 3.5) * ca))
        mid_bot.append((cx + lx * ca - (wave + 3.5) * sa,
                        cy + lx * sa + (wave + 3.5) * ca))
    poly(mid_top + mid_bot[::-1], (232, 158, 116))
    # a second, thinner fat line near the top edge
    edge_top, edge_bot = [], []
    for i in range(33):
        t = i / 32
        lx = -length / 2 + t * length
        wave = 9 * math.sin(t * math.pi * 2.4)
        edge_top.append((cx + lx * ca - (wave - 10) * sa,
                         cy + lx * sa + (wave - 10) * ca))
        edge_bot.append((cx + lx * ca - (wave - 7.5) * sa,
                         cy + lx * sa + (wave - 7.5) * ca))
    poly(edge_top + edge_bot[::-1], (214, 138, 98))
    # charred edges
    for i in range(0, 33, 2):
        x, y = top[i]
        blend(int(x), int(y), 90, 30, 16, 0.5)


def avocado(cx, cy, rot):
    """Fan of avocado slices."""
    for k in range(5):
        off = (k - 2) * 26
        ex = cx + off * math.cos(rot) - 8 * math.sin(rot)
        ey = cy + off * math.sin(rot) + 8 * math.cos(rot)
        disc(ex, ey, 30, (168, 198, 108), (110, 150, 62), squash=1.35)
        disc(ex - 4, ey - 5, 20, (190, 214, 130), (150, 185, 95), squash=1.3)


def tomato(cx, cy, r):
    disc(cx, cy, r, (214, 74, 52), (150, 34, 22))
    disc(cx - r * 0.28, cy - r * 0.3, r * 0.45, (240, 120, 95), (214, 74, 52))
    disc(cx - r * 0.32, cy - r * 0.34, r * 0.16, (255, 220, 200),
         (255, 220, 200))
    # star cut
    for ang in range(0, 360, 72):
        a = math.radians(ang)
        x2 = cx + int(r * 0.22 * math.cos(a))
        y2 = cy + int(r * 0.22 * math.sin(a))
        blend(x2, y2, 120, 60, 30, 0.7)


def egg(cx, cy):
    # soft shadow under the white
    soft_disc(cx + 6, cy + 10, 185, (120, 90, 50), peak=0.28, squash=0.92)
    # the white: one irregular glossy blob
    blob(cx, cy, 175, 160, 14, (253, 250, 242), shade=-26)
    # thinner, crisper inner white
    blob(cx - 6, cy - 4, 140, 126, 10, (255, 253, 247), shade=-14)
    # the yolk: a proud orange dome
    disc(cx + 8, cy - 2, 78, (250, 176, 60), (226, 128, 12), squash=0.94)
    disc(cx - 2, cy - 12, 56, (255, 198, 90), (244, 160, 40), squash=0.92)
    # specular gloss on the yolk
    disc(cx - 22, cy - 30, 18, (255, 236, 180), (255, 214, 130), squash=0.8)
    disc(cx - 26, cy - 34, 7, (255, 255, 244), (255, 255, 244))
    # yolk rim light
    for ang in range(200, 340):
        a = math.radians(ang)
        x = cx + 8 + int(74 * math.cos(a))
        y = cy - 2 + int(74 * 0.94 * math.sin(a))
        blend(x, y, 255, 210, 120, 0.45)


def herbs(cx, cy, spread=210, n=46):
    for _ in range(n):
        x = cx + rng.randint(-spread, spread)
        y = cy + rng.randint(-spread, spread)
        if (x - cx) ** 2 + (y - cy) ** 2 > spread * spread:
            continue
        ln = rng.randint(6, 12)
        ang = rng.random() * math.pi
        for i in range(ln):
            blend(int(x + i * math.cos(ang)), int(y + i * math.sin(ang)),
                  52, 116, 44, 0.9)


def steam(cx, cy, top):
    """Three rising wisps of steam above the hot egg."""
    for sx, phase in ((-70, 0.0), (0, 1.3), (70, 2.6)):
        for step in range(46):
            t = step / 45
            y = cy - t * (cy - top)
            x = cx + sx + 16 * math.sin(t * 5.0 + phase) * (0.4 + t)
            a = 0.30 * (1 - t) * (0.5 + 0.5 * math.sin(t * 9 + phase))
            soft_disc(x, y, 9 + 7 * t, (255, 255, 255), peak=max(0.0, a),
                      squash=1.0)


def caption_band():
    # dark linen band across the bottom, like a menu card
    for y in range(928, H):
        t = (y - 928) / 96
        for x in range(W):
            r = int(lerp(52, 34, t))
            g = int(lerp(38, 24, t))
            b = int(lerp(26, 16, t))
            put(x, y, r, g, b)
    for x in range(W):
        blend(x, 928, 220, 180, 120, 0.8)
        blend(x, 929, 220, 180, 120, 0.4)
    line1 = "THE ONE-EGG LEGEND"
    line2 = "ONE EGG, SOURDOUGH, BACON, AVOCADO, TOMATO"
    c1 = (246, 226, 188)
    c2 = (200, 170, 120)
    draw_text(line1, (W - text_width(line1, 5)) // 2, 942, 5, c1)
    draw_text(line2, (W - text_width(line2, 2)) // 2, 986, 2, c2)


def vignette():
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            d = math.sqrt((x - W / 2) ** 2 + (y - H / 2) ** 2) / 724.0
            a = max(0.0, (d - 0.82)) * 0.5
            if a > 0:
                blend(x, y, 20, 10, 4, a)
                blend(x + 1, y, 20, 10, 4, a)
                blend(x, y + 1, 20, 10, 4, a)
                blend(x + 1, y + 1, 20, 10, 4, a)


def render():
    wooden_table()
    plate(512, 470, 335)
    # sourdough soldiers behind the egg
    toast(330, 330, 150, 190, -0.5)
    toast(700, 320, 150, 190, 0.45)
    # smoked bacon, crossed at the plate's lower edge
    bacon(360, 660, 250, 0.35)
    bacon(660, 665, 250, -0.3)
    # avocado fan, peeking out at the plate's right edge
    avocado(742, 500, 0.5)
    # roasted tomatoes, left of the plate
    tomato(330, 520, 46)
    tomato(345, 610, 38)
    # the star of the plate: one egg, sunny-side up
    egg(512, 470)
    # fresh herbs over everything
    herbs(512, 470, spread=230, n=60)
    # steam rising off the hot egg
    steam(512, 330, 120)
    # salt sparkle on the yolk
    speckle(470, 420, 560, 500, 26, (255, 255, 255), alpha=0.7)
    caption_band()
    vignette()


def write_png(path):
    raw = b"".join(b"\x00" + bytes(fb[y * W * 3:(y + 1) * W * 3])
                   for y in range(H))
    comp = zlib.compress(raw, 6)

    def chunk(typ, data):
        c = struct.pack(">I", len(data)) + typ + data
        return c + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


if __name__ == "__main__":
    render()
    n = write_png(OUT)
    print(f"wrote {OUT}: {n} bytes, {W}x{H}")
