"""The eight named buildings of Midtown and the plaza between them (ADR-009).

Each function builds one block: massing, facade, entrance, roof, and the
colliders that leave its ground floor hollow. What stands inside is in
`city_interiors.py`; `INSIDE` is where the two meet.

    A sentinel   B exchange   C second_act   D homes
    E institute  F legacy     G cloud        H plaza
"""

import math
import random

from city_core import *  # noqa: F401,F403
from city_parts import *  # noqa: F401,F403

ICE = (0.72, 0.84, 1.0)
CYAN = (0.10, 0.72, 0.95)            # Sentinel edge light only, see ADR-009
BRONZE = (0.36, 0.22, 0.11)
STEEL = (0.16, 0.18, 0.22)
LIMESTONE = (0.56, 0.53, 0.48)
RAW = (0.42, 0.42, 0.44)             # exposed concrete
SOIL = (0.07, 0.055, 0.045)
SHRUB = (0.07, 0.15, 0.085)
BLUE_GLASS, BRONZE_GLASS = (0.44, 0.62, 1.0), (1.0, 0.68, 0.38)
SMOKE_GLASS, PALE_GLASS = (0.55, 0.62, 0.78), (0.78, 0.90, 1.0)
CLEAR_GLASS = (0.86, 0.90, 1.0)


# ------------------------------------------------------------ small pieces
def rod(g, P, a, b, th, col, mat=CITY, glow=(0.0, 0.0)):
    g.beam(P(*a), P(*b), th, col, mat, glow)


def wall_box(P, a0, a1, d0, d1, z0, z1, kind="p"):
    """Collider of a box given in a wall's own frame."""
    p, q = P(a0, 0, d0), P(a1, 0, d1)
    collide(min(p[0], q[0]), min(p[1], q[1]), z0, max(p[0], q[0]), max(p[1], q[1]), z1, kind)


def pane(g, pts, tint, cell=(1, 2), strength=0.9, clear=0.0):
    """See-through glass. The atlas cell stands in for the room when far."""
    g.poly(pts, tint, GLASS, cell_uv(*cell), (strength, clear))


def back(g, P, a0, a1, d, z0, z1, col):
    """Inner face of a frame member, seen from the room."""
    g.poly([P(a1, z0, d), P(a0, z0, d), P(a0, z1, d), P(a1, z1, d)], col)


def glass_front(g, p0, u, n, a0, a1, doors, z, h, metal, tint, cell=(1, 2), strength=0.9, step=2.3, lamp=WARM):
    """Glazed ground floor from a0 to a1 with open doorways (centre, width)."""
    P = framed(p0, u, n)
    cuts = sorted(doors)
    spans, x = [], a0
    for c, w in cuts:
        spans.append((x, c - w / 2))
        x = c + w / 2
    spans.append((x, a1))
    g.surf = S_METAL
    head = min(3.05, h - 0.55)
    for a, b in spans:
        if b - a < 0.05:
            continue
        k = max(1, round((b - a) / step))
        for i in range(k + 1):
            m = min(max(a + (b - a) * i / k, a + 0.05), b - 0.05)
            wbox(g, P, m - 0.05, m + 0.05, -0.16, 0.10, z, z + h, metal, skip="tb")
            back(g, P, m - 0.05, m + 0.05, -0.16, z, z + h, metal)
        for lo, hi in ((z, z + 0.16), (z + head, z + head + 0.09), (z + h - 0.12, z + h)):
            wbox(g, P, a, b, -0.10, 0.07, lo, hi, metal, skip="lr")
            back(g, P, a, b, -0.10, lo, hi, metal)
        for i in range(k):
            l, r = a + (b - a) * i / k, a + (b - a) * (i + 1) / k
            for lo, hi in ((z + 0.16, z + head), (z + head + 0.09, z + h - 0.12)):
                pane(g, [P(l, lo, -0.03), P(r, lo, -0.03), P(r, hi, -0.03), P(l, hi, -0.03)], tint, cell, strength)
        wall_box(P, a, b, -0.18, 0.08, 0, z + h, "b")
        far_glow([P(a, z, 0.02), P(b, z, 0.02), P(b, z + h, 0.02), P(a, z + h, 0.02)], shade(tint, 0.8), 0.42 * strength)
    for c, w in cuts:
        l, r = c - w / 2, c + w / 2
        for m in (l, r):
            wbox(g, P, m - 0.09, m + 0.09, -0.24, 0.16, z, z + h, metal, skip="tb")
            back(g, P, m - 0.09, m + 0.09, -0.24, z, z + h, metal)
        wbox(g, P, l, r, -0.22, 0.14, z + head, z + head + 0.26, metal, skip="lr")
        back(g, P, l, r, -0.22, z + head, z + head + 0.26, metal)
        g.surf = S_PAINT
        wbox(g, P, l + 0.1, r - 0.1, 0.14, 0.16, z + head + 0.08, z + head + 0.15, lamp, GLOW, (2.2, 0.0), skip="lrtb")
        g.surf = S_METAL
        pane(g, [P(l, z + head + 0.26, -0.03), P(r, z + head + 0.26, -0.03), P(r, z + h, -0.03), P(l, z + h, -0.03)], tint, cell, strength)
        for s, e in ((l, l - w * 0.46), (r, r + w * 0.46)):      # the leaves, slid open
            lo, hi = min(s, e), max(s, e)
            pane(g, [P(lo, z + 0.05, -0.22), P(hi, z + 0.05, -0.22), P(hi, z + head, -0.22), P(lo, z + head, -0.22)], tint, cell, strength * 0.4)
            for zz in (0.05, 1.05, head - 0.06):
                rod(g, P, (lo, z + zz, -0.22), (hi, z + zz, -0.22), 0.06, metal)
        wall_box(P, l, r, -0.18, 0.08, z + head, z + h, "b")
        far_glow([P(l, z, 0.02), P(r, z, 0.02), P(r, z + head, 0.02), P(l, z + head, 0.02)], lamp, 0.55)
    g.surf = S_PAINT


def canopy(g, P, a0, a1, depth, z, col, lamp=WARM, posts=(), th=0.26, power=420):
    """Entrance roof with downlights, on posts or hung from rods."""
    g.surf = S_METAL
    wbox(g, P, a0, a1, 0, depth, z, z + th, col)
    k = max(2, round((a1 - a0) / 2.2))
    for i in range(k):
        m = a0 + (a1 - a0) * (i + 0.5) / k
        for d in ((depth * 0.35, depth * 0.75) if depth > 2.4 else (depth * 0.55,)):
            g.poly([P(m - 0.14, z - 0.01, d - 0.14), P(m + 0.14, z - 0.01, d - 0.14), P(m + 0.14, z - 0.01, d + 0.14), P(m - 0.14, z - 0.01, d + 0.14)], lamp, GLOW, glow=(4.0, 0.0))
    g.surf = S_PAINT
    wbox(g, P, a0, a1, depth, depth + 0.02, z + 0.08, z + 0.13, lamp, GLOW, (1.6, 0.0), skip="lrtb")
    g.surf = S_METAL
    for a in posts:
        rod(g, P, (a, KERB, depth - 0.35), (a, z, depth - 0.35), 0.24, col)
        wall_box(P, a - 0.16, a + 0.16, depth - 0.5, depth - 0.2, 0, z)
    if not posts:
        for a in (a0 + 0.3, a1 - 0.3):
            rod(g, P, (a, z + th + 1.7, 0), (a, z + th, depth - 0.3), 0.06, col)
    wall_box(P, a0, a1, 0, depth, z, z + th, "b")
    o, q = P(0, 0, 0), P(0, 0, 1)
    n = (q[0] - o[0], q[1] - o[1])
    light("AREA", P((a0 + a1) / 2, z - 0.1, depth * 0.55), power, lamp, (n[0] * 0.15, n[1] * 0.15, -1),
          (abs(a1 - a0) * 0.8, depth * 0.7) if abs(n[1]) > 0.5 else (depth * 0.7, abs(a1 - a0) * 0.8))
    g.surf = S_PAINT


def shaft(g, q, z, fl, style, col, rs, kit=None, detail=None, lit=None, fh=FLOOR, sides="senw"):
    """Facades of one tier; detail may be given per side."""
    for s in sides:
        p0, p1, u, n, ln = side(*q, s)
        d = 2 if detail is None else detail.get(s, 1)
        facade(g, p0, u, n, ln, z, fl, style, col, rs, d, lit, fh=fh, kit=kit)
    return z + fl * fh


def ledge(g, q, z, h, d, col, surf=S_CONC):
    g.surf = surf
    for s in "senw":
        p0, p1, u, n, ln = side(*q, s)
        band(g, p0, u, n, ln, z, h, d, col, d)
    g.surf = S_PAINT


def edge_line(g, x, y, z0, z1, col, strength=2.2, th=0.12):
    """Light tube standing on a corner."""
    k = max(1, int((z1 - z0) / 14))
    for j in range(k):
        g.beam((x, y, z0 + (z1 - z0) * j / k + 0.1), (x, y, z0 + (z1 - z0) * (j + 1) / k - 0.1), th, col, GLOW, (strength, 0.0))
    for px, py in ((0.17, 0), (0, 0.17)):
        far_glow([(x - px, y - py, z0), (x + px, y + py, z0), (x + px, y + py, z1), (x - px, y - py, z1)], col, strength * 0.55)


def uplight(q, z, col, power=700, sides="senw", out=1.2):
    for s in sides:
        p0, p1, u, n, ln = side(*q, s)
        light("AREA", (p0[0] + u[0] * ln / 2 + n[0] * out, p0[1] + u[1] * ln / 2 + n[1] * out, z), power, col,
              (-n[0] * 0.35, -n[1] * 0.35, 1), (ln * 0.8, 0.5) if abs(n[1]) > 0.5 else (0.5, ln * 0.8))


def base_wall(g, q, s, z, h, col, surf, rs, windows=True, lamp=WARM):
    """Closed ground floor of a landmark: panels, plinth, a few tall windows."""
    p0, p1, u, n, ln = side(*q, s)
    P = framed(p0, u, n)
    g.surf = surf
    plain(g, p0, u, ln, z, z + h, col, 3.2)
    g.surf = S_GRANITE
    band(g, p0, u, n, ln, z, 0.55, 0.12, shade(col, 0.6))
    k = max(1, round(ln / 5))
    for i in range(1, k):
        a = ln * i / k
        g.surf = surf
        wbox(g, P, a - 0.28, a + 0.28, 0, 0.18, z + 0.55, z + h - 0.7, shade(col, 1.15), skip="tb")
    if windows:
        for i in range(k):
            a, b = ln * i / k + 0.9, ln * (i + 1) / k - 0.9
            if b - a < 1.2 or rs.random() < 0.25:
                continue
            g.surf = S_METAL
            wbox(g, P, a - 0.08, b + 0.08, 0, 0.1, z + 1.0, z + 1.1, STEEL)
            g.surf = S_PAINT
            g.poly([P(a, z + 1.1, 0.03), P(b, z + 1.1, 0.03), P(b, z + h - 1.6, 0.03), P(a, z + h - 1.6, 0.03)], (1, 1, 1), GLOW, cell_uv(rs.randrange(8), 2), (1.2, 0.0))
        light("AREA", P(ln / 2, z + h * 0.5, 1.0), 22 * ln, lamp, (n[0], n[1], -0.7), (ln * 0.7, 2) if abs(n[1]) > 0.5 else (2, ln * 0.7))
    g.surf = S_PAINT


def hollow(q, room, z, ceiling, h):
    """Ground-floor colliders: solid round the room, a slab over it."""
    solid(*q, [room], 0, z + h)
    collide(*room[:2], z + ceiling, *room[2:], z + h)


def tier_box(q, z0, z1):
    collide(*q[:2], z0, *q[2:], z1)


# ---------------------------------------------------------------- planting
def shrubs(g, x0, y0, x1, y1, z, rs, n, r=0.34):
    g.surf = S_LEAF
    wide = x1 - x0 > y1 - y0
    for i in range(n):
        t = (i + 0.5) / n
        x = x0 + (x1 - x0) * (t if wide else rs.random())
        y = y0 + (y1 - y0) * (rs.random() if wide else t)
        bush(g, (x, y, z + r * 0.5), r * rs.uniform(0.8, 1.25), shade(SHRUB, rs.uniform(0.7, 1.4)), rs)
    g.surf = S_PAINT


def bush(g, c, r, col, rs, n=26):
    """Clipped shrub: a round body the shader covers in leaves, and loose shoots."""
    crown(g, c, r * 0.94, shade(col, 0.8), rs)
    for k in range(n):                     # evenly spread directions, upper two thirds
        u = 1 - 1.45 * (k + 0.5) / n
        t, s = k * 2.39996 + rs.random() * 0.5, math.sqrt(max(0.0, 1 - u * u))
        d = (s * math.cos(t), s * math.sin(t), u)
        p = tuple(c[i] + d[i] * r * rs.uniform(0.80, 1.02) for i in (0, 1, 2))
        e = (-math.sin(t), math.cos(t), rs.uniform(-0.5, 0.5))                     # across the leaf
        f = (e[1] * d[2] - e[2] * d[1], e[2] * d[0] - e[0] * d[2], e[0] * d[1] - e[1] * d[0])
        a, b = r * rs.uniform(0.10, 0.15), r * rs.uniform(0.20, 0.30)
        lift = rs.uniform(-0.05, 0.16) * r
        q = [tuple(p[i] + e[i] * x * a - f[i] * y * b + d[i] * z for i in (0, 1, 2)) for x, y, z in ((0, -1, -lift), (1, 0, 0), (0, 1, lift), (-1, 0, 0))]
        g.poly(q[::-1], shade(col, rs.uniform(0.75, 1.7)))


