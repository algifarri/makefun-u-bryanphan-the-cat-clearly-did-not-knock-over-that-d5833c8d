# SPDX-License-Identifier: MIT
"""The Cat Clearly Did Not Knock Over That Mug - make.fun entry.

Deterministic, stdlib-only. One 1024x1024 picture, "Caught at
Midnight": a tuxedo cat sits bolt upright on a kitchen counter under
a round moon window, one white paw pressed to its chest in wounded
dignity - "moi?" - huge amber eyes rolled pointedly away from the
mustard mug lying on its side beside it, coffee spilling across the
counter, paw-prints trailing back to the cat and one tell-tale drip
on its white bib. No text; the denial reads at a glance.

Rendered at 2x supersampling into an RGB buffer, box-downsampled to
1024x1024, written as PNG (zlib + struct, no PIL) to
$MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png).
No network, no external files, fixed seeds: byte-identical reruns.
"""

import math
import os
import random
import struct
import zlib

W = H = 1024
SS = 2
SW, SH = W * SS, H * SS

# ---------------------------------------------------------------- palette
WALL_TOP = (24, 52, 74)       # deep teal night
WALL_BOT = (38, 84, 104)
MOON_GLOW = (250, 232, 180)
MOON = (253, 244, 205)
WINDOW_RING = (16, 38, 56)
STAR = (255, 250, 225)
COUNTER = (94, 64, 52)
COUNTER_DARK = (74, 48, 40)
COUNTER_LINE = (58, 38, 32)
SHADOW = (40, 26, 24)

FUR = (38, 40, 54)            # tuxedo black-blue
FUR_LIGHT = (62, 66, 88)
FUR_DARK = (24, 26, 38)
WHITE = (252, 248, 240)
WHITE_SHADE = (232, 224, 210)
EAR_PINK = (240, 150, 158)
NOSE = (238, 110, 124)
EYE_WHITE = (255, 255, 250)
IRIS = (246, 168, 44)         # amber
IRIS_DARK = (196, 116, 22)
PUPIL = (22, 20, 28)
BLUSH = (244, 140, 140)
MOUTH = (120, 70, 66)
WHISKER = (255, 252, 244)

MUG = (238, 172, 44)          # mustard
MUG_LIGHT = (252, 200, 92)
MUG_DARK = (204, 138, 28)
MUG_RIM = (255, 244, 214)
COFFEE = (84, 44, 26)
COFFEE_LIGHT = (132, 78, 44)
COFFEE_DEEP = (58, 30, 18)
STEAM = (255, 252, 246)

buf = bytearray(SW * SH * 3)


# ---------------------------------------------------------------- canvas
def _blend(i, color, a):
    if a >= 1.0:
        buf[i:i + 3] = bytes(color)
    elif a > 0.0:
        ia = 1.0 - a
        buf[i] = int(buf[i] * ia + color[0] * a)
        buf[i + 1] = int(buf[i + 1] * ia + color[1] * a)
        buf[i + 2] = int(buf[i + 2] * ia + color[2] * a)


def fill_row(y, x0, x1, color, a=1.0):
    if y < 0 or y >= SH:
        return
    x0, x1 = max(0, x0), min(SW, x1)
    if x1 <= x0:
        return
    if a >= 1.0:
        i = (y * SW + x0) * 3
        buf[i:i + (x1 - x0) * 3] = bytes(color) * (x1 - x0)
    else:
        for x in range(x0, x1):
            _blend((y * SW + x) * 3, color, a)


def ellipse(cx, cy, rx, ry, color, a=1.0, rot=0.0):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    cr, sr = math.cos(rot), math.sin(rot)
    ext = math.sqrt((rx * cr) ** 2 + (ry * sr) ** 2) + 2
    exty = math.sqrt((rx * sr) ** 2 + (ry * cr) ** 2) + 2
    A = (cr / rx) ** 2 + (sr / ry) ** 2
    for y in range(int(cy - exty), int(cy + exty) + 1):
        if y < 0 or y >= SH:
            continue
        dy = y - cy
        B = 2 * dy * (cr * sr / rx ** 2 - sr * cr / ry ** 2)
        C = dy * dy * ((sr / rx) ** 2 + (cr / ry) ** 2) - 1
        disc = B * B - 4 * A * C
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        fill_row(y, int(cx + (-B - sq) / (2 * A)),
                 int(cx + (-B + sq) / (2 * A)) + 1, color, a)


def circle(cx, cy, r, color, a=1.0):
    ellipse(cx, cy, r, r, color, a)


