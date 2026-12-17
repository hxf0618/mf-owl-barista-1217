"""A sleepy owl barista pouring her first, hilariously crooked latte heart.

Pure standard library: a scanline rasterizer rendered at 2x and box-
downsampled for smooth edges, plus a hand-rolled PNG encoder.
Writes /output/entry.png at 1024x1024.
"""
import math
import os
import random
import struct
import zlib

S = 2
W = H = 1024 * S
img = bytearray(W * H * 3)
rng = random.Random(1707)


def C(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def span(y, x0, x1, col):
    yy = int(round(y * S))
    xa, xb = max(0, int(round(x0 * S))), min(W, int(round(x1 * S)))
    if xb <= xa or yy >= H:
        return
    row = bytes(col) * (xb - xa)
    for k in range(S):
        if 0 <= yy + k < H:
            base = ((yy + k) * W + xa) * 3
            img[base:base + len(row)] = row


def rect(x, y, w, h, col):
    for yy in range(int(y), int(y + h)):
        span(yy, x, x + w, col)


def ellipse(cx, cy, rx, ry, col):
    for yy in range(int(cy - ry), int(cy + ry) + 1):
        t = (yy + 0.5 - cy) / ry
        if abs(t) < 1:
            dx = rx * math.sqrt(1 - t * t)
            span(yy, cx - dx, cx + dx, col)


def rrect(x, y, w, h, r, col):
    for yy in range(int(y), int(y + h)):
        dy = min(yy + 0.5 - y, y + h - yy - 0.5)
        inset = r - math.sqrt(max(0.0, r * r - (r - dy) ** 2)) if dy < r else 0
        span(yy, x + inset, x + w - inset, col)


def poly(points, col):
    ys = [p[1] for p in points]
    n = len(points)
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        yc, xs = yy + 0.5, []
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= yc < y2) or (y2 <= yc < y1):
                xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, xs[i], xs[i + 1], col)


def rot_ellipse(cx, cy, rx, ry, deg, col):
    a = math.radians(deg)
    poly([(cx + rx * math.cos(t) * math.cos(a) - ry * math.sin(t) * math.sin(a),
           cy + rx * math.cos(t) * math.sin(a) + ry * math.sin(t) * math.cos(a))
          for t in (2 * math.pi * i / 64 for i in range(64))], col)


def capsule(x1, y1, x2, y2, r, col):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / max(2.0, r * 0.45)))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, col)


def curve(points, r, col):
    for a, b in zip(points, points[1:]):
        capsule(a[0], a[1], b[0], b[1], r, col)


def arc(cx, cy, rx, ry, a0, a1, r, col):
    prev = None
    for i in range(49):
        t = math.radians(a0 + (a1 - a0) * i / 48)
        p = (cx + rx * math.cos(t), cy + ry * math.sin(t))
        if prev:
            capsule(prev[0], prev[1], p[0], p[1], r, col)
        prev = p


def smooth_closed(ctrl, samples=12):
    pts, n = [], len(ctrl)
    for i in range(n):
        p0, p1, p2, p3 = ctrl[(i - 1) % n], ctrl[i], ctrl[(i + 1) % n], ctrl[(i + 2) % n]
        for j in range(samples):
            t = j / samples
            pts.append(tuple(0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * t
                                    + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t ** 2
                                    + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t ** 3)
                             for k in (0, 1)))
    return pts


def vgrad(y0, y1, top, bottom):
    for yy in range(int(y0), int(y1)):
        span(yy, 0, 1024, mix(top, bottom, (yy - y0) / max(1, y1 - y0)))


def sparkle(cx, cy, r, col):
    poly([(cx, cy - r), (cx + r * .22, cy - r * .22), (cx + r, cy),
          (cx + r * .22, cy + r * .22), (cx, cy + r),
          (cx - r * .22, cy + r * .22), (cx - r, cy),
          (cx - r * .22, cy - r * .22)], col)


# ------------------------------------------------------------------ palette
WALL_T, WALL_B = C("#2c6466"), C("#173e46")
CREAM, PAPER = C("#fdf3e0"), C("#f6e3c2")
WOOD, WOOD_D, WOOD_L = C("#9a5a33"), C("#74401f"), C("#c0834f")
OWL, OWL_D, OWL_L = C("#8a5a36"), C("#65401f"), C("#b07c48")
BELLY = C("#f3dfba")
SAGE, SAGE_D = C("#7fae8d"), C("#59826a")
CORAL, PINK = C("#e4573d"), C("#f2a18e")
COFFEE, COFFEE_D, FOAM = C("#7a4522"), C("#57300f"), C("#fff6e6")
STEEL, STEEL_D = C("#cfd8dc"), C("#8fa3ab")
GOLD = C("#f2b84b")
WHITE = C("#ffffff")
INK = C("#2b2118")