def crown(g, c, r, col, rs, n=10, m=5):
    """Lumpy ball without a base, denser rings than an icosahedron."""
    lump = [[r * rs.uniform(0.88, 1.08) for _ in range(n)] for _ in range(m)]

    def P(i, k):
        if i == m:
            return (c[0], c[1], c[2] + r * 0.97)
        a, b = 2 * math.pi * (k % n) / n + i * 0.3, -0.75 + 2.2 * i / m
        s = lump[i][k % n]
        return (c[0] + math.cos(a) * math.cos(b) * s, c[1] + math.sin(a) * math.cos(b) * s, c[2] + math.sin(b) * s)
    for i in range(m):
        for k in range(n):
            q = [P(i, k), P(i, k + 1), P(i + 1, k + 1), P(i + 1, k)]
            g.poly(q if i < m - 1 else q[:3], shade(col, rs.uniform(0.85, 1.15)))


def planter(g, x0, y0, x1, y1, z, rs, h=0.55, col=RAW, n=None):
    g.surf = S_CONC
    t = 0.12
    g.box(x0, y0, z, x1, y1, z + h, col, skip="bt")
    for a, b, c, d in ((x0, y0, x1, y0 + t), (x0, y1 - t, x1, y1), (x0, y0 + t, x0 + t, y1 - t), (x1 - t, y0 + t, x1, y1 - t)):
        g.poly([(a, b, z + h), (c, b, z + h), (c, d, z + h), (a, d, z + h)], shade(col, 1.15))
    g.poly([(x0 + t, y0 + t, z + h - 0.06), (x1 - t, y0 + t, z + h - 0.06), (x1 - t, y1 - t, z + h - 0.06), (x0 + t, y1 - t, z + h - 0.06)], SOIL)
    ln = max(x1 - x0, y1 - y0)
    shrubs(g, x0 + 0.3, y0 + 0.3, x1 - 0.3, y1 - 0.3, z + h, rs, n or max(2, round(ln / 0.72)))
    collide(x0, y0, z - 0.2, x1, y1, z + h, "p")


def lawn(g, x0, y0, x1, y1, h, col, rs):
    """Raised grass square with a seat-high rim (its top is ground mesh)."""
    g.surf = S_CONC
    g.box(x0, y0, KERB, x1, y1, KERB + h, col, skip="bt")
    g.surf = S_PAINT
    t = 0.5
    HOLES.setdefault(HERE_NOW["block"], []).append((x0, y0, x1, y1))
    inner = (x0 + t, y0 + t, x1 - t, y1 - t)
    top(x0, y0, x1, y1, KERB + h, shade(col, 1.1), [inner], S_CONC)
    top(*inner, KERB + h - 0.06, (0.055, 0.115, 0.06), (), S_LEAF)
    collide(x0, y0, 0, x1, y1, KERB + h, "g")


def bollards(g, pts, z=KERB, col=STEEL, lamp=None):
    for x, y in pts:
        g.surf = S_METAL
        g.cyl(x, y, z, z + 0.85, 0.11, 0.11, col, 8)
        if lamp:
            g.cyl(x, y, z + 0.70, z + 0.76, 0.118, 0.118, lamp, 8, GLOW, (2.4, 0.0), cap=False)
        collide(x - 0.12, y - 0.12, 0, x + 0.12, y + 0.12, z + 0.85, "p")
    g.surf = S_PAINT


def rail(g, pts, z, h=1.08, col=STEEL, glass=None, kind="p"):
    """Safety railing along a polyline; glass infill when a tint is given."""
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        ln = math.hypot(x1 - x0, y1 - y0)
        k = max(1, round(ln / 1.8))
        g.surf = S_METAL
        for i in range(k + 1):
            x, y = x0 + (x1 - x0) * i / k, y0 + (y1 - y0) * i / k
            g.beam((x, y, z), (x, y, z + h), 0.055, col)
        g.beam((x0, y0, z + h), (x1, y1, z + h), 0.07, col)
        if glass:
            for p, q in (((x0, y0), (x1, y1)), ((x1, y1), (x0, y0))):
                pane(g, [(*p, z + 0.08), (*q, z + 0.08), (*q, z + h - 0.06), (*p, z + h - 0.06)], glass, (0, 7), 0.0, 1.0)
        else:
            for f in (0.35, 0.68):
                g.beam((x0, y0, z + h * f), (x1, y1, z + h * f), 0.035, col)
        collide(min(x0, x1) - 0.06, min(y0, y1) - 0.06, z, max(x0, x1) + 0.06, max(y0, y1) + 0.06, z + h, kind)
    g.surf = S_PAINT


def bench_at(g, x, y, z, rot):
    """City bench at any height (city_parts.bench stands on the kerb)."""
    g.at(x, y, z, rot)
    g.surf = S_PLASTER
    for k in range(3):
        g.box(-1.1, -0.28 + 0.2 * k, 0.42, 1.1, -0.12 + 0.2 * k, 0.48, WOOD)
    for k in range(2):
        g.box(-1.1, 0.33, 0.62 + 0.2 * k, 1.1, 0.38, 0.76 + 0.2 * k, WOOD)
    g.surf = S_METAL
    for a in (-0.9, 0.9):
        g.box(a - 0.04, -0.28, 0, a + 0.04, 0.3, 0.42, DARK, skip="bt")
        g.box(a - 0.04, 0.3, 0, a + 0.04, 0.38, 1.0, DARK, skip="b")
    g.at()
    g.surf = S_PAINT
    v = rot % 180 == 0
    ex, ey = (1.1, 0.34) if v else (0.34, 1.1)
    collide(x - ex, y - ey, z - 0.1, x + ex, y + ey, z + 0.5, "p")


def cafe_set(g, x, y, z, rs):
    """Round table with two bentwood chairs."""
    g.surf = S_METAL
    g.cyl(x, y, z + 0.70, z + 0.74, 0.32, 0.32, (0.50, 0.48, 0.45), 12)
    g.cyl(x, y, z, z + 0.70, 0.035, 0.035, DARK, 6, cap=False)
    g.cyl(x, y, z, z + 0.03, 0.2, 0.2, DARK, 8)
    for s in (-1, 1):
        cy = y + s * 0.62
        g.box(x - 0.2, cy - 0.2, z + 0.43, x + 0.2, cy + 0.2, z + 0.47, WOOD)
        for a in (-0.17, 0.17):
            for b in (-0.17, 0.17):
                g.beam((x + a, cy + b, z), (x + a, cy + b, z + 0.43), 0.035, DARK)
            g.beam((x + a, cy + s * 0.18, z + 0.45), (x + a, cy + s * 0.20, z + 0.88), 0.035, DARK)
        for zz in (0.66, 0.86):
            g.beam((x - 0.19, cy + s * 0.2, z + zz), (x + 0.19, cy + s * 0.2, z + zz), 0.045, WOOD)
    if rs.random() < 0.7:
        g.surf = S_PAINT
        g.cyl(x + 0.08, y - 0.06, z + 0.74, z + 0.83, 0.036, 0.042, (0.62, 0.60, 0.56), 8)
    collide(x - 0.34, y - 0.85, z - 0.1, x + 0.34, y + 0.85, z + 0.74, "p")
    g.surf = S_PAINT


# -------------------------------------------------------------------- roofs
def hvac(g, x, y, z, rot, w=3.6, d=1.9, h=1.9):
    """Packaged air handler with intake louvres, fans and a duct stub."""
    g.surf = S_METAL
    c = (0.45, 0.46, 0.48)
    g.at(x, y, z, rot)
    for a in (-w * 0.4, w * 0.4):
        g.box(a - 0.12, -d / 2, 0, a + 0.12, d / 2, 0.28, DARK, skip="bt")
    g.box(-w / 2, -d / 2, 0.28, w / 2, d / 2, 0.28 + h, c, skip="b")
    for i in range(3):
        m = -w / 3 + w / 3 * i
        g.cyl(m, 0, 0.28 + h, 0.46 + h, 0.46, 0.46, METAL, 10, cap_col=(0.03, 0.03, 0.035))
        g.box(m - 0.44, -0.03, 0.47 + h, m + 0.44, 0.03, 0.50 + h, METAL, skip="b")
    g.surf = S_PAINT
    for i in range(5):
        zz = 0.55 + 0.26 * i
        g.box(-w * 0.42, -d / 2 - 0.03, zz, w * 0.1, -d / 2, zz + 0.12, DARK, skip="bnt")
    for s in (-1, 1):                      # panel joints, service door, rating plate
        yy = s * (d / 2 + 0.004)
        for m in ((-w * 0.45, w * 0.13, w * 0.31, w * 0.46) if s < 0 else (-w * 0.3, 0.0, w * 0.3)):
            q = [(m - 0.012, yy, 0.30), (m + 0.012, yy, 0.30), (m + 0.012, yy, 0.26 + h), (m - 0.012, yy, 0.26 + h)]
            g.poly(q if s < 0 else q[::-1], (0.05, 0.05, 0.06))
    g.box(w * 0.27, -d / 2 - 0.05, 1.05, w * 0.29, -d / 2, 1.35, DARK, skip="n")
    g.box(w * 0.34, -d / 2 - 0.012, 1.45, w * 0.44, -d / 2, 1.60, (0.62, 0.46, 0.06), skip="n")
    g.cbox(w * 0.39, -d / 2 - 0.02, 1.8, 0.05, 0.03, 0.05, (0.25, 1.0, 0.45), GLOW, (2.6, 0.0))
    g.surf = S_METAL
    g.box(w / 2, -0.4, 0.5, w / 2 + 1.0, 0.4, 1.2, (0.36, 0.37, 0.40), skip="w")
    g.box(w / 2 + 0.3, -0.4, 0, w / 2 + 1.0, 0.4, 0.5, (0.36, 0.37, 0.40), skip="bt")
    g.at()
    ex, ey = (w / 2 + 0.5, d / 2) if rot % 180 == 0 else (d / 2, w / 2 + 0.5)
    collide(x - ex, y - ey, z, x + ex, y + ey, z + h + 0.4, "p")
    g.surf = S_PAINT


def duct(g, a, b, z, w=0.62, col=(0.40, 0.41, 0.44)):
    """Sheet-metal duct on sleepers, with a flange at every joint."""
    along_y = abs(b[1] - a[1]) > abs(b[0] - a[0])
    lo, hi = (min(a[1], b[1]), max(a[1], b[1])) if along_y else (min(a[0], b[0]), max(a[0], b[0]))
    c = a[0] if along_y else a[1]

    def put(s0, s1, r, z0, z1, k):
        q = (c - r, s0, z0, c + r, s1, z1) if along_y else (s0, c - r, z0, s1, c + r, z1)
        g.box(*q, k, skip="" if z0 > z + 0.2 else "b")
    g.surf = S_METAL
    put(lo, hi, w / 2, z + 0.34, z + 0.34 + w * 0.8, col)
    n = max(2, round((hi - lo) / 1.5))
    for i in range(n + 1):
        s = lo + (hi - lo - 0.07) * i / n
        put(s, s + 0.07, w / 2 + 0.045, z + 0.295, z + 0.385 + w * 0.8, shade(col, 0.78))
        if i % 2 == 0:
            put(s, s + 0.12, w / 2 + 0.1, z, z + 0.3, DARK)
    g.surf = S_PAINT
    q = (c - w / 2, lo, c + w / 2, hi) if along_y else (lo, c - w / 2, hi, c + w / 2)
    collide(q[0], q[1], z, q[2], q[3], z + 0.34 + w * 0.8, "p")


def walkway(g, pts, z, w=0.95):
    """Rubber tread pads that keep boots off the roofing."""
    g.surf = S_PAVE
    for a, b in zip(pts, pts[1:]):
        along_y = abs(b[1] - a[1]) > abs(b[0] - a[0])
        ln = abs(b[1] - a[1]) + abs(b[0] - a[0])
        n = max(1, round(ln / 1.1))
        for i in range(n):
            t0, t1 = (i + 0.04) / n, (i + 0.96) / n
            if along_y:
                y0, y1 = sorted((a[1] + (b[1] - a[1]) * t0, a[1] + (b[1] - a[1]) * t1))
                g.box(a[0] - w / 2, y0, z, a[0] + w / 2, y1, z + 0.035, (0.22, 0.22, 0.23), skip="b")
            else:
                x0, x1 = sorted((a[0] + (b[0] - a[0]) * t0, a[0] + (b[0] - a[0]) * t1))
                g.box(x0, a[1] - w / 2, z, x1, a[1] + w / 2, z + 0.035, (0.22, 0.22, 0.23), skip="b")
    g.surf = S_PAINT


