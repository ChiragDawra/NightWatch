"""What stands inside the buildings that can be entered (ADR-009).

Every room is its own small model, loaded and drawn only near its glass
front. Rooms are described from the doorstep: x runs along the front (to the
right for someone walking in), y goes deeper into the building.

A room hands three lists to the runtime through INSIDE:
    screens  flat displays, painted at runtime (project/src/scene/exhibits)
    holos    floating displays
    uses     spots where a visitor can open something
"""

import math
import random

from city_core import *  # noqa: F401,F403
from city_landmarks import BRONZE, DEEP, HALL, ICE, LIMESTONE, RAILS, RAW, STAIR, STEEL, cafe_set

WHITE_WALL = (0.52, 0.52, 0.54)
CHARCOAL = (0.055, 0.06, 0.075)
OAK = (0.34, 0.22, 0.13)
MARBLE = (0.50, 0.49, 0.47)
TILE = (0.56, 0.57, 0.55)
BLUE = (0.45, 0.65, 1.0)


def tiled(g, a, b, z0, z1, col, step, vary=0.0, rs=None):
    """Wall from point a to point b in tiles, facing the left of a to b."""
    ln = math.hypot(b[0] - a[0], b[1] - a[1])
    k, m = max(1, round(ln / step)), max(1, round((z1 - z0) / step))
    for i in range(k):
        p, q = [tuple(a[c] + (b[c] - a[c]) * t / k for c in (0, 1)) for t in (i, i + 1)]
        for j in range(m):
            l, u = z0 + (z1 - z0) * j / m, z0 + (z1 - z0) * (j + 1) / m
            g.poly([(*q, l), (*p, l), (*p, u), (*q, u)], shade(col, 1 - vary + 2 * vary * rs.random()) if vary else col)


def sheet(g, q, z, col, step, up=True, vary=0.0, rs=None, inlay=None):
    """Floor or ceiling in tiles; `inlay` colours the second ring of tiles."""
    k, m = max(1, round((q[2] - q[0]) / step)), max(1, round((q[3] - q[1]) / step))
    for i in range(k):
        for j in range(m):
            x0, x1 = q[0] + (q[2] - q[0]) * i / k, q[0] + (q[2] - q[0]) * (i + 1) / k
            y0, y1 = q[1] + (q[3] - q[1]) * j / m, q[1] + (q[3] - q[1]) * (j + 1) / m
            ring = inlay and 0 < i < k - 1 and 0 < j < m - 1 and (i in (1, k - 2) or j in (1, m - 2))
            c = inlay if ring else col
            f = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
            g.poly(f if up else f[::-1], shade(c, 1 - vary + 2 * vary * rs.random()) if vary else c)


