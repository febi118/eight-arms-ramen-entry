#!/usr/bin/env python3
"""Eight Arms, One Ramen Pot - a deterministic stdlib-only illustration.

Concept (one specific idea, per the Mini brief): a single focused octopus
chef whose eight arms each do a different kitchen job at the same moment -
ladle, noodle strainer, serving bowl, chopping scallions, seasoning shaker,
chopsticks lifting noodles, pouring kettle, and ringing the service bell -
around one big steaming ramen pot on a warm wooden counter.

Composition candidates considered:
  A. Octopus centred, arms radiating to eight labelled-by-prop tasks around
     the frame, big pot front-centre, bowls on the counter. (chosen: the
     arm count and every job read at a glance, which is the joke)
  B. Side view of a long counter with the octopus sliding bowls along it
     (rejected: far arms overlap and the count of eight is lost).
  C. Close-up face with arms entering from the edges (rejected: kitchen
     storytelling and the counter disappear).

No third-party packages: the sandbox only guarantees the Python standard
library, so this file rasterises shapes into an RGB buffer at 2x size,
box-downsamples for anti-aliasing, and encodes the PNG with zlib/struct.
Output is /output/entry.png when /output exists, else ./entry.png.
The drawing is fully deterministic: same bytes on every run.
"""

import math
import os
import struct
import sys
import zlib

SS = 2            # supersampling factor
W = H = 1024      # final image size (square, at the kit's cap)

# Warm kitchen palette.
INK = (74, 32, 38)
WALL_TOP = (38, 62, 66)
WALL_BOT = (92, 52, 44)
WOOD = (146, 84, 48)
WOOD_DARK = (104, 56, 32)
WOOD_LIGHT = (188, 122, 70)
CORAL = (240, 106, 92)
CORAL_DARK = (205, 72, 66)
CORAL_LIGHT = (252, 152, 128)
SUCKER = (255, 214, 196)
CREAM = (255, 243, 220)
WHITE = (255, 252, 246)
RED = (206, 48, 52)
TEAL = (28, 128, 128)
GOLD = (246, 178, 72)
BROTH = (248, 196, 96)
BROTH_DARK = (222, 144, 56)
NOODLE = (252, 226, 156)
GREEN = (84, 168, 92)
GREEN_DARK = (44, 122, 66)
STEEL = (196, 204, 210)
STEEL_DARK = (120, 132, 142)
BLACK = (40, 26, 30)
PINK = (248, 150, 168)


