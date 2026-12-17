#!/usr/bin/env python3
"""Sleepy owl barista pouring a hilariously crooked latte heart.

Stdlib-only procedural renderer: draws at 2048x2048 (2x supersample),
box-downsamples to 1024x1024, writes PNG via zlib/struct.
Output: $MAKEFUN_OUTPUT_DIR/entry.png or /output/entry.png
"""
import math
import os
import struct
import zlib

S = 2            # supersample factor
W = 1024 * S
H = 1024 * S

# ---------- palette ----------
INK      = (74, 44, 28)      # warm dark-brown outline
WALL     = (250, 231, 199)   # morning cream
WALL_LO  = (243, 214, 172)
WINDOW   = (255, 243, 205)
SKY      = (255, 226, 158)
SUN      = (255, 196, 64)
SUN_CORE = (255, 222, 110)
WOOD     = (166, 106, 62)
WOOD_DK  = (138, 84, 46)
OWL      = (150, 96, 58)     # warm brown feathers
OWL_DK   = (118, 72, 42)
OWL_LT   = (178, 124, 80)
FACE     = (250, 232, 200)
BELLY    = (252, 238, 210)
CHEEK    = (244, 150, 130)
BEAK     = (240, 140, 44)
IRIS     = (232, 150, 32)
APRON    = (38, 138, 130)    # teal
APRON_DK = (26, 106, 100)
APRON_LT = (84, 176, 166)
STEEL    = (196, 206, 214)
STEEL_DK = (140, 152, 162)
STEEL_LT = (232, 240, 244)
MILK     = (255, 252, 244)
MUG      = (196, 74, 52)     # terracotta
MUG_DK   = (158, 54, 38)
MUG_LT   = (222, 110, 82)
COFFEE   = (92, 52, 30)
COFFEE_LT= (122, 74, 42)
CREAM    = (255, 246, 224)
LAMP     = (52, 110, 104)
GLOW     = (255, 214, 120)
WHITE    = (255, 255, 255)
BLACK    = (40, 26, 18)


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def blend_row(self, y, x0, x1, color, alpha=1.0):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0); x1 = min(W - 1, x1)
        if x1 < x0:
            return
        base = (y * W + x0) * 3
        n = x1 - x0 + 1
        r, g, b = color
        if alpha >= 1.0:
            self.px[base:base + n * 3] = bytes((r, g, b)) * n
        else:
            ia = 1.0 - alpha
            px = self.px
            for i in range(base, base + n * 3, 3):
                px[i]     = int(r * alpha + px[i] * ia)
                px[i + 1] = int(g * alpha + px[i + 1] * ia)
                px[i + 2] = int(b * alpha + px[i + 2] * ia)

    def rect(self, x0, y0, x1, y1, color, alpha=1.0):
        for y in range(int(y0 * S), int(y1 * S) + 1):
            self.blend_row(y, int(x0 * S), int(x1 * S), color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.blend_row(y, int(cx - dx), int(cx + dx), color, alpha)

    def ellipse_out(self, cx, cy, rx, ry, color, outline=INK, ow=6):
        self.ellipse(cx, cy, rx + ow, ry + ow, outline)
        self.ellipse(cx, cy, rx, ry, color)

    def poly(self, pts, color, alpha=1.0):
        pts = [(x * S, y * S) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.blend_row(y, int(xs[i]), int(xs[i + 1]), color, alpha)

    def disc(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def line(self, p1, p2, width, color, alpha=1.0):
        """Thick segment with round caps (stamped discs)."""
        x1, y1 = p1; x2, y2 = p2
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist / max(1.0, width * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.disc(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                      width / 2, color, alpha)

    def polyline(self, pts, width, color, alpha=1.0, close=False):
        seq = list(pts) + ([pts[0]] if close else [])
        for a, b in zip(seq, seq[1:]):
            self.line(a, b, width, color, alpha)

    def bezier(self, p0, p1, p2, p3, width, color, alpha=1.0, taper=1.0):
        prev = p0
        steps = 60
        for i in range(1, steps + 1):
            t = i / steps
            mt = 1 - t
            x = (mt**3 * p0[0] + 3 * mt * mt * t * p1[0]
                 + 3 * mt * t * t * p2[0] + t**3 * p3[0])
            y = (mt**3 * p0[1] + 3 * mt * mt * t * p1[1]
                 + 3 * mt * t * t * p2[1] + t**3 * p3[1])
            w = width * (1 - (1 - taper) * t)
            self.line(prev, (x, y), w, color, alpha)
            prev = (x, y)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=1.0):
        steps = max(8, int(abs(a1 - a0) * 40))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.line(prev, p, width, color, alpha)
            prev = p

    def rrect(self, x0, y0, x1, y1, r, color, alpha=1.0):
        self.rect(x0 + r, y0, x1 - r, y1, color, alpha)
        self.rect(x0, y0 + r, x1, y1 - r, color, alpha)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.disc(cx, cy, r, color, alpha)


def blob(cx, cy, rx, ry, wobble=0.0, phase=0.0, n=48):
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        k = 1 + wobble * math.sin(3 * a + phase)
        pts.append((cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)))
    return pts


def draw():
    c = Canvas()

    # ---------- background: cozy morning cafe ----------
    c.rect(0, 0, 1024, 1024, WALL)
    c.rect(0, 620, 1024, 1024, WALL_LO)

    # arched window behind, upper right
    win = [(600, 470), (600, 240)]
    for i in range(25):
        a = math.pi - math.pi * i / 24
        win.append((760 + 160 * math.cos(a), 240 - 150 * math.sin(a)))
    win.append((920, 470))
    c.poly([(x, y) for x, y in win], INK)  # frame shadow pass scaled below
    win_in = [(618, 470), (618, 248)]
    for i in range(25):
        a = math.pi - math.pi * i / 24
        win_in.append((760 + 142 * math.cos(a), 248 - 132 * math.sin(a)))
    win_in.append((902, 470))
    c.poly(win_in, SKY)
    # sun + soft rays
    for ang in (-0.9, -0.45, 0.0, 0.45, 0.9):
        c.line((812, 205),
               (812 + 190 * math.sin(ang), 205 + 190 * math.cos(ang)),
               26, GLOW, alpha=0.35)
    c.disc(812, 205, 62, SUN)
    c.disc(812, 205, 46, SUN_CORE)
    # window muntins + sill
    c.line((760, 112), (760, 470), 12, INK)
    c.line((618, 330), (902, 330), 12, INK)
    c.rrect(588, 462, 932, 492, 10, WOOD_DK)
    # tiny plant on sill
    c.poly([(842, 462), (850, 428), (886, 428), (894, 462)], MUG)
    for dx, dy in ((-16, -34), (0, -46), (16, -34)):
        c.ellipse(868 + dx, 428 + dy, 13, 22, (86, 150, 92))

    # hanging lamps
    for lx in (128, 952):
        c.line((lx, 0), (lx, 92), 7, INK)
        c.disc(lx, 150, 58, GLOW, alpha=0.30)
        c.poly([(lx - 52, 150), (lx + 52, 150), (lx + 24, 92), (lx - 24, 92)], LAMP)
        c.polyline([(lx - 52, 150), (lx + 52, 150), (lx + 24, 92), (lx - 24, 92)],
                   7, INK, close=True)
        c.disc(lx, 156, 17, GLOW)
        c.disc(lx, 156, 10, SUN_CORE)

    # wall picture (tiny coffee cup doodle, no text)
    c.rrect(38, 340, 152, 456, 8, WOOD_DK)
    c.rrect(50, 352, 140, 444, 6, CREAM)
    c.rrect(68, 388, 114, 422, 8, MUG)
    c.arc(120, 405, 13, 12, -1.2, 1.2, 6, MUG_DK)
    c.bezier((82, 378), (74, 366), (90, 360), (82, 348), 5, STEEL_DK)
    c.bezier((102, 378), (94, 366), (110, 360), (102, 348), 5, STEEL_DK)

    # ---------- table ----------
    c.rect(0, 812, 1024, 1024, WOOD)
    c.rect(0, 812, 1024, 836, WOOD_DK)
    for gy in (880, 940, 995):
        c.line((0, gy), (1024, gy - 6), 5, WOOD_DK, alpha=0.55)
    # soft shadows
    c.ellipse(360, 848, 250, 34, WOOD_DK, alpha=0.45)
    c.ellipse(768, 962, 210, 30, WOOD_DK, alpha=0.45)

    # ---------- owl body ----------
    # ear tufts + ruffled spikes (behind head)
    tufts = [((218, 308), (176, 192), (284, 240)),
             ((492, 308), (540, 190), (430, 238)),
             ((338, 240), (326, 196), (364, 228))]
    for tri in tufts:
        c.poly(list(tri), OWL_DK)
        c.polyline(list(tri), 8, INK, close=True)
    # body
    c.ellipse_out(355, 540, 232, 292, OWL, ow=7)
    # feather scallops on sides
    for sx, sy in ((168, 470), (160, 560), (178, 650),
                   (542, 470), (550, 560), (532, 650)):
        c.arc(sx, sy, 34, 26, 0.15 * math.pi, 0.85 * math.pi, 7, OWL_DK, alpha=0.7)
    # belly
    c.ellipse(355, 650, 152, 185, BELLY)
    for row, yy in enumerate((600, 660, 720)):
        for xx in (285, 355, 425):
            if row == 1 and xx == 355:
                continue
            c.arc(xx, yy, 26, 18, 0.15 * math.pi, 0.85 * math.pi, 6,
                  (222, 190, 150), alpha=0.8)

    # face disc (two overlapping lobes, owl-style)
    c.ellipse(278, 392, 108, 118, FACE)
    c.ellipse(438, 392, 108, 118, FACE)
    c.ellipse(358, 452, 120, 92, FACE)
    # brow V between eyes
    c.polyline([(300, 300), (358, 348), (416, 300)], 9, OWL_DK, alpha=0.85)

    # cheeks
    c.ellipse(212, 478, 42, 26, CHEEK, alpha=0.75)
    c.ellipse(508, 478, 42, 26, CHEEK, alpha=0.75)

    # ---- left eye: HALF-SHUT, heavy lid ----
    c.ellipse_out(278, 398, 56, 58, WHITE, ow=6)
    c.disc(286, 416, 30, IRIS)
    c.disc(288, 420, 15, BLACK)
    c.disc(280, 408, 6, WHITE)
    # heavy eyelid covering top 60%
    lid = []
    for i in range(25):
        a = math.pi + math.pi * i / 24          # top half arc
        lid.append((278 + 58 * math.cos(a), 398 + 60 * math.sin(a)))
    lid += [(336, 414), (300, 428), (262, 424), (220, 410)]
    c.poly(lid, OWL_LT)
    c.bezier((220, 410), (262, 430), (300, 432), (336, 414), 10, INK)
    # droopy lash ticks
    for lx, ly in ((238, 424), (278, 434), (318, 426)):
        c.line((lx, ly), (lx - 3, ly + 14), 6, INK)

    # ---- right eye: WIDE OPEN, concentrating on the mug ----
    c.ellipse_out(438, 398, 56, 58, WHITE, ow=6)
    c.disc(456, 414, 32, IRIS)
    c.disc(460, 418, 16, BLACK)
    c.disc(450, 404, 8, WHITE)
    c.disc(468, 430, 4, WHITE)
    c.arc(438, 398, 58, 60, math.pi * 1.08, math.pi * 1.92, 9, INK)
    # raised determined brow
    c.bezier((392, 322), (430, 302), (472, 304), (498, 326), 11, INK)

    # beak: small earnest diamond, slightly open
    c.poly([(330, 452), (386, 452), (358, 496)], BEAK)
    c.polyline([(330, 452), (386, 452), (358, 496)], 7, INK, close=True)
    c.line((340, 464), (376, 464), 6, INK)

    # ruffled stray feathers on cheeks
    for p1, p2 in (((168, 430), (128, 414)), ((172, 486), (130, 486)),
                   ((548, 430), (590, 412)), ((544, 486), (586, 488))):
        c.line(p1, p2, 9, OWL_DK)

    # sleepy Z's (drawn strokes, growing)
    def zed(cx, cy, s, color):
        pts = [(cx - s, cy - s), (cx + s, cy - s),
               (cx - s, cy + s), (cx + s, cy + s)]
        c.polyline(pts, max(6, s * 0.34), color)
    zed(196, 300, 16, (120, 140, 190))
    zed(158, 232, 23, (100, 124, 182))
    zed(212, 148, 31, (82, 108, 172))

    # ---------- apron (teal, clearly a barista apron) ----------
    # neck strap
    c.bezier((292, 548), (308, 512), (408, 512), (424, 548), 9, APRON_DK)
    # bib + skirt
    apron = [(282, 544), (434, 544), (470, 700), (486, 838),
             (230, 838), (246, 700)]
    c.poly(apron, APRON)
    c.polyline(apron, 8, INK, close=True)
    # bib top band + stitching
    c.line((282, 570), (434, 570), 7, APRON_LT)
    c.line((258, 700), (458, 700), 6, APRON_LT, alpha=0.8)
    # waist ties bow at side
    c.ellipse(222, 688, 34, 20, APRON_DK)
    c.ellipse(206, 726, 26, 16, APRON_DK)
    c.disc(240, 700, 13, APRON_DK)
    # pocket with a spoon peeking out
    c.rrect(300, 724, 416, 812, 12, APRON_DK)
    c.polyline([(300, 736), (300, 800), (312, 812), (404, 812),
                (416, 800), (416, 736)], 6, INK)
    c.line((300, 752), (416, 752), 6, APRON_LT)
    c.line((388, 724), (398, 688), 9, STEEL_DK)
    c.ellipse(400, 680, 13, 17, STEEL)
    # nametag
    c.rrect(372, 584, 442, 622, 8, CREAM)
    c.polyline([(372, 584), (442, 584), (442, 622), (372, 622)], 5, INK, close=True)
    c.disc(388, 603, 8, MUG)
    c.line((404, 596), (432, 596), 6, STEEL_DK)
    c.line((404, 610), (424, 610), 6, STEEL_DK)
    # little heart pin on bib
    pin = []
    for i in range(40):
        t = 2 * math.pi * i / 40
        hx = 16 * math.sin(t) ** 3
        hy = (13 * math.cos(t) - 5 * math.cos(2 * t)
              - 2 * math.cos(3 * t) - math.cos(4 * t))
        pin.append((318 + hx * 0.95, 606 - hy * 0.95))
    c.poly(pin, MUG_LT)

    # feet on table
    for fx in (268, 448):
        for toe in (-26, 0, 26):
            c.ellipse(fx + toe, 850, 17, 12, BEAK)
            c.arc(fx + toe, 850, 17, 12, 0, math.pi, 5, INK, alpha=0.6)

    # left wing resting on table edge
    wing_l = blob(158, 690, 62, 130, wobble=0.06, phase=1.2)
    c.poly(wing_l, OWL_DK)
    c.polyline(wing_l, 8, INK, close=True)
    for fy in (640, 700, 760):
        c.arc(158, fy, 38, 24, 0.1 * math.pi, 0.9 * math.pi, 7, OWL, alpha=0.9)

    # ---------- right wing reaching to pitcher ----------
    wing_r = blob(598, 554, 98, 64, wobble=0.05, phase=0.6)
    c.poly(wing_r, OWL_DK)
    c.polyline(wing_r, 8, INK, close=True)
    c.arc(596, 548, 42, 26, 0.1 * math.pi, 0.9 * math.pi, 7, OWL, alpha=0.9)

    # ---------- milk pitcher (tilted, stainless) ----------
    # handle
    c.arc(588, 470, 46, 58, math.pi * 0.55, math.pi * 1.55, 17, STEEL_DK)
    c.arc(588, 470, 46, 58, math.pi * 0.55, math.pi * 1.55, 9, STEEL)
    # body: tilted trapezoid, spout at upper right
    pitcher = [(588, 402), (690, 372), (726, 398), (706, 540),
               (676, 576), (612, 566), (584, 520)]
    c.poly(pitcher, STEEL)
    c.polyline(pitcher, 8, INK, close=True)
    # milk surface at the lip
    c.ellipse(656, 390, 56, 17, MILK)
    c.arc(656, 390, 56, 17, 0, math.pi, 6, STEEL_DK)
    # spout lip
    c.poly([(690, 372), (742, 392), (726, 414), (694, 402)], STEEL_LT)
    c.polyline([(690, 372), (742, 392), (726, 414)], 7, INK)
    # shine + base band
    c.bezier((616, 420), (606, 470), (612, 520), (628, 548), 15, STEEL_LT, alpha=0.9)
    c.line((592, 528), (702, 540), 8, STEEL_DK, alpha=0.8)
    # wing tip gripping handle
    c.ellipse(576, 500, 34, 44, OWL_DK)
    c.arc(576, 500, 34, 44, -0.4, 1.8, 7, INK, alpha=0.7)

    # ---------- mug (big, foreground right) ----------
    # handle behind body right
    c.arc(928, 826, 62, 84, -1.25, 1.25, 34, MUG_DK)
    c.arc(928, 826, 62, 84, -1.25, 1.25, 20, MUG)
    # saucer (behind mug)
    c.ellipse(765, 952, 212, 32, CREAM)
    c.arc(765, 952, 212, 32, 0, math.pi, 7, INK, alpha=0.65)
    c.ellipse(765, 946, 156, 21, (238, 220, 190))
    # body
    mug = [(588, 706), (942, 706), (926, 918), (900, 952),
           (630, 952), (604, 918)]
    c.poly(mug, MUG)
    c.polyline(mug, 8, INK, close=True)
    # side shading + highlight
    c.poly([(856, 706), (942, 706), (926, 918), (900, 952), (852, 952)],
           MUG_DK, alpha=0.55)
    c.bezier((636, 750), (628, 830), (636, 900), (652, 932), 20, MUG_LT, alpha=0.85)
    # rim + coffee surface (seen from slightly above)
    c.ellipse_out(765, 700, 182, 74, MUG_LT, ow=7)
    c.ellipse(765, 700, 164, 63, COFFEE)
    c.ellipse(765, 694, 142, 52, COFFEE_LT, alpha=0.55)

    # ---------- THE CROOKED HEART (punchline) ----------
    # Built explicitly so it reads at thumbnail size: one huge lobe,
    # one small deflated lobe sitting lower, tail bending sideways.
    def heart_shapes(grow, color):
        c.ellipse(694, 668, 55 + grow, 41 + grow, color)      # big lobe
        c.ellipse(798, 686, 30 + grow, 23 + grow, color)      # deflated lobe
        c.poly([(644 - grow, 678), (664, 714 + grow),
                (714, 740 + grow), (766, 754 + grow),   # bent tail tip
                (796, 720), (826 + grow, 698), (790, 676),
                (750, 690), (708, 650), (662, 654)], color)
    heart_shapes(6, (206, 166, 124))                          # tan edge
    heart_shapes(0, CREAM)
    # carve the notch between the lobes so the heart shape pops
    c.poly([(726, 634), (768, 642), (748, 700)], COFFEE)
    c.poly([(732, 638), (762, 644), (748, 690)], COFFEE_LT)
    # stray drip trailing off the tail + splat dots
    c.bezier((768, 752), (806, 758), (840, 750), (868, 736), 9, CREAM, taper=0.25)
    c.ellipse(640, 664, 14, 8, CREAM)
    c.ellipse(876, 684, 10, 6, CREAM)

    # ---------- milk stream (over coffee edge, into mug) ----------
    c.bezier((736, 402), (792, 500), (826, 600), (838, 700), 20, (226, 216, 196))
    c.bezier((736, 402), (792, 500), (826, 600), (838, 700), 13, MILK)
    # splash where stream lands
    c.ellipse(838, 702, 19, 8, MILK)
    for dx, dy, r in ((-34, -16, 7), (30, -20, 6), (2, -30, 5)):
        c.disc(838 + dx, 702 + dy, r, MILK)
    # a couple of falling droplets beside the stream
    c.ellipse(712, 520, 8, 13, MILK)
    c.ellipse(806, 570, 7, 11, MILK)

    # steam curls rising left of the stream
    for sx, ph in ((886, 0.0), (922, 1.6)):
        pts = []
        for i in range(41):
            t = i / 40
            pts.append((sx + 14 * math.sin(t * 5.2 + ph), 644 - t * 104))
        c.polyline(pts, 7, WHITE, alpha=0.42)


    return c


def downsample(c):
    out = bytearray(1024 * 1024 * 3)
    px = c.px
    row = W * 3
    for y in range(1024):
        r0 = (2 * y) * row
        r1 = r0 + row
        ob = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            o = ob + x * 3
            out[o]     = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2
            out[o + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4]) >> 2
            out[o + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5]) >> 2
    return out


def write_png(path, rgb):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
    raw = bytearray()
    stride = 1024 * 3
    for y in range(1024):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    canvas = draw()
    write_png(os.path.join(out_dir, "entry.png"), downsample(canvas))


if __name__ == "__main__":
    main()