# ------------------------------------------------------------------ cafe
vgrad(0, 830, WALL_T, WALL_B)
for gx in range(86, 1024, 172):                    # faint wall panelling
    rect(gx, 0, 3, 830, mix(WALL_B, WALL_T, 0.5))

# arched dawn window, left
rrect(56, 92, 252, 470, 126, WOOD_D)
rrect(72, 108, 220, 438, 110, C("#ffd9a0"))
vgrad_win = [(108, C("#ffb98a")), (330, C("#ffe3ae")), (546, C("#fff0cd"))]
for yy in range(108, 546):
    t = (yy - 108) / 438
    col = mix(C("#ffb98a"), C("#fff0cd"), t)
    dy = min(yy - 108, 546 - yy)
    inset = 110 - math.sqrt(max(0.0, 110 ** 2 - (110 - dy) ** 2)) if dy < 110 else 0
    span(yy, 72 + inset, 292 - inset, col)
ellipse(150, 300, 52, 52, C("#fff3c4"))            # low morning sun
ellipse(150, 300, 38, 38, C("#ffe08a"))
poly([(72, 546), (72, 452), (160, 408), (238, 462), (292, 430), (292, 546)],
     mix(C("#7fae8d"), C("#ffb98a"), 0.35))        # sleepy rooftops/hills
rect(176, 108, 10, 438, WOOD_D)                    # window cross
rect(72, 322, 220, 10, WOOD_D)
# little plant on the sill
rrect(96, 512, 56, 46, 10, CORAL)
for dx, dy, ang in [(-26, -34, -38), (0, -48, 0), (26, -34, 38), (-12, -22, -18), (14, -24, 20)]:
    rot_ellipse(124 + dx, 512 + dy, 26, 11, ang, SAGE)

# string of warm bulbs across the top
for i in range(9):
    bx = 330 + i * 82
    by = 58 + 34 * math.sin(i / 8 * math.pi)
    if i:
        px = 330 + (i - 1) * 82
        py = 58 + 34 * math.sin((i - 1) / 8 * math.pi)
        capsule(px, py - 26, bx, by - 26, 3, mix(WALL_B, INK, 0.4))
    capsule(bx, by - 26, bx, by - 8, 4, INK)
    ellipse(bx, by + 8, 17, 20, GOLD)
    ellipse(bx - 5, by + 1, 6, 8, C("#ffe9b0"))

# shelf of cups, right
rect(756, 252, 232, 14, WOOD)
rect(756, 266, 232, 7, WOOD_D)
for cx, cc in [(796, CORAL), (862, GOLD), (928, SAGE)]:
    rrect(cx - 26, 204, 52, 48, 10, cc)
    arc(cx + 32, 228, 16, 15, -80, 80, 6, cc)
    rect(cx - 26, 204, 52, 10, mix(cc, WHITE, 0.35))
# hanging mugs under the shelf
for cx, cc in [(800, PAPER), (880, CORAL), (950, GOLD)]:
    capsule(cx, 273, cx, 292, 3, INK)
    rrect(cx - 22, 292, 44, 40, 9, cc)
    arc(cx + 27, 312, 13, 12, -80, 80, 5, cc)

# counter
vgrad(812, 1024, WOOD_L, WOOD_D)
rect(0, 812, 1024, 16, mix(WOOD_L, WHITE, 0.3))
for px in range(140, 1024, 190):
    rect(px, 846, 5, 178, WOOD_D)
for _ in range(40):
    gx, gy = rng.uniform(10, 990), rng.uniform(856, 1004)
    capsule(gx, gy, gx + rng.uniform(26, 76), gy, 2.2, mix(WOOD, WOOD_D, 0.5))