def work_lamp(g, x, y, z, rot, col=WARM, h=2.7, power=420):
    """Flood lamp on a ballasted post: what makes a plant roof readable at night."""
    a = math.radians(rot)
    f = (math.cos(a), math.sin(a))
    g.surf = S_CONC
    g.box(x - 0.24, y - 0.24, z, x + 0.24, y + 0.24, z + 0.16, (0.34, 0.33, 0.31), skip="b")
    g.surf = S_METAL
    g.beam((x, y, z + 0.16), (x, y, z + h), 0.075, STEEL)
    g.beam((x, y, z + h), (x + f[0] * 0.34, y + f[1] * 0.34, z + h), 0.05, STEEL)
    g.at(x + f[0] * 0.42, y + f[1] * 0.42, z + h, rot)
    g.box(-0.11, -0.26, -0.06, 0.13, 0.26, 0.08, DARK, skip="b")
    g.surf = S_PAINT
    g.poly([(-0.09, 0.23, -0.055), (0.11, 0.23, -0.055), (0.11, -0.23, -0.055), (-0.09, -0.23, -0.055)], col, GLOW, glow=(4.2, 0.0))
    g.at()
    light("AREA", (x + f[0] * 0.5, y + f[1] * 0.5, z + h - 0.12), power, col, (f[0] * 0.75, f[1] * 0.75, -1.0), (0.45, 0.45))
    collide(x - 0.24, y - 0.24, z, x + 0.24, y + 0.24, z + h, "p")


def dish(g, x, y, z, rot, r=0.9, tilt=35, mast=1.0):
    """Satellite dish: a shallow bowl on a post, aimed up by tilt degrees."""
    g.surf = S_METAL
    g.beam((x, y, z), (x, y, z + mast), 0.12, METAL)
    a, t = math.radians(rot), math.radians(tilt)
    f = (math.cos(a) * math.cos(t), math.sin(a) * math.cos(t), math.sin(t))
    s = (-math.sin(a), math.cos(a), 0.0)
    w = (-math.cos(a) * math.sin(t), -math.sin(a) * math.sin(t), math.cos(t))
    o = (x + f[0] * 0.15, y + f[1] * 0.15, z + mast + r * 0.5)
    m = 14

    def Q(rad, k, d):
        b = 2 * math.pi * k / m
        return tuple(o[i] + (s[i] * math.cos(b) + w[i] * math.sin(b)) * rad + f[i] * d for i in range(3))
    g.beam((x, y, z + mast - 0.05), tuple(o[i] - f[i] * 0.03 for i in range(3)), 0.10, METAL)      # yoke behind the bowl
    g.beam(tuple(o[i] - f[i] * 0.10 for i in range(3)), tuple(o[i] + f[i] * 0.01 for i in range(3)), 0.30 * r, DARK)
    c = (0.60, 0.61, 0.63)
    for r0, r1, d0, d1 in ((0.0, 0.55 * r, 0.0, 0.10 * r), (0.55 * r, r, 0.10 * r, 0.32 * r)):
        for k in range(m):
            q = [Q(r0, k, d0), Q(r1, k, d1), Q(r1, k + 1, d1), Q(r0, k + 1, d0)]
            if r0 == 0:
                q = q[:3]
            g.poly(q, c)
            g.poly(q[::-1], shade(c, 0.7))
    tip = tuple(o[i] + f[i] * r * 0.85 for i in range(3))
    for k in (1, 6, 11):
        g.beam(Q(r * 0.9, k, 0.28 * r), tip, 0.035, METAL)
    g.cbox(*tip, 0.14, 0.14, 0.14, DARK)
    g.surf = S_PAINT
    collide(x - r * 0.6, y - r * 0.6, z, x + r * 0.6, y + r * 0.6, z + mast + r, "p")


def vent(g, x, y, z, h=1.6, r=0.42):
    """Ventilation shaft with a rain cowl."""
    g.surf = S_METAL
    c = (0.38, 0.39, 0.42)
    g.cyl(x, y, z, z + h, r, r, c, 10, cap=False)
    g.cyl(x, y, z + h - 0.02, z + h + 0.02, r * 0.95, r * 0.95, (0.03, 0.03, 0.035), 10)
    for k in range(3):
        a = k * 2.094
        p = (x + r * 0.9 * math.cos(a), y + r * 0.9 * math.sin(a))
        g.beam((*p, z + h), (*p, z + h + 0.3), 0.04, c)
    g.cyl(x, y, z + h + 0.3, z + h + 0.62, r * 1.45, 0.05, c, 10)
    collide(x - r, y - r, z, x + r, y + r, z + h + 0.5, "p")
    g.surf = S_PAINT


def cooling_tower(g, x, y, z, s=1.0):
    g.surf = S_METAL
    c = (0.40, 0.42, 0.45)
    w = 1.9 * s
    g.box(x - w, y - w, z + 0.5, x + w, y + w, z + 3.0 * s, c, skip="b")
    for a in (-0.85, 0.85):
        for b in (-0.85, 0.85):
            g.box(x + a * w - 0.12, y + b * w - 0.12, z, x + a * w + 0.12, y + b * w + 0.12, z + 0.5, DARK, skip="bt")
    g.surf = S_PAINT
    e = w * 0.9
    for i in range(5):
        zz = z + 0.75 + 0.42 * s * i
        for q in ((x - e, y - w - 0.04, x + e, y - w), (x - e, y + w, x + e, y + w + 0.04), (x - w - 0.04, y - e, x - w, y + e), (x + w, y - e, x + w + 0.04, y + e)):
            g.box(q[0], q[1], zz, q[2], q[3], zz + 0.2, (0.07, 0.08, 0.09), skip="bt")
    g.surf = S_METAL
    g.cyl(x, y, z + 3.0 * s, z + 3.9 * s, w * 0.84, w * 0.70, c, 16, cap=False)
    g.cyl(x, y, z + 3.4 * s, z + 3.42 * s, w * 0.74, w * 0.74, (0.02, 0.02, 0.025), 16)
    for k in range(4):
        a = k * math.pi / 4
        dx, dy = math.cos(a) * w * 0.72, math.sin(a) * w * 0.72
        g.beam((x - dx, y - dy, z + 3.62 * s), (x + dx, y + dy, z + 3.62 * s), 0.07, METAL)
    collide(x - w, y - w, z, x + w, y + w, z + 3.6 * s, "p")
    g.surf = S_PAINT


def pipes(g, a, b, z, n=3, col=(0.42, 0.24, 0.16)):
    """Run of parallel pipes on low sleepers."""
    g.surf = S_METAL
    along_y = abs(b[1] - a[1]) > abs(b[0] - a[0])
    for k in range(n):
        o = (k - (n - 1) / 2) * 0.24
        d = (o, 0) if along_y else (0, o)
        g.beam((a[0] + d[0], a[1] + d[1], z + 0.35), (b[0] + d[0], b[1] + d[1], z + 0.35), 0.16, col if k else (0.38, 0.39, 0.42))
    g.surf = S_PAINT


def lattice(g, x, y, z, h, w=1.1, col=(0.42, 0.10, 0.08)):
    """Square lattice mast with aviation lights."""
    g.surf = S_METAL
    k = max(3, int(h / 2.6))
    ring = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for i in range(k):
        a, b = z + h * i / k, z + h * (i + 1) / k
        r0, r1 = w * (1 - 0.72 * i / k), w * (1 - 0.72 * (i + 1) / k)
        cc = col if i % 2 else (0.60, 0.60, 0.60)
        c0 = [(x + sx * r0 / 2, y + sy * r0 / 2, a) for sx, sy in ring]
        c1 = [(x + sx * r1 / 2, y + sy * r1 / 2, b) for sx, sy in ring]
        for j in range(4):
            g.beam(c0[j], c1[j], 0.09, cc)
            g.beam(c0[j], c1[(j + 1) % 4], 0.05, cc)
            g.beam(c1[j], c1[(j + 1) % 4], 0.05, cc)
    g.surf = S_PAINT
    for f in (0.5, 1.0):
        g.cbox(x, y, z + h * f + 0.1, 0.26, 0.26, 0.26, (1.0, 0.12, 0.10), GLOW, (5.0, 2.0))
    collide(x - w / 2, y - w / 2, z, x + w / 2, y + w / 2, z + h * 0.7, "p")


def shed(g, x, y, z, w, d, h, col, door="s"):
    """Small maintenance hut with a lit door."""
    g.at()
    q = (x - w / 2, y - d / 2, x + w / 2, y + d / 2)
    g.surf = S_SHUTTER
    g.box(q[0], q[1], z, q[2], q[3], z + h, col, skip="b")
    g.surf = S_METAL
    g.box(q[0] - 0.15, q[1] - 0.15, z + h, q[2] + 0.15, q[3] + 0.15, z + h + 0.12, STEEL)
    p0, p1, u, n, ln = side(*q, door)
    P = framed(p0, u, n)
    m = ln / 2
    g.surf = S_PAINT
    g.poly([P(m - 0.5, z + 0.05, 0.03), P(m + 0.5, z + 0.05, 0.03), P(m + 0.5, z + 2.05, 0.03), P(m - 0.5, z + 2.05, 0.03)], (1, 1, 1), GLOW, cell_uv(1, 7), (1.2, 0.0))
    wbox(g, P, m - 0.2, m + 0.2, 0.03, 0.16, z + 2.15, z + 2.26, WARM, GLOW, (3.0, 0.0))
    light("POINT", P(m, z + 2.0, 0.7), 60, WARM)
    collide(q[0], q[1], z, q[2], q[3], z + h + 0.12, "p")


def solar(g, x0, y0, x1, y1, z, rows=3):
    """Tilted panels in rows, facing south."""
    for i in range(rows):
        y = y0 + (y1 - y0) * i / rows
        k = max(1, round((x1 - x0) / 1.8))
        for j in range(k):
            a, b = x0 + (x1 - x0) * j / k + 0.05, x0 + (x1 - x0) * (j + 1) / k - 0.05
            def on(u, v, up):
                return (a + (b - a) * u, y + v, z + 0.35 + 0.6 * v + up)
            g.surf = S_METAL               # aluminium frame, two glass fields, busbars
            g.poly([on(0, 0, 0), on(1, 0, 0), on(1, 1, 0), on(0, 1, 0)], (0.42, 0.44, 0.47))
            g.surf = S_PAINT
            for v0, v1 in ((0.035, 0.49), (0.51, 0.965)):
                g.poly([on(0.022, v0, 0.006), on(0.978, v0, 0.006), on(0.978, v1, 0.006), on(0.022, v1, 0.006)], (0.018, 0.030, 0.075))
            for u in (0.26, 0.5, 0.74):
                g.poly([on(u - 0.004, 0.035, 0.01), on(u + 0.004, 0.035, 0.01), on(u + 0.004, 0.965, 0.01), on(u - 0.004, 0.965, 0.01)], (0.16, 0.19, 0.26))
            g.surf = S_METAL
            g.poly([(b, y, z + 0.32), (a, y, z + 0.32), (a, y + 1.0, z + 0.92), (b, y + 1.0, z + 0.92)], METAL)
            g.beam((a, y + 0.98, z), (a, y + 0.98, z + 0.92), 0.06, METAL)
        collide(x0, y, z, x1, y + 1.0, z + 0.9, "p")
    g.surf = S_PAINT


def roof_slab(g, q, z, holes=(), col=ROOF, wall=STONE, h=1.0):
    top(*q, z, col, holes)
    g.surf = S_CONC
    parapet(g, *q, z, wall, h)
    g.surf = S_PAINT


def lookout(key, x, y, z):
    """A roof worth finding: this holds the spot, content.js holds the words."""
    LOOKOUTS.append({"id": key, "p": gp((x, y, z))})


def catwalk(g, a, b, z, w=1.3):
    """Steel bridge between two roofs of the same height."""
    x0, x1, y0, y1 = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
    if x1 - x0 > y1 - y0:
        y0, y1 = y0 - w / 2, y1 + w / 2
        rails = [((x0, y0), (x1, y0)), ((x0, y1), (x1, y1))]
    else:
        x0, x1 = x0 - w / 2, x1 + w / 2
        rails = [((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))]
    g.surf = S_SHUTTER
    g.box(x0, y0, z - 0.14, x1, y1, z, (0.24, 0.25, 0.28))
    collide(x0, y0, z - 0.14, x1, y1, z)
    for r in rails:
        rail(g, r, z)