class Canvas:
    """Tiny RGB rasteriser: span-filled shapes on a bytearray."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        self.px[i:i + n * 3] = bytes(color) * n

    def blend_span(self, y, x0, x1, color, alpha):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        ia = 1.0 - alpha
        for x in range(x0, x1 + 1):
            i = (y * self.w + x) * 3
            self.px[i] = int(self.px[i] * ia + color[0] * alpha)
            self.px[i + 1] = int(self.px[i + 1] * ia + color[1] * alpha)
            self.px[i + 2] = int(self.px[i + 2] * ia + color[2] * alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            if alpha >= 1.0:
                self.span(y, cx - dx, cx + dx, color)
            else:
                self.blend_span(y, cx - dx, cx + dx, color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self.span(y, x0 * SS, x1 * SS, color)

    def polygon(self, pts, color):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, nodes[i], nodes[i + 1], color)

    def thick_line(self, pts, width, color, alpha=1.0):
        """Stroke a polyline by stamping circles along it."""
        r = width / 2.0
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            dist = math.hypot(x2 - x1, y2 - y1)
            steps = max(1, int(dist / max(2.0, r * 0.75)))
            for s in range(steps + 1):
                t = s / steps
                self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                            r, color, alpha)

    def bezier(self, p0, p1, p2, p3, width, color, alpha=1.0):
        pts = []
        for i in range(41):
            t = i / 40.0
            u = 1 - t
            x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
            y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
            pts.append((x, y))
        self.thick_line(pts, width, color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=1.0):
        pts = []
        steps = 48
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.thick_line(pts, width, color, alpha)

    def downsample(self):
        """Box-average 2x2 blocks into the final W x H image bytes.

        Strided slices pull each channel of the even/odd pixels in a row
        pair, so the averaging runs as three flat generator passes.
        """
        px = bytes(self.px)
        stride = self.w * 3
        channels = [bytearray(), bytearray(), bytearray()]
        for y in range(H):
            row0 = px[(2 * y) * stride:(2 * y + 1) * stride]
            row1 = px[(2 * y + 1) * stride:(2 * y + 2) * stride]
            for ch in range(3):
                a = row0[ch::6]
                b = row0[ch + 3::6]
                d = row1[ch::6]
                e = row1[ch + 3::6]
                channels[ch].extend(
                    bytes((p + q + r + s) >> 2 for p, q, r, s in zip(a, b, d, e)))
        out = bytearray(W * H * 3)
        for ch in range(3):
            out[ch::3] = channels[ch]
        return bytes(out)


def write_png(path, rgb):
    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw.extend(rgb[y * stride:(y + 1) * stride])
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


# ---------------------------------------------------------------- scene parts

def background(c):
    for y in range(H):
        t = y / H
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        c.rect(0, y, W, y + 1, col)
    # Warm glow behind the chef: solid concentric rings pre-blended
    # against the wall, far cheaper than per-pixel alpha over this area.
    for i in range(14, 0, -1):
        t = i / 14.0
        col = (int(66 + 74 * (1 - t)), int(56 + 48 * (1 - t)),
               int(54 + 18 * (1 - t)))
        c.ellipse(512, 430, 150 + 300 * t, (150 + 300 * t) * 0.92, col)
    # Wall planks.
    for x in range(64, W, 128):
        c.thick_line([(x, 0), (x, 760)], 3, (34, 54, 56))
    # Shelves with jars and stacked bowls, left and right.
    for sx in (36, 812):
        for sy in (300, 470):
            c.rect(sx, sy, sx + 176, sy + 14, WOOD_DARK)
            c.rect(sx, sy, sx + 176, sy + 5, WOOD_LIGHT)
        for i, (jx, col) in enumerate(((58, TEAL), (118, GOLD), (172, RED))):
            c.rect(sx + jx - 36, 238, sx + jx - 2, 300, col)
            c.rect(sx + jx - 36, 238, sx + jx - 2, 250, INK)
        for i in range(3):
            c.polygon([(sx + 30, 470 - i * 22), (sx + 110, 470 - i * 22),
                       (sx + 96, 448 - i * 22), (sx + 44, 448 - i * 22)],
                      (CREAM, TEAL, RED)[i])
        c.ellipse(sx + 148, 438, 26, 32, GOLD)
        c.rect(sx + 138, 398, sx + 158, 412, WOOD_DARK)


def lantern(c, cx, cy, r, color):
    c.thick_line([(cx, 0), (cx, cy - r)], 5, INK)
    c.ellipse(cx, cy, r, r * 0.86, color)
    for f in (-0.62, -0.3, 0.0, 0.3, 0.62):
        c.arc(cx, cy, r * abs(f) + 4, r * 0.86, 90, 270, 3, INK, alpha=0.28)
        c.arc(cx, cy, r * abs(f) + 4, r * 0.86, -90, 90, 3, INK, alpha=0.28)
    c.ellipse(cx - r * 0.3, cy - r * 0.3, r * 0.34, r * 0.22,
              (255, 226, 160), alpha=0.55)
    c.rect(cx - 16, cy - r * 0.86 - 12, cx + 16, cy - r * 0.86 + 2, INK)
    c.rect(cx - 16, cy + r * 0.86 - 2, cx + 16, cy + r * 0.86 + 12, INK)
    c.thick_line([(cx, cy + r * 0.86 + 12), (cx, cy + r * 0.86 + 44)], 5, GOLD)
    c.circle(cx, cy + r * 0.86 + 52, 9, GOLD)


def steam(c, cx, cy, scale=1.0, alpha=0.5):
    for dx, ph in ((-46, 0), (0, 26), (46, 12)):
        pts = []
        for i in range(25):
            t = i / 24.0
            pts.append((cx + dx * scale + math.sin(t * 5.2 + ph) * 20 * scale,
                        cy - t * 150 * scale))
        c.thick_line(pts, 15 * scale, WHITE, alpha=alpha * (1 - 0.45 * t))


def bowl(c, cx, cy, r, body=RED, toppings=True):
    """A ramen bowl seen from the front, broth ellipse on top."""
    c.polygon([(cx - r, cy), (cx + r, cy), (cx + r * 0.62, cy + r * 0.78),
               (cx - r * 0.62, cy + r * 0.78)], body)
    c.rect(cx - r * 0.4, cy + r * 0.78, cx + r * 0.4, cy + r * 0.92, body)
    c.ellipse(cx, cy, r, r * 0.30, CREAM)
    c.ellipse(cx, cy, r * 0.88, r * 0.24, BROTH)
    for f in (-0.5, -0.18, 0.16, 0.48):
        c.arc(cx + f * r, cy, r * 0.20, r * 0.10, 15, 345, 5, NOODLE)
    if toppings:
        # Halved egg.
        c.ellipse(cx - r * 0.52, cy - r * 0.06, r * 0.20, r * 0.15, WHITE)
        c.ellipse(cx - r * 0.52, cy - r * 0.06, r * 0.11, r * 0.085, GOLD)
        # Narutomaki swirl.
        c.circle(cx + r * 0.55, cy - r * 0.04, r * 0.17, WHITE)
        c.arc(cx + r * 0.55, cy - r * 0.04, r * 0.10, r * 0.10, 0, 300, 5, PINK)
        # Scallions.
        for dx, dy in ((-0.1, -0.1), (0.08, 0.02), (0.28, -0.12), (-0.28, 0.04)):
            c.circle(cx + dx * r, cy + dy * r, r * 0.055, GREEN)
            c.circle(cx + dx * r, cy + dy * r, r * 0.028, CREAM)


def arm(c, pts, tip_r=26):
    """One octopus arm: dark outline pass, coral pass, pale suckers."""
    c.bezier(*pts, 62, INK)
    c.bezier(*pts, 50, CORAL)
    # Suckers along the last stretch of the curve.
    p0, p1, p2, p3 = pts
    for i in range(5):
        t = 0.62 + i * 0.085
        u = 1 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        c.circle(x, y + 12, 8 - i * 0.8, SUCKER)
    c.circle(p3[0], p3[1], tip_r, CORAL)
    c.arc(p3[0], p3[1], tip_r, tip_r, 0, 360, 5, INK, alpha=0.55)


def draw():
    c = Canvas(W * SS, H * SS)
    background(c)
    lantern(c, 138, 128, 72, RED)
    lantern(c, 886, 128, 72, GOLD)
    lantern(c, 512, 66, 46, (240, 128, 64))

    # ---- eight arms, drawn before the head so shoulders tuck behind it.
    # 1 upper-left: ladle. 2 left: strainer. 3 lower-left: serving bowl.
    # 4 bottom-left: chopping. 5 upper-right: shaker. 6 right: chopsticks.
    # 7 lower-right: kettle. 8 bottom-right: service bell.
    arm(c, [(360, 470), (250, 380), (205, 300), (196, 252)])
    arm(c, [(330, 560), (205, 540), (150, 500), (128, 452)])
    arm(c, [(340, 640), (240, 660), (198, 672), (188, 648)])
    arm(c, [(382, 672), (292, 704), (252, 722), (264, 736)])
    arm(c, [(664, 470), (775, 375), (822, 300), (830, 250)])
    arm(c, [(694, 560), (820, 540), (878, 500), (898, 452)])
    arm(c, [(684, 642), (744, 622), (762, 604), (768, 582)])
    arm(c, [(634, 672), (688, 688), (712, 692), (724, 694)])

    # ---- head / body.
    c.ellipse(512, 470, 252, 238, INK)
    c.ellipse(512, 466, 240, 228, CORAL)
    c.ellipse(512, 560, 196, 140, CORAL)
    c.ellipse(430, 330, 120, 80, CORAL_LIGHT, alpha=0.5)
    for x, y, r in ((356, 420, 15), (668, 400, 18), (640, 520, 12),
                    (384, 530, 11), (700, 470, 10), (330, 480, 9)):
        c.circle(x, y, r, CORAL_DARK, alpha=0.55)

    # Chef headband (hachimaki) with knot tails.
    c.polygon([(716, 302), (776, 272), (782, 328), (724, 346)], WHITE)
    c.polygon([(722, 338), (772, 354), (750, 404), (714, 376)], CREAM)
    c.polygon([(292, 330), (512, 252), (732, 330), (724, 392),
               (512, 322), (300, 392)], WHITE)
    c.polygon([(292, 330), (512, 252), (732, 330), (728, 356),
               (512, 284), (296, 356)], (255, 255, 255))
    c.thick_line([(300, 392), (512, 322), (724, 392)], 6, INK, alpha=0.6)
    c.circle(512, 306, 34, RED)
    c.circle(512, 306, 34, RED)
    c.arc(512, 306, 34, 34, 0, 360, 5, INK, alpha=0.5)

    # Focused face: angled brows, half-lidded eyes glancing at the pot,
    # small determined mouth, blush, one sweat drop of effort.
    c.thick_line([(382, 438), (462, 462)], 17, INK)
    c.thick_line([(642, 438), (562, 462)], 17, INK)
    for ex in (424, 600):
        c.ellipse(ex, 500, 47, 40, WHITE)
        c.ellipse(ex, 500, 47, 40, WHITE)
        c.arc(ex, 500, 47, 40, 0, 360, 6, INK, alpha=0.65)
        c.circle(ex - 12, 512, 19, BLACK)
        c.circle(ex - 18, 504, 6, WHITE)
        c.polygon([(ex - 50, 478), (ex + 50, 478), (ex + 50, 462),
                   (ex - 50, 462)], CORAL)  # heavy eyelid line area
        c.thick_line([(ex - 48, 474), (ex + 48, 474)], 9, INK)
    c.ellipse(362, 566, 40, 22, PINK, alpha=0.75)
    c.ellipse(662, 566, 40, 22, PINK, alpha=0.75)
    c.arc(512, 566, 30, 24, 25, 155, 10, INK)          # tight little mouth
    c.circle(512, 592, 7, CORAL_DARK)
    # Sweat drop flying off the effort.
    c.polygon([(742, 418), (722, 458), (762, 458)], (140, 210, 240))
    c.circle(742, 458, 20, (140, 210, 240))
    c.circle(734, 450, 6, WHITE)

    # Neckerchief.
    c.polygon([(428, 648), (596, 648), (512, 742)], TEAL)
    c.polygon([(428, 648), (596, 648), (512, 700)], (36, 150, 150))
    c.circle(512, 656, 20, TEAL)
    c.arc(512, 656, 20, 20, 0, 360, 5, INK, alpha=0.5)

    # ---- props in the eight hands.
    # 1 Ladle with broth, dripping.
    c.thick_line([(196, 252), (150, 176)], 13, WOOD_DARK)
    c.ellipse(140, 168, 40, 30, STEEL_DARK)
    c.ellipse(140, 162, 34, 23, BROTH)
    for dx in (-14, 8):
        c.thick_line([(140 + dx, 196), (140 + dx, 232)], 6, BROTH)
        c.circle(140 + dx, 240, 7, BROTH)
    # 2 Strainer basket of noodles, dripping.
    c.thick_line([(128, 452), (104, 392)], 12, WOOD_DARK)
    c.ellipse(104, 372, 62, 40, STEEL_DARK)
    c.ellipse(104, 362, 56, 33, NOODLE)
    for f in (-0.6, -0.25, 0.1, 0.45):
        c.arc(104 + f * 56, 362, 16, 10, 10, 350, 5, BROTH_DARK)
    for dx in (-38, -12, 16, 40):
        c.thick_line([(104 + dx, 404), (104 + dx, 430)], 5, NOODLE)
        c.circle(104 + dx, 438, 5, BROTH)
    steam(c, 104, 330, 0.55, 0.4)
    # 3 Serving bowl held out.
    bowl(c, 188, 616, 84, TEAL)
    steam(c, 188, 592, 0.6, 0.45)
    # 5 Seasoning shaker + falling spice.
    c.polygon([(806, 250), (854, 250), (846, 178), (814, 178)], STEEL)
    c.rect(812, 156, 848, 180, RED)
    for dx, dy in ((-30, 36), (-8, 58), (16, 40), (-20, 84), (6, 96), (28, 74)):
        c.circle(830 + dx, 250 + dy, 5, GOLD)
        c.circle(830 + dx + 12, 250 + dy + 18, 4, RED)
    # 6 Chopsticks lifting a noodle bundle from a bowl.
    bowl(c, 898, 560, 78, RED)
    c.thick_line([(898, 452), (952, 356)], 9, WOOD_DARK)
    c.thick_line([(912, 462), (982, 382)], 9, WOOD_DARK)
    for dx in (-26, -12, 2, 16, 28):
        pts = [(898 + dx, 452), (892 + dx, 500), (900 + dx, 548)]
        c.thick_line(pts, 7, NOODLE)
    c.ellipse(898, 450, 42, 20, NOODLE)
    steam(c, 898, 540, 0.55, 0.4)
    # 7 Kettle pouring a stream of hot water into the big pot.
    c.ellipse(780, 540, 54, 47, STEEL_DARK)
    c.ellipse(780, 540, 46, 39, STEEL)
    c.polygon([(734, 518), (692, 568), (706, 584), (742, 550)], STEEL_DARK)
    c.arc(780, 504, 38, 28, 180, 360, 10, INK)
    c.circle(780, 490, 11, RED)
    c.thick_line([(698, 580), (672, 632), (656, 672)], 7, (170, 220, 245))
    c.circle(656, 678, 8, (170, 220, 245))

    # ---- counter.
    c.rect(0, 756, W, 796, WOOD_LIGHT)
    c.rect(0, 756, W, 766, (214, 152, 92))
    c.rect(0, 796, W, H, WOOD)
    for x in range(0, W + 1, 128):
        c.thick_line([(x, 796), (x, H)], 4, WOOD_DARK, alpha=0.7)
    c.rect(0, 796, W, 806, WOOD_DARK)
    # Noren-style cloth strips on the counter front.
    for x in (64, 320, 576, 832):
        c.rect(x, 806, x + 128, 1006, (52, 84, 92))
        c.circle(x + 64, 906, 34, CREAM)
        c.arc(x + 64, 906, 34, 34, 0, 360, 5, GOLD)
        c.circle(x + 64, 906, 13, RED)

    # ---- the one big ramen pot, front and centre.
    steam(c, 512, 656, 0.72, 0.38)
    c.polygon([(372, 676), (652, 676), (624, 812), (400, 812)], STEEL_DARK)
    c.polygon([(386, 690), (638, 690), (614, 798), (410, 798)], STEEL)
    c.ellipse(512, 676, 142, 42, STEEL_DARK)
    c.ellipse(512, 672, 132, 37, BROTH)
    for f in (-0.62, -0.3, 0.0, 0.3, 0.62):
        c.arc(512 + f * 120, 672, 30, 13, 10, 350, 7, NOODLE)
    c.ellipse(446, 664, 27, 17, WHITE)
    c.ellipse(446, 664, 15, 10, GOLD)
    c.circle(584, 668, 22, WHITE)
    c.arc(584, 668, 13, 13, 0, 300, 6, PINK)
    for dx, dy in ((-30, -12), (18, 8), (52, -14), (-66, 6)):
        c.circle(512 + dx, 672 + dy, 8, GREEN)
    c.arc(372, 716, 34, 30, 90, 270, 13, STEEL_DARK)   # pot handles
    c.arc(652, 716, 34, 30, -90, 90, 13, STEEL_DARK)
    c.rect(452, 812, 572, 830, INK)                    # burner
    for dx in (-42, -14, 14, 42):                      # flames
        c.polygon([(512 + dx - 13, 830), (512 + dx, 792),
                   (512 + dx + 13, 830)], (240, 128, 48))
        c.polygon([(512 + dx - 7, 830), (512 + dx, 806),
                   (512 + dx + 7, 830)], GOLD)

    # 4 Chopping board with scallions on the counter, under the knife hand.
    c.rect(172, 728, 366, 756, (206, 164, 104))
    c.rect(172, 728, 366, 738, (228, 190, 128))
    for i in range(8):
        c.circle(202 + i * 20, 722 - (i % 3) * 5, 9, GREEN)
        c.circle(202 + i * 20, 722 - (i % 3) * 5, 4, CREAM)
    c.polygon([(272, 732), (348, 692), (360, 708), (286, 746)], STEEL)
    c.thick_line([(264, 736), (238, 712)], 15, WOOD_DARK)
    # 8 Service bell on the counter under the eighth hand, with ring marks.
    dome = [(724 + 52 * math.cos(math.radians(a)),
             754 - 46 * math.sin(math.radians(a))) for a in range(0, 181, 10)]
    c.polygon(dome, GOLD)
    c.arc(724, 754, 52, 46, 180, 360, 6, INK, alpha=0.55)
    c.ellipse(700, 728, 18, 10, (255, 226, 160), alpha=0.7)
    c.ellipse(724, 756, 58, 13, STEEL_DARK)
    c.circle(724, 702, 11, RED)
    for r in (72, 94):
        c.arc(724, 740, r, r * 0.8, -168, -118, 6, GOLD, alpha=0.8)
        c.arc(724, 740, r, r * 0.8, -62, -12, 6, GOLD, alpha=0.8)
    # Broth droplets flying off the busy arms, for motion.
    for x, y in ((262, 640), (700, 452), (322, 470)):
        c.circle(x, y, 7, BROTH)
    return c


def main():
    canvas = draw()
    rgb = canvas.downsample()
    if len(sys.argv) > 1:  # local preview override; the grader passes none
        out = sys.argv[1]
    elif os.path.isdir("/output"):
        out = "/output/entry.png"
    else:
        out = "entry.png"
    write_png(out, rgb)
    print("wrote", out, W, "x", H)


if __name__ == "__main__":
    main()
