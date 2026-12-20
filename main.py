#!/usr/bin/env python3
"""World's Worst Guard Dog: The Snack Heist.

A wordless comedy picture, drawn from scratch with nothing but the
Python standard library: a tiny signed-distance rasteriser paints the
scene into an RGB buffer, and a hand-rolled PNG encoder writes it out.

The gag: a big, dopey, badge-wearing guard dog is not guarding the
kitchen at all. Tail wagging, tongue out, chest puffed with pride, he
is tipping the cookie jar over so a smug little raccoon standing on
the counter can fill its loot sack. No words anywhere -- the faces
and poses carry the joke.

Output: $MAKEFUN_OUTPUT_DIR/entry.png, defaulting to /output/entry.png
(1024x1024, well under 1 MiB).
"""

import math
import os
import struct
import zlib

W = H = 1024
INK = (43, 32, 48)  # warm near-black used for every outline


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 3)

    def blend(self, x, y, color, a):
        if a <= 0.0 or x < 0 or y < 0 or x >= self.w or y >= self.h:
            return
        if a > 1.0:
            a = 1.0
        i = (y * self.w + x) * 3
        b = self.buf
        ia = 1.0 - a
        b[i] = int(color[0] * a + b[i] * ia)
        b[i + 1] = int(color[1] * a + b[i + 1] * ia)
        b[i + 2] = int(color[2] * a + b[i + 2] * ia)

    def paint(self, bbox, dist_fn, color, alpha=1.0):
        """Fill where dist_fn(x, y) < 0, anti-aliased by signed distance."""
        x0 = max(0, int(math.floor(bbox[0])))
        y0 = max(0, int(math.floor(bbox[1])))
        x1 = min(self.w - 1, int(math.ceil(bbox[2])))
        y1 = min(self.h - 1, int(math.ceil(bbox[3])))
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                d = dist_fn(x + 0.5, y + 0.5)
                if d < 0.5:
                    self.blend(x, y, color, alpha * (0.5 - d if d > -0.5 else 1.0))

    # -- primitives -------------------------------------------------------
    def ellipse(self, cx, cy, rx, ry, color, rot=0.0, alpha=1.0):
        c, s = math.cos(rot), math.sin(rot)
        m = min(rx, ry)
        r = max(rx, ry) + 2

        def dist(x, y):
            dx, dy = x - cx, y - cy
            u = (dx * c + dy * s) / rx
            v = (-dx * s + dy * c) / ry
            return (math.sqrt(u * u + v * v) - 1.0) * m

        self.paint((cx - r, cy - r, cx + r, cy + r), dist, color, alpha)

    def ellipse_o(self, cx, cy, rx, ry, color, rot=0.0, wdt=7.0, alpha=1.0):
        self.ellipse(cx, cy, rx + wdt, ry + wdt, INK, rot, alpha)
        self.ellipse(cx, cy, rx, ry, color, rot, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, 0.0, alpha)

    def circle_o(self, cx, cy, r, color, wdt=6.0, alpha=1.0):
        self.ellipse_o(cx, cy, r, r, color, 0.0, wdt, alpha)

    def capsule(self, ax, ay, bx, by, r, color, alpha=1.0):
        vx, vy = bx - ax, by - ay
        vv = vx * vx + vy * vy or 1.0

        def dist(x, y):
            t = ((x - ax) * vx + (y - ay) * vy) / vv
            t = 0.0 if t < 0 else (1.0 if t > 1 else t)
            dx, dy = x - (ax + t * vx), y - (ay + t * vy)
            return math.sqrt(dx * dx + dy * dy) - r

        self.paint((min(ax, bx) - r - 2, min(ay, by) - r - 2,
                    max(ax, bx) + r + 2, max(ay, by) + r + 2), dist, color, alpha)

    def capsule_o(self, ax, ay, bx, by, r, color, wdt=7.0, alpha=1.0):
        self.capsule(ax, ay, bx, by, r + wdt, INK, alpha)
        self.capsule(ax, ay, bx, by, r, color, alpha)

    def polyline(self, pts, r, color, alpha=1.0):
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            self.capsule(ax, ay, bx, by, r, color, alpha)

    def polyline_o(self, pts, r, color, wdt=7.0, alpha=1.0):
        self.polyline(pts, r + wdt, INK, alpha)
        self.polyline(pts, r, color, alpha)

    def polygon(self, pts, color, alpha=1.0):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        n = len(pts)

        def dist(x, y):
            inside = False
            best = 1e18
            for i in range(n):
                ax, ay = pts[i]
                bx, by = pts[(i + 1) % n]
                if (ay > y) != (by > y):
                    if x < ax + (y - ay) * (bx - ax) / (by - ay):
                        inside = not inside
                vx, vy = bx - ax, by - ay
                vv = vx * vx + vy * vy or 1.0
                t = ((x - ax) * vx + (y - ay) * vy) / vv
                t = 0.0 if t < 0 else (1.0 if t > 1 else t)
                dx, dy = x - (ax + t * vx), y - (ay + t * vy)
                d2 = dx * dx + dy * dy
                if d2 < best:
                    best = d2
            d = math.sqrt(best)
            return -d if inside else d

        self.paint((min(xs) - 2, min(ys) - 2, max(xs) + 2, max(ys) + 2),
                   dist, color, alpha)

    def polygon_o(self, pts, color, wdt=7.0, alpha=1.0):
        self.polygon(pts, color, alpha)
        ring = pts + [pts[0]]
        self.polyline(ring, wdt / 2.0, INK, alpha)

    def rrect(self, x0, y0, x1, y1, rad, color, alpha=1.0):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        hx, hy = (x1 - x0) / 2 - rad, (y1 - y0) / 2 - rad

        def dist(x, y):
            qx = abs(x - cx) - hx
            qy = abs(y - cy) - hy
            ox, oy = max(qx, 0.0), max(qy, 0.0)
            return math.sqrt(ox * ox + oy * oy) + min(max(qx, qy), 0.0) - rad

        self.paint((x0 - 2, y0 - 2, x1 + 2, y1 + 2), dist, color, alpha)

    def rrect_o(self, x0, y0, x1, y1, rad, color, wdt=7.0, alpha=1.0):
        self.rrect(x0 - wdt, y0 - wdt, x1 + wdt, y1 + wdt, rad + wdt, INK, alpha)
        self.rrect(x0, y0, x1, y1, rad, color, alpha)

    def arc(self, cx, cy, r, a0, a1, wdt, color, alpha=1.0, ry=None):
        steps = max(8, int(abs(a1 - a0) * r / 6))
        pts = [(cx + r * math.cos(a0 + (a1 - a0) * i / steps),
                cy + (ry or r) * math.sin(a0 + (a1 - a0) * i / steps))
               for i in range(steps + 1)]
        self.polyline(pts, wdt, color, alpha)