# ------------------------------------------------------------ A: Sentinel
def sentinel(g, blk, rs, poster):
    """Dark blue curtain wall, thin steel, a radar mast. Forecourt to the west."""
    q, z, H = (27, -104, 51, -84), KERB, 8.4
    room, ceil = (27.0, -103.4, 45.0, -84.6), 6.4
    kit = {"tint": BLUE_GLASS, "span": (0.030, 0.045, 0.085), "fin": (0.30, 0.33, 0.38)}
    stone, skin = (0.12, 0.13, 0.16), (0.12, 0.14, 0.19)
    p0, p1, u, n, ln = side(*q, "w")
    P = framed(p0, u, n)
    glass_front(g, p0, u, n, 0.6, ln - 0.6, [(10.0, 3.6)], z, ceil, STEEL, BLUE_GLASS, (4, 2), 1.0, lamp=ICE)
    g.surf = S_GRANITE
    for a, b in ((0, 0.6), (ln - 0.6, ln)):
        wbox(g, P, a, b, -0.2, 0.0, z, z + ceil, stone, skip="tb")
    plain(g, P(0, 0)[:2], u, ln, z + ceil, z + H, stone, 3.0)
    for s in "sen":
        base_wall(g, q, s, z, H, stone, S_GRANITE, rs, s != "n", ICE)
    canopy(g, P, 5.2, 14.8, 4.4, z + 4.3, STEEL, ICE, posts=(5.9, 14.1), power=520)
    wall_sign(g, "SENTINEL OPS", P(10, z + 7.35, 0), u, n, 0.95, ICE, 2.6, box=False)
    hollow(q, room, z, ceil, H)
    z += H
    zt = shaft(g, q, z, 13, "curtain", skin, rs, kit, {"w": 2, "s": 2, "e": 2, "n": 1})
    q2 = (29, -102, 49, -86)
    ledge(g, q, zt, 1.5, 0.12, (0.05, 0.055, 0.07), S_SHUTTER)          # plant floor
    tier_box(q, z, zt + 1.5)
    top(*q, zt + 1.5, ROOF, [q2])
    for x, y in ((26.88, -104.12), (26.88, -83.88), (51.12, -104.12)):
        edge_line(g, x, y, z, zt, CYAN, 1.5, 0.09)
    z = zt + 1.5
    zt = shaft(g, q2, z, 9, "curtain", skin, rs, kit, {"w": 2, "s": 2, "e": 1, "n": 1})
    tier_box(q2, z, zt)
    fin = (0.30, 0.33, 0.38)
    g.surf = S_METAL                     # crown: the skin runs on as open fins
    for s in "senw":
        a0, a1, uu, nn, l2 = side(*q2, s)
        Q = framed(a0, uu, nn)
        k = round(l2 / 1.6)
        for i in range(k + 1):
            wbox(g, Q, l2 * i / k - 0.07, l2 * i / k + 0.07, -0.3, 0.24, zt, zt + 4.2, fin, skip="b")
            back(g, Q, l2 * i / k - 0.07, l2 * i / k + 0.07, -0.3, zt, zt + 4.2, fin)
        for zz in (1.4, 2.8, 4.1):
            rod(g, Q, (0, zt + zz, 0.0), (l2, zt + zz, 0.0), 0.10, fin)
        g.beam(Q(0, zt + 4.35, 0.1), Q(l2, zt + 4.35, 0.1), 0.10, CYAN, GLOW, (1.7, 0.0))
        far_glow([Q(0, zt + 4.0, 0.1), Q(l2, zt + 4.0, 0.1), Q(l2, zt + 4.5, 0.1), Q(0, zt + 4.5, 0.1)], CYAN, 0.8)
        wall_box(Q, 0, l2, -0.3, 0.1, zt, zt + 1.4, "b")
    top(*q2, zt, ROOF)
    # radar on its pedestal, radome beside it
    g.surf = S_METAL
    g.cyl(35, -94, zt, zt + 5.2, 0.75, 0.55, (0.44, 0.45, 0.48), 10)
    g.cyl(35, -94, zt + 5.2, zt + 5.5, 1.3, 1.3, METAL, 12)
    g.at(35, -94, zt + 6.0, 24)
    for k in range(7):
        c = -0.24 + 0.05 * abs(k - 3)
        g.box(-3.0 + 0.86 * k, c, -0.45, -2.2 + 0.86 * k, c + 0.08, 0.75, (0.62, 0.63, 0.65))
    g.beam((-3.0, 0.1, 0.1), (3.0, 0.1, 0.1), 0.18, METAL)
    g.beam((0, 0, -0.5), (0, 0.1, 0.1), 0.3, METAL)
    g.at()
    collide(34.2, -94.8, zt, 35.8, -93.2, zt + 5.5, "p")
    for i in range(5):
        a, b = math.pi / 2 * i / 5, math.pi / 2 * (i + 1) / 5
        g.cyl(44, -98, zt + 1.2 + 2.2 * math.sin(a), zt + 1.2 + 2.2 * math.sin(b), 2.2 * math.cos(a), max(0.0, 2.2 * math.cos(b)), (0.66, 0.67, 0.70), 14, cap=False)
    g.cyl(44, -98, zt, zt + 1.2, 2.3, 2.3, (0.30, 0.31, 0.34), 14)
    collide(42, -100, zt, 46, -96, zt + 3.0, "p")
    lattice(g, 45.5, -89.2, zt, 13.0)
    dish(g, 31.5, -99.5, zt, 200, 1.0, 30)
    dish(g, 31.2, -89.0, zt, 150, 0.8, 42)
    hvac(g, 38.5, -100, zt, 0)
    bulkhead(g, 40.5, -88.4, zt, 180, (0.2, 0.22, 0.26), rs)
    walkway(g, [(40.5, -90.2), (36.5, -90.2), (36.5, -96.8), (33.0, -96.8)], zt)
    work_lamp(g, 33.4, -92.2, zt, 330, ICE)
    work_lamp(g, 40.6, -95.4, zt, 200, ICE)
    lookout("radar", 36.5, -91.0, zt)
    ROOFS.append((39, -94, zt, q2))
    # forecourt
    planter(g, 19.4, -100.5, 20.6, -96.2, KERB, rs)
    planter(g, 19.4, -92.0, 20.6, -87.6, KERB, rs)
    bollards(g, [(16.2, y) for y in (-97.2, -95.6, -94.0, -92.4, -90.8)], lamp=ICE)
    tree(g, 23.6, -87.2, rs)
    g.surf = S_GRANITE
    g.box(17.2, -86.4, KERB, 17.7, -84.2, KERB + 1.7, (0.10, 0.11, 0.14), skip="b")
    g.surf = S_PAINT
    g.text("SENTINEL", 0.32, (17.18, -85.3, KERB + 1.2), (0, -1, 0), (0, 0, 1), ICE, 1.8)
    collide(17.2, -86.4, 0, 17.7, -84.2, KERB + 1.7, "p")
    # older neighbours to the north keep the poster corner
    low = [(17, -81.4, 33.4, -70), (35.8, -81.4, 51, -70)]
    sec = SECTORS["south"]
    building(g, blk, *low[0], 6, "brick", (0.42, 0.26, 0.24), rs, shops=False, kit={**sec, "awning": 0, "hang": 0})
    poster_corner(g, low[0], poster[0], poster[2], f"p{poster[2]}", rs, poster[1])
    building(g, blk, *low[1], 8, "stone", STONE, rs, kit=sec)
    INSIDE["sentinel"] = {"block": "31", "room": room, "z": KERB, "h": ceil, "front": "w", "doors": [((27, -94), 3.6)]}
    POIS["sentinel"] = {"pos": gp((24.6, -94, KERB)), "look": gp((33, -94, 2.2)), "beacon": gp((24.6, -94, KERB))}
    CLEAR["31"] = [(14.7, -94, 4.0)]
    return [q, *low]


# ------------------------------------------------- B: Innovation Exchange
def exchange(g, blk, rs, _):
    """Stacked concrete frames with deep balconies and black steel bracing."""
    q, z, H = (75, 70, 109, 92), KERB, 6.6
    room, ceil = (79.0, 70.0, 103.0, 88.0), 5.4
    kit = {"tint": PALE_GLASS, "balcony": 1.0, "span": RAW}
    black = (0.05, 0.055, 0.065)
    p0, p1, u, n, ln = side(*q, "s")
    P = framed(p0, u, n)
    glass_front(g, p0, u, n, 4.0, 28.0, [(16.0, 3.8)], z, ceil, black, PALE_GLASS, (2, 2), 1.1)
    g.surf = S_CONC
    for a, b in ((0, 4.0), (28.0, ln)):
        plain(g, P(a, 0)[:2], u, b - a, z, z + ceil, RAW, 2.0)
        for k in range(3):                 # shadow gaps between the pours
            m = a + (b - a) * (k + 0.5) / 3
            rod(g, P, (m, z + 0.2, 0.01), (m, z + ceil, 0.01), 0.05, shade(RAW, 0.7))
    plain(g, P(0, 0)[:2], u, ln, z + ceil, z + H, RAW, 3.0)
    for s in "enw":
        base_wall(g, q, s, z, H, RAW, S_CONC, rs)
    canopy(g, P, 9.5, 22.5, 2.4, z + 4.0, black, WARM)
    wall_sign(g, "INNOVATION EXCHANGE", P(16, z + 6.0, 0), u, n, 0.72, WARM, 2.6, box=False)
    hollow(q, room, z, ceil, H)
    z += H
    zt = shaft(g, q, z, 8, "frame", RAW, rs, kit, {"s": 2, "w": 2, "e": 2, "n": 1})
    tier_box(q, z, zt)
    g.surf = S_METAL                       # exposed bracing at the street corners
    for s, a, b in (("s", 0.2, 8.4), ("s", 25.6, 33.8)):
        a0, _, uu, nn, _ = side(*q, s)
        Q = framed(a0, uu, nn)
        for k in range(4):
            lo, hi = z + 7.2 * k, z + 7.2 * (k + 1)
            for e, f in ((a, b), (b, a)):
                rod(g, Q, (e, lo, 0.42), (f, hi, 0.42), 0.26, black)
            rod(g, Q, (a, hi, 0.42), (b, hi, 0.42), 0.22, black)
        for e in (a, b):
            rod(g, Q, (e, z, 0.42), (e, z + 28.8, 0.42), 0.28, black)
    g.surf = S_PAINT
    q2 = (81, 73, 109.0, 92)
    roof_slab(g, q, zt, [q2], wall=RAW)
    for x in (76.4, 78.6):                 # terrace on the step
        planter(g, x, 82.0, x + 1.0, 89.5, zt, rs)
    dish(g, 78.0, 74.0, zt, 220, 0.8)
    z = zt
    zt = shaft(g, q2, z, 6, "frame", shade(RAW, 0.86), rs, {**kit, "balcony": 0.5}, {"s": 2, "w": 2, "e": 1, "n": 1})
    tier_box(q2, z, zt)
    roof_slab(g, q2, zt, wall=RAW)
    hvac(g, 87, 77, zt, 0)
    hvac(g, 87, 81, zt, 0)
    hvac(g, 101, 78, zt, 90)
    vent(g, 95, 88, zt)
    vent(g, 97, 88, zt, 2.1)
    bulkhead(g, 104, 88, zt, 180, RAW, rs)
    solar(g, 83, 84.5, 92.5, 90, zt, 3)
    antenna(g, 107.4, 74.6, zt, 6)
    edge_line(g, 80.88, 72.88, z, zt, VIOLET, 2.0, 0.12)
    lattice(g, 95.6, 75.2, zt, 11.0, 1.0)
    lattice(g, 83.0, 74.8, zt, 8.0, 0.8, (0.20, 0.22, 0.26))
    for x, r, a in ((98.6, 1.15, 236), (101.6, 0.8, 214), (107.2, 0.95, 250)):
        dish(g, x, 74.6 if x < 107 else 79.8, zt, a, r, 34, 1.1)
    duct(g, (90.2, 79.2), (99.6, 79.2), zt)
    pipes(g, (92.8, 81.6), (92.8, 84.2), zt, 2)
    walkway(g, [(104, 86.4), (98, 86.4), (98, 81.2), (92.2, 81.2)], zt)
    work_lamp(g, 95.6, 84.6, zt, 300)
    work_lamp(g, 104.6, 82.2, zt, 215)
    lookout("array", 98, 83, zt)
    ROOFS.append((95, 82, zt, q2))
    low = [(75, 95.5, 91, 104), (93.4, 95.5, 109, 104)]
    building(g, blk, *low[0], 5, "loft", (0.36, 0.30, 0.30), rs, kit=SECTORS["circuit"])
    building(g, blk, *low[1], 4, "slab", (0.36, 0.38, 0.46), rs, kit=SECTORS["circuit"])
    INSIDE["exchange"] = {"block": "44", "room": room, "z": KERB, "h": ceil, "front": "s", "doors": [((91, 70), 3.8)]}
    POIS["exchange"] = {"pos": gp((91, 68.6, KERB)), "look": gp((91, 78, 2.2)), "beacon": gp((91, 68.6, KERB))}
    CLEAR["44"] = [(91, 67.7, 4.5)]
    return [q, *low]