def polygon(points, color, a=1.0):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(max(0, int(min(ys))), min(SH, int(max(ys)) + 1)):
        yc = y + 0.5
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= yc < y2) or (y2 <= yc < y1):
                xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            fill_row(y, int(xs[i]), int(xs[i + 1]) + 1, color, a)


def capsule(x1, y1, x2, y2, r, color, a=1.0):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / max(1.0, r * 0.5)))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, color, a)


def bezier(p0, p1, p2, p3, r, color, a=1.0, taper=0.0):
    for i in range(61):
        t = i / 60
        mt = 1 - t
        x = (mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
             + 3 * mt * t * t * p2[0] + t ** 3 * p3[0])
        y = (mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
             + 3 * mt * t * t * p2[1] + t ** 3 * p3[1])
        circle(x, y, r * (1 - taper * t), color, a)


def arc(cx, cy, rx, ry, a0, a1, r, color, alpha=1.0):
    steps = max(8, int(abs(a1 - a0) * max(rx, ry) / max(1.0, r * 0.4)))
    prev = None
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        p = (cx + rx * math.cos(t), cy + ry * math.sin(t))
        if prev:
            capsule(prev[0], prev[1], p[0], p[1], r, color, alpha)
        prev = p


def blob(cx, cy, rx, ry, color, a=1.0, wobble=0.16, seed=7, rot=0.0):
    rng = random.Random(seed)
    ph = [rng.uniform(0, 6.28) for _ in range(3)]
    pts = []
    for i in range(56):
        t = i / 56 * 2 * math.pi
        k = 1 + wobble * (0.55 * math.sin(3 * t + ph[0])
                          + 0.3 * math.sin(5 * t + ph[1])
                          + 0.15 * math.sin(8 * t + ph[2]))
        x, y = rx * k * math.cos(t), ry * k * math.sin(t)
        pts.append((cx + x * math.cos(rot) - y * math.sin(rot),
                    cy + x * math.sin(rot) + y * math.cos(rot)))
    polygon(pts, color, a)


def rounded_rect(x, y, w, h, r, color, a=1.0):
    polygon([(x + r, y), (x + w - r, y), (x + w, y + r), (x + w, y + h - r),
              (x + w - r, y + h), (x + r, y + h), (x, y + h - r), (x, y + r)],
             color, a)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, color, a)


def vgradient(y0, y1, top, bot):
    for y in range(int(y0 * SS), int(y1 * SS)):
        if 0 <= y < SH:
            t = (y / SS - y0) / max(1.0, y1 - y0)
            c = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
            fill_row(y, 0, SW, c)


# ---------------------------------------------------------------- scene
def draw_background():
    vgradient(0, 1024, WALL_TOP, WALL_BOT)
    # round moon window behind the cat: a pale halo of innocence
    circle(400, 400, 348, MOON_GLOW, a=0.16)
    circle(400, 400, 318, WINDOW_RING)
    circle(400, 400, 300, (30, 66, 94))
    circle(400, 400, 300, MOON_GLOW, a=0.35)
    # crescent moon upper-left inside the window
    circle(608, 318, 44, MOON)
    circle(628, 306, 38, (52, 90, 110))
    # stars
    rng = random.Random(11)
    for _ in range(46):
        x, y = rng.uniform(130, 670), rng.uniform(120, 660)
        if math.hypot(x - 400, y - 400) < 286:
            circle(x, y, rng.uniform(2, 4.5), STAR, a=rng.uniform(0.4, 0.95))
    # window cross bars, soft
    capsule(400, 104, 400, 696, 8, WINDOW_RING, a=0.8)
    capsule(104, 400, 696, 400, 8, WINDOW_RING, a=0.8)
    circle(400, 400, 318, WINDOW_RING, a=0.0)
    arc(400, 400, 309, 309, 0, 6.29, 10, WINDOW_RING)
    # shelf right with jars + plant silhouette
    rounded_rect(756, 300, 232, 16, 8, WINDOW_RING)
    rounded_rect(786, 228, 52, 74, 12, (70, 128, 128))
    rounded_rect(786, 216, 52, 17, 8, (52, 104, 106))
    ellipse(812, 272, 18, 15, MOON, a=0.75)
    rounded_rect(862, 244, 44, 58, 10, (196, 140, 84))
    rounded_rect(862, 234, 44, 15, 7, (164, 112, 62))
    polygon([(932, 300), (978, 300), (970, 260), (940, 260)], (178, 96, 74))
    for dx, dy, rot in ((-22, -40, -0.7), (0, -54, 0.0), (22, -40, 0.7)):
        ellipse(955 + dx, 260 + dy, 13, 30, (62, 140, 96), rot=rot)
    # string of warm bulbs top-right corner
    bezier((700, -10), (820, 90), (930, 60), (1030, 130), 3,
           WINDOW_RING, a=0.9)
    for t in (0.18, 0.42, 0.66, 0.88):
        mt = 1 - t
        x = mt**3*700 + 3*mt*mt*t*820 + 3*mt*t*t*930 + t**3*1030
        y = mt**3*-10 + 3*mt*mt*t*90 + 3*mt*t*t*60 + t**3*130
        capsule(x, y, x, y + 16, 3, WINDOW_RING)
        circle(x, y + 28, 13, MOON)
        circle(x, y + 28, 26, MOON_GLOW, a=0.3)
    # countertop
    polygon([(0, 776), (1024, 776), (1024, 1024), (0, 1024)], COUNTER)
    polygon([(0, 776), (1024, 776), (1024, 798), (0, 798)], COUNTER_DARK)
    capsule(0, 776, 1024, 776, 3, MOON_GLOW, a=0.35)
    for x in range(-40, 1080, 180):
        capsule(x, 820, x - 40, 1020, 4, COUNTER_LINE, a=0.55)
    capsule(0, 900, 1024, 900, 3, COUNTER_LINE, a=0.35)
    # contact shadows
    ellipse(392, 912, 276, 52, SHADOW, a=0.7)
    ellipse(792, 892, 226, 48, SHADOW, a=0.65)