class Room:
    """A Geo with the frame of one building's front door."""

    def __init__(self, key, origin, rot, w, d):
        self.g = ROOMS[key] = Geo()
        self.i = INSIDE[key]
        self.i.update(screens=[], holos=[], uses=[])
        self.key, self.w, self.d, self.rot = key, w, d, rot
        self.z, self.h = self.i["z"], self.i["h"]
        self.o = (*origin, self.z)
        self.rs = random.Random(sum(map(ord, key)))
        self.g.at(*self.o, rot)

    # -- frame ---------------------------------------------------------
    def p(self, a, b, z=0.0):
        return self.g._p((a, b, z))

    def dir(self, a, b):
        t = math.radians(self.rot)
        return (a * math.cos(t) - b * math.sin(t), a * math.sin(t) + b * math.cos(t))

    def hit(self, a0, b0, a1, b1, z0, z1, kind="p"):
        p, q = self.p(a0, b0, z0), self.p(a1, b1, z1)
        collide(min(p[0], q[0]), min(p[1], q[1]), p[2], max(p[0], q[0]), max(p[1], q[1]), q[2], kind)

    def box(self, a0, b0, z0, a1, b1, z1, col, surf=S_PAINT, hit=False, skip="b", mat=CITY, glow=(0.0, 0.0)):
        self.g.surf = surf
        self.g.box(a0, b0, z0, a1, b1, z1, col, mat, glow, skip)
        self.g.surf = S_PAINT
        if hit:
            self.hit(a0, b0, a1, b1, z0, z1)

    def lamp(self, a, b, z, power, col=WARM, size=(2.0, 2.0), n=(0, 0, -1), kind="AREA"):
        if kind == "POINT":
            light("POINT", self.p(a, b, z), power, col)
            return
        d = (*self.dir(n[0], n[1]), n[2])
        turned = self.rot % 180 != 0 and abs(n[2]) > 0.9
        light("AREA", self.p(a, b, z), power, col, d, size[::-1] if turned else size)

    def strip(self, a0, b0, a1, b1, z, col=(1.0, 0.95, 0.86), strength=2.6, power=200):
        """Ceiling light: a glowing slot and the lamp behind it."""
        self.g.poly([(a0, b1, z), (a1, b1, z), (a1, b0, z), (a0, b0, z)], col, GLOW, glow=(strength, 0.0))
        self.lamp((a0 + a1) / 2, (b0 + b1) / 2, z - 0.05, power, col, (a1 - a0, b1 - b0))

    # -- shell ---------------------------------------------------------
    def wall(self, a, b, z0, z1, col, surf, step=0.62):
        self.g.surf = surf
        tiled(self.g, a, b, z0, z1, col, step)
        self.g.surf = S_PAINT

    def floor(self, a0, b0, a1, b1, col, surf=S_POLISH, step=1.3, vary=0.10, z=0.0, inlay=None):
        self.g.surf = surf
        sheet(self.g, (a0, b0, a1, b1), z, col, step, True, vary, self.rs, inlay)
        self.g.surf = S_PAINT

    def ceiling(self, a0, b0, a1, b1, z, col, step=1.1):
        sheet(self.g, (a0, b0, a1, b1), z, col, step, False)

    def shell(self, floor, wall, ceil, surf=S_PLASTER, fsurf=S_POLISH, inlay=None, skirt=None, step=1.0):
        w, d, h = self.w, self.d, self.h
        self.floor(0, 0, w, d, floor, fsurf, step, inlay=inlay)
        for a, b in (((0, d), (0, 0)), ((w, 0), (w, d)), ((w, d), (0, d))):
            self.wall(a, b, 0.18, h, wall, surf)
        self.ceiling(0, 0, w, d, h, ceil)
        s = skirt or shade(wall, 0.5)
        for q in ((0, 0, 0.05, d), (w - 0.05, 0, w, d), (0, d - 0.05, w, d)):
            self.box(q[0], q[1], 0, q[2], q[3], 0.18, s)

    def front(self, a0, a1, col, surf=S_PLASTER, z0=0.0):
        """Inside of the closed parts of the front."""
        self.wall((a0, 0.02), (a1, 0.02), z0, self.h, col, surf)

    # -- displays ------------------------------------------------------
    def on_wall(self, side, t, out=0.0):
        """Point, reading direction and normal. side: l r b(ack)."""
        return {"b": ((t, self.d - out), (1, 0), (0, -1)), "l": ((out, t), (0, 1), (1, 0)), "r": ((self.w - out, t), (0, -1), (-1, 0))}[side]

    def screen(self, k, side, t, z, w, h, col=ICE, use=True, frame=CHARCOAL, out=0.0):
        """Display on a wall, t metres along it."""
        (a, b), u, n = self.on_wall(side, t, out)
        g = self.g

        def P(x, y, d):
            return (a + u[0] * x + n[0] * d, b + u[1] * x + n[1] * d, y)
        e, f = 0.09, 0.14
        X, Z = w / 2, h / 2
        g.surf = S_METAL
        for x0, x1, y0, y1 in ((-X - e, X + e, z - Z - e, z - Z), (-X - e, X + e, z + Z, z + Z + e), (-X - e, -X, z - Z, z + Z), (X, X + e, z - Z, z + Z)):
            g.poly([P(x0, y0, f), P(x1, y0, f), P(x1, y1, f), P(x0, y1, f)], frame)
            g.poly([P(x0, y1, f), P(x1, y1, f), P(x1, y1, 0), P(x0, y1, 0)], frame)
            g.poly([P(x0, y0, 0), P(x1, y0, 0), P(x1, y0, f), P(x0, y0, f)], frame)
            g.poly([P(x1, y0, f), P(x1, y0, 0), P(x1, y1, 0), P(x1, y1, f)], frame)
            g.poly([P(x0, y0, 0), P(x0, y0, f), P(x0, y1, f), P(x0, y1, 0)], frame)
        g.surf = S_PAINT
        # what the display looks like before its picture is drawn
        g.poly([P(-X, z - Z, 0.09), P(X, z - Z, 0.09), P(X, z + Z, 0.09), P(-X, z + Z, 0.09)], shade(col, 0.4), GLOW, glow=(0.35, 0.0))
        wu, wn = self.dir(*u), self.dir(*n)
        self.i["screens"].append({"k": k, "c": gp(g._p(P(0, z, 0.11))), "u": g3((*wu, 0)), "n": g3((*wn, 0)), "w": round(w, 2), "h": round(h, 2)})
        q = P(0, z, 0.5)
        self.lamp(q[0], q[1], q[2], 16 * w * h, col, (w, h), (n[0], n[1], -0.35))
        if use:
            s = P(0, 0, 2.2)
            self.use(k, s[0], s[1])

    def use(self, k, a, b, z=0.0):
        self.i["uses"].append({"k": k, "p": gp(self.p(a, b, z))})

    def holo(self, k, a, b, z, r):
        self.i["holos"].append({"k": k, "p": gp(self.p(a, b, z)), "r": r})
        self.lamp(a, b, z + 0.4, 90 * r, (0.35, 0.80, 1.0), kind="POINT")

    def word(self, s, side, t, z, size, col, strength=2.2):
        (a, b), u, _ = self.on_wall(side, t, 0.03)
        self.g.text(s, size, (a, b, z), (*u, 0), (0, 0, 1), col, strength)

    # -- furniture -----------------------------------------------------
    def column(self, a, b, r, col, surf=S_CONC, n=16):
        h = self.h
        self.g.surf = surf
        self.g.cyl(a, b, 0, 0.22, r * 1.3, r * 1.3, shade(col, 0.8), n)
        for k in range(3):
            self.g.cyl(a, b, 0.22 + (h - 0.5) * k / 3, 0.22 + (h - 0.5) * (k + 1) / 3, r, r, col, n, cap=False)
        self.g.cyl(a, b, h - 0.28, h, r, r * 1.35, shade(col, 0.9), n, cap=False)
        self.g.surf = S_PAINT
        self.hit(a - r, b - r, a + r, b + r, 0, h)

    def counter(self, a0, b0, a1, b1, col, top_col, h=1.08, surf=S_POLISH, line=None):
        """Reception desk with a shadow gap and a light line under the top."""
        self.box(a0 + 0.06, b0 + 0.06, 0, a1 - 0.06, b1 - 0.06, h - 0.10, col, surf)
        self.box(a0, b0, h - 0.06, a1, b1, h, top_col, S_POLISH, skip="")
        if line:
            self.box(a0 + 0.05, b0 + 0.05, h - 0.10, a1 - 0.05, b1 - 0.05, h - 0.065, line, skip="tb", mat=GLOW, glow=(2.0, 0.0))
        self.hit(a0, b0, a1, b1, 0, h)

    def monitor(self, a, b, z, turn=0.0, w=0.62, col=(0.35, 0.60, 1.0)):
        """Desk monitor; turn 0 shows its picture towards the door."""
        t = math.radians(turn)
        u, n = (math.cos(t), math.sin(t)), (math.sin(t), -math.cos(t))

        def P(x, y, d):
            return (a + u[0] * x + n[0] * d, b + u[1] * x + n[1] * d, z + y)
        g, h = self.g, w * 0.58
        g.surf = S_METAL
        g.beam(P(0, 0, -0.06), P(0, 0.2, -0.06), 0.06, CHARCOAL)
        for d, flip in ((0.02, 1), (-0.03, -1)):
            g.poly([P(-w / 2, 0.14, d), P(w / 2, 0.14, d), P(w / 2, 0.14 + h, d), P(-w / 2, 0.14 + h, d)][::flip], CHARCOAL)
        g.surf = S_PAINT
        g.poly([P(-w / 2 + 0.02, 0.16, 0.025), P(w / 2 - 0.02, 0.16, 0.025), P(w / 2 - 0.02, 0.12 + h, 0.025), P(-w / 2 + 0.02, 0.12 + h, 0.025)], shade(col, 0.5), GLOW, glow=(0.8, 0.0))
        for k in range(5):
            y, x = 0.19 + k * (h - 0.1) / 5, (0.35 + 0.5 * self.rs.random()) * (w - 0.08)
            g.poly([P(-w / 2 + 0.04, y, 0.03), P(-w / 2 + 0.04 + x, y, 0.03), P(-w / 2 + 0.04 + x, y + 0.022, 0.03), P(-w / 2 + 0.04, y + 0.022, 0.03)], col, GLOW, glow=(1.7, 0.0))

    def desk(self, a, b, turn=0, w=1.7, col=OAK):
        """Work desk with a chair; the sitter looks along +y when turn is 0."""
        s = {0: (1, 0, 0, 1), 90: (0, 1, -1, 0), 180: (-1, 0, 0, -1), 270: (0, -1, 1, 0)}[turn]
        seat = (0.10, 0.11, 0.15)

        def L(x, y):
            return a + s[0] * x + s[2] * y, b + s[1] * x + s[3] * y

        def bx(x0, y0, z0, x1, y1, z1, c, sf, skip="b"):
            p, q = L(x0, y0), L(x1, y1)
            self.box(min(p[0], q[0]), min(p[1], q[1]), z0, max(p[0], q[0]), max(p[1], q[1]), z1, c, sf, skip=skip)
        bx(-w / 2, -0.38, 0.70, w / 2, 0.38, 0.75, col, S_PLASTER, "")
        for x in (-w / 2 + 0.05, w / 2 - 0.09):
            bx(x, -0.34, 0, x + 0.04, 0.34, 0.70, CHARCOAL, S_METAL, "tb")
        self.monitor(*L(0, 0.12), 0.75, turn, 0.7)
        bx(-0.24, -0.2, 0.75, 0.24, -0.05, 0.775, CHARCOAL, S_PAINT)
        bx(-0.24, -0.98, 0.44, 0.24, -0.52, 0.51, seat, S_PLASTER, "")
        bx(-0.22, -1.03, 0.55, 0.22, -0.97, 1.02, seat, S_PLASTER, "")
        c = L(0, -0.75)
        self.g.surf = S_METAL
        self.g.beam((*c, 0.04), (*c, 0.44), 0.06, METAL)
        self.g.cyl(*c, 0, 0.05, 0.26, 0.24, DARK, 5)
        self.g.surf = S_PAINT
        p, q = L(-w / 2, -0.38), L(w / 2, 0.38)
        self.hit(min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1]), 0, 0.78)

    def sofa(self, a, b, turn=0, w=2.0, col=(0.16, 0.19, 0.27)):
        """Two-seater; the sitter faces the door when turn is 0."""
        g = self.g
        x, y, z = self.p(a, b)
        g.at(x, y, z, self.rot + turn)
        g.surf = S_PLASTER
        g.box(-w / 2, -0.42, 0.10, w / 2, 0.42, 0.42, col, skip="b")
        g.box(-w / 2, 0.22, 0.42, w / 2, 0.46, 0.84, shade(col, 0.9), skip="b")
        for x0 in (-w / 2, w / 2 - 0.18):
            g.box(x0, -0.42, 0.42, x0 + 0.18, 0.24, 0.62, shade(col, 0.95), skip="b")
        for k in range(2):
            m = (w - 0.4) / 2
            g.box(-m + k * m + 0.02, -0.40, 0.42, -m + (k + 1) * m - 0.02, 0.2, 0.50, shade(col, 1.2), skip="b")
        g.surf = S_PAINT
        g.at(*self.o, self.rot)
        ex, ey = (w / 2, 0.46) if turn % 180 == 0 else (0.46, w / 2)
        self.hit(a - ex, b - ey, a + ex, b + ey, 0, 0.62)

    def plant(self, a, b, s=1.0, pot=CHARCOAL):
        g = self.g
        g.surf = S_CONC
        g.cyl(a, b, 0, 0.52 * s, 0.22 * s, 0.30 * s, pot, 12, cap=False)
        g.cyl(a, b, 0.44 * s, 0.46 * s, 0.27 * s, 0.27 * s, (0.05, 0.04, 0.03), 12)
        g.surf = S_LEAF
        for k in range(13):                # arching fronds, folded along the rib
            t, lean = k * 2.39996, (k % 3) / 2
            r, h = (0.20 + 0.34 * lean + 0.10 * self.rs.random()) * s, (1.25 - 0.55 * lean + 0.2 * self.rs.random()) * s
            d, e = (math.cos(t), math.sin(t)), (-math.sin(t), math.cos(t))
            c = shade((0.06, 0.17, 0.085), 0.7 + 0.7 * self.rs.random())
            row = []
            for i in range(6):
                u = i / 5
                m = (a + d[0] * (0.04 * s + r * u ** 1.4), b + d[1] * (0.04 * s + r * u ** 1.4), 0.46 * s + h * (u * (1.95 - 1.05 * u ** (1 + lean))) * 0.9)
                w = 0.062 * s * math.sin(math.pi * min(1.0, 0.12 + 0.88 * u) ** 0.8) + 0.003
                row.append(tuple((m[0] + e[0] * w * q, m[1] + e[1] * w * q, m[2] + abs(q) * w * 0.55) for q in (-1, 0, 1)))
            for p, q in zip(row, row[1:]):
                for i in (0, 1):
                    f = [p[i], p[i + 1], q[i + 1], q[i]]
                    g.poly(f, shade(c, 1.0 + 0.12 * i))
                    g.poly(f[::-1], shade(c, 0.8))
        g.surf = S_PAINT
        self.hit(a - 0.26 * s, b - 0.26 * s, a + 0.26 * s, b + 0.26 * s, 0, 0.8 * s)

    def plinth(self, a, b, w=0.8, h=1.0, col=CHARCOAL, line=GOLD):
        self.box(a - w / 2, b - w / 2, 0, a + w / 2, b + w / 2, h, col, S_POLISH, hit=True)
        self.box(a - w / 2 - 0.01, b - w / 2 - 0.01, h - 0.07, a + w / 2 + 0.01, b + w / 2 + 0.01, h - 0.045, line, skip="tb", mat=GLOW, glow=(2.0, 0.0))

    def crystal(self, a, b, z, r, h, col, n=6):
        """Cut glass piece on a plinth: lit from below."""
        self.g.surf = S_POLISH
        self.g.cyl(a, b, z, z + h * 0.72, r, r * 0.86, shade(col, 0.42), n, GLOW, (0.55, 0.0), cap=False)
        self.g.cyl(a, b, z + h * 0.72, z + h, r * 0.86, 0.0, col, n, GLOW, (0.9, 0.0))
        self.g.surf = S_PAINT

    def rack(self, a, b, turn=0, h=2.1):
        """Server cabinet with blinking status lights towards -y."""
        g = self.g
        x, y, z = self.p(a, b)
        g.at(x, y, z, self.rot + turn)
        g.surf = S_METAL
        g.box(-0.30, -0.5, 0, 0.30, 0.5, h, (0.035, 0.038, 0.048), skip="b")
        g.surf = S_PAINT
        for k in range(12):
            y0 = 0.16 + k * (h - 0.3) / 12
            g.box(-0.26, -0.515, y0, 0.26, -0.5, y0 + 0.11, shade((0.09, 0.10, 0.125), 0.8 + 0.4 * self.rs.random()), skip="bn")
            for j in range(3):
                if self.rs.random() < 0.72:
                    c = (0.25, 1.0, 0.45) if self.rs.random() < 0.7 else (0.35, 0.60, 1.0) if self.rs.random() < 0.8 else AMBER
                    x0 = -0.22 + 0.05 * j
                    g.poly([(x0, -0.518, y0 + 0.04), (x0 + 0.03, -0.518, y0 + 0.04), (x0 + 0.03, -0.518, y0 + 0.07), (x0, -0.518, y0 + 0.07)], c, GLOW, glow=(3.0, 2.0 + round(self.rs.random(), 2)))
        g.at(*self.o, self.rot)
        ex, ey = (0.30, 0.52) if turn % 180 == 0 else (0.52, 0.30)
        self.hit(a - ex, b - ey, a + ex, b + ey, 0, h)

    def rope(self, pts, col=BRONZE):
        g = self.g
        red = (0.30, 0.05, 0.07)
        g.surf = S_METAL
        for a, b in pts:
            g.cyl(a, b, 0, 0.03, 0.16, 0.16, col, 10)
            g.cyl(a, b, 0.03, 0.95, 0.025, 0.025, col, 6)
            g.cyl(a, b, 0.95, 1.0, 0.045, 0.045, col, 6)
        g.surf = S_PLASTER
        for p, q in zip(pts, pts[1:]):
            m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, 0.68)
            g.beam((*p, 0.92), m, 0.035, red)
            g.beam(m, (*q, 0.92), 0.035, red)
            self.hit(min(p[0], q[0]) - 0.03, min(p[1], q[1]) - 0.03, max(p[0], q[0]) + 0.03, max(p[1], q[1]) + 0.03, 0, 0.95)
        g.surf = S_PAINT