# croissant on a plate, far left of the counter
ellipse(148, 884, 112, 26, mix(WOOD_D, INK, 0.25))
ellipse(148, 872, 112, 28, PAPER)
ellipse(148, 868, 88, 20, CREAM)
for k, (dx, sc) in enumerate([(-56, 0.62), (-28, 0.86), (0, 1.0), (28, 0.86), (56, 0.62)]):
    rot_ellipse(148 + dx, 852 - 8 * sc, 34 * sc, 26 * sc, dx * 0.5,
                mix(C("#c97a2e"), C("#eaa94f"), sc - 0.4))
    arc(148 + dx, 852 - 8 * sc, 20 * sc, 15 * sc, 200, 330, 4, C("#9c5518"))

# scattered coffee beans
for bx, by, ang in [(300, 936, 30), (348, 962, -20), (828, 946, 50),
                    (884, 922, 10), (790, 972, -35)]:
    rot_ellipse(bx, by, 17, 11, ang, COFFEE_D)
    a = math.radians(ang)
    capsule(bx - 12 * math.cos(a), by - 12 * math.sin(a),
            bx + 12 * math.cos(a), by + 12 * math.sin(a), 2.5, COFFEE)

# ------------------------------------------------------------------ the owl
ellipse(408, 838, 216, 30, mix(WOOD_D, INK, 0.3))          # shadow on counter

# tail feathers peeking behind, left
for dx, ang in [(-168, 38), (-146, 18), (-128, -2)]:
    rot_ellipse(408 + dx, 742, 30, 86, ang, OWL_D)

# body: one round, slightly slumped pear
body = smooth_closed([(408, 252), (540, 300), (596, 470), (566, 700),
                      (470, 820), (340, 820), (252, 690), (228, 460),
                      (286, 300)])
poly([(x, y + 8) for x, y in body], OWL_D)
poly(body, OWL)
ellipse(318, 420, 66, 150, OWL_L)                          # side light
# ruffled feather scallops on the shoulders
for fx, fy in [(286, 470), (268, 540), (282, 612), (540, 470), (556, 540)]:
    arc(fx, fy, 26, 20, 15, 165, 6, OWL_D)

# belly
ellipse(408, 668, 128, 158, BELLY)
for row in range(4):
    for col_i in range(3):
        arc(352 + col_i * 56 + (28 if row % 2 else 0), 592 + row * 52,
            22, 15, 15, 165, 5, mix(BELLY, OWL_L, 0.55))

# apron over the belly: sage, with straps, pocket and a crescent-moon pin
poly([(318, 560), (500, 560), (540, 826), (278, 826)], SAGE)
poly([(318, 560), (500, 560), (512, 626), (306, 626)], SAGE_D)
capsule(332, 560, 356, 470, 13, SAGE_D)                    # straps
capsule(486, 560, 462, 470, 13, SAGE_D)
rrect(356, 716, 106, 80, 16, SAGE_D)                       # pocket
capsule(356, 734, 462, 734, 5, mix(SAGE_D, INK, 0.3))
rot_ellipse(452, 760, 9, 26, 24, WOOD)                     # spoon in pocket
ellipse(466, 728, 13, 17, STEEL)
ellipse(336, 600, 20, 20, GOLD)                            # moon pin
ellipse(346, 594, 17, 17, SAGE_D)

# left wing resting on the counter, holding a folded towel
curve([(268, 560), (222, 668), (232, 776)], 40, OWL_D)
curve([(272, 556), (232, 660), (240, 764)], 31, OWL)
for i in range(3):
    arc(240, 700 + i * 30, 24, 16, 20, 160, 5, OWL_D)
poly([(196, 792), (300, 792), (316, 856), (182, 856)], PAPER)   # towel
poly([(196, 792), (300, 792), (306, 822), (190, 822)], mix(PAPER, CORAL, 0.25))
capsule(190, 838, 312, 838, 4, CORAL)
ellipse(246, 788, 34, 24, OWL_L)                           # wingtip on towel

# ------------------------------------------------------------------ face
# heart-shaped facial disc
ellipse(348, 398, 86, 96, BELLY)
ellipse(468, 398, 86, 96, BELLY)
poly([(300, 452), (516, 452), (408, 566)], BELLY)
ellipse(408, 366, 96, 62, BELLY)
# ruffled ear tufts: one up, one flopped over with sleepiness
for pts, col in [([(292, 300), (252, 208), (330, 252)], OWL_D),
                 ([(306, 288), (282, 222), (340, 256)], OWL),
                 ([(524, 300), (588, 238), (592, 322)], OWL_D),
                 ([(516, 292), (566, 252), (570, 316)], OWL)]:
    poly(smooth_closed(pts, 8), col)