# --------------------------------------------------------- C: Second Act
def second_act(g, blk, rs, _):
    """Bronze glass between dark fins, a deep plaza and a terrace wing."""
    q, z, H = (76, -46, 97, -25), KERB, 7.8
    wing = (97, -46, 109, -25)
    room, ceil = (76.8, -43.0, 96.2, -25.0), 6.2
    kit = {"tint": BRONZE_GLASS, "span": (0.075, 0.055, 0.045), "fin": (0.085, 0.07, 0.06)}
    dark, trim = (0.10, 0.085, 0.075), (0.20, 0.13, 0.075)
    p0, p1, u, n, ln = side(*q, "n")
    P = framed(p0, u, n)
    glass_front(g, p0, u, n, 0.8, ln - 0.8, [(10.5, 3.8)], z, ceil, trim, BRONZE_GLASS, (5, 2), 1.1)
    g.surf = S_GRANITE
    for a, b in ((0, 0.8), (ln - 0.8, ln)):
        wbox(g, P, a, b, -0.2, 0.0, z, z + ceil, dark, skip="tb")
    plain(g, P(0, 0)[:2], u, ln, z + ceil, z + H, dark, 3.0)
    for s in "sw":
        base_wall(g, q, s, z, H, dark, S_GRANITE, rs)
    canopy(g, P, 3.5, 17.5, 4.8, z + 4.4, trim, WARM, posts=(4.4, 16.6), power=620)
    wall_sign(g, "SECOND ACT", P(10.5, z + 7.0, 0), u, n, 1.0, GOLD, 2.8, box=False)
    hollow(q, room, z, ceil, H)
    # terrace wing
    for s in "sen":
        a0, _, uu, nn, l2 = side(*wing, s)
        storefront(g, a0, uu, nn, l2, z, 4.8, (0.24, 0.19, 0.16), rs, ("BOOKS", AMBER) if s == "n" else None, {"awning": 0.4, "neon": [GOLD]})
        facade(g, a0, uu, nn, l2, z + 4.8, 5, "bronze", dark, rs, 2, kit=kit)
    zw = z + 4.8 + 5 * FLOOR
    tier_box(wing, 0, zw)
    top(*wing, zw, (0.26, 0.20, 0.15), surf=S_SLAB)
    rail(g, [(97.2, -45.8), (108.8, -45.8), (108.8, -25.2), (97.2, -25.2)], zw, 1.15, trim, BRONZE_GLASS)
    for y in (-44.6, -27.6):
        planter(g, 99, y, 107, y + 1.0, zw, rs)
    g.surf = S_METAL
    for x, y in ((99.5, -32), (104.5, -32), (99.5, -40), (104.5, -40)):    # pergola
        g.beam((x, y, zw), (x, y, zw + 2.9), 0.16, dark)
        collide(x - 0.1, y - 0.1, zw, x + 0.1, y + 0.1, zw + 2.9, "p")
    g.surf = S_PLASTER
    for k in range(8):
        g.box(99.1, -40.4 + 1.15 * k, zw + 2.9, 104.9, -40.25 + 1.15 * k, zw + 3.1, WOOD)
    g.surf = S_PAINT
    for k in range(3):
        string_lights(g, (99.5, -40 + 4 * k, zw + 2.8), (104.5, -40 + 4 * k, zw + 2.8), 8, 0.35)
    for y, r in ((-38.5, 0), (-33.5, 180)):
        bench_at(g, 102, y, zw, r)
    lookout("terrace", 106.6, -36, zw)
    ROOFS.append((103, -35.5, zw, wing))
    z += H
    zt = shaft(g, q, z, 14, "bronze", dark, rs, kit, {"n": 2, "w": 2, "s": 1, "e": 2})
    tier_box(q, z, zt)
    ledge(g, q, zt - 0.5, 0.9, 0.4, trim, S_METAL)
    q2 = (78.4, -43.6, 94.6, -27.4)
    roof_slab(g, q, zt, [q2], wall=trim)
    uplight(q2, zt + 0.5, AMBER, 520, "nwe")
    z = zt
    zt = shaft(g, q2, z, 5, "bronze", dark, rs, kit, {"n": 2, "w": 2, "s": 1, "e": 2}, 0.6)
    tier_box(q2, z, zt)
    ledge(g, q2, zt - 0.6, 1.1, 0.55, (0.30, 0.19, 0.10), S_METAL)
    roof_slab(g, q2, zt, wall=trim)
    for s in "nwes":                       # lit crown band
        a0, _, uu, nn, l2 = side(*q2, s)
        Q = framed(a0, uu, nn)
        wbox(g, Q, 0.4, l2 - 0.4, 0.56, 0.6, zt - 0.2, zt + 0.1, AMBER, GLOW, (1.8, 0.0), skip="lrtb")
        far_glow([Q(0.4, zt - 0.3, 0.6), Q(l2 - 0.4, zt - 0.3, 0.6), Q(l2 - 0.4, zt + 0.3, 0.6), Q(0.4, zt + 0.3, 0.6)], AMBER, 0.9)
    hvac(g, 83, -31, zt, 0)
    cooling_tower(g, 90, -39, zt, 0.8)
    vent(g, 82, -38, zt)
    dish(g, 80.4, -41.6, zt, 240, 0.7)
    bulkhead(g, 91, -31, zt, 180, dark, rs)
    lattice(g, 86.5, -35.5, zt, 9, 0.8, trim)
    ROOFS.append((86.5, -35.5, zt, q2))
    # plaza: trees, long benches, planters, lit bollards
    for x in (78.5, 95.5, 104.5):
        tree(g, x, -16.2, rs, lights=True)
    for x0, x1 in ((75.6, 81.6), (92.4, 98.4), (101.4, 107.4)):
        planter(g, x0, -20.6, x1, -19.4, KERB, rs)
        bench_at(g, (x0 + x1) / 2, -18.7, KERB, 180)
    bollards(g, [(x, -11.0) for x in (82.0, 83.6, 85.2, 87.8, 89.4, 91.0)], lamp=GOLD)
    INSIDE["act"] = {"block": "42", "room": room, "z": KERB, "h": ceil, "front": "n", "doors": [((86.5, -25), 3.8)]}
    POIS["act"] = {"pos": gp((86.5, -21.4, KERB)), "look": gp((86.5, -32, 2.2)), "beacon": gp((86.5, -21.4, KERB))}
    CLEAR["42"] = [(86.5, -9.6, 4.6)]
    return [q, wing]


# -------------------------------------------------------- D: Residential
def homes(g, blk, rs, _):
    """Red-brick walk-ups round a yard: fire escapes, air conditioners,
    a cafe, a laundromat, and one front door that is open."""
    z, H = KERB, 4.9
    old = SECTORS["old"]
    kit = {**old, "ac": 0.26, "balcony": 0.45}
    red, ox = (0.40, 0.17, 0.13), (0.44, 0.21, 0.15)
    a, b, base = (-90, 12, -75, 31), (-90, 31, -75, 46), (-90, 12, -75, 46)
    room, ceil = (-87.4, 12.5, -75.0, 45.5), 4.2
    p0, p1, u, n, ln = side(*base, "e")
    P = framed(p0, u, n)
    glass = (1.0, 0.92, 0.80)
    for a0, a1, door, paint, cell in ((0.8, 9.2, 6.6, (0.06, 0.12, 0.10), (0, 6)), (10.4, 18.4, 12.2, (0.10, 0.12, 0.20), (4, 6)), (21.4, 31.6, 28.6, (0.16, 0.06, 0.05), (1, 0))):
        glass_front(g, p0, u, n, a0, a1, [(door, 1.9)], z, 3.7, paint, glass, cell, 1.0, 1.9)
    g.surf = S_BRICK
    for a0, a1 in ((0, 0.8), (9.2, 10.4), (18.4, 21.4), (31.6, ln)):
        plain(g, P(a0, 0)[:2], u, a1 - a0, z, z + 3.7, red, 2.0)
        wall_box(P, a0, a1, -0.4, 0, 0, z + H, "b")
    plain(g, P(0, 0)[:2], u, ln, z + 3.7, z + H, shade(red, 0.9), 3.0)
    for a0, a1, s, c in ((0.8, 9.2, "CAFE", AMBER), (10.4, 18.4, "LAUNDRY", MINT)):
        wall_sign(g, s, P((a0 + a1) / 2, z + 4.35, 0), u, n, 0.62, c, 3.0)
        g.surf = S_PAINT
        for k in range(8):                 # striped awning over the window
            x0, x1 = a0 + (a1 - a0) * k / 8, a0 + (a1 - a0) * (k + 1) / 8
            cc = (0.42, 0.09, 0.10) if (k % 2) == (s == "CAFE") else (0.56, 0.53, 0.48)
            g.poly([P(x0, z + 3.1, 1.4), P(x1, z + 3.1, 1.4), P(x1, z + 3.72, 0.03), P(x0, z + 3.72, 0.03)], cc)
            g.poly([P(x0, z + 2.86, 1.4), P(x1, z + 2.86, 1.4), P(x1, z + 3.1, 1.4), P(x0, z + 3.1, 1.4)], cc)
            g.poly([P(x1, z + 3.09, 1.38), P(x0, z + 3.09, 1.38), P(x0, z + 3.70, 0.03), P(x1, z + 3.70, 0.03)], shade(cc, 0.5))
    canopy(g, P, 27.0, 30.2, 1.7, z + 3.25, (0.16, 0.06, 0.05), WARM, power=160)
    hollow(base, room, z, ceil, H)
    for s, q in (("s", a), ("n", b)):
        a0, _, uu, nn, l2 = side(*q, s)
        storefront(g, a0, uu, nn, l2, z, H, (0.30, 0.16, 0.13), rs, ("BAKERY", AMBER) if s == "s" else None, old)
    a0, _, uu, nn, l2 = side(*base, "w")
    g.surf = S_BRICK2
    plain(g, a0, uu, l2, z, z + H, shade(red, 0.8))
    tops = []
    for q, fl, c, sides, surf in ((a, 7, red, "sew", S_BRICK), (b, 6, ox, "enw", S_BRICK2)):
        for s in sides:
            a0, _, uu, nn, l2 = side(*q, s)
            facade(g, a0, uu, nn, l2, z + H, fl, "brick", c, rs, 2, kit=kit, surf=surf)
            g.surf = S_PLASTER
            band(g, a0, uu, nn, l2, z + H + fl * FLOOR - 0.6, 0.6, 0.45, shade(c, 1.3), 0.45)
        zt = z + H + fl * FLOOR
        tier_box(q, z + H, zt)
        roof_slab(g, q, zt, wall=c)
        tops.append(zt)
    g.surf = S_BRICK
    plain(g, (-75, 31), (-1, 0), 15, tops[1], tops[0], shade(red, 0.8))
    g.surf = S_PAINT
    fire_escape(g, p0, u, n, 19, z + H - FLOOR, 8)
    n0 = side(*b, "n")
    fire_escape(g, n0[0], n0[2], n0[3], 15, z + H - FLOOR, 7)
    # the two older houses at the back; d is as tall as b, a catwalk joins them
    c, d = (-109, 12, -93, 27), (-109, 31, -93, 46)
    zc, _ = building(g, blk, *c, 5, "brick", (0.38, 0.22, 0.18), rs, kit={**kit, "awning": 0.8}, front="e", props=False)
    zd, _ = building(g, blk, *d, 6, "brick", (0.34, 0.16, 0.14), rs, kit=kit, front="e", props=False)
    # roofs: tanks, a garden, washing, aerials
    water_tower(g, -86.2, 15.6, tops[0], 1.0)
    bulkhead(g, -78.4, 27.4, tops[0], 180, red, rs)
    ac_unit(g, -78.6, 15.4, tops[0], 0)
    collide(-79.8, 14.5, tops[0], -77.4, 16.3, tops[0] + 1.5, "p")
    vent(g, -83, 27.6, tops[0], 1.2, 0.3)
    vent(g, -84.4, 27.6, tops[0], 1.5, 0.3)
    antenna(g, -88.6, 29.6, tops[0], 4.5)
    zg = tops[1]
    catwalk(g, (-93.4, 41.5), (-89.6, 41.5), zg + 0.95)
    for x0, y0, x1, y1 in ((-88.6, 33.2, -87.4, 39.4), (-85.6, 43.4, -78.6, 44.6), (-77.6, 34.0, -76.4, 42.0)):
        planter(g, x0, y0, x1, y1, zg, rs, col=WOOD)
    for x, y in ((-85.4, 36.4), (-81.6, 36.4)):
        planter(g, x, y, x + 2.6, y + 1.2, zg, rs, 0.45, WOOD)
    bench_at(g, -82.2, 41.4, zg, 180)
    for k in range(3):
        string_lights(g, (-88, 34 + 4 * k, zg + 2.7), (-77, 35 + 4 * k, zg + 2.7), 12, 0.5)
    for x, y in ((-88, 34), (-88, 42), (-77, 35), (-77, 43)):
        g.beam((x, y, zg), (x, y, zg + 2.8), 0.08, WOOD)
    shed(g, -83.0, 32.6, zg, 2.6, 1.9, 2.4, (0.30, 0.20, 0.15), "n")
    lookout("garden", -82.4, 39.2, zg)
    water_tower(g, -105.4, 42.4, zd, 1.1)
    shed(g, -96.4, 42.8, zd, 3.0, 2.2, 2.3, (0.24, 0.26, 0.28), "s")
    dish(g, -95.0, 33.6, zd, 200, 0.6)
    bulkhead(g, -106.4, 34.2, zd, 0, (0.34, 0.16, 0.14), rs)
    bulkhead(g, -106.6, 15.0, zc, 0, (0.38, 0.22, 0.18), rs)
    ac_unit(g, -97, 23.4, zc, 90)
    for y0 in (17.0, 20.5):                # washing lines
        g.surf = S_METAL
        for x in (-103.5, -96.5):
            g.beam((x, y0, zc), (x, y0, zc + 1.9), 0.07, METAL)
        g.beam((-103.5, y0, zc + 1.85), (-96.5, y0, zc + 1.85), 0.025, DARK)
        g.surf = S_PLASTER
        for k in range(6):
            x = -103.0 + 1.08 * k
            cc = rs.choice(((0.52, 0.50, 0.46), (0.36, 0.12, 0.13), (0.14, 0.19, 0.36), (0.44, 0.36, 0.16)))
            f = [(x, y0, zc + 0.95), (x + 0.75, y0, zc + 0.95), (x + 0.75, y0, zc + 1.84), (x, y0, zc + 1.84)]
            g.poly(f, cc)
            g.poly(f[::-1], cc)
    g.surf = S_PAINT
    # yard, and seats outside the cafe
    dumpster(g, -91.6, 41.5, 90, rs)
    for x, y in ((-104, 29), (-98, 29)):
        planter(g, x - 1.4, y - 0.7, x + 1.4, y + 0.7, KERB, rs, 0.5, BRICK)
    light("POINT", (-91.5, 24, 4.2), 160, WARM)
    for y in (14.2, 16.3):
        cafe_set(g, -73.9, y, KERB, rs)
    INSIDE["home"] = {"block": "13", "room": room, "z": KERB, "h": ceil, "front": "e", "doors": [((-75, 18.6), 1.9), ((-75, 24.2), 1.9), ((-75, 40.6), 1.9)]}
    POIS["home"] = {"pos": gp((-73.7, 40.6, KERB)), "look": gp((-80, 40.6, 2.0)), "beacon": gp((-73.7, 40.6, KERB))}
    CLEAR["13"] = [(-72.8, 40.6, 3.0), (-72.8, 18.6, 2.6), (-72.8, 24.2, 2.2), (-73.0, 15.2, 2.0)]
    ROOFS.append((-82.5, 38.5, zg, b))
    return [a, b, c, d]