# ------------------------------------------------------------- the rooms
def gear(g, c, r, th, teeth, col, turn=0.0):
    """Spoked gear wheel standing upright (its axle runs along y)."""
    n, ri = teeth * 4, r * 0.76

    def at(a, rr, d):
        return (c[0] + math.cos(a) * rr, c[1] + d, c[2] + math.sin(a) * rr)
    y0, y1 = -th / 2, th / 2
    s = 2 * math.pi / n
    for i in range(n):
        a, b = turn + i * s, turn + (i + 1) * s
        ra, rb = [r if k % 4 in (0, 1) else r * 0.91 for k in (i, i + 1)]
        g.poly([at(a, ra, y0), at(b, rb, y0), at(b, ri, y0), at(a, ri, y0)], col)
        g.poly([at(a, ri, y1), at(b, ri, y1), at(b, rb, y1), at(a, ra, y1)], col)
        g.poly([at(b, rb, y0), at(a, ra, y0), at(a, ra, y1), at(b, rb, y1)], shade(col, 0.8))
        if i % 2 == 0:
            g.poly([at(a, ri, y0), at(b + s, ri, y0), at(b + s, ri, y1), at(a, ri, y1)], shade(col, 0.6))
    for k in range(6):
        g.beam(c, at(turn + k * math.pi / 3, ri * 1.02, 0), th * 0.8, shade(col, 0.9))
    for k in range(8):
        a, b, rr = k * math.pi / 4, (k + 1) * math.pi / 4, r * 0.17
        g.poly([at(0, 0, -th), at(a, rr, -th), at(b, rr, -th)], shade(col, 1.2))
        g.poly([at(0, 0, th), at(b, rr, th), at(a, rr, th)], shade(col, 1.2))
        g.poly([at(b, rr, -th), at(a, rr, -th), at(a, rr, th), at(b, rr, th)], shade(col, 0.9))


def legacy():
    """Exhibition hall: a clock movement in the middle, four zones round it."""
    r = Room("watch", (20.0, 41.6), -90, 25.2, 24.0)
    g, w, d, h = r.g, r.w, r.d, r.h
    stone, black = shade(LIMESTONE, 0.85), (0.10, 0.09, 0.08)
    r.shell((0.30, 0.27, 0.24), stone, (0.20, 0.17, 0.14), S_GRANITE, inlay=(0.13, 0.09, 0.06), skirt=BRONZE)
    r.front(0, 7.4, stone, S_GRANITE)
    r.front(17.8, w, stone, S_GRANITE)
    for a in (6.2, 19.0):
        for b in (4.6, 12.0, 19.4):
            r.column(a, b, 0.42, LIMESTONE, S_GRANITE)
    g.surf = S_METAL                       # coffered ceiling in bronze
    for a in (0.2, 6.2, 12.6, 19.0, 25.0):
        g.box(a - 0.16, 0, h - 0.42, a + 0.16, d, h, BRONZE, skip="tns")
    for b in (4.6, 12.0, 19.4):
        g.box(0, b - 0.16, h - 0.40, w, b + 0.16, h, BRONZE, skip="tew")
    g.surf = S_PAINT
    for a in (3.2, 9.4, 15.8, 22.0):
        for b in (2.3, 8.3, 15.7, 21.7):
            r.strip(a - 0.9, b - 0.9, a + 0.9, b + 0.9, h - 0.02, (1.0, 0.86, 0.62), 1.6, 230)
    # the movement, on a round dais behind a rope
    a0, b0 = 12.6, 12.0
    g.surf = S_GRANITE
    g.cyl(a0, b0, 0, 0.32, 2.9, 2.9, (0.12, 0.11, 0.10), 28)
    g.surf = S_METAL
    r.hit(a0 - 2.6, b0 - 1.9, a0 + 2.6, b0 + 1.9, 0, 0.32)
    brass, steel = (0.52, 0.36, 0.14), (0.34, 0.35, 0.38)
    for y in (-0.55, 0.55):                # frame
        for x in (-1.9, 1.9):
            g.beam((a0 + x, b0 + y, 0.3), (a0 + x * 0.8, b0 + y, 4.6), 0.16, steel)
        g.beam((a0 - 1.62, b0 + y, 4.4), (a0 + 1.62, b0 + y, 4.4), 0.16, steel)
        g.beam((a0 - 1.9, b0 + y, 1.0), (a0 + 1.9, b0 + y, 1.0), 0.16, steel)
    for x, z, rr, t, y, c in ((-0.55, 2.2, 1.15, 30, 0.0, brass), (0.86, 3.05, 0.62, 16, 0.0, (0.46, 0.24, 0.12)), (0.95, 1.75, 0.78, 20, -0.22, brass),
                              (-0.62, 3.75, 0.52, 14, 0.18, steel), (0.05, 3.9, 0.34, 10, -0.2, brass)):
        gear(g, (a0 + x, b0 + y, z), rr, 0.12, t, c, x)
        g.beam((a0 + x, b0 - 0.6, z), (a0 + x, b0 + 0.6, z), 0.09, steel)
    g.surf = S_PAINT
    r.hit(a0 - 2.0, b0 - 0.75, a0 + 2.0, b0 + 0.75, 0, 4.6)
    for s in (-1, 1):
        r.lamp(a0, b0 + s * 2.6, 5.6, 420, WARM, (2.0, 0.6), (0, -s * 0.55, -1))
        r.rope([(a0 - 3.3, b0 + s * 2.6), (a0 - 1.1, b0 + s * 3.2), (a0 + 1.1, b0 + s * 3.2), (a0 + 3.3, b0 + s * 2.6)])
    r.counter(2.0, 2.2, 5.0, 3.1, black, MARBLE, line=GOLD)
    r.monitor(2.9, 2.75, 1.08, 180, 0.5, GOLD)
    # four zones
    for k, title, side, t, wide in (("wins", "COMPETITIONS", "l", 9.4, 7.2), ("metrics", "ENGINEERING MILESTONES", "r", 9.4, 7.2),
                                    ("certs", "CERTIFICATIONS", "b", 18.6, 9.4), ("timeline", "CAREER TIMELINE", "b", 6.6, 9.4)):
        r.word(title, side, t, 5.9, 0.42, GOLD)
        r.screen(k, side, t, 3.6, wide, 3.6, GOLD, frame=BRONZE)
    for i, b in enumerate((6.4, 9.4, 12.4)):
        r.plinth(3.2, b, 0.8, 1.02, black)
        r.crystal(3.2, b, 1.02, 0.20, 0.62 - 0.1 * i, (GOLD, WARM, WARM)[i], (6, 5, 4)[i])
        r.plinth(w - 3.2, b, 0.8, 1.02, black)
        g.surf = S_METAL
        gear(g, (w - 3.2, b, 1.42), 0.32 - 0.03 * i, 0.08, 12, (brass, steel, brass)[i], 0.3 * i)
        g.surf = S_PAINT
    r.holo("card:wins", 3.2, 9.4, 2.5, 0.9)
    r.holo("card:metrics", w - 3.2, 9.4, 2.5, 0.9)
    # light line in the floor under the timeline, one dot per year
    r.box(2.2, 20.9, 0.0, 11.2, 21.0, 0.008, GOLD, skip="bnsew", mat=GLOW, glow=(1.2, 0.0))
    for k in range(5):
        g.cyl(2.4 + 2.15 * k, 20.95, 0.0, 0.012, 0.16, 0.16, GOLD, 12, GLOW, (1.6, 0.0))
    for a in (9.0, 16.2):
        r.sofa(a, 4.4, 180, 2.0, (0.24, 0.10, 0.08))
    for a, b in ((1.0, 1.0), (w - 1.0, 1.0), (12.6, 22.9)):
        r.plant(a, b, 1.3, BRONZE)