# a stray feather sticking up
curve([(408, 260), (402, 224), (420, 202)], 8, OWL_D)
rot_ellipse(428, 198, 18, 9, -32, OWL_L)

# eyes: left wide and earnest, right half-shut and fighting sleep
ellipse(348, 404, 40, 44, WHITE)
ellipse(354, 414, 24, 28, INK)                             # looking down-right
ellipse(362, 402, 9, 11, WHITE)
ellipse(468, 404, 40, 44, WHITE)
ellipse(474, 420, 23, 24, INK)
ellipse(482, 410, 8, 9, WHITE)
# REVISION (v1 lid was a huge brown blob that read as a snout): the heavy
# eyelid is now just the top cap of the eye, chorded at mid-eye, so the
# half-shut sleepy eye still shows a sliver of pupil underneath.
lid = [(468 + 41 * math.cos(math.radians(a)), 404 + 45 * math.sin(math.radians(a)))
       for a in range(180, 361, 10)] + [(509, 414), (427, 414)]
poly(lid, OWL_L)
arc(468, 408, 42, 34, 12, 168, 6, OWL_D)                   # lid crease line
for lx in (440, 468, 496):
    capsule(lx, 416, lx - 3, 430, 4, OWL_D)                # sleepy lashes
arc(348, 376, 44, 34, 205, 320, 7, OWL_D)                  # raised brow, left
arc(468, 352, 44, 30, 215, 330, 7, OWL_D)                  # droopy brow, right
# beak: small, pursed with concentration, tongue tip of effort
poly(smooth_closed([(382, 470), (434, 470), (408, 508)], 8), GOLD)
poly(smooth_closed([(392, 472), (424, 472), (408, 496)], 8), mix(GOLD, CORAL, 0.35))
ellipse(424, 500, 11, 8, PINK)
# blush
ellipse(300, 472, 30, 17, PINK)
ellipse(516, 472, 30, 17, PINK)

# ------------------------------------------------------------------ pouring
# right wing stretched out, gripping the milk pitcher
curve([(540, 586), (636, 560), (706, 522)], 38, OWL_D)
curve([(542, 578), (634, 552), (700, 516)], 29, OWL)
for i in range(3):
    arc(600 + i * 34, 566 - i * 14, 20, 13, 200, 330, 5, OWL_D)

# steel pitcher, tipped toward the mug
pitcher = smooth_closed([(668, 430), (756, 404), (806, 452), (792, 556),
                         (724, 592), (664, 548), (650, 478)], 10)
poly([(x, y + 7) for x, y in pitcher], STEEL_D)
poly(pitcher, STEEL)
ellipse(700, 486, 26, 62, mix(STEEL, WHITE, 0.55))         # steel shine
arc(800, 486, 34, 52, -78, 78, 11, STEEL_D)                # handle
poly([(652, 452), (612, 486), (656, 500)], STEEL_D)        # spout
poly([(656, 458), (624, 486), (656, 494)], STEEL)
ellipse(716, 428, 52, 17, FOAM)                            # milk surface
ellipse(700, 424, 30, 10, WHITE)
ellipse(694, 534, 36, 26, OWL_L)                           # wingtip gripping
for i in range(3):
    capsule(672 + i * 20, 552, 668 + i * 20, 572, 6, OWL_D)

# the careful stream of steamed milk
curve([(628, 490), (606, 566), (592, 646), (588, 700)], 7, FOAM)
curve([(628, 490), (606, 566), (592, 646), (588, 700)], 3, WHITE)
ellipse(588, 706, 26, 10, FOAM)                            # splash ripple
arc(588, 708, 44, 15, 10, 170, 5, mix(FOAM, COFFEE, 0.35))

# ------------------------------------------------------------------ the mug
# big foreground mug so the crooked heart reads at a glance
ellipse(588, 968, 252, 34, mix(WOOD_D, INK, 0.3))          # saucer shadow
ellipse(588, 950, 258, 40, PAPER)                          # saucer
ellipse(588, 944, 258, 38, CREAM)
ellipse(588, 942, 196, 27, mix(CREAM, WOOD_L, 0.3))
arc(806, 826, 62, 76, -82, 82, 26, CORAL)                  # handle
arc(806, 826, 62, 76, -82, 82, 13, mix(CORAL, WHITE, 0.25))
mug = smooth_closed([(396, 716), (780, 716), (762, 902), (700, 946),
                     (476, 946), (414, 902)], 12)