def star_pts(cx, cy, r_out, r_in, rot=-math.pi / 2):
    pts = []
    for i in range(10):
        r = r_out if i % 2 == 0 else r_in
        a = rot + i * math.pi / 5
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def heart_pts(cx, cy, s):
    pts = []
    for i in range(40):
        t = i / 40 * 2 * math.pi
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * s, cy - y * s))
    return pts


def cookie(cv, cx, cy, r, rot=0.0):
    cv.circle_o(cx, cy, r, (216, 154, 84), 5)
    chips = [(-0.4, -0.3), (0.35, -0.45), (0.05, 0.1), (-0.45, 0.4),
             (0.5, 0.35), (-0.05, -0.65), (0.15, 0.6)]
    c, s = math.cos(rot), math.sin(rot)
    for ux, uy in chips:
        cv.circle(cx + (ux * c - uy * s) * r, cy + (ux * s + uy * c) * r,
                  max(3.0, r * 0.14), (96, 54, 32))


# ------------------------------------------------------------------- scene
def draw():
    cv = Canvas(W, H)

    # night kitchen wall, warm teal gradient
    for y in range(H):
        t = y / H
        col = (int(38 + 30 * t), int(92 + 42 * t), int(110 + 38 * t))
        cv.rrect(0, y, W, y + 1, 0, col)
    # subtle wall tiles
    for gx in range(0, W + 1, 128):
        cv.capsule(gx, 0, gx, 610, 2, (255, 255, 255), 0.07)
    for gy in range(0, 611, 128):
        cv.capsule(0, gy, W, gy, 2, (255, 255, 255), 0.07)

    # round window, moon and stars (top right, behind the raccoon)
    cv.circle_o(858, 158, 118, (24, 38, 78), 10)
    cv.circle(902, 116, 40, (250, 232, 160))
    cv.circle(884, 104, 36, (24, 38, 78))
    for sx, sy, sr in [(790, 96, 5), (826, 196, 4), (946, 206, 5),
                       (768, 170, 3), (880, 238, 4)]:
        cv.polygon(star_pts(sx, sy, sr * 2.2, sr * 0.9), (255, 244, 190))
    cv.capsule(858, 44, 858, 272, 6, INK)
    cv.capsule(744, 158, 972, 158, 6, INK)

    # shelf with plain jars (top left, no labels -- wordless!)
    cv.rrect_o(52, 238, 330, 262, 8, (146, 96, 58), 6)
    for jx, jw, jh, jc in [(84, 56, 92, (232, 120, 92)), (162, 48, 70, (250, 196, 84)),
                           (232, 62, 104, (120, 200, 170))]:
        cv.rrect_o(jx, 238 - jh, jx + jw, 238, 12, jc, 6)
        cv.rrect_o(jx - 4, 238 - jh - 18, jx + jw + 4, 238 - jh + 4, 8,
                   (90, 58, 40), 5)
        cookie(cv, jx + jw / 2, 238 - jh / 2, min(jw, jh) * 0.3)

    # hanging lamp and its warm pool of light
    cv.capsule(560, 0, 560, 84, 5, INK)
    cv.polygon_o([(492, 168), (628, 168), (584, 80), (536, 80)],
                 (238, 92, 84), 6)
    cv.circle_o(560, 176, 26, (255, 226, 140), 5)
    cv.ellipse(560, 470, 430, 360, (255, 214, 130), 0, 0.10)
    cv.ellipse(560, 440, 300, 250, (255, 224, 150), 0, 0.10)

    # floor with checker tiles
    cv.rrect(0, 902, W, H, 0, (232, 214, 188))
    for row in range(2):
        for col_i in range(8):
            if (row + col_i) % 2 == 0:
                cv.rrect(col_i * 128, 902 + row * 61, col_i * 128 + 128,
                         902 + row * 61 + 61, 0, (198, 168, 140))
    cv.capsule(0, 902, W, 902, 5, INK)

    # counter: wooden slab over teal cabinets
    cv.rrect_o(-10, 640, 1034, 912, 4, (44, 112, 120), 7)
    for dx in (36, 286, 536, 786):
        cv.rrect_o(dx, 676, dx + 204, 876, 14, (56, 132, 140), 6)
        cv.circle_o(dx + 102, 706, 11, (250, 196, 84), 4)
    cv.rrect_o(-14, 596, 1038, 646, 10, (176, 116, 70), 7)
    cv.rrect(-14, 596, 1038, 614, 8, (204, 142, 88))

    # snacks already raided on the counter
    # cookie stack + a spilled trail heading right
    cookie(cv, 348, 578, 34)
    cookie(cv, 356, 552, 32, 0.7)
    cookie(cv, 440, 584, 24, 1.9)
    cookie(cv, 520, 590, 20, 0.4)
    cookie(cv, 958, 580, 26, 2.6)
    for cx, cy in [(486, 602), (566, 600), (640, 604), (920, 604), (150, 610)]:
        cv.circle(cx, cy, 5, (150, 96, 52))

    # ---------------------------------------------------------- raccoon
    # striped tail curling up behind him
    tail = [(884, 580), (950, 560), (982, 492), (966, 408), (916, 362)]
    cv.polyline_o(tail, 40, (148, 156, 168), 7)
    for tx, ty, ta in [(958, 528, 0.5), (976, 452, 0.1), (944, 388, -0.6)]:
        cv.capsule(tx - 34 * math.cos(ta), ty - 34 * math.sin(ta),
                    tx + 34 * math.cos(ta), ty + 34 * math.sin(ta),
                    17, (74, 80, 96))
    # body and feet on the counter
    cv.ellipse_o(818, 512, 92, 104, (148, 156, 168), 0, 7)
    cv.ellipse(818, 540, 56, 66, (226, 230, 236))
    cv.ellipse_o(762, 606, 34, 17, (96, 102, 116), 0, 6)
    cv.ellipse_o(872, 606, 34, 17, (96, 102, 116), 0, 6)
    # ears
    cv.polygon_o([(742, 356), (726, 282), (796, 320)], (120, 128, 142), 6)
    cv.polygon_o([(894, 356), (910, 282), (840, 320)], (120, 128, 142), 6)
    cv.polygon([(748, 340), (740, 302), (780, 326)], (250, 178, 188))
    cv.polygon([(888, 340), (896, 302), (856, 326)], (250, 178, 188))
    # head
    cv.ellipse_o(818, 398, 96, 88, (164, 172, 184), 0, 7)
    # bandit mask
    cv.ellipse(818, 392, 88, 40, (52, 56, 72), -0.04)
    cv.ellipse(818, 452, 52, 38, (240, 242, 246))  # muzzle
    # smug half-lidded eyes, glancing at the loot
    for ex in (782, 854):
        cv.ellipse_o(ex, 390, 19, 21, (255, 255, 255), 0, 4)
        cv.circle(ex - 6, 394, 9, INK)
        cv.circle(ex - 9, 390, 3, (255, 255, 255))
        cv.capsule(ex - 20, 376, ex + 20, 372, 7, (52, 56, 72))
    cv.ellipse_o(818, 434, 15, 11, (40, 34, 44), 0, 4)  # nose
    cv.arc(818, 446, 30, 0.25, math.pi - 0.9, 6, INK)  # smug grin
    cv.ellipse(748, 440, 18, 12, (250, 150, 160), 0, 0.65)
    cv.ellipse(888, 440, 18, 12, (250, 150, 160), 0, 0.65)
    # loot sack in front of him, already overflowing, both paws gripping it
    sack = [(648, 620), (630, 522), (668, 462), (764, 462), (802, 522),
            (784, 618)]
    cv.polygon_o(sack, (176, 122, 72), 7)
    cv.ellipse_o(716, 466, 62, 20, (140, 94, 52), 0, 6)
    cookie(cv, 688, 458, 30, 0.5)
    cookie(cv, 742, 452, 28, 2.2)
    cv.circle_o(716, 434, 17, (226, 44, 66), 5)       # candy
    cv.polygon_o([(692, 434), (664, 418), (668, 450)], (250, 196, 84), 4)
    cv.polygon_o([(740, 434), (768, 418), (764, 450)], (250, 196, 84), 4)
    cv.ellipse(716, 552, 46, 36, (196, 142, 88))       # sack belly patch
    cv.capsule_o(812, 536, 790, 562, 20, (130, 138, 152), 6)  # gripping paw
    cv.circle_o(786, 568, 23, (96, 102, 116), 6)
    cv.circle_o(650, 568, 23, (96, 102, 116), 6)              # other paw

    # -------------------------------------------------------------- dog
    # wagging tail, with motion arcs
    cv.polyline_o([(238, 780), (148, 762), (94, 694), (100, 612)],
                  34, (232, 164, 84), 7)
    cv.circle_o(102, 604, 36, (250, 226, 180), 6)
    for rr in (72, 108):
        cv.arc(168, 668, rr, math.pi * 0.78, math.pi * 1.18, 6,
               (255, 255, 255), 0.65)
    # legs and big feet
    cv.capsule_o(306, 820, 292, 936, 44, (232, 164, 84), 7)
    cv.capsule_o(474, 820, 492, 936, 44, (232, 164, 84), 7)
    cv.ellipse_o(282, 958, 66, 34, (250, 226, 180), 0, 7)
    cv.ellipse_o(502, 958, 66, 34, (250, 226, 180), 0, 7)
    for tx in (252, 288, 472, 508):
        cv.capsule(tx, 936, tx, 962, 5, INK)
    # body, puffed up with pride
    cv.ellipse_o(392, 714, 176, 218, (240, 178, 96), 0, 8)
    cv.ellipse(392, 756, 112, 158, (252, 232, 196))
    # left arm: waving hello at his accomplice, paw pad to the viewer
    cv.capsule_o(248, 648, 192, 548, 40, (240, 178, 96), 7)
    cv.ellipse_o(186, 504, 46, 54, (250, 226, 180), -0.15, 7)
    cv.ellipse(186, 522, 24, 19, (240, 150, 158), -0.15)   # main pad
    for tx, ty in [(150, 474), (176, 460), (204, 462), (226, 482)]:
        cv.ellipse(tx, ty, 11, 15, (240, 150, 158), -0.15)  # toe beans
    for rr in (78, 112):
        cv.arc(186, 504, rr, math.pi * 1.08, math.pi * 1.42, 6,
               (255, 255, 255), 0.7)
    # right arm reaching up to tip the jar over the sack
    cv.capsule_o(528, 640, 622, 512, 42, (240, 178, 96), 7)

    # floppy ears
    cv.ellipse_o(238, 372, 56, 128, (176, 108, 56), 0.28, 7)
    cv.ellipse_o(540, 372, 56, 128, (176, 108, 56), -0.28, 7)
    cv.ellipse(244, 392, 30, 92, (202, 136, 76), 0.28)
    cv.ellipse(534, 392, 30, 92, (202, 136, 76), -0.28)
    # head
    cv.ellipse_o(389, 356, 158, 146, (240, 178, 96), 0, 8)
    cv.ellipse(389, 300, 118, 84, (248, 198, 124))  # forehead sheen
    # guard cap, tilted at a jaunty angle, gold star badge
    cap = []
    for i in range(21):
        a = math.pi + i / 20 * math.pi
        x, y = 118 * math.cos(a), 92 * math.sin(a)
        ca, sa = math.cos(-0.16), math.sin(-0.16)
        cap.append((389 + x * ca - y * sa, 252 + x * sa + y * ca))
    cv.polygon_o(cap + [(507, 252), (271, 252)], (44, 64, 128), 7)
    cv.ellipse_o(389, 258, 146, 30, (34, 50, 104), -0.16, 7)  # brim
    cv.polygon_o(star_pts(389, 196, 30, 13), (250, 196, 64), 4)
    # dopey proud eyes, looking up at his partner in crime
    for ex in (322, 452):
        cv.ellipse_o(ex, 348, 34, 40, (255, 255, 255), 0, 6)
        cv.circle(ex + 13, 334, 16, INK)
        cv.circle(ex + 18, 327, 6, (255, 255, 255))
        cv.circle(ex + 6, 344, 3, (255, 255, 255))
    cv.arc(322, 296, 40, math.pi * 1.12, math.pi * 1.78, 9, (120, 72, 36))
    cv.arc(452, 292, 40, math.pi * 1.18, math.pi * 1.84, 9, (120, 72, 36))
    # muzzle, huge open grin, tongue lolling out
    cv.ellipse_o(389, 446, 104, 76, (252, 232, 196), 0, 7)
    cv.ellipse(389, 472, 66, 46, (112, 40, 48))          # open mouth
    cv.rrect(368, 434, 410, 458, 8, (255, 255, 255))     # two front teeth
    cv.capsule(389, 436, 389, 456, 4, (210, 210, 216))
    cv.ellipse_o(404, 512, 34, 42, (250, 128, 152), 0.18, 6)  # tongue
    cv.capsule(400, 484, 408, 532, 5, (226, 96, 124))
    cv.ellipse_o(389, 408, 34, 25, (52, 40, 48), 0, 6)  # nose
    cv.ellipse(376, 400, 12, 7, (255, 255, 255), -0.4, 0.8)
    cv.ellipse(272, 438, 28, 18, (250, 140, 150), 0, 0.6)   # blush
    cv.ellipse(506, 438, 28, 18, (250, 140, 150), 0, 0.6)
    # freckles
    for fx, fy in [(316, 436), (334, 448), (462, 436), (444, 448)]:
        cv.circle(fx, fy, 4, (176, 108, 56))

    # collar with a star badge -- he IS the guard dog, after all
    cv.arc(389, 516, 126, 0.15 * math.pi, 0.85 * math.pi, 17,
           (214, 52, 64), 1.0, ry=84)
    cv.arc(389, 516, 136, 0.15 * math.pi, 0.85 * math.pi, 5, INK, 1.0, ry=94)
    cv.arc(389, 516, 116, 0.15 * math.pi, 0.85 * math.pi, 5, INK, 1.0, ry=74)
    cv.polygon_o(star_pts(389, 616, 36, 16), (250, 196, 64), 5)

    # the cookie jar, tipped mouth-down over the sack by his paw
    jar = [(566, 422), (628, 512), (734, 448), (672, 358)]
    cv.polygon_o(jar, (196, 228, 244), 7, 0.92)
    cookie(cv, 632, 446, 32, 0.9)
    cookie(cv, 676, 408, 28, 2.4)
    cv.capsule(672, 358, 734, 448, 17, INK)                    # jar rim
    cv.capsule(672, 358, 734, 448, 11, (150, 200, 226))
    cv.capsule(596, 442, 646, 376, 9, (255, 255, 255), 0.65)  # glass shine
    cv.circle_o(606, 502, 44, (250, 226, 180), 7)          # his paw on the jar
    for fx in (-24, 0, 24):
        cv.arc(606 + fx, 488, 14, math.pi, 2 * math.pi, 5, INK)
    # lid flying off, cookies tumbling out of the mouth into the sack
    cv.ellipse_o(664, 306, 44, 19, (214, 52, 64), 0.7, 6)
    cv.arc(664, 306, 66, -2.9, -2.0, 6, (255, 255, 255), 0.8)
    cookie(cv, 724, 462, 23, 1.2)
    cv.circle(700, 500, 6, (150, 96, 52))
    cv.circle(748, 494, 5, (150, 96, 52))

    # raided snacks in the foreground corners of the counter
    # cupcake, front left
    cv.polygon_o([(30, 632), (44, 574), (112, 574), (126, 632)],
                 (96, 150, 220), 6)
    for sx in (58, 78, 98):
        cv.capsule(sx - 5, 628, sx, 580, 5, (255, 255, 255), 0.55)
    cv.circle_o(54, 570, 28, (250, 150, 180), 6)
    cv.circle_o(102, 570, 28, (250, 150, 180), 6)
    cv.circle_o(78, 544, 30, (252, 170, 196), 6)
    cv.circle_o(78, 512, 14, (226, 44, 66), 5)
    cv.capsule(78, 500, 90, 484, 4, (70, 140, 70))
    # cheese wedge, front right
    cv.polygon_o([(868, 632), (994, 632), (994, 534)], (250, 196, 64), 6)
    for hx, hy, hr in [(950, 602, 14), (972, 568, 10), (916, 618, 9)]:
        cv.circle(hx, hy, hr, (226, 164, 40))

    # hearts and sparkles: pure, clueless devotion to the heist
    cv.polygon_o(heart_pts(150, 356, 2.6), (250, 110, 140), 5)
    cv.polygon_o(heart_pts(656, 216, 1.9), (250, 110, 140), 5)
    cv.polygon_o(heart_pts(96, 470, 1.6), (252, 150, 170), 5)
    for sx, sy, sr in [(586, 300, 16), (700, 160, 13), (206, 196, 12),
                       (936, 330, 12)]:
        cv.polygon(star_pts(sx, sy, sr, sr * 0.38, -math.pi / 2),
                   (255, 232, 140))

    return cv


# --------------------------------------------------------------------- png
def write_png(cv, path):
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)
        raw += cv.buf[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        return out + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(draw(), path)
    print(f"wrote {path} ({W}x{H}, {size} bytes)")


if __name__ == "__main__":
    main()