def sentinel():
    """Security lobby: airspace table in front, detection wall behind."""
    r = Room("sentinel", (27.0, -84.6), -90, 18.8, 18.0)
    g, w, h = r.g, r.w, r.h
    shine, desk = (0.55, 0.80, 1.0), (0.10, 0.11, 0.14)
    r.shell((0.085, 0.095, 0.12), (0.16, 0.18, 0.23), (0.06, 0.065, 0.08), S_CONC, skirt=(0.03, 0.035, 0.05))
    for a in (3.0, 15.8):
        for b in (5.4, 12.4):
            r.column(a, b, 0.36, (0.20, 0.22, 0.27), S_METAL)
    for b in (2.6, 6.4, 10.2, 14.0):
        r.strip(1.6, b - 0.06, w - 1.6, b + 0.06, h - 0.03, ICE, 3.0, 330)
    for a in (0.10, w - 0.10):             # light lines up the side walls
        for b in (3.0, 14.4):
            r.box(a - 0.02, b - 0.03, 0.4, a + 0.02, b + 0.03, h - 0.5, ICE, skip="tb", mat=GLOW, glow=(1.3, 0.0))
    # guard's desk and the gates
    r.counter(1.6, 2.4, 5.6, 3.4, (0.07, 0.08, 0.10), (0.14, 0.16, 0.20), line=ICE)
    for a in (2.6, 3.6, 4.6):
        r.monitor(a, 2.95, 1.08, 180, 0.6, (0.40, 0.75, 1.0))
    for k in range(5):
        a = 6.6 + 1.4 * k
        go = (0.3, 1.0, 0.5) if k % 4 else AMBER
        r.box(a - 0.07, 3.26, 0, a + 0.07, 4.54, 0.10, (0.05, 0.05, 0.06), S_METAL)          # plinth, then the steel case
        r.box(a - 0.10, 3.2, 0.10, a + 0.10, 4.6, 0.94, (0.17, 0.18, 0.21), S_METAL, skip="")
        r.box(a - 0.115, 3.17, 0.94, a + 0.115, 4.63, 0.98, (0.42, 0.44, 0.48), S_METAL, skip="")
        r.hit(a - 0.10, 3.2, a + 0.10, 4.6, 0, 1.0)
        for s in (-1, 1):                  # dark glass set into each side, seams of the service doors
            r.box(a + s * 0.101 - 0.004, 3.34, 0.44, a + s * 0.101 + 0.004, 4.46, 0.86, (0.02, 0.022, 0.03), S_POLISH, skip="")
            for b in (3.62, 4.18):
                r.box(a + s * 0.101 - 0.003, b - 0.005, 0.12, a + s * 0.101 + 0.003, b + 0.005, 0.42, (0.03, 0.03, 0.035))
        r.box(a - 0.03, 3.3, 0.981, a + 0.03, 4.5, 0.986, go, skip="bnsew", mat=GLOW, glow=(1.5, 0.0))
        r.box(a - 0.06, 3.192, 0.62, a + 0.06, 3.2, 0.80, go, skip="bnew", mat=GLOW, glow=(1.1, 0.0))   # reader facing the visitor
        if k < 4:                          # leaves stand open, folded against the cases
            for s in (a + 0.13, a + 1.27):
                r.box(s - 0.006, 3.80, 0.24, s + 0.006, 4.26, 1.28, (0.20, 0.30, 0.34), S_POLISH, skip="")
                r.box(s - 0.012, 3.78, 0.20, s + 0.012, 3.81, 1.30, (0.42, 0.44, 0.48), S_METAL, skip="")
    # the table: a ring to lean on, the picture floats above it
    a0, b0 = 9.4, 9.2
    g.surf = S_METAL
    g.cyl(a0, b0, 0, 0.8, 1.2, 1.5, (0.06, 0.065, 0.08), 24, cap=False)
    g.cyl(a0, b0, 0.8, 0.96, 1.9, 2.0, desk, 32)
    g.surf = S_PAINT
    g.cyl(a0, b0, 0.955, 0.97, 1.72, 1.72, (0.05, 0.30, 0.42), 32, GLOW, (0.45, 0.0))
    g.cyl(a0, b0, 0.86, 0.90, 1.97, 1.99, ICE, 32, GLOW, (2.0, 0.0), cap=False)
    r.hit(a0 - 1.5, b0 - 1.5, a0 + 1.5, b0 + 1.5, 0, 0.96)
    r.holo("airspace", a0, b0, 0.98, 1.7)
    r.use("airspace", a0, b0 - 2.7)
    r.word("LIVE DETECTION", "b", 9.4, 5.55, 0.34, ICE)
    r.screen("vision", "b", 9.4, 3.2, 7.4, 4.1, shine)
    r.word("DEMO REEL", "r", 9.0, 5.2, 0.30, ICE)
    r.screen("video:sentinel-ops", "r", 9.0, 3.1, 5.8, 3.26, shine)
    r.word("SENTINEL OPS", "l", 9.0, 4.6, 0.55, ICE, 1.8)
    r.word("COMPUTER VISION / DRONE DETECTION", "l", 9.0, 3.8, 0.17, ICE, 1.4)
    for b in (8.0, 11.0):                  # operators' row under the wall name
        r.desk(1.4, b, 90, 1.8, desk)
    # a drone on a stand, the thing all this is about
    r.plinth(15.6, 15.4, 0.9, 1.0, (0.07, 0.08, 0.10), ICE)
    g.surf = S_METAL
    g.beam((15.6, 15.4, 1.0), (15.6, 15.4, 1.5), 0.04, STEEL)
    g.cbox(15.6, 15.4, 1.55, 0.30, 0.42, 0.12, CHARCOAL)
    for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        q = (15.6 + x * 0.42, 15.4 + y * 0.42, 1.60)
        g.beam((15.6, 15.4, 1.56), q, 0.04, CHARCOAL)
        g.cyl(q[0], q[1], 1.62, 1.64, 0.24, 0.24, (0.12, 0.13, 0.15), 12)
    g.surf = S_PAINT
    r.sofa(16.6, 2.0, 270, 2.0, (0.08, 0.10, 0.16))
    r.plant(17.9, 4.6, 1.2)
    r.plant(0.8, 16.6, 1.3)


def exchange():
    """Open lab: raw concrete, black steel, long tables, walls of data."""
    r = Room("exchange", (79.0, 70.0), 0, 24.0, 18.0)
    g, w, d, h = r.g, r.w, r.d, r.h
    lilac = (0.80, 0.76, 1.0)
    r.shell((0.20, 0.20, 0.215), shade(RAW, 0.95), (0.10, 0.10, 0.115), S_CONC, S_POLISH, skirt=CHARCOAL)
    for a in (6.0, 18.0):
        for b in (5.0, 12.6):
            r.column(a, b, 0.40, RAW, S_CONC)
    g.surf = S_METAL                       # exposed ducts and trays
    for b in (1.6, 9.2):                   # clear of the titles on the side walls
        for k in range(6):
            g.beam((w * k / 6, b, h - 0.55), (w * (k + 1) / 6, b, h - 0.55), 0.55, (0.30, 0.31, 0.34))
    for a in (3.0, 9.0, 15.0, 21.0):
        g.beam((a, 0.2, h - 0.2), (a, d, h - 0.2), 0.14, CHARCOAL)
    g.surf = S_PAINT
    for a in (4.4, 12.0, 19.6):
        for b in (3.0, 9.0, 15.0):
            r.strip(a - 1.5, b - 0.08, a + 1.5, b + 0.08, h - 0.9, (0.96, 0.95, 1.0), 3.0, 270)
    r.counter(9.4, 2.6, 12.4, 3.5, OAK, (0.12, 0.12, 0.14), surf=S_PLASTER, line=VIOLET)
    r.monitor(10.4, 3.1, 1.08, 180, 0.55, VIOLET)
    for k, title, side, t, z, wide, tall in (("match", "ENTITY MATCHING", "b", 6.2, 2.85, 6.4, 3.4), ("pipeline", "PIPELINE", "b", 17.8, 2.85, 6.4, 3.4),
                                             ("hash", "IMAGE AUTHENTICITY", "r", 5.6, 2.75, 5.6, 3.1), ("video:fakeshield", "FAKESHIELD DEMO", "r", 12.8, 2.75, 5.4, 3.04),
                                             ("video:entity-forge", "ENTITY FORGE DEMO", "l", 12.8, 2.75, 5.4, 3.04)):
        r.word(title, side, t, z + tall / 2 + 0.24, 0.26, WARM)
        r.screen(k, side, t, z, wide, tall, lilac)
    for a in (10.2, 13.8):                 # bench of four in the middle
        for b, t in ((8.6, 0), (9.4, 180)):
            r.desk(a, b, t, 1.8)
    r.box(9.2, 8.97, 0.75, 14.8, 9.03, 1.12, (0.30, 0.18, 0.42), S_PLASTER)
    # lounge by the window
    r.sofa(2.2, 6.6, 90, 2.4, (0.26, 0.14, 0.34))
    r.sofa(4.4, 2.4, 180, 2.0, (0.18, 0.18, 0.21))
    r.box(2.9, 4.0, 0, 4.1, 4.9, 0.38, OAK, S_PLASTER, hit=True)
    # whiteboard on wheels with a sketch of the pipeline
    r.box(18.6, 8.9, 0.5, 21.6, 8.96, 2.1, (0.66, 0.67, 0.68), skip="")
    g.surf = S_METAL
    for a in (18.7, 21.5):
        g.beam((a, 8.93, 0), (a, 8.93, 2.15), 0.05, STEEL)
    g.surf = S_PAINT
    for k, c in enumerate(((0.10, 0.16, 0.45), (0.45, 0.08, 0.10), (0.06, 0.28, 0.12), (0.10, 0.16, 0.45))):
        a = 18.85 + 0.70 * k
        for q in ((a, 1.3, a + 0.5, 1.32), (a, 1.68, a + 0.5, 1.70), (a, 1.3, a + 0.02, 1.70), (a + 0.48, 1.3, a + 0.5, 1.70), (a + 0.5, 1.49, a + 0.70, 1.51)):
            g.poly([(q[0], 8.895, q[1]), (q[2], 8.895, q[1]), (q[2], 8.895, q[3]), (q[0], 8.895, q[3])], c)
    r.hit(18.6, 8.8, 21.6, 9.06, 0, 2.1)
    for a, b, s in ((1.0, 1.0, 1.4), (23.0, 1.0, 1.4), (12.0, 17.2, 1.2), (1.0, 17.0, 1.2)):
        r.plant(a, b, s)