def paw_print(cx, cy, s, color, a, rot=0.0):
    cr, sr = math.cos(rot), math.sin(rot)

    def place(dx, dy):
        return (cx + dx * cr - dy * sr, cy + dx * sr + dy * cr)

    x, y = place(0, 6 * s)
    ellipse(x, y, 15 * s, 12 * s, color, a=a, rot=rot)
    for dx, dy in ((-19, -8), (-7, -15), (7, -15), (19, -8)):
        x, y = place(dx * s, dy * s)
        ellipse(x, y, 6.5 * s, 8.5 * s, color, a=a, rot=rot)


def draw_spill():
    # glossy coffee pool pouring from the mug mouth toward bottom-right
    blob(806, 902, 212, 62, COFFEE, wobble=0.13, seed=21, rot=0.05)
    blob(800, 896, 196, 54, COFFEE_LIGHT, a=0.85, wobble=0.13, seed=21, rot=0.05)
    blob(742, 884, 120, 34, COFFEE_LIGHT, a=0.55, wobble=0.18, seed=5)
    blob(660, 920, 84, 30, COFFEE, wobble=0.2, seed=9)
    # stream from mug mouth into the pool
    bezier((716, 836), (736, 872), (760, 884), (792, 894), 13, COFFEE)
    bezier((716, 836), (736, 872), (760, 884), (792, 894), 6,
           COFFEE_LIGHT, a=0.7)
    # moonlight glints on the surface
    ellipse(742, 888, 58, 10, MOON, a=0.5, rot=-0.06)
    ellipse(872, 908, 40, 8, MOON, a=0.4, rot=0.04)
    ellipse(660, 916, 26, 6, MOON, a=0.35)
    # splashes + drips over the counter edge
    for x, y, r in ((596, 884, 9), (620, 946, 7), (972, 856, 8),
                    (1000, 922, 6), (700, 962, 8), (556, 918, 6)):
        circle(x, y, r, COFFEE)
    capsule(946, 930, 946, 992, 7, COFFEE)
    circle(946, 998, 10, COFFEE)
    capsule(838, 946, 838, 986, 6, COFFEE, a=0.9)
    circle(838, 992, 9, COFFEE, a=0.9)
    # paw-prints: evidence trailing from the spill back to the cat
    paw_print(652, 966, 1.05, COFFEE_DEEP, 0.95, rot=0.6)
    paw_print(566, 982, 1.0, COFFEE_DEEP, 0.9, rot=1.0)
    paw_print(700, 918, 0.95, MOON, 0.35, rot=0.4)