# -------------------------------------------------- E: Research Institute
def institute(g, blk, rs, _):
    """Concrete fins over a glazed hall, a colonnade and an open court."""
    q, z, H = (-109, -46, -75, -29), KERB, 7.4
    wing = (-109, -29, -98.5, -13)
    room, ceil = (-97.6, -44.0, -76.4, -29.0), 6.2
    pale = (0.50, 0.49, 0.47)
    kit = {"tint": PALE_GLASS, "span": (0.30, 0.30, 0.30), "fin": (0.56, 0.55, 0.53)}
    p0, p1, u, n, ln = side(*q, "n")               # runs from x=-75 westward
    P = framed(p0, u, n)
    glass_front(g, p0, u, n, 1.4, 22.6, [(12.0, 3.8)], z, ceil, (0.24, 0.25, 0.27), PALE_GLASS, (3, 2), 1.2, 2.6)
    g.surf = S_CONC
    for a, b in ((0, 1.4), (22.6, 23.5)):
        plain(g, P(a, 0)[:2], u, b - a, z, z + ceil, pale, 2.0)
    plain(g, P(0, 0)[:2], u, 23.5, z + ceil, z + H, pale, 3.0)
    for s in "sew":
        base_wall(g, q, s, z, H, pale, S_CONC, rs)
    hollow(q, room, z, ceil, H)
    # portico: round columns under a deep slab
    g.surf = S_CONC
    d = 4.0
    wbox(g, P, -0.6, 23.5, 0, d + 0.6, z + H - 1.0, z + H, shade(pale, 1.1))
    wall_box(P, -0.6, 23.5, 0, d + 0.6, z + H - 1.0, z + H, "b")
    for k in range(8):
        m = 0.6 + 3.05 * k
        if abs(m - 12.0) < 1.2:
            continue
        x, y = P(m, 0, d)[:2]
        g.cyl(x, y, z, z + 0.25, 0.52, 0.52, pale, 16)
        g.cyl(x, y, z + 0.25, z + H - 1.3, 0.38, 0.34, shade(pale, 1.1), 16, cap=False)
        g.cyl(x, y, z + H - 1.3, z + H - 1.0, 0.36, 0.55, pale, 16)
        collide(x - 0.36, y - 0.36, 0, x + 0.36, y + 0.36, z + H - 1.0, "p")
    g.surf = S_PAINT
    for k in range(6):
        a = 1.4 + 4.0 * k
        g.poly([P(a, z + H - 1.01, 1.8), P(a + 1.6, z + H - 1.01, 1.8), P(a + 1.6, z + H - 1.01, 2.0), P(a, z + H - 1.01, 2.0)], ICE, GLOW, glow=(3.2, 0.0))
    light("AREA", P(11.5, z + H - 1.2, 2.2), 760, (0.92, 0.95, 1.0), (0, 0.1, -1), (20, 3))
    wall_sign(g, "RESEARCH INSTITUTE", P(11.5, z + H - 0.5, d + 0.6), u, n, 0.62, ICE, 2.2, box=False)
    z += H
    zt = shaft(g, q, z, 8, "lab", pale, rs, kit, {"n": 2, "w": 2, "e": 2, "s": 1})
    tier_box(q, z, zt)
    ledge(g, q, zt - 0.3, 0.9, 0.6, shade(pale, 1.1))
    roof_slab(g, q, zt, wall=pale)
    # observatory
    ox, oy = -81.5, -37.5
    g.surf = S_CONC
    g.cyl(ox, oy, zt, zt + 2.4, 3.6, 3.6, pale, 20)
    g.surf = S_METAL
    for i in range(6):
        a, b = math.pi / 2 * i / 6, math.pi / 2 * (i + 1) / 6
        g.cyl(ox, oy, zt + 2.4 + 3.5 * math.sin(a), zt + 2.4 + 3.5 * math.sin(b), 3.5 * math.cos(a), max(0.0, 3.5 * math.cos(b)), (0.46, 0.48, 0.52), 20, cap=False)
    g.surf = S_PAINT
    w = 0.42                               # the slit, open to the north
    for i in range(6):
        a, b = math.pi / 2 * i / 6 * 0.95 + 0.05, math.pi / 2 * (i + 1) / 6 * 0.95 + 0.05
        ya, za, yb, zb = oy + 3.56 * math.cos(a), zt + 2.4 + 3.56 * math.sin(a), oy + 3.56 * math.cos(b), zt + 2.4 + 3.56 * math.sin(b)
        g.poly([(ox - w, yb, zb), (ox + w, yb, zb), (ox + w, ya, za), (ox - w, ya, za)][::-1], (0.95, 0.55, 0.25), GLOW, glow=(0.7, 0.0))
    collide(ox - 3.1, oy - 3.1, zt, ox + 3.1, oy + 3.1, zt + 4.6, "p")
    solar(g, -106, -44, -92, -37, zt, 4)
    hvac(g, -104, -33, zt, 0)
    hvac(g, -98, -33, zt, 0)
    bulkhead(g, -90, -33, zt, 90, pale, rs)
    vent(g, -87.5, -43.5, zt)
    dish(g, -90.5, -43.4, zt, 90, 0.8)
    duct(g, (-101.2, -33.0), (-100.4, -33.0), zt)
    duct(g, (-95.2, -33.0), (-92.4, -33.0), zt)
    pipes(g, (-91.0, -36.6), (-91.0, -42.0), zt, 2)
    walkway(g, [(-88.4, -33.0), (-87.2, -33.0), (-87.2, -41.6)], zt)
    work_lamp(g, -89.4, -39.6, zt, 40)
    work_lamp(g, -96.0, -35.2, zt, 235)
    lookout("dome", -87.4, -37.4, zt)
    ROOFS.append((-92, -37.5, zt, q))
    # low wing with a planted roof
    zw = KERB + 4.6 + 2 * FLOOR
    for s in "enw":
        a0, _, uu, nn, l2 = side(*wing, s)
        storefront(g, a0, uu, nn, l2, KERB, 4.6, pale, rs, ("BOOKS", ICE) if s == "e" else None, {"awning": 0.0})
        facade(g, a0, uu, nn, l2, KERB + 4.6, 2, "lab", pale, rs, 2, kit=kit)
    tier_box(wing, 0, zw)
    top(*wing, zw, (0.10, 0.17, 0.10), surf=S_PAVE)
    rail(g, [(-98.7, -28.6), (-98.7, -13.2), (-108.8, -13.2), (-108.8, -28.6)], zw, 1.1, STEEL, PALE_GLASS)
    for y in (-26.5, -21.5, -16.5):
        planter(g, -107.4, y, -103.6, y + 1.3, zw, rs)
    bench_at(g, -101.4, -20.4, zw, 270)
    # court
    for x0, y0, x1, y1 in ((-95.0, -20.6, -89.4, -14.8), (-83.4, -20.6, -77.8, -14.8)):
        lawn(g, x0, y0, x1, y1, 0.38, pale, rs)
        tree(g, (x0 + x1) / 2, (y0 + y1) / 2, rs, lights=True)
    bollards(g, [(x, -10.6) for x in (-91.2, -89.4, -87.6, -85.8, -84.0)], lamp=ICE)
    INSIDE["institute"] = {"block": "12", "room": room, "z": KERB, "h": ceil, "front": "n", "doors": [((-87, -29), 3.8)]}
    POIS["institute"] = {"pos": gp((-87, -23.4, KERB)), "look": gp((-87, -36, 2.2)), "beacon": gp((-87, -23.4, KERB))}
    CLEAR["12"] = [(-87.6, -9.6, 4.6)]
    return [q, wing]


# ---------------------------------------------------------- F: Legacy Tower
def clock_face(g, s, q, z0, z1, zc, r=6.0):
    """Illuminated dial in a bronze ring, on one side of the clock stage."""
    a0, a1, uu, nn, l2 = side(*q, s)
    Q = framed(a0, uu, nn)
    g.surf = S_GRANITE
    plain(g, a0, uu, l2, z0, z1, LIMESTONE, 3.0)
    c = ((a0[0] + a1[0]) / 2, (a0[1] + a1[1]) / 2)

    def C(a, b, d):
        return (c[0] + uu[0] * a + nn[0] * d, c[1] + uu[1] * a + nn[1] * d, zc + b)
    m = 48
    rim = r + 0.8
    for r0, r1, cc, st, d in ((0, r - 0.3, (1.0, 0.87, 0.64), 1.05, 0.30), (r - 0.3, r, GOLD, 2.4, 0.34), (r, rim, BRONZE, 0, 0.55), (r * 0.80, r * 0.815, BRONZE, 0, 0.33)):
        g.surf = S_PAINT if st else S_METAL
        for k in range(m):
            a, b = 2 * math.pi * k / m, 2 * math.pi * (k + 1) / m
            pts = [C(r1 * math.cos(a), r1 * math.sin(a), d), C(r1 * math.cos(b), r1 * math.sin(b), d)]
            pts += [C(r0 * math.cos(b), r0 * math.sin(b), d), C(r0 * math.cos(a), r0 * math.sin(a), d)] if r0 else [C(0, 0, d)]
            g.poly(pts, cc, GLOW if st else CITY, glow=(st, 0.0))
    for k in range(m):                     # depth of the ring
        a, b = 2 * math.pi * k / m, 2 * math.pi * (k + 1) / m
        e, f = (rim * math.cos(a), rim * math.sin(a)), (rim * math.cos(b), rim * math.sin(b))
        g.poly([C(*e, 0), C(*f, 0), C(*f, 0.55), C(*e, 0.55)], shade(BRONZE, 0.8))
    g.surf = S_PAINT
    for k in range(60):
        a = math.radians(6 * k)
        big, mid = k % 15 == 0, k % 5 == 0
        r0, r1, w = (r * 0.60, r * 0.765, 0.28) if big else (r * 0.66, r * 0.765, 0.14) if mid else (r * 0.84, r * 0.90, 0.05)
        du, dv = math.sin(a), math.cos(a)
        pu, pv = dv * w, -du * w
        pts = [(du * r0 - pu, dv * r0 - pv), (du * r0 + pu, dv * r0 + pv), (du * r1 + pu, dv * r1 + pv), (du * r1 - pu, dv * r1 - pv)]
        if sum(pts[i][0] * pts[(i + 1) % 4][1] - pts[(i + 1) % 4][0] * pts[i][1] for i in range(4)) < 0:
            pts.reverse()
        g.poly([C(*p, 0.33) for p in pts], (0.05, 0.045, 0.04))
    sign_rec(C(0, 0, 0.4), uu, nn, 2 * r, 2 * r, (1.0, 0.82, 0.55), 1.4)
    g.surf = S_GRANITE
    for e in (0.7, l2 - 0.7):              # corner piers with bronze inlay
        wbox(g, Q, e - 0.7, e + 0.7, 0, 0.7, z0, z1, shade(LIMESTONE, 1.1), skip="b")
    g.surf = S_METAL
    for e in (0.7, l2 - 0.7):
        wbox(g, Q, e - 0.45, e + 0.45, 0.7, 0.78, z0 + 1.0, z1 - 1.0, BRONZE)
    g.surf = S_PAINT
    return {"c": gp(C(0, 0, 0.42)), "u": g3((*uu, 0)), "n": g3((*nn, 0)), "r": r}