def second_act():
    """Warm hall in bronze and dark stone; evidence on the left, maths on the right."""
    r = Room("act", (96.2, -25.0), 180, 19.4, 18.0)
    g, w, d, h = r.g, r.w, r.d, r.h
    glow, frame, stone = (1.0, 0.86, 0.62), (0.20, 0.13, 0.075), (0.11, 0.09, 0.08)
    r.shell((0.22, 0.17, 0.13), (0.27, 0.20, 0.15), stone, S_GRANITE, inlay=(0.07, 0.055, 0.045), skirt=frame)
    g.surf = S_METAL                       # bronze fins on the back wall
    for k in range(21):
        a = 0.4 + (w - 0.8) * k / 20
        g.box(a - 0.04, d - 0.10, 5.15 if 1.4 < a < 8.6 or 10.8 < a < 18.0 else 0.2, a + 0.04, d, h - 0.1, BRONZE, skip="nb")
    g.surf = S_PAINT
    for a in (4.0, 15.4):
        for b in (6.4, 12.6):
            r.column(a, b, 0.38, stone, S_GRANITE)
    # chandelier: three rings of light over the desk
    for rr, z in ((2.2, 5.0), (1.5, 4.5), (0.9, 4.0)):
        ring = [(9.7 + rr * math.cos(math.pi * k / 14), 9.0 + rr * math.sin(math.pi * k / 14), z) for k in range(29)]
        for p, q in zip(ring, ring[1:]):
            g.beam(p, q, 0.07, WARM, GLOW, (2.2, 0.0))
        for k in (0, 9, 19):
            g.beam(ring[k], (9.7, 9.0, h), 0.015, DARK)
    r.lamp(9.7, 9.0, 4.4, 900, WARM, kind="POINT")
    for a in (2.4, 9.7, 17.0):
        for b in (2.4, 15.4):
            r.strip(a - 0.8, b - 0.8, a + 0.8, b + 0.8, h - 0.02, (1.0, 0.82, 0.56), 1.6, 240)
    r.counter(8.0, 8.4, 11.4, 9.4, (0.10, 0.08, 0.07), (0.30, 0.19, 0.10), line=GOLD)
    for a in (9.0, 10.4):
        r.monitor(a, 9.0, 1.08, 180, 0.55, GOLD)
    for k, title, side, t, z, wide, tall in (("evidence", "RESUME EVIDENCE", "b", 5.0, 2.95, 6.6, 3.7), ("score", "SCORED BY CODE", "b", 14.4, 2.95, 6.6, 3.7),
                                             ("tests", "TEST SUITE", "l", 9.4, 2.9, 5.6, 3.14), ("video:second-act", "DEMO REEL", "r", 9.4, 2.9, 5.6, 3.14)):
        r.word(title, side, t, z + tall / 2 + 0.24, 0.28, GOLD)
        r.screen(k, side, t, z, wide, tall, glow, frame=frame)
    for a, t in ((2.2, 90), (17.2, 270)):
        r.sofa(a, 3.4, t, 2.4, (0.30, 0.17, 0.09))
        r.plant(a, 5.6, 1.3, BRONZE)
    for a in (3.2, 15.4):
        r.box(a, 2.9, 0, a + 0.8, 3.9, 0.36, (0.10, 0.08, 0.07), S_POLISH, hit=True)


def washer(r, a, s, b, z, on):
    """Front loader at depth position b, facing +x (s 1) or -x (s -1)."""
    g = r.g
    q = sorted((a, a + s * 0.78))
    f, y = a + s * 0.79, b + 0.47

    def ring(rr, out, n=14):
        return [(f + s * out, y + s * rr * math.cos(2 * math.pi * i / n), z + 0.46 + rr * math.sin(2 * math.pi * i / n)) for i in range(n)]

    def plate(y0, y1, z0, z1, out, col, mat=CITY, glow=(0.0, 0.0)):
        g.poly([(f + s * out, y + s * y0, z + z0), (f + s * out, y + s * y1, z + z0), (f + s * out, y + s * y1, z + z1), (f + s * out, y + s * y0, z + z1)], col, mat, glow=glow)
    g.surf = S_METAL
    g.box(q[0], b, z, q[1], b + 0.94, z + 0.98, (0.56, 0.57, 0.58), skip="b")
    g.poly(ring(0.33, 0.0), (0.30, 0.31, 0.33))
    g.surf = S_PAINT
    if on:
        g.poly(ring(0.25, 0.012), (0.42, 0.62, 0.80), GLOW, glow=(0.42, 0.0))
        for _ in range(4):                 # clothes against the glass
            c = r.rs.choice(((0.50, 0.12, 0.14), (0.12, 0.20, 0.44), (0.56, 0.54, 0.50), (0.44, 0.34, 0.10)))
            yy, zz = y + r.rs.uniform(-0.13, 0.13), z + 0.46 + r.rs.uniform(-0.18, 0.04)
            g.poly([(f + s * 0.02, yy + s * 0.09 * math.cos(1.05 * i), zz + 0.08 * math.sin(1.05 * i)) for i in range(6)], c)
    else:
        g.poly(ring(0.25, 0.012), (0.02, 0.025, 0.035))
    plate(-0.36, 0.36, 0.84, 0.92, 0.012, (0.12, 0.13, 0.15))
    plate(0.18, 0.28, 0.86, 0.90, 0.016, (0.3, 1.0, 0.45) if on else CORAL, GLOW, (2.0, 0.0))