def draw_mug():
    # mustard mug on its side, mouth facing lower-left toward the cat,
    # handle up-right. Body axis from mouth (716,820) to base (876,752).
    # handle first (behind body top edge)
    arc(848, 714, 60, 68, -2.75, 1.25, 19, MUG_DARK)
    arc(848, 714, 60, 68, -2.75, 1.25, 12, MUG)
    arc(848, 714, 60, 68, -2.4, -0.6, 5, MUG_LIGHT, alpha=0.85)
    # body: tapered capsule stack along the axis
    for i in range(41):
        t = i / 40
        x = 716 + (876 - 716) * t
        y = 820 + (752 - 820) * t
        r = 86 - 14 * t
        circle(x, y, r, MUG)
    # shading: lower band + top highlight along the axis
    for i in range(41):
        t = i / 40
        x = 716 + (876 - 716) * t
        y = 820 + (752 - 820) * t
        circle(x + 10, y + 34, 62 - 10 * t, MUG_DARK, a=0.55)
    for i in range(41):
        t = i / 40
        x = 716 + (876 - 716) * t
        y = 820 + (752 - 820) * t
        circle(x - 6, y - 40, 44 - 8 * t, MUG_LIGHT, a=0.75)
    # crescent emblem on the body
    circle(796, 790, 24, WHITE, a=0.95)
    circle(806, 783, 20, MUG)
    # base end (right): flat ellipse cap
    ellipse(876, 752, 34, 72, MUG_DARK, rot=0.42)
    ellipse(880, 750, 26, 62, MUG, rot=0.42)
    ellipse(884, 748, 17, 48, MUG_LIGHT, a=0.8, rot=0.42)
    # mouth (left): rim ring + dark coffee inside, tilted toward viewer
    ellipse(716, 820, 52, 88, MUG_RIM, rot=0.42)
    ellipse(714, 820, 44, 78, MUG_DARK, rot=0.42)
    ellipse(712, 822, 38, 70, COFFEE_DEEP, rot=0.42)
    ellipse(706, 848, 30, 44, COFFEE, rot=0.42)
    ellipse(700, 862, 18, 24, COFFEE_LIGHT, a=0.8, rot=0.42)
    ellipse(724, 786, 10, 22, MOON, a=0.55, rot=0.42)
    # coffee dripping from the mouth lip
    capsule(688, 884, 686, 916, 6, COFFEE)
    circle(686, 922, 8, COFFEE)
    # steam curls rising from the fallen mug
    bezier((700, 724), (676, 676), (724, 640), (700, 586), 7,
           STEAM, a=0.5, taper=0.4)
    bezier((764, 700), (742, 656), (786, 622), (764, 572), 6,
           STEAM, a=0.4, taper=0.4)