poly([(x, y + 8) for x, y in mug], mix(CORAL, INK, 0.22))
poly(mug, CORAL)
ellipse(470, 824, 40, 104, mix(CORAL, WHITE, 0.28))        # mug shine
# polka dots on the mug
for dx, dy in [(520, 872), (612, 896), (696, 862), (566, 816), (668, 800)]:
    ellipse(dx, dy, 15, 15, mix(CORAL, WHITE, 0.55))
# coffee surface
ellipse(588, 716, 196, 52, mix(CORAL, INK, 0.3))           # rim shadow
ellipse(588, 712, 196, 52, CREAM)                          # rim
ellipse(588, 712, 178, 44, COFFEE)
ellipse(588, 712, 160, 37, mix(COFFEE, COFFEE_D, 0.35))
# crema swirls
arc(500, 706, 52, 14, 160, 350, 6, mix(COFFEE, FOAM, 0.4))
arc(684, 722, 46, 12, 20, 200, 6, mix(COFFEE, FOAM, 0.4))

# THE crooked heart: one huge lobe, one shy little lobe, tilted, with a
# wobbly tail that wandered off -- her first latte art, and she's proud
heart = []
for i in range(90):
    t = 2 * math.pi * i / 90
    hx = 16 * math.sin(t) ** 3
    hy = (13 * math.cos(t) - 5 * math.cos(2 * t)
          - 2 * math.cos(3 * t) - math.cos(4 * t))
    # squash vertically to sit on the coffee surface, stretch the left
    # lobe, pinch the right, then tilt the whole thing
    sx = 7.2 if hx < 0 else 4.0
    x, y = hx * sx, -hy * 2.35
    a = math.radians(-14)
    heart.append((576 + x * math.cos(a) - y * math.sin(a),
                  714 + x * math.sin(a) + y * math.cos(a)))
poly(heart, FOAM)
# foam highlight + the runaway drip tail
ellipse(516, 690, 22, 7, WHITE)
curve([(612, 742), (648, 752), (678, 748)], 7, FOAM)
ellipse(690, 746, 10, 6, FOAM)
ellipse(486, 730, 12, 6, FOAM)

# steam curls, one shaped almost like a sleepy question mark
for sx, phase in [(466, 0), (700, 3.6)]:
    pts = [(sx + 18 * math.sin(phase + k / 6 * 3.6), 662 - k * 21)
           for k in range(7)]
    curve(pts, 6, mix(FOAM, C("#9fc6c2"), 0.45))
    curve(pts, 3, mix(FOAM, C("#cfe8e4"), 0.3))

# sparkles of quiet triumph + drifting dust in the bulb light
for sx, sy, sr in [(862, 470, 24), (352, 168, 20), (700, 640, 18), (240, 640, 16)]:
    sparkle(sx, sy, sr, GOLD)
for _ in range(46):
    ellipse(rng.uniform(340, 990), rng.uniform(120, 780),
            rng.uniform(2, 4.5), rng.uniform(2, 4.5), mix(GOLD, WALL_T, 0.55))


# ------------------------------------------------------------------ output
def downsample():
    out = bytearray(1024 * 1024 * 3)
    row = W * 3
    for y in range(1024):
        r0, r1, o = 2 * y * row, 2 * y * row + row, y * 1024 * 3
        for x in range(1024):
            i0, i1, j = r0 + x * 6, r1 + x * 6, o + x * 3
            out[j] = (img[i0] + img[i0 + 3] + img[i1] + img[i1 + 3]) >> 2
            out[j + 1] = (img[i0 + 1] + img[i0 + 4] + img[i1 + 1] + img[i1 + 4]) >> 2
            out[j + 2] = (img[i0 + 2] + img[i0 + 5] + img[i1 + 2] + img[i1 + 5]) >> 2
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = 1024 * 3
    for y in range(1024):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n"
                 + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
                 + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
                 + chunk(b"IEND", b""))


def main():
    try:
        os.makedirs("/output", exist_ok=True)
        out = "/output/entry.png"
    except OSError:
        os.makedirs("output", exist_ok=True)
        out = "output/entry.png"
    write_png(out, downsample())
    print("wrote", out)


if __name__ == "__main__":
    main()