def home():
    """Cafe, laundromat and one flat, side by side behind the brick front."""
    r = Room("home", (-75.0, 12.5), 90, 33.0, 12.4)
    g, w, d, h, rs = r.g, r.w, r.d, r.h, r.rs
    cream, sage, white = (0.52, 0.44, 0.33), (0.34, 0.42, 0.40), (0.46, 0.52, 0.53)
    rooms = ((0, 9.1, (0.30, 0.19, 0.12), S_PLASTER, cream, S_PLASTER, (0.34, 0.30, 0.25), (0.3, 8.7)),
             (9.3, 19.3, (0.44, 0.46, 0.46), S_POLISH, white, S_POLISH, (0.42, 0.43, 0.43), (9.9, 17.9)),
             (19.5, w, (0.33, 0.21, 0.13), S_PLASTER, sage, S_PLASTER, (0.40, 0.38, 0.34), (20.9, 31.1)))
    for a0, a1, fl, fs, wc, ws, cc, (o0, o1) in rooms:
        r.floor(a0, 0, a1, d, fl, fs, 0.9, 0.16)
        r.wall((a0, d), (a0, 0), 0.16, h, wc, ws)
        r.wall((a1, 0), (a1, d), 0.16, h, wc, ws)
        r.wall((a1, d), (a0, d), 0.16, h, wc if a0 else (0.40, 0.19, 0.14), ws if a0 else S_BRICK)
        r.ceiling(a0, 0, a1, d, h, cc)
        for q in ((a0, 0, a0 + 0.04, d), (a1 - 0.04, 0, a1, d), (a0, d - 0.04, a1, d)):
            r.box(q[0], q[1], 0, q[2], q[3], 0.16, shade(wc, 1.25))
        r.front(a0, o0, wc)
        r.front(o1, a1, wc)
        r.front(o0, o1, wc, z0=3.7)
    for a in (9.1, 19.3):
        r.hit(a, 0, a + 0.2, d, 0, h, "b")
    # --- cafe
    r.counter(1.0, 8.2, 7.4, 9.1, OAK, (0.46, 0.44, 0.41), surf=S_PLASTER)
    r.box(5.2, 8.35, 1.08, 6.5, 8.95, 1.62, (0.50, 0.51, 0.53), S_METAL)             # espresso machine
    for k in range(3):
        g.cyl(5.5 + 0.35 * k, 8.3, 1.22, 1.30, 0.045, 0.045, DARK, 8)
    r.box(1.3, 8.3, 1.08, 3.6, 8.9, 1.55, (0.75, 0.62, 0.42), mat=GLOW, glow=(0.6, 0.0))      # pastry case
    for k in range(9):
        g.cbox(1.5 + 0.24 * k, 8.27, 1.2 + 0.18 * (k % 2), 0.15, 0.08, 0.08, (0.40, 0.22, 0.08))
    for z in (1.5, 2.1, 2.7):              # shelves with cups, jars and bottles
        r.box(0.8, d - 0.34, z, 4.4, d, z + 0.05, OAK, S_PLASTER, skip="")
        for k in range(12):
            c = rs.choice(((0.60, 0.58, 0.54), (0.42, 0.20, 0.10), (0.16, 0.26, 0.20), (0.55, 0.40, 0.18)))
            g.cyl(1.0 + 0.29 * k, d - 0.18, z + 0.05, z + 0.05 + rs.uniform(0.12, 0.30), 0.055, 0.05, c, 7)
    r.screen("menu", "b", 6.6, 2.35, 2.9, 1.6, WARM, use=False, frame=OAK)
    for a, b in ((1.6, 2.4), (1.6, 5.4), (4.2, 5.6), (7.9, 2.6)):
        x, y, z = r.p(a, b)
        g.at()
        cafe_set(g, x, y, z, rs)
        g.at(*r.o, r.rot)
    for a in (1.6, 4.4, 7.2):
        for b in (2.8, 6.0):
            g.beam((a, b, h), (a, b, 2.75), 0.02, DARK)
            g.surf = S_METAL
            g.cyl(a, b, 2.45, 2.75, 0.24, 0.05, (0.10, 0.18, 0.15), 14, cap=False)
            g.surf = S_PAINT
            g.poly([(a - 0.12, b + 0.12, 2.47), (a + 0.12, b + 0.12, 2.47), (a + 0.12, b - 0.12, 2.47), (a - 0.12, b - 0.12, 2.47)], WARM, GLOW, glow=(4.0, 0.0))
            r.lamp(a, b, 2.4, 130, WARM, (0.4, 0.4))
    r.plant(0.6, 0.8, 1.1, (0.40, 0.20, 0.12))
    # --- laundromat: two walls of machines, folding table, bench
    for a, s, levels in ((9.3, 1, 1), (19.3, -1, 2)):
        for k in range(9):
            for lv in range(levels):
                washer(r, a, s, 1.6 + 1.02 * k, lv * 1.0, rs.random() < 0.45)
        r.hit(min(a, a + s * 0.78), 1.6, max(a, a + s * 0.78), 10.8, 0, float(levels))
    r.box(13.2, 5.0, 0.86, 15.4, 7.4, 0.92, (0.56, 0.57, 0.56), S_POLISH, skip="")
    for a, b in ((13.3, 5.1), (15.3, 5.1), (15.3, 7.3), (13.3, 7.3)):
        g.beam((a, b, 0), (a, b, 0.86), 0.06, METAL)
    r.hit(13.2, 5.0, 15.4, 7.4, 0, 0.92)
    for a, b, c in ((13.8, 5.6, (0.50, 0.48, 0.44)), (14.7, 6.0, (0.14, 0.20, 0.42)), (14.0, 6.8, (0.42, 0.10, 0.12))):
        for k in range(3):
            r.box(a - 0.18, b - 0.14, 0.92 + 0.06 * k, a + 0.18, b + 0.14, 0.97 + 0.06 * k, shade(c, 0.85 + 0.15 * k), S_PLASTER)
    for a in (12.0, 14.3, 16.6):
        r.strip(a - 0.12, 1.2, a + 0.12, 10.8, h - 0.03, (0.90, 1.0, 0.96), 2.6, 420)
    r.word("WASH  DRY  FOLD", "b", 14.3, 3.2, 0.36, MINT, 2.0)
    r.box(11.6, d - 0.7, 0, 17.0, d - 0.2, 0.46, (0.30, 0.36, 0.38), S_PLASTER, hit=True)
    # --- the flat: living room in front, desk at the window, kitchen at the back
    r.floor(23.0, 3.2, 27.4, 7.2, (0.30, 0.10, 0.10), S_PLASTER, 0.9, 0.25, z=0.012)
    r.sofa(25.2, 7.7, 0, 2.6, (0.20, 0.24, 0.22))
    r.box(24.4, 4.9, 0, 26.0, 5.7, 0.40, OAK, S_PLASTER, hit=True)
    for k, c in enumerate(((0.50, 0.15, 0.12), (0.12, 0.22, 0.42), (0.52, 0.44, 0.22))):
        r.box(24.7 + 0.04 * k, 5.1, 0.40 + 0.035 * k, 25.2, 5.45, 0.433 + 0.035 * k, c)
    spines = ((0.42, 0.12, 0.10), (0.12, 0.20, 0.34), (0.50, 0.42, 0.28), (0.14, 0.26, 0.20), (0.50, 0.49, 0.46), (0.40, 0.26, 0.08), (0.20, 0.13, 0.28))
    for z in (0.35, 0.85, 1.35, 1.85, 2.35):     # shelf wall with books and records
        r.box(19.5, 2.2, z, 19.84, 7.4, z + 0.04, OAK, S_PLASTER, skip="w")
        b = 2.3
        while b < 7.2:
            t = rs.uniform(0.04, 0.08)
            if rs.random() < 0.88:
                r.box(19.55, b, z + 0.04, 19.55 + rs.uniform(0.18, 0.24), b + t, z + 0.04 + rs.uniform(0.24, 0.38), rs.choice(spines), skip="bw")
            else:
                b += 0.25
            b += t + 0.004
    r.hit(19.5, 2.2, 19.84, 7.4, 0, 2.4)
    r.box(20.0, 8.6, 0, 20.5, 10.4, 0.62, OAK, S_PLASTER, hit=True)      # record player on a cabinet
    r.box(20.04, 9.2, 0.62, 20.46, 9.75, 0.70, CHARCOAL, S_PLASTER)
    g.cyl(20.25, 9.48, 0.70, 0.715, 0.17, 0.17, (0.02, 0.02, 0.022), 20)
    g.cyl(20.25, 9.48, 0.715, 0.718, 0.055, 0.055, CORAL, 12)
    r.desk(22.4, 1.5, 180, 1.9)
    r.plant(20.2, 0.8, 0.9, (0.40, 0.20, 0.12))
    r.screen("about", "r", 5.4, 2.0, 3.6, 2.02, WARM, frame=OAK)
    r.screen("journal", "b", 25.6, 2.1, 3.4, 1.9, WARM, frame=OAK)
    r.screen("music", "l", 9.5, 1.95, 1.9, 1.07, WARM, frame=OAK, out=19.5)
    r.box(28.4, d - 0.65, 0, 32.4, d, 0.90, (0.16, 0.25, 0.27), S_PLASTER, hit=True)      # kitchen line
    r.box(28.35, d - 0.70, 0.90, 32.4, d, 0.95, (0.52, 0.50, 0.47), S_POLISH, skip="")
    r.box(28.4, d - 0.36, 1.55, 32.4, d, 2.35, (0.16, 0.25, 0.27), S_PLASTER, skip="")
    r.box(32.40, d - 0.8, 0, w, d - 0.05, 2.0, (0.52, 0.52, 0.52), S_METAL, hit=True)
    r.box(28.6, d - 0.34, 1.52, 32.2, d - 0.30, 1.55, WARM, mat=GLOW, glow=(2.2, 0.0), skip="t")
    r.lamp(30.4, d - 0.4, 1.45, 120, WARM, (3.4, 0.3))
    g.cyl(29.4, d - 0.35, 0.95, 1.15, 0.11, 0.09, (0.50, 0.14, 0.12), 10)
    g.surf = S_METAL                       # floor lamp, pendant
    g.beam((27.4, 8.2, 0), (27.4, 8.2, 1.6), 0.04, BRONZE)
    g.cyl(27.4, 8.2, 0, 0.03, 0.17, 0.17, BRONZE, 12)
    g.surf = S_PAINT
    g.cyl(27.4, 8.2, 1.5, 1.85, 0.26, 0.17, WARM, 14, GLOW, (1.7, 0.0))
    r.lamp(27.4, 8.2, 1.7, 170, WARM, kind="POINT")
    g.beam((25.2, 4.8, h), (25.2, 4.8, 2.9), 0.02, DARK)
    g.cyl(25.2, 4.8, 2.55, 2.9, 0.38, 0.10, (0.95, 0.72, 0.44), 16, GLOW, (1.3, 0.0))
    r.lamp(25.2, 4.8, 2.5, 330, WARM, (0.8, 0.8))
    r.lamp(30.0, 2.4, 3.6, 240, WARM, (1.4, 1.4))
    r.box(27.4, 0.35, 0.0, 28.8, 1.05, 0.012, (0.24, 0.20, 0.17), S_PLASTER)       # door mat
    r.box(31.6, 0.5, 0, 32.6, 0.9, 1.0, OAK, S_PLASTER, hit=True)