def draw_cat():
    cx = 392
    # tail curled around the front, white tip dipped in coffee
    bezier((cx - 196, 856), (cx - 268, 916), (cx - 120, 962),
           (cx + 84, 948), 34, FUR_DARK)
    bezier((cx - 196, 850), (cx - 262, 908), (cx - 122, 952),
           (cx + 80, 940), 27, FUR)
    bezier((cx + 20, 946), (cx + 60, 944), (cx + 84, 942),
           (cx + 104, 936), 24, WHITE)
    circle(cx + 112, 934, 20, COFFEE, a=0.9)
    circle(cx + 118, 928, 9, COFFEE_LIGHT, a=0.8)
    # haunches + body, sitting bolt upright
    ellipse(cx - 150, 838, 104, 92, FUR, rot=0.25)
    ellipse(cx + 150, 838, 104, 92, FUR, rot=-0.25)
    ellipse(cx, 700, 196, 238, FUR)
    ellipse(cx - 60, 660, 130, 190, FUR_LIGHT, a=0.5, rot=0.18)
    # white bib / chest (the tuxedo shirt)
    blob(cx, 712, 104, 196, WHITE, wobble=0.05, seed=3)
    blob(cx - 14, 700, 84, 172, WHITE_SHADE, a=0.5, wobble=0.05, seed=4)
    # tell-tale coffee drip on the bib
    capsule(cx - 46, 648, cx - 43, 682, 6, COFFEE, a=0.92)
    circle(cx - 42, 689, 9, COFFEE, a=0.92)
    circle(cx - 62, 614, 6, COFFEE, a=0.85)
    # hind paws, white socks, one smudged with coffee
    ellipse(cx - 168, 920, 74, 34, WHITE, rot=0.1)
    ellipse(cx + 168, 920, 74, 34, WHITE, rot=-0.1)
    for sgn in (-1, 1):
        for dx in (-26, 0, 26):
            capsule(cx + sgn * 168 + dx, 900, cx + sgn * 168 + dx, 922,
                    3, WHITE_SHADE)
    blob(cx + 188, 912, 30, 17, COFFEE, a=0.85, wobble=0.25, seed=8)
    # front leg planted straight (left), white sock
    capsule(cx - 92, 720, cx - 98, 884, 40, FUR)
    capsule(cx - 98, 836, cx - 98, 888, 38, WHITE)
    ellipse(cx - 98, 902, 48, 28, WHITE)
    for dx in (-20, 0, 20):
        capsule(cx - 98 + dx, 888, cx - 98 + dx, 908, 3, WHITE_SHADE)
    # right paw pressed to chest: "moi?" - forearm up, paw flat on bib
    capsule(cx + 118, 800, cx + 66, 668, 38, FUR)
    capsule(cx + 84, 716, cx + 62, 662, 36, WHITE)
    ellipse(cx + 56, 644, 46, 40, WHITE, rot=-0.5)
    for dx, dy in ((-22, -16), (0, -24), (22, -16)):
        ellipse(cx + 56 + dx, 644 + dy, 10, 13, WHITE_SHADE, a=0.9,
                rot=-0.5)
    blob(cx + 44, 656, 16, 11, COFFEE, a=0.8, wobble=0.3, seed=6)
    # ears
    for sgn in (-1, 1):
        polygon([(cx + sgn * 66, 330), (cx + sgn * 158, 178),
                 (cx + sgn * 196, 352)], FUR)
        polygon([(cx + sgn * 92, 322), (cx + sgn * 150, 220),
                 (cx + sgn * 172, 340)], EAR_PINK)
        polygon([(cx + sgn * 104, 318), (cx + sgn * 148, 246),
                 (cx + sgn * 162, 334)], (246, 182, 184))
    # head, tilted slightly away from the mug (to the left)
    ellipse(cx, 428, 208, 178, FUR, rot=-0.05)
    ellipse(cx - 66, 386, 128, 116, FUR_LIGHT, a=0.45, rot=-0.1)
    # white muzzle blaze
    blob(cx - 6, 512, 118, 84, WHITE, wobble=0.06, seed=12)
    ellipse(cx - 6, 470, 34, 52, WHITE)
    # blush
    ellipse(cx - 138, 500, 34, 20, BLUSH, a=0.55, rot=0.15)
    ellipse(cx + 126, 500, 34, 20, BLUSH, a=0.55, rot=-0.15)
    # huge amber eyes rolled up-left, pointedly NOT at the mug
    for sgn in (-1, 1):
        ex = cx + sgn * 82
        ellipse(ex, 424, 52, 60, EYE_WHITE)
        ellipse(ex - 16, 402, 34, 40, IRIS)
        ellipse(ex - 16, 402, 34, 40, IRIS_DARK, a=0.35)
        ellipse(ex - 18, 400, 15, 30, PUPIL)
        circle(ex - 28, 384, 10, EYE_WHITE)
        circle(ex - 6, 416, 5, EYE_WHITE, a=0.9)
        # heavy innocent upper lid line + raised brow
        arc(ex, 424, 54, 62, 3.35, 6.05, 7, FUR_DARK)
        arc(ex - 4, 352, 44, 26, 3.5, 5.9, 7, WHITE, alpha=0.85)
    # nose + flat deadpan mouth, tiny fang of innocence
    polygon([(cx - 24, 492), (cx + 12, 492), (cx - 6, 514)], NOSE)
    capsule(cx - 6, 514, cx - 6, 528, 4, MOUTH)
    arc(cx - 30, 522, 24, 16, 0.15, 2.6, 5, MOUTH)
    arc(cx + 18, 522, 24, 16, 0.55, 3.0, 5, MOUTH)
    polygon([(cx + 16, 534), (cx + 30, 534), (cx + 23, 552)], EYE_WHITE)
    # whiskers, swept back in offended dignity
    for sgn in (-1, 1):
        for dy, lift in ((-14, -34), (2, -8), (18, 20)):
            bezier((cx + sgn * 78, 500 + dy),
                   (cx + sgn * 168, 492 + dy + lift * 0.4),
                   (cx + sgn * 238, 488 + dy + lift),
                   (cx + sgn * 292, 484 + dy + lift * 1.3),
                   3.2, WHISKER, a=0.9, taper=0.55)


def draw():
    draw_background()
    draw_spill()
    draw_mug()
    draw_cat()


# ---------------------------------------------------------------- output
def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            i0 = ((y * SS) * SW + x * SS) * 3
            i1 = i0 + SW * 3
            o = (y * W + x) * 3
            for c in range(3):
                out[o + c] = (buf[i0 + c] + buf[i0 + 3 + c]
                              + buf[i1 + c] + buf[i1 + 3 + c]) // 4
    return bytes(out)


def png_bytes(rgb):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3]
                   for y in range(H))
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def main():
    draw()
    data = png_bytes(downsample())
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
        with open(path, "wb") as f:
            f.write(data)
    except OSError:
        os.makedirs("output", exist_ok=True)
        with open(os.path.join("output", "entry.png"), "wb") as f:
            f.write(data)


if __name__ == "__main__":
    main()