def legacy(g, blk, rs, _):
    """Clock tower: stone podium, bronze detail, lit faces, a glass top with
    an observation deck. Stands where the Watch stood (ADR-009)."""
    q, z, H = (20, 15, 48, 43), KERB, 9.4
    room, ceil = (20.0, 16.4, 44.0, 41.6), 7.6
    kit = {"span": BRONZE, "fin": shade(LIMESTONE, 1.12)}
    bright = shade(LIMESTONE, 1.1)
    p0, p1, u, n, ln = side(*q, "w")
    P = framed(p0, u, n)
    glass_front(g, p0, u, n, 8.8, 19.2, [(14.0, 4.0)], z, ceil, BRONZE, (1.0, 0.90, 0.74), (6, 2), 1.3, 2.4)
    for a, b in ((0, 8.8), (19.2, ln)):    # stone either side of the portal
        g.surf = S_GRANITE
        plain(g, P(a, 0)[:2], u, b - a, z, z + ceil, LIMESTONE, 2.4)
        wall_box(P, a, b, -0.4, 0, 0, z + H, "b")
        for w in (-2.2, 2.2):
            m = (a + b) / 2 + w
            g.surf = S_METAL
            wbox(g, P, m - 0.75, m + 0.75, 0, 0.08, z + 1.2, z + 6.6, BRONZE)
            g.surf = S_PAINT
            g.poly([P(m - 0.6, z + 1.35, 0.09), P(m + 0.6, z + 1.35, 0.09), P(m + 0.6, z + 6.45, 0.09), P(m - 0.6, z + 6.45, 0.09)], (1.0, 0.84, 0.62), GLOW, cell_uv(5, 2), (0.9, 0.0))
            g.surf = S_METAL
            for k in range(1, 6):
                wbox(g, P, m - 0.6, m + 0.6, 0.09, 0.13, z + 1.32 + 0.85 * k, z + 1.38 + 0.85 * k, BRONZE)
    g.surf = S_GRANITE
    plain(g, P(0, 0)[:2], u, ln, z + ceil, z + H, LIMESTONE, 3.0)
    for a in (8.4, 19.6):                  # bronze portal
        g.surf = S_METAL
        wbox(g, P, a - 0.4, a + 0.4, 0, 0.55, z, z + ceil + 0.5, BRONZE, skip="b")
        g.surf = S_PAINT
        wbox(g, P, a - 0.12, a + 0.12, 0.55, 0.57, z + 2.2, z + 5.6, WARM, GLOW, (1.6, 0.0), skip="lrtb")
    g.surf = S_METAL
    wbox(g, P, 8.0, 20.0, 0, 0.6, z + ceil, z + ceil + 0.55, BRONZE)
    canopy(g, P, 9.4, 18.6, 2.6, z + 4.5, BRONZE, WARM, power=560)
    for s in "sen":
        base_wall(g, q, s, z, H, LIMESTONE, S_GRANITE, rs)
    hollow(q, room, z, ceil, H)
    ledge(g, q, z + H - 0.5, 0.7, 0.6, bright, S_GRANITE)
    wall_sign(g, "LEGACY TOWER", P(14, z + 8.52, 0.1), u, n, 0.68, GOLD, 3.0, box=False)
    z += H
    zt = shaft(g, q, z, 5, "tall", LIMESTONE, rs, kit)
    tier_box(q, z, zt)
    ledge(g, q, zt - 0.9, 0.9, 0.7, bright, S_GRANITE)
    q2 = (23, 18, 45, 40)
    roof_slab(g, q, zt, [q2], wall=LIMESTONE)
    uplight(q2, zt + 0.5, AMBER, 950)
    for x, y in ((21.4, 16.4), (46.6, 16.4), (21.4, 41.6), (46.6, 41.6)):      # fire bowls on the corners
        g.surf = S_GRANITE
        g.box(x - 0.55, y - 0.55, zt, x + 0.55, y + 0.55, zt + 1.7, LIMESTONE, skip="b")
        g.surf = S_METAL
        g.cyl(x, y, zt + 1.7, zt + 2.6, 0.32, 0.55, BRONZE, 10)
        g.surf = S_PAINT
        g.cyl(x, y, zt + 2.6, zt + 3.1, 0.46, 0.2, WARM, 10, GLOW, (2.4, 0.0))
        collide(x - 0.55, y - 0.55, zt, x + 0.55, y + 0.55, zt + 2.6, "p")
    # shaft, stepping in once below the clock
    z = zt
    zt = shaft(g, q2, z, 9, "tall", shade(LIMESTONE, 0.92), rs, kit)
    tier_box(q2, z, zt)
    ledge(g, q2, zt - 0.8, 0.8, 0.6, bright, S_GRANITE)
    q3 = (25, 20, 43, 38)
    roof_slab(g, q2, zt, [q3], wall=LIMESTONE)
    uplight(q3, zt + 0.5, AMBER, 700)
    z = zt
    zt = shaft(g, q3, z, 7, "tall", shade(LIMESTONE, 0.92), rs, kit)
    tier_box(q3, z, zt)
    # clock stage; its centre is the height the opening shot was framed for
    z0, z1, zc = zt, 102.4, 93.9
    faces = [clock_face(g, s, q3, z0, z1, zc) for s in "senw"]
    ledge(g, q3, z0 - 0.5, 1.0, 0.8, shade(LIMESTONE, 1.12), S_GRANITE)
    ledge(g, q3, z1 - 0.9, 1.1, 1.0, shade(LIMESTONE, 1.12), S_GRANITE)
    tier_box(q3, z0, z1)
    # glass upper floors
    q4 = (26.5, 21.5, 41.5, 36.5)
    roof_slab(g, q3, z1, [q4], wall=LIMESTONE)
    uplight(q4, z1 + 0.4, WARM, 520)
    zt = shaft(g, q4, z1, 9, "crown", (0.13, 0.13, 0.15), rs, {"tint": CLEAR_GLASS, "span": (0.10, 0.075, 0.05), "fin": BRONZE})
    tier_box(q4, z1, zt)
    g.surf = S_METAL
    for x, y in ((26.5, 21.5), (41.5, 21.5), (41.5, 36.5), (26.5, 36.5)):
        g.beam((x, y, z1), (x, y, zt + 3.4), 0.5, BRONZE)
    ledge(g, q4, zt - 0.4, 0.8, 0.8, BRONZE, S_METAL)
    # observation deck: open walk behind glass, a lit room at its heart
    core = (31, 26, 37, 32)
    top(*q4, zt, (0.30, 0.24, 0.19), [core], S_SLAB)
    rail(g, [(26.9, 21.9), (41.1, 21.9), (41.1, 36.1), (26.9, 36.1), (26.9, 21.9)], zt, 1.25, BRONZE, CLEAR_GLASS)
    for s in "senw":
        a0, _, uu, nn, l2 = side(*core, s)
        Q = framed(a0, uu, nn)
        g.surf = S_PAINT
        for k in range(3):
            l, r = l2 * k / 3 + 0.1, l2 * (k + 1) / 3 - 0.1
            g.poly([Q(l, zt + 0.2, 0), Q(r, zt + 0.2, 0), Q(r, zt + 3.2, 0), Q(l, zt + 3.2, 0)], (1.0, 0.86, 0.66), GLOW, cell_uv(6, 2), (1.3, 0.0))
        g.surf = S_METAL
        for k in range(4):
            wbox(g, Q, l2 * k / 3 - 0.1, l2 * k / 3 + 0.1, -0.05, 0.1, zt, zt + 3.4, BRONZE, skip="b")
        light("AREA", Q(l2 / 2, zt + 2.4, 0.6), 160, WARM, (nn[0], nn[1], -0.8), (4, 1) if abs(nn[1]) > 0.5 else (1, 4))
    g.box(28.6, 23.6, zt + 3.4, 39.4, 34.4, zt + 3.8, BRONZE)          # roof of the deck
    collide(*core[:2], zt, *core[2:], zt + 3.4)
    collide(28.6, 23.6, zt + 3.4, 39.4, 34.4, zt + 3.8)
    for x, y in ((28.0, 29.0), (40.0, 29.0), (34.0, 35.0)):            # coin telescopes
        g.cyl(x, y, zt, zt + 1.15, 0.09, 0.07, DARK, 8)
        g.beam((x - 0.28, y - 0.1, zt + 1.3), (x + 0.28, y + 0.1, zt + 1.38), 0.2, METAL)
        collide(x - 0.2, y - 0.2, zt, x + 0.2, y + 0.2, zt + 1.4, "p")
    zs = zt + 3.8
    g.cyl(34, 29, zs, zs + 1.0, 4.4, 3.9, BRONZE, 8)
    g.surf = S_PAINT
    g.cyl(34, 29, zs + 1.0, zs + 3.6, 3.0, 3.0, AMBER, 8, GLOW, (1.5, 0.0), cap=False)
    g.surf = S_METAL
    for k in range(8):
        a = math.pi * 2 * (k + 0.5) / 8
        p = (34 + 3.1 * math.cos(a), 29 + 3.1 * math.sin(a))
        g.beam((*p, zs + 1.0), (*p, zs + 3.6), 0.42, BRONZE)
    g.cyl(34, 29, zs + 3.6, zs + 13.0, 3.5, 0.32, (0.14, 0.22, 0.21), 8)
    g.cyl(34, 29, zs + 13.0, zs + 25, 0.22, 0.05, METAL, 6)
    g.surf = S_PAINT
    g.cbox(34, 29, zs + 25.2, 0.5, 0.5, 0.5, (1.0, 0.12, 0.10), GLOW, (5.0, 2.0))
    light("POINT", (34, 29, zs + 2.4), 1500, AMBER)
    collide(30, 25, zs, 38, 33, zs + 3.6)
    collide(32, 27, zs + 3.6, 36, 31, zs + 11)
    lookout("deck", 29.4, 24.6, zt)
    ROOFS.append((34, 29, zt, q4))
    for y in (18, 23, 35, 40):
        tree(g, 16.6, y, rs, lights=True)
    INSIDE["watch"] = {"block": "33", "room": room, "z": KERB, "h": ceil, "front": "w", "doors": [((20, 29), 4.0)]}
    POIS["watch"] = {"pos": gp((14.6, 29, KERB)), "look": gp((20, 29, 9)), "cam": gp((3, 23, 4.5)),
                     "beacon": gp((14.6, 29, KERB)), "clock": faces, "top": round(zs, 2), "deck": round(zt, 2)}
    CLEAR["33"] = [(14.8, 29, 4.0)]
    return [q]


# --------------------------------------------- G: Cloud Infrastructure
def perforated(g, p0, u, n, width, z0, fl, fh, rs, skip=()):
    """Screens of punched steel hung in front of the glass."""
    P = framed(p0, u, n)
    k = max(1, round(width / 3.4))
    w = width / k
    c = (0.20, 0.21, 0.24)
    for f in range(fl):
        for i in range(k):
            if (i * 7 + f * 3) % 5 == 0 or (i, f) in skip:
                continue
            a0, a1 = i * w + 0.08, (i + 1) * w - 0.08
            lo, hi = z0 + f * fh + 0.12, z0 + (f + 1) * fh - 0.12
            g.surf = S_METAL
            wbox(g, P, a0, a1, 0.34, 0.42, lo, hi, shade(c, 0.85 + 0.35 * rs.random()))
            g.surf = S_PAINT
            nx, nz = 6, 7
            for x in range(nx):
                for y in range(nz):
                    if (x + y) % 2:
                        continue
                    m, t = a0 + (a1 - a0) * (x + 0.5) / nx, lo + (hi - lo) * (y + 0.5) / nz
                    g.poly([P(m - 0.17, t - 0.17, 0.425), P(m + 0.17, t - 0.17, 0.425), P(m + 0.17, t + 0.17, 0.425), P(m - 0.17, t + 0.17, 0.425)], (0.010, 0.011, 0.014))
    g.surf = S_PAINT