def institute():
    """Teaching lab: a classifier that trains while you watch, edges, a gallery."""
    r = Room("institute", (-76.4, -29.0), 180, 21.2, 15.0)
    g, w, h = r.g, r.w, r.h
    pale, ink = (0.85, 0.92, 1.0), (0.30, 0.50, 1.0)
    r.shell((0.40, 0.40, 0.39), WHITE_WALL, (0.36, 0.36, 0.36), S_PLASTER, inlay=(0.24, 0.25, 0.27))
    for a in (5.2, 16.0):
        for b in (4.4, 10.6):
            r.column(a, b, 0.38, (0.50, 0.49, 0.47))
    for a in (2.6, 7.9, 13.3, 18.6):
        for b in (3.0, 7.5, 12.0):
            r.strip(a - 1.3, b - 0.3, a + 1.3, b + 0.3, h - 0.03, (0.95, 0.97, 1.0), 2.0, 260)
    for k, title, side, t, z, wide, tall in (("learn", "MACHINE LEARNING LAB", "b", 5.4, 2.9, 6.4, 3.4), ("edges", "COMPUTER VISION", "b", 15.8, 2.9, 6.4, 3.4),
                                             ("satellite", "RESEARCH SHOWCASE", "l", 7.6, 2.8, 5.6, 3.14), ("school", "EDUCATION", "r", 7.6, 2.8, 5.6, 3.14)):
        r.word(title, side, t, z + tall / 2 + 0.26, 0.28, ink, 2.0)
        r.screen(k, side, t, z, wide, tall, pale)
    r.counter(9.0, 2.4, 12.2, 3.3, WHITE_WALL, OAK, line=ICE)
    r.monitor(10.0, 2.9, 1.08, 180)
    for a in (8.4, 10.6, 12.8):            # rows of seats facing the lab wall
        for b in (6.4, 9.0):
            r.desk(a, b, 0, 1.9, (0.46, 0.42, 0.36))
    r.box(2.0, 11.4, 0, 3.6, 12.4, 0.9, (0.20, 0.21, 0.24), S_METAL, hit=True)      # robot arm on a bench
    g.surf = S_METAL
    pts = [(2.8, 11.9, 0.9), (2.8, 11.9, 1.35), (3.2, 11.7, 1.95), (2.75, 11.3, 2.2), (2.5, 11.1, 1.85)]
    for p, q, t in zip(pts, pts[1:], (0.26, 0.18, 0.14, 0.09)):
        g.beam(p, q, t, (0.62, 0.34, 0.08))
        g.cbox(*q, t * 1.15, t * 1.15, t * 1.15, STEEL)
    g.surf = S_PAINT
    for a, b, s in ((1.0, 1.0, 1.4), (w - 1.0, 1.0, 1.4), (10.6, 14.2, 1.2)):
        r.plant(a, b, s, WHITE_WALL)
    r.sofa(18.8, 3.4, 270, 2.2, (0.14, 0.22, 0.42))


def cloud():
    """Data hall: two rows of cabinets, a map of the pipeline, cold light."""
    r = Room("cloud", (133.0, 39.0), -90, 20.0, 19.0)
    g, w, d, h = r.g, r.w, r.d, r.h
    wall, shine = (0.24, 0.25, 0.28), (0.60, 0.78, 1.0)
    r.shell((0.19, 0.20, 0.225), wall, (0.07, 0.075, 0.085), S_CONC, S_METAL, skirt=CHARCOAL)
    r.front(0, 0.4, wall, S_CONC)
    r.front(19.6, w, wall, S_CONC)
    for b in (3.0, 8.0, 13.0):
        r.strip(2.0, b - 0.07, w - 2.0, b + 0.07, h - 0.03, (0.80, 0.90, 1.0), 2.8, 330)
    for a, t in ((5.6, 270), (6.7, 90), (13.3, 270), (14.4, 90)):      # cabinets back to back
        for k in range(8):
            r.rack(a, 6.6 + 0.62 * k, t)
    for a in (6.15, 13.85):                # cable trays over them, blue light down the aisles
        g.surf = S_METAL
        g.box(a - 1.0, 6.2, 2.45, a + 1.0, 11.3, 2.6, (0.28, 0.29, 0.32), skip="")
        for k in range(4):
            g.beam((a - 0.8 + 0.5 * k, 6.3, 2.7), (a - 0.8 + 0.5 * k, 11.2, 2.7), 0.09, ((0.42, 0.26, 0.05), (0.10, 0.18, 0.42), (0.30, 0.31, 0.34), (0.10, 0.18, 0.42))[k])
        g.surf = S_PAINT
        for e in (-0.98, 0.98):
            r.box(a + e - 0.02, 6.2, 2.40, a + e + 0.02, 11.3, 2.45, (0.30, 0.50, 1.0), mat=GLOW, glow=(2.2, 0.0), skip="t")
            r.lamp(a + e * 1.5, 8.8, 2.4, 150, (0.35, 0.55, 1.0), (0.4, 4.6))
    g.surf = S_METAL                       # pipes under the ceiling
    for a, c in ((1.0, (0.14, 0.22, 0.42)), (1.4, (0.14, 0.22, 0.42)), (18.8, (0.42, 0.26, 0.05))):
        for k in range(5):
            g.beam((a, d * k / 5, h - 0.4), (a, d * (k + 1) / 5, h - 0.4), 0.20, c)
    g.surf = S_PAINT
    for k, title, side, t, z, wide, tall in (("flow", "EVENT PIPELINE", "b", 10.0, 3.05, 7.2, 3.8), ("threat", "THREAT INTELLIGENCE", "l", 4.2, 2.8, 5.0, 2.8),
                                             ("anomaly", "ANOMALY DETECTION", "r", 4.2, 2.8, 5.0, 2.8), ("video:cyvora", "CYVORA DEMO", "l", 14.4, 2.8, 5.0, 2.8)):
        r.word(title, side, t, z + tall / 2 + 0.24, 0.26, BLUE)
        r.screen(k, side, t, z, wide, tall, shine)
    r.counter(8.2, 3.0, 11.8, 3.9, (0.10, 0.11, 0.13), (0.24, 0.25, 0.28), line=BLUE)
    for a in (9.2, 10.8):
        r.monitor(a, 3.5, 1.08, 180, 0.6)
    for b in (13.0, 15.4):
        r.desk(17.9, b, 270, 1.9, (0.12, 0.13, 0.15))