def cloud(g, blk, rs, _):
    """Concrete data hall behind punched steel, cooling plant on the roof."""
    q, z, H = (133, 14, 165, 43), KERB, 7.0
    room, ceil = (133.0, 19.0, 152.0, 39.0), 5.8
    fh, fl = 4.4, 5
    black = (0.07, 0.08, 0.09)
    p0, p1, u, n, ln = side(*q, "w")               # runs from y=43 south
    P = framed(p0, u, n)
    glass_front(g, p0, u, n, 4.4, 23.6, [(14.0, 3.8)], z, ceil, black, SMOKE_GLASS, (7, 2), 0.9, 2.4, lamp=ICE)
    g.surf = S_CONC
    for a, b in ((0, 4.4), (23.6, ln)):
        plain(g, P(a, 0)[:2], u, b - a, z, z + ceil, RAW, 2.0)
    plain(g, P(0, 0)[:2], u, ln, z + ceil, z + H, RAW, 3.0)
    for s in "sen":
        base_wall(g, q, s, z, H, shade(RAW, 0.85), S_CONC, rs, s == "s", ICE)
    canopy(g, P, 9.0, 19.0, 2.4, z + 4.2, black, ICE)
    wall_sign(g, "CLOUD INFRASTRUCTURE CENTER", P(14, z + 6.35, 0), u, n, 0.62, ICE, 2.4, box=False)
    hollow(q, room, z, ceil, H)
    z += H
    zt = shaft(g, q, z, fl, "ribbon", shade(RAW, 0.8), rs, {"tint": SMOKE_GLASS}, {}, 0.55, fh)
    for s in "swn":
        a0, _, uu, nn, l2 = side(*q, s)
        perforated(g, a0, uu, nn, l2, z, fl, fh, rs, ((8, 1), (8, 2), (7, 2)) if s == "w" else ())
    tier_box(q, z, zt)
    a0, _, uu, nn, l2 = side(*q, "e")      # exhaust stacks up the back
    Q = framed(a0, uu, nn)
    g.surf = S_METAL
    for a in (4, 6.4, 8.8, 20):
        for k in range(4):
            rod(g, Q, (a, KERB + 1 + (zt + 1.5) * k / 4, 0.7), (a, KERB + 1 + (zt + 1.5) * (k + 1) / 4, 0.7), 1.0, (0.36, 0.37, 0.40))
        wall_box(Q, a - 0.5, a + 0.5, 0, 1.2, 0, zt + 1.5)
    ledge(g, q, zt - 0.4, 0.8, 0.5, shade(RAW, 0.9))
    roof_slab(g, q, zt, wall=shade(RAW, 0.8))
    for x, y in ((138, 20), (138, 27), (138, 34), (145, 34)):
        cooling_tower(g, x, y, zt)
    for x, y in ((153, 19), (158, 19), (153, 23.5)):
        hvac(g, x, y, zt, 0, 4.2, 2.2, 2.1)
    pipes(g, (140.4, 20), (150, 20), zt)
    pipes(g, (150, 20), (150, 38), zt)
    pipes(g, (147.4, 34), (150, 34), zt)
    for x in (156, 158, 160):
        vent(g, x, 37.5, zt, 2.4, 0.5)
    shed(g, 160.5, 30.5, zt, 4.4, 5.0, 2.8, (0.26, 0.28, 0.31), "w")
    bulkhead(g, 146.0, 26.5, zt, 0, RAW, rs)
    dish(g, 161.8, 40.8, zt, 160, 1.1, 32)
    duct(g, (149.0, 23.5), (150.4, 23.5), zt)
    duct(g, (156.6, 21.0), (156.6, 26.4), zt)
    walkway(g, [(146.0, 28.2), (158.0, 28.2)], zt)
    walkway(g, [(153.4, 28.2), (153.4, 36.6)], zt)
    work_lamp(g, 151.6, 30.6, zt, 60)
    work_lamp(g, 143.0, 30.4, zt, 200, ICE)
    work_lamp(g, 155.2, 25.6, zt, 240)
    lookout("cooling", 153.5, 29.5, zt)
    ROOFS.append((149, 28.5, zt, q))
    INSIDE["cloud"] = {"block": "53", "room": room, "z": KERB, "h": ceil, "front": "w", "doors": [((133, 29), 3.8)]}
    POIS["cloud"] = {"pos": gp((131.2, 29, KERB)), "look": gp((140, 29, 2.2)), "beacon": gp((131.2, 29, KERB))}
    CLEAR["53"] = [(130.7, 29, 4.2)]
    return [q]


# --------------------------------------------------- H: plaza and station
STAIR = (-31.0, 17.0, -20.4, 21.0)       # opening in the pavement
HALL = (-52.0, 15.0, -17.0, 32.0)        # platform hall under the plaza
DEEP, RAILS = -5.2, -6.3                 # platform level, track bed


def plaza(g, blk, rs, _):
    """Open square with the Transit Exchange; kept low for the opening view."""
    back_row = (-51, 34.5, -31, 46)
    building(g, blk, *back_row, 6, "stone", TAN, rs, kit={**SECTORS["midtown"], "awning": 1.0}, front="s")
    x0, y0, x1, y1 = STAIR
    green = (0.05, 0.13, 0.10)
    # entrance: granite kerbs, steel railings, glass roof on posts, globes
    g.surf = S_GRANITE
    for a, b, c, d in ((x0, y0 - 0.3, x1, y0), (x0, y1, x1, y1 + 0.3), (x0 - 0.3, y0 - 0.3, x0, y1 + 0.3)):
        g.box(a, b, KERB, c, d, KERB + 0.5, (0.22, 0.23, 0.26), skip="b")
        collide(a, b, -0.4, c, d, KERB + 0.5, "p")
    rail(g, [(x1, y0 - 0.15), (x0 - 0.15, y0 - 0.15), (x0 - 0.15, y1 + 0.15), (x1, y1 + 0.15)], KERB + 0.5, 0.75, green)
    g.surf = S_METAL
    zr = KERB + 3.5
    for x in (x1 - 0.2, (x0 + x1) / 2, x0 + 0.1):
        for y in (y0 - 0.15, y1 + 0.15):
            g.beam((x, y, KERB), (x, y, zr), 0.16, green)
        g.beam((x, y0 - 0.15, zr), (x, y1 + 0.15, zr), 0.16, green)
    for y in (y0 - 0.15, (y0 + y1) / 2, y1 + 0.15):
        g.beam((x0 - 0.4, y, zr + 0.12), (x1 + 0.5, y, zr + 0.12), 0.12, green)
    for zz, flip in ((zr + 0.2, 1), (zr + 0.19, -1)):
        q = [(x0 - 0.4, y0 - 0.5, zz), (x1 + 0.5, y0 - 0.5, zz), (x1 + 0.5, y1 + 0.5, zz), (x0 - 0.4, y1 + 0.5, zz)]
        pane(g, q[::flip], PALE_GLASS, (0, 7), 0.0, 1.0)
    collide(x0 - 0.4, y0 - 0.5, zr + 0.1, x1 + 0.5, y1 + 0.5, zr + 0.22, "p")
    for y in (y0 - 0.15, y1 + 0.15):
        g.surf = S_METAL
        g.cyl(x1 + 0.35, y, KERB, KERB + 2.7, 0.07, 0.06, green, 8)
        g.surf = S_PAINT
        for i in range(4):
            a, b = math.pi * i / 4 - math.pi / 2, math.pi * (i + 1) / 4 - math.pi / 2
            g.cyl(x1 + 0.35, y, KERB + 2.95 + 0.26 * math.sin(a), KERB + 2.95 + 0.26 * math.sin(b), 0.26 * math.cos(a), max(0.0, 0.26 * math.cos(b)), MINT, 10, GLOW, (1.7, 0.0), cap=False)
        light("POINT", (x1 + 0.35, y, KERB + 2.95), 130, MINT)
    wall_sign(g, "MIDTOWN STATION", (x1 + 0.15, (y0 + y1) / 2, zr + 0.62), (0, 1), (1, 0), 0.42, ICE, 2.4)
    light("AREA", ((x0 + x1) / 2, (y0 + y1) / 2, zr - 0.1), 260, (0.92, 0.95, 1.0), (0, 0, -1), (9, 3))
    # the square: trees along the edge, a round planter to sit by, string lights
    for x, y in ((-49.0, 13.5), (-41.0, 13.5), (-49.0, 28.5), (-36.5, 27.6), (-27.0, 27.6), (-18.6, 27.6)):
        tree(g, x, y, rs, lights=True)
    cx, cy = -41.5, 21.5
    g.surf = S_GRANITE
    g.cyl(cx, cy, KERB, KERB + 0.46, 2.3, 2.3, (0.30, 0.30, 0.33), 20)
    g.cyl(cx, cy, KERB + 0.46, KERB + 0.50, 1.7, 1.7, SOIL, 20)
    shrubs(g, cx - 1.1, cy - 1.0, cx + 1.1, cy + 1.0, KERB + 0.5, rs, 9, 0.42)
    collide(cx - 1.9, cy - 1.9, 0, cx + 1.9, cy + 1.9, KERB + 0.46, "p")
    g.surf = S_METAL
    g.beam((cx, cy, KERB + 0.4), (cx, cy, 8.2), 0.2, STEEL)
    collide(cx - 0.12, cy - 0.12, 0, cx + 0.12, cy + 0.12, 8.2, "p")
    for k in range(8):
        a = k * math.pi / 4 + 0.2
        string_lights(g, (cx, cy, 8.0), (cx + 8.5 * math.cos(a), cy + 7.2 * math.sin(a), 5.4), 11, 0.7)
    for x, y, r in ((-45.4, 21.5, 90), (-37.6, 21.5, 270), (-41.5, 17.6, 180), (-41.5, 25.4, 0)):
        bench_at(g, x, y, KERB, r)
    bollards(g, [(-15.4, y) for y in (13, 15, 23, 25, 27)], lamp=WARM)
    for x in (-28.8, -22.6):
        planter(g, x, 30.4, x + 5.0, 31.5, KERB, rs)
    prop("cart", -33.5, 13.6, 180)
    prop("cart", -23.0, 13.4, 180, c=1)
    light("POINT", (-33.5, 12.4, 2.4), 150, AMBER)
    light("POINT", (-23.0, 12.2, 2.4), 150, CORAL)
    HOLES.setdefault("23", []).append(STAIR)
    PITS.append((*HALL, RAILS))
    INSIDE["station"] = {"block": "23", "room": HALL, "z": DEEP, "h": 4.2, "front": "", "doors": [((x1, 19), 4.0)], "under": True}
    POIS["station"] = {"pos": gp((-18.4, 19, KERB)), "look": gp((-28, 19, 1.6)), "beacon": gp((-18.4, 19, KERB))}
    STATIONS.append({"id": "midtown", "pos": gp((-17.6, 19, KERB)), "look": gp((-4, 19, 1.7))})
    CLEAR["23"] = [(-14.7, 19, 3.4)]
    return [back_row]


# ----------------------------------------------------------- other stations
STOPS = {   # id: (x, y, rot, block)
    "southgate": (22.2, -104.9, 180, "31"), "institute": (-79.2, -12.3, 0, "12"), "oldtown": (-144.4, 153.6, 0, "05"),
    "neon": (87.2, 158.4, 90, "45"), "depot": (138.6, -101.6, 180, "51"), "circuit": (156.0, 46.0, 0, "53"),
}


def stops():
    """Smaller entrances in the other districts, all on the same line."""
    for key, (x, y, rot, b) in STOPS.items():
        HERE_NOW["block"] = b
        subway(CHUNKS[b], x, y, rot)
        a = math.radians(rot)
        o = (x + 4.4 * math.cos(a), y + 4.4 * math.sin(a))
        STATIONS.append({"id": key, "pos": gp((*o, KERB)), "look": gp((o[0] + 6 * math.cos(a), o[1] + 6 * math.sin(a), 1.7))})


# -------------------------------------------------------------- street works
def scaffold(g, p0, u, n, width, z0, levels, rs):
    """Pavement shed and scaffold on a facade under repair."""
    P = framed(p0, u, n)
    c = (0.30, 0.31, 0.33)
    g.surf = S_METAL
    k = max(2, round(width / 2.4))
    for i in range(k + 1):
        a = 0.1 + (width - 0.2) * i / k
        for d in (0.35, 1.7):
            rod(g, P, (a, z0, d), (a, z0 + 2.9 + 2.0 * levels, d), 0.075, c)
        wall_box(P, a - 0.06, a + 0.06, 1.62, 1.78, 0, z0 + 2.8)
        if i < k and i % 2 == 0:
            b = 0.1 + (width - 0.2) * (i + 1) / k
            for l in range(levels):
                rod(g, P, (a, z0 + 2.9 + 2.0 * l, 1.7), (b, z0 + 4.9 + 2.0 * l, 1.7), 0.05, c)
    for l in range(levels + 1):
        zz = z0 + 2.9 + 2.0 * l
        g.surf = S_PLASTER
        wbox(g, P, 0, width, 0.3, 1.75, zz - 0.06, zz, WOOD)
        wall_box(P, 0, width, 0.3, 1.75, zz - 0.06, zz, "p")
        g.surf = S_METAL
        for h in (0.55, 1.05):
            rod(g, P, (0, zz + h, 1.7), (width, zz + h, 1.7), 0.05, c)
    m = max(1, round(width / 2.4))
    g.surf = S_PAINT
    for i in range(m):                                 # painted boards round the shed roof
        a, b = width * i / m, width * (i + 1) / m
        cc = (0.10, 0.20, 0.42) if i % 2 else (0.12, 0.23, 0.47)
        q = [P(a, z0 + 2.9, 1.78), P(b, z0 + 2.9, 1.78), P(b, z0 + 3.9, 1.78), P(a, z0 + 3.9, 1.78)]
        g.poly(q, cc)
        g.poly(q[::-1], cc)
        a = (a + b) / 2
        g.poly([P(a - 0.3, z0 + 2.83, 0.9), P(a + 0.3, z0 + 2.83, 0.9), P(a + 0.3, z0 + 2.83, 1.0), P(a - 0.3, z0 + 2.83, 1.0)], (0.9, 0.94, 1.0), GLOW, glow=(3.4, 0.0))
    light("AREA", P(width / 2, z0 + 2.7, 1.0), 26 * width, (0.88, 0.93, 1.0), (0, 0, -1), (width * 0.8, 0.6) if abs(n[1]) > 0.5 else (0.6, width * 0.8))
    if levels > 1:                                     # debris net on the upper lifts
        g.surf = S_POLISH                              # outdoors this id is netting, see cityMaterial
        for i in range(m):
            if i % 3 == 1:
                continue
            a, b = width * i / m, width * (i + 1) / m
            q = [P(a, z0 + 4.9, 1.76), P(b, z0 + 4.9, 1.76), P(b, z0 + 2.9 + 2.0 * levels, 1.76), P(a, z0 + 2.9 + 2.0 * levels, 1.76)]
            g.poly(q, (0.16, 0.25, 0.23))
            g.poly(q[::-1], (0.16, 0.25, 0.23))
    g.surf = S_PAINT


BUILD = {(3, 1): sentinel, (4, 4): exchange, (4, 2): second_act, (1, 3): homes,
         (1, 2): institute, (3, 3): legacy, (5, 3): cloud, (2, 3): plaza}