def station():
    """Midtown station: stair, ticket gates, one platform, two dark tunnels."""
    g = ROOMS["station"] = Geo()
    info = INSIDE["station"]
    info.update(screens=[], holos=[], uses=[])
    x0, y0, x1, y1 = HALL
    sx0, sy0, sx1, sy1 = STAIR
    ex, edge = -19.6, 26.4                 # east end of the hall, platform edge
    top_z = DEEP + 4.2
    rs = random.Random(9)
    grey, black = (0.10, 0.10, 0.105), (0.02, 0.02, 0.022)
    green, step_col = (0.10, 0.17, 0.15), (0.34, 0.34, 0.35)

    def wall(a, b, z0, z1, col=TILE, surf=S_POLISH, step=1.3):
        g.surf = surf
        tiled(g, a, b, z0, z1, col, step, 0.06, rs)
        g.surf = S_PAINT

    def slab(q, z, col, surf, step=1.0, up=True):
        g.surf = surf
        sheet(g, q, z, col, step, up, 0.08, rs)
        g.surf = S_PAINT
    # floors: platform, yellow edge, track bed running into the tunnels
    slab((x0, y0, sx0, edge - 0.6), DEEP, (0.33, 0.33, 0.32), S_POLISH)
    slab((sx0, sy1 + 0.3, ex, edge - 0.6), DEEP, (0.33, 0.33, 0.32), S_POLISH)
    slab((x0, edge - 0.6, ex, edge), DEEP, (0.62, 0.44, 0.06), S_SLAB, 0.9)
    collide(x0, y0, RAILS - 1, ex, edge, DEEP, "g")
    wall((x0, edge), (ex, edge), RAILS, DEEP, (0.26, 0.26, 0.27), S_CONC)
    t0, t1 = x0 - 14, ex + 14
    slab((t0, edge, t1, y1), RAILS, (0.12, 0.115, 0.11), S_PAVE, 2.4)
    g.surf = S_RUST
    for y in (28.1, 29.55):
        for k in range(12):
            g.box(t0 + (t1 - t0) * k / 12, y - 0.04, RAILS + 0.10, t0 + (t1 - t0) * (k + 1) / 12, y + 0.04, RAILS + 0.26, (0.36, 0.33, 0.30), skip="bew")
    g.surf = S_PLASTER
    x = t0 + 0.4
    while x < t1:
        g.box(x, 27.5, RAILS, x + 0.24, 30.15, RAILS + 0.10, (0.13, 0.10, 0.08), skip="b")
        x += 0.85
    g.surf = S_PAINT
    # walls, with skirting and a coloured band
    inner = [((x0, y0), (sx0, y0)), ((sx0, y0), (sx0, sy0)), ((ex, sy1 + 0.3), (ex, edge)), ((x0, edge), (x0, y0)), ((sx0, sy1 + 0.3), (ex, sy1 + 0.3))]
    for a, b in inner:
        wall(a, b, DEEP, top_z)
        ln = math.hypot(b[0] - a[0], b[1] - a[1])
        n = (-(b[1] - a[1]) / ln * 0.02, (b[0] - a[0]) / ln * 0.02)
        a2, b2 = (a[0] + n[0], a[1] + n[1]), (b[0] + n[0], b[1] + n[1])
        wall(a2, b2, DEEP, DEEP + 0.22, grey, step=3.0)
        wall(a2, b2, DEEP + 2.75, DEEP + 3.09, (0.06, 0.17, 0.14), step=3.0)
    wall((t1, y1), (t0, y1), RAILS, top_z)
    wall((t1, y1 - 0.02), (t0, y1 - 0.02), DEEP + 2.75, DEEP + 3.09, (0.06, 0.17, 0.14), step=3.0)
    for q in ((x0 - 0.4, y0 - 0.4, sx0, y0), (sx0, y0 - 0.4, ex + 0.4, sy0), (ex, sy1, ex + 0.4, y1), (x0 - 0.4, y0, x0, y1), (x0, y1, ex, y1 + 0.4)):
        collide(q[0], q[1], RAILS, q[2], q[3], top_z, "p")
    for x in (-46, -36, -26):              # name of the station in the tiles
        g.text("MIDTOWN", 0.24, (x, y1 - 0.04, DEEP + 2.92), (1, 0, 0), (0, 0, 1), (0.92, 0.92, 0.88), 0.9)
    for a, s in ((x0, -1), (ex, 1)):       # tunnel mouths, dark beyond
        e = a + s * 14
        end = ((e, y1), (e, edge)) if s < 0 else ((e, edge), (e, y1))
        wall(*end, RAILS, top_z, black, S_CONC, 3.0)
        wall((min(a, e), edge), (max(a, e), edge), RAILS, top_z, grey, S_CONC, 3.0)
        slab((min(a, e), edge, max(a, e), y1), top_z, (0.09, 0.09, 0.095), S_CONC, 3.0, up=False)
        g.box(a + s * 6 - 0.1, y1 - 0.06, DEEP + 1.2, a + s * 6 + 0.1, y1, DEEP + 1.45, (0.35, 0.55, 1.0), GLOW, (2.4, 0.0))
        light("POINT", (a + s * 6, y1 - 0.5, DEEP + 1.4), 40, (0.35, 0.55, 1.0))
    # ceiling round the stair opening, steel beams, riveted columns, tube lights
    for q in ((x0, y0, sx0, y1), (sx0, sy1, ex, y1)):
        slab(q, top_z, (0.30, 0.31, 0.31), S_PLASTER, 2.2, up=False)
    g.surf = S_METAL
    for x in (-49, -45, -41, -37, -33, -28.5, -24):
        g.box(x - 0.12, y0 if x < sx0 else sy1 + 0.3, top_z - 0.34, x + 0.12, y1, top_z, green, skip="tns")
        g.box(x - 0.13, 24.3, DEEP, x + 0.13, 24.56, top_z - 0.3, green, skip="bt")
        g.box(x - 0.2, 24.23, DEEP, x + 0.2, 24.63, DEEP + 0.3, shade(green, 0.8), skip="b")
        collide(x - 0.16, 24.27, DEEP, x + 0.16, 24.59, top_z, "p")
    g.surf = S_PAINT
    for y, a0, a1 in ((25.4, x0 + 1, ex - 0.6), (18.4, x0 + 1, sx0 - 1), (22.6, x0 + 1, ex - 0.6)):
        x = a0
        while x < a1 - 1.6:
            g.box(x, y - 0.09, top_z - 0.46, x + 1.5, y + 0.09, top_z - 0.38, (0.5, 0.5, 0.5), skip="b")
            g.poly([(x, y + 0.06, top_z - 0.47), (x + 1.5, y + 0.06, top_z - 0.47), (x + 1.5, y - 0.06, top_z - 0.47), (x, y - 0.06, top_z - 0.47)], (0.92, 1.0, 0.94), GLOW, glow=(3.0, 0.0))
            x += 3.0
        light("AREA", ((a0 + a1) / 2, y, top_z - 0.5), 34 * (a1 - a0), (0.90, 1.0, 0.94), (0, 0, -1), (a1 - a0, 0.3))
    # the stair: tiled cheeks, hand rails, light from above
    n, run, rise = 31, 0.30, (KERB - DEEP) / 31
    for i in range(n):
        z, a, b = KERB - rise * (i + 1), sx1 - run * (i + 1), sx1 - run * i
        g.surf = S_SLAB
        g.poly([(a, sy0, z), (b, sy0, z), (b, sy1, z), (a, sy1, z)], step_col)
        g.poly([(b, sy0, z + rise), (b, sy1, z + rise), (b, sy1, z), (b, sy0, z)], shade(step_col, 0.7))
        g.surf = S_PAINT
        g.poly([(a, sy0, z + 0.004), (a + 0.05, sy0, z + 0.004), (a + 0.05, sy1, z + 0.004), (a, sy1, z + 0.004)], (0.60, 0.44, 0.08))
        if i < n - 1:
            collide(a, sy0, RAILS, b, sy1, z, "g")
    foot = sx1 - run * n
    slab((sx0, sy0, foot, sy1), DEEP, (0.33, 0.33, 0.32), S_POLISH)
    wall((sx0, sy0), (sx1, sy0), DEEP, KERB)
    wall((sx1, sy1), (sx0, sy1), DEEP, KERB)
    wall((sx0, sy1), (sx0, sy1 + 0.3), DEEP, top_z)
    wall((sx0, sy1), (sx0, sy0), top_z, KERB, (0.20, 0.21, 0.23), S_GRANITE)
    collide(sx0, sy1, RAILS, ex, sy1 + 0.3, 0, "p")
    steel = (0.44, 0.45, 0.47)
    g.surf = S_METAL
    for y in (sy0 + 0.10, sy1 - 0.10):
        g.beam((sx1 - 0.2, y, KERB + 0.86), (foot, y, DEEP + 0.86), 0.06, steel)
        for k in range(6):
            t = (k + 0.5) / 6
            p = (sx1 - 0.2 + (foot - sx1 + 0.2) * t, y, KERB + (DEEP - KERB) * t)
            g.beam(p, (p[0], y, p[2] + 0.86), 0.04, steel)
    light("AREA", (sx0 + 4, (sy0 + sy1) / 2, -0.6), 260, (0.92, 0.98, 1.0), (-0.4, 0, -1), (5, 2))
    # gates and the fence beside them
    for k in range(5):
        y = sy0 - 1.2 + 1.35 * k
        g.surf = S_METAL
        g.box(-34.4, y - 0.12, DEEP, -33.1, y + 0.12, DEEP + 1.0, (0.42, 0.43, 0.45), skip="b")
        g.surf = S_PAINT
        g.box(-34.3, y - 0.06, DEEP + 1.0, -33.9, y + 0.06, DEEP + 1.015, (0.3, 1.0, 0.45), GLOW, (1.6, 0.0), skip="b")
        collide(-34.4, y - 0.12, DEEP, -33.1, y + 0.12, DEEP + 1.0, "p")
    g.surf = S_METAL
    for z in (0.15, 1.05):
        g.beam((-33.7, 21.3, DEEP + z), (-33.7, 24.2, DEEP + z), 0.05, steel)
    for k in range(16):
        g.beam((-33.7, 21.4 + 0.18 * k, DEEP + 0.15), (-33.7, 21.4 + 0.18 * k, DEEP + 1.05), 0.025, steel)
    collide(-33.74, 21.3, DEEP, -33.66, 24.2, DEEP + 1.05, "p")
    for x in (-37.2, -38.6):               # ticket machines
        g.surf = S_METAL
        g.box(x - 0.55, y0, DEEP, x + 0.55, y0 + 0.6, DEEP + 2.0, (0.10, 0.17, 0.30), skip="bs")
        g.surf = S_PAINT
        g.poly([(x + 0.36, y0 + 0.61, DEEP + 1.15), (x - 0.36, y0 + 0.61, DEEP + 1.15), (x - 0.36, y0 + 0.61, DEEP + 1.65), (x + 0.36, y0 + 0.61, DEEP + 1.65)], (0.30, 0.55, 1.0), GLOW, glow=(1.0, 0.0))
        collide(x - 0.55, y0, DEEP, x + 0.55, y0 + 0.6, DEEP + 2.0, "p")
    for x in (-47, -39, -26.3, -22.2):     # benches
        g.surf = S_PLASTER
        g.box(x - 1.1, 23.2, DEEP + 0.42, x + 1.1, 23.7, DEEP + 0.48, OAK)
        g.surf = S_METAL
        for a in (-0.9, 0, 0.9):
            g.box(x + a - 0.04, 23.24, DEEP, x + a + 0.04, 23.66, DEEP + 0.42, DARK, skip="bt")
        collide(x - 1.1, 23.2, DEEP, x + 1.1, 23.7, DEEP + 0.48, "p")
    # line map on the end wall
    w, h, z = 5.2, 2.6, DEEP + 1.6
    cy = 20.4
    g.box(x0, cy - w / 2 - 0.1, z - h / 2 - 0.1, x0 + 0.05, cy + w / 2 + 0.1, z + h / 2 + 0.1, STEEL, skip="w")
    g.surf = S_PAINT
    info["screens"].append({"k": "lines", "c": gp((x0 + 0.06, cy, z)), "u": g3((0, 1, 0)), "n": g3((1, 0, 0)), "w": w, "h": h})
    info["uses"].append({"k": "lines", "p": gp((x0 + 2.2, cy, DEEP))})
    light("AREA", (x0 + 0.8, cy, z + 0.4), 150, (0.92, 0.98, 1.0), (1, 0, -0.3), (4, 1.6))
    for x in (-43.0, -30.0):               # signs hung over the platform
        g.surf = S_METAL
        g.box(x - 1.7, 24.0, top_z - 1.0, x + 1.7, 24.12, top_z - 0.55, (0.02, 0.022, 0.026))
        for a in (-1.4, 1.4):
            g.beam((x + a, 24.06, top_z - 0.55), (x + a, 24.06, top_z), 0.04, STEEL)
        g.surf = S_PAINT
        for y, s in ((23.99, 1), (24.13, -1)):
            g.text("ALL DISTRICTS", 0.2, (x, y, top_z - 0.78), (s, 0, 0), (0, 0, 1), (0.95, 0.95, 0.9), 1.6)
    info["edge"] = round(-edge, 2)
    info["track"] = {"z": -28.82, "y": round(RAILS + 0.26, 2), "x0": round(t0, 2), "x1": round(t1, 2)}


def furnish():
    """Build every room. Runs after the blocks, which register the rooms."""
    for make in (legacy, sentinel, exchange, second_act, home, institute, cloud, station):
        make()
    for k, g in ROOMS.items():
        g.at()
        log("room", k, g.tris(), "tris,", len(INSIDE[k]["screens"]), "screens")
