"""Street objects of the NightWatch city, one mesh each, instanced at runtime.

They are separate from the baked blocks because the player can hit, knock over
or use them. Origin: on the ground, at the point the object tips over or turns
about. Front faces local -Y (Blender), cars and the train face +X.

Colour convention read by the prop shader:
    albedo (1, 1, 1)   replaced by the colour of the instance
    alpha              surface id / 15, as in the city (S_METAL and S_PAINT
                       are glossy, S_ASPHALT is glass here)
"""

import math

import bpy

from city_core import (AMBER, GLOW, GOLD, PINK, S_ASPHALT, S_LEAF, S_METAL, S_PAINT, S_PLASTER, S_RUST, VIOLET, WARM,
                       WOOD, Geo)
from city_vehicles import fleet

S_GLASS = S_ASPHALT
TINT = (1.0, 1.0, 1.0)
BLACK = (0.022, 0.024, 0.030)
RUBBER = (0.030, 0.030, 0.034)
CHROME = (0.62, 0.64, 0.68)
RIM = (0.30, 0.31, 0.34)


def loft(g, rings, col):
    """Skin over rings of equal length; each ring runs counter-clockwise
    seen from the end the rings grow towards."""
    n = len(rings[0])
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            g.poly([a[i], a[j], b[j], b[i]], col)


def wheel(g, x, y, s, r=0.34):
    """Tyre, rim and five spokes; s is the side it faces (+1 or -1)."""
    n = 16
    w = 0.12

    def ring(rad, d):
        return [(x + rad * math.cos(2 * math.pi * i / n), y + s * d, r + rad * math.sin(2 * math.pi * i / n)) for i in range(n)]

    def skin(a, b, col):
        for i in range(n):
            j = (i + 1) % n
            q = [a[i], a[j], b[j], b[i]]
            g.poly(q if s < 0 else q[::-1], col)
    g.surf = S_PLASTER
    skin(ring(r, -w), ring(r, w * 0.6), RUBBER)
    skin(ring(r, w * 0.6), ring(r * 0.92, w), RUBBER)
    skin(ring(r * 0.92, w), ring(r * 0.70, w), RUBBER)
    g.surf = S_METAL
    skin(ring(r * 0.70, w), ring(r * 0.64, w * 0.5), RIM)
    back = ring(r * 0.64, w * 0.5)
    g.poly(back if s < 0 else back[::-1], BLACK)
    for k in range(5):
        a = 2 * math.pi * k / 5 + 0.3
        c, d = math.cos(a), math.sin(a)
        q = [(x + c * u * r - d * v * r, y + s * w * 0.8, r + d * u * r + c * v * r) for u, v in ((0.05, -0.09), (0.66, -0.06), (0.66, 0.06), (0.05, 0.09))]
        g.poly(q if s < 0 else q[::-1], (0.25, 0.26, 0.29))
    hub = [(x + 0.144 * r * math.cos(i * math.pi / 4), y + s * w * 0.9, r + 0.144 * r * math.sin(i * math.pi / 4)) for i in range(8)]
    g.poly(hub if s < 0 else hub[::-1], RIM)
    g.surf = S_PAINT


def lamp(g):
    """Street lamp; the arm reaches local +X, over the road."""
    c = (0.10, 0.11, 0.15)
    g.surf = S_METAL
    g.cyl(0, 0, 0, 0.12, 0.26, 0.24, c, 10)
    g.cyl(0, 0, 0.12, 0.85, 0.17, 0.12, c, 10)
    g.cyl(0, 0, 0.85, 0.93, 0.15, 0.15, c, 10)
    g.cyl(0, 0, 0.93, 6.5, 0.085, 0.065, c, 8)
    pts = [(0, 0, 6.45), (0.18, 0, 6.85), (0.60, 0, 7.08), (1.25, 0, 7.14), (2.2, 0, 7.12)]
    for a, b in zip(pts, pts[1:]):
        g.beam(a, b, 0.09, c)
    g.box(1.65, -0.20, 7.02, 2.75, 0.20, 7.16, c)
    g.box(1.75, -0.15, 6.98, 2.65, 0.15, 7.02, WARM, GLOW, (6.0, 0.0), skip="t")
    g.surf = S_PAINT
    g.box(0.07, -0.15, 2.55, 0.085, 0.15, 3.0, (0.42, 0.42, 0.40))     # parking plate
    for z0, z1, w in ((2.86, 2.96, 0.12), (2.76, 2.79, 0.10), (2.69, 2.72, 0.10), (2.60, 2.64, 0.07)):
        g.box(0.085, -w, z0, 0.088, w, z1, (0.40, 0.05, 0.04), skip="w")


def signal(g):
    """Mast and arm; lamps are drawn by the runtime, which knows the phase."""
    c = (0.11, 0.115, 0.145)
    g.surf = S_METAL
    g.cyl(0, 0, 0, 0.3, 0.22, 0.16, c, 10)
    g.cyl(0, 0, 0.3, 5.9, 0.12, 0.09, c, 8)
    g.beam((0, 0, 5.6), (2.4, 0, 5.85), 0.11, c)
    g.beam((2.4, 0, 5.85), (4.8, 0, 5.90), 0.09, c)
    g.surf = S_PAINT
    for a in (2.6, 4.4):
        g.box(a - 0.19, -0.16, 4.62, a + 0.19, 0.16, 5.82, (0.22, 0.17, 0.05))
        for s in (-1, 1):
            q = [(a - 0.27, s * 0.165, 4.54), (a + 0.27, s * 0.165, 4.54), (a + 0.27, s * 0.165, 5.90), (a - 0.27, s * 0.165, 5.90)]
            g.poly(q if s < 0 else q[::-1], BLACK)
            for k in range(3):
                zc = 5.58 - 0.36 * k
                for t0, t1 in ((0.15, 0.5), (0.5, 0.85)):          # hoods
                    p = [(a + 0.15 * math.cos(math.pi * t), zc + 0.15 * math.sin(math.pi * t)) for t in (t0, t1)]
                    f = [(p[0][0], s * 0.17, p[0][1]), (p[1][0], s * 0.17, p[1][1]), (p[1][0], s * 0.32, p[1][1]), (p[0][0], s * 0.32, p[0][1])]
                    g.poly(f, BLACK)
                    g.poly(f[::-1], BLACK)
    g.box(-0.16, -0.22, 1.0, 0.16, -0.10, 1.35, (0.55, 0.42, 0.08))   # crossing button


def hydrant(g):
    c = (0.56, 0.09, 0.07)
    g.surf = S_PAINT
    g.cyl(0, 0, 0, 0.06, 0.19, 0.19, c, 12)
    g.cyl(0, 0, 0.06, 0.58, 0.125, 0.115, c, 12)
    g.cyl(0, 0, 0.58, 0.63, 0.155, 0.155, c, 12)
    g.cyl(0, 0, 0.63, 0.75, 0.14, 0.05, c, 12)
    g.cyl(0, 0, 0.75, 0.80, 0.03, 0.03, c, 6)
    g.surf = S_METAL
    for a, b in (((-0.13, 0, 0.42), (-0.23, 0, 0.42)), ((0.13, 0, 0.42), (0.23, 0, 0.42)), ((0, -0.12, 0.38), (0, -0.25, 0.38))):
        g.beam(a, b, 0.115, CHROME)


def litter_bin(g):
    c = (0.09, 0.16, 0.14)
    g.surf = S_METAL
    g.cyl(0, 0, 0.0, 0.08, 0.25, 0.25, BLACK, 14)
    g.cyl(0, 0, 0.08, 0.88, 0.26, 0.31, c, 14, cap=False)
    g.cyl(0, 0, 0.88, 0.94, 0.33, 0.33, c, 14, cap_col=BLACK)
    for k in range(14):
        a = 2 * math.pi * k / 14
        g.beam((0.275 * math.cos(a), 0.275 * math.sin(a), 0.10), (0.325 * math.cos(a), 0.325 * math.sin(a), 0.86), 0.022, (0.05, 0.09, 0.08))
    g.surf = S_PLASTER
    g.cbox(0.05, 0.03, 0.96, 0.22, 0.16, 0.10, (0.40, 0.37, 0.32))
    g.cbox(-0.10, -0.06, 0.96, 0.12, 0.12, 0.09, (0.38, 0.10, 0.08))


def newsbox(g):
    g.surf = S_PAINT
    g.box(-0.24, -0.20, 0.38, 0.24, 0.20, 1.02, TINT)
    g.poly([(-0.24, -0.20, 1.02), (0.24, -0.20, 1.02), (0.24, 0.06, 1.18), (-0.24, 0.06, 1.18)], TINT)
    g.poly([(0.24, 0.20, 1.02), (-0.24, 0.20, 1.02), (-0.24, 0.06, 1.18), (0.24, 0.06, 1.18)], TINT)
    for s in (-1, 1):
        q = [(s * 0.24, -0.20, 1.02), (s * 0.24, 0.20, 1.02), (s * 0.24, 0.06, 1.18)]
        g.poly(q if s > 0 else q[::-1], TINT)
    g.surf = S_GLASS
    g.box(-0.18, -0.215, 0.62, 0.18, -0.20, 0.96, BLACK, skip="n")
    g.surf = S_PLASTER
    g.box(-0.15, -0.222, 0.66, 0.15, -0.215, 0.92, (0.60, 0.58, 0.52), skip="n")
    g.surf = S_METAL
    g.box(-0.05, -0.05, 0.04, 0.05, 0.05, 0.38, BLACK, skip="tb")
    g.box(-0.20, -0.18, 0, 0.20, 0.18, 0.04, BLACK, skip="b")


def bag(g):
    """Tied rubbish sack: a sphere with folds, pinched at the top."""
    g.surf = S_LEAF
    col = (0.030, 0.033, 0.042)
    n, m, r = 10, 6, 0.34
    rings = []
    for j in range(m + 1):
        t = math.pi * j / m
        k = math.sin(t) ** 0.8
        rings.append([(r * k * math.cos(2 * math.pi * i / n) * (1 + 0.10 * math.sin(i * 2.3 + 1 + j)),
                       r * k * math.sin(2 * math.pi * i / n) * (1 + 0.10 * math.cos(i * 1.7 + 1 + j)),
                       0.26 - r * 0.8 * math.cos(t)) for i in range(n)])
    loft(g, rings, col)
    g.cyl(0, 0, 0.50, 0.62, 0.05, 0.11, col, 7)


def crate(g):
    g.surf = S_PLASTER
    c = (0.34, 0.23, 0.14)
    h = 0.38
    g.box(-h, -h, 0, h, h, 2 * h, tuple(v * 0.55 for v in c))
    for a in (-h, h):
        for b in (-h, h):
            g.box(a - 0.05, b - 0.05, 0, a + 0.05, b + 0.05, 2 * h + 0.02, c)
    for z in (0.10, 0.38, 0.66):
        g.box(-h - 0.02, -h - 0.02, z - 0.09, h + 0.02, h + 0.02, z + 0.09, tuple(v * (0.9 + 0.2 * (z > 0.3)) for v in c))


def cone(g):
    g.surf = S_PAINT
    g.box(-0.21, -0.21, 0, 0.21, 0.21, 0.045, BLACK, skip="b")
    c, w = (0.80, 0.20, 0.03), (0.80, 0.80, 0.78)
    for z0, z1, r0, r1, col in ((0.045, 0.24, 0.155, 0.118, c), (0.24, 0.38, 0.118, 0.090, w), (0.38, 0.50, 0.090, 0.066, c), (0.50, 0.58, 0.066, 0.050, w), (0.58, 0.70, 0.050, 0.025, c)):
        g.cyl(0, 0, z0, z1, r0, r1, col, 12)


def barrel(g):
    c = (0.16, 0.20, 0.30)
    g.surf = S_RUST
    r = 0.29
    for z0, z1, a, b in ((0, 0.03, r, r + 0.012), (0.03, 0.29, r, r), (0.29, 0.31, r + 0.014, r + 0.014), (0.31, 0.57, r, r), (0.57, 0.59, r + 0.014, r + 0.014), (0.59, 0.86, r, r), (0.86, 0.89, r + 0.012, r + 0.012)):
        g.cyl(0, 0, z0, z1, a, b, c, 16, cap=z1 > 0.88, cap_col=(0.04, 0.03, 0.03))


def board(g):
    """Pavement sign of a bar or cafe."""
    g.surf = S_PLASTER
    for s in (-1, 1):
        q = [(-0.30, s * 0.24, 0.02), (0.30, s * 0.24, 0.02), (0.30, s * 0.03, 0.98), (-0.30, s * 0.03, 0.98)]
        g.poly(q if s < 0 else q[::-1], (0.05, 0.07, 0.07))
        g.poly(q[::-1] if s < 0 else q, WOOD)
        for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
            g.beam(q[a], q[b], 0.05, WOOD)
        for k, (w, cc) in enumerate(((0.20, AMBER), (0.14, (1.0, 0.92, 0.8)), (0.17, PINK), (0.10, (1.0, 0.92, 0.8)))):
            t = 0.80 - 0.18 * k
            y, z = s * (0.24 - 0.21 * t + 0.012), 0.02 + 0.96 * t
            f = [(-w, y, z - 0.03), (w, y, z - 0.03), (w, y - s * 0.012, z + 0.03), (-w, y - s * 0.012, z + 0.03)]
            g.poly(f if s < 0 else f[::-1], cc, GLOW, glow=(0.55, 0.0))


def vend(g):
    """Vending machine: lit shelves, a coin panel and a delivery flap."""
    g.surf = S_PAINT
    c = (0.30, 0.05, 0.14)
    g.box(-0.55, -0.38, 0.06, 0.55, 0.38, 1.92, c)
    g.box(-0.50, -0.34, 0, 0.50, 0.34, 0.06, BLACK, skip="tb")
    g.box(-0.55, -0.40, 1.70, 0.55, -0.38, 1.92, (1.0, 0.30, 0.55), GLOW, (2.6, 0.0), skip="n")
    g.surf = S_GLASS
    g.box(-0.48, -0.392, 0.62, 0.24, -0.38, 1.66, (0.05, 0.05, 0.07), skip="n")
    g.surf = S_PAINT
    cans = ((1.0, 0.28, 0.20), (1.0, 0.72, 0.25), (0.45, 0.95, 0.55), (0.62, 0.42, 1.0), (1.0, 0.45, 0.65), (0.95, 0.92, 0.85))
    for j in range(5):
        z = 0.68 + 0.195 * j
        g.box(-0.46, -0.402, z - 0.018, 0.22, -0.392, z - 0.006, (1.0, 0.95, 0.9), GLOW, (2.2, 0.0), skip="n")
        for i in range(6):
            x = -0.43 + 0.112 * i
            g.box(x, -0.408, z, x + 0.075, -0.392, z + 0.135, cans[(i * 2 + j * 3) % 6], GLOW, (0.95, 0.0), skip="n")
    g.box(0.31, -0.396, 1.20, 0.48, -0.38, 1.46, (1.0, 0.78, 0.35), GLOW, (1.6, 0.0), skip="n")
    g.surf = S_METAL
    g.box(0.31, -0.396, 0.92, 0.48, -0.38, 1.12, CHROME, skip="n")
    g.box(-0.42, -0.40, 0.22, 0.20, -0.38, 0.46, BLACK, skip="n")


def drone(g):
    """Courier drone with a parcel, about a metre across."""
    g.surf = S_METAL
    c = (0.20, 0.21, 0.26)
    n = 14
    g.box(-0.24, -0.15, -0.06, 0.24, 0.15, 0.08, c)
    g.box(-0.17, -0.10, 0.08, 0.17, 0.10, 0.13, BLACK)
    for a in (-1, 1):
        for b in (-1, 1):
            x, y = a * 0.42, b * 0.36
            g.beam((a * 0.18, b * 0.11, 0.03), (x, y, 0.07), 0.05, c)
            g.cyl(x, y, 0.03, 0.12, 0.05, 0.04, BLACK, 8)
            g.cyl(x, y, 0.125, 0.130, 0.22, 0.22, (0.10, 0.11, 0.14), n)
            rim = [(x + 0.24 * math.cos(2 * math.pi * i / n), y + 0.24 * math.sin(2 * math.pi * i / n), 0.10) for i in range(n + 1)]
            for p, q in zip(rim, rim[1:]):
                g.beam(p, q, 0.022, c)
            g.cbox(x, y, 0.0, 0.05, 0.05, 0.03, (1.0, 0.25, 0.2) if a < 0 else (1.0, 0.9, 0.7), GLOW, (5.0, 0.0))
    g.surf = S_PLASTER
    g.box(-0.18, -0.14, -0.34, 0.18, 0.14, -0.07, (0.40, 0.28, 0.16))
    g.box(-0.185, -0.03, -0.345, 0.185, 0.03, -0.065, (0.65, 0.55, 0.35))
    g.box(0.24, -0.10, -0.02, 0.255, 0.10, 0.04, VIOLET, GLOW, (4.0, 0.0), skip="w")


def ball(g):
    g.surf = S_LEAF
    n, m, r = 14, 8, 0.13
    rings = [[(r * math.sin(math.pi * j / m) * math.cos(2 * math.pi * i / n), r * math.sin(math.pi * j / m) * math.sin(2 * math.pi * i / n),
               r - r * math.cos(math.pi * j / m)) for i in range(n)] for j in range(m + 1)]
    loft(g, rings, (0.62, 0.20, 0.05))


def train(g):
    """One 14 m carriage of the elevated line, wheels on z = 0."""
    L, W, H = 6.85, 1.42, 3.55
    body = (0.34, 0.36, 0.40)
    g.surf = S_METAL
    prof = [(-W, 0.95), (W, 0.95), (W + 0.05, 1.6), (W + 0.02, 2.9), (W - 0.12, 3.25), (W - 0.55, H), (-W + 0.55, H), (-W + 0.12, 3.25), (-W - 0.02, 2.9), (-W - 0.05, 1.6)]
    loft(g, [[(-L + 2 * L * i / 6, y, z) for y, z in prof] for i in range(7)], body)
    g.poly([(-L, y, z) for y, z in prof[::-1]], body)
    g.poly([(L, y, z) for y, z in prof], body)
    for s in (-1, 1):
        g.surf = S_PAINT
        w = W + 0.062
        for z0, z1, cc in ((1.25, 1.42, (0.62, 0.30, 0.05)), (1.46, 1.52, (0.70, 0.66, 0.58))):
            q = [(-L, s * w, z0), (L, s * w, z0), (L, s * w, z1), (-L, s * w, z1)]
            g.poly(q if s < 0 else q[::-1], cc)
        for k in range(9):
            x = -L + 0.55 + k * 1.44
            door = k in (1, 4, 7)
            z0 = 1.12 if door else 1.85
            q = [(x, s * (w + 0.004), z0), (x + 1.16, s * (w + 0.004), z0), (x + 1.16, s * (w - 0.004), 2.78), (x, s * (w - 0.004), 2.78)]
            g.poly(q if s < 0 else q[::-1], (0.07, 0.07, 0.09))
            z0 += 0.75 if door else 0.12
            q = [(x + 0.08, s * (w + 0.012), z0), (x + 1.08, s * (w + 0.012), z0), (x + 1.08, s * (w + 0.004), 2.70), (x + 0.08, s * (w + 0.004), 2.70)]
            g.poly(q if s < 0 else q[::-1], (1.0, 0.86, 0.62), GLOW, glow=(1.25, 0.0))
            if door:
                g.box(x + 0.57, min(s * (w + 0.02), s * w), 1.12, x + 0.59, max(s * (w + 0.02), s * w), 2.78, BLACK, skip="tb")
        g.surf = S_RUST
        for x in (-4.6, -3.0, 3.0, 4.6):                # bogies
            q = [(x + 0.42 * math.cos(math.pi * i / 6), s * 0.98, 0.52 + 0.42 * math.sin(math.pi * i / 6)) for i in range(12)]
            g.poly(q if s < 0 else q[::-1], (0.16, 0.14, 0.13))
        g.box(-5.3, min(s * 0.8, s * 1.0), 0.40, -2.3, max(s * 0.8, s * 1.0), 0.66, BLACK)
        g.box(2.3, min(s * 0.8, s * 1.0), 0.40, 5.3, max(s * 0.8, s * 1.0), 0.66, BLACK)
    g.surf = S_METAL
    g.box(-6.2, -1.1, 0.66, 6.2, 1.1, 0.95, BLACK, skip="t")
    for x in (-4.0, 0.0, 4.0):
        g.box(x - 0.9, -0.6, H, x + 0.9, 0.6, H + 0.22, (0.26, 0.27, 0.30), skip="b")
    for e in (-1, 1):
        for y in (-0.85, 0.85):
            lo, hi = sorted((e * L, e * (L + 0.03)))
            g.box(lo, y - 0.16, 1.15, hi, y + 0.16, 1.32, (1.0, 0.95, 0.85) if e > 0 else (1.0, 0.08, 0.06), GLOW, (6.0, 0.0))
        q = [(e * (L + 0.012), -0.95, 1.9), (e * (L + 0.012), 0.95, 1.9), (e * (L + 0.012), 0.8, 2.95), (e * (L + 0.012), -0.8, 2.95)]
        g.surf = S_GLASS
        g.poly(q if e > 0 else q[::-1], BLACK)


def cartridge(g):
    """Skill cartridge of the arcade: chunky shell, label slot, gold contacts."""
    g.surf = S_PAINT
    c = (0.20, 0.21, 0.28)
    g.prism([(-1.15, -1.35), (1.15, -1.35), (1.15, 1.1), (0.9, 1.35), (-0.9, 1.35), (-1.15, 1.1)], -0.22, 0.22, c)
    for k in range(5):
        g.box(-0.95, -0.27, 0.93 + 0.07 * k, 0.95, 0.27, 0.95 + 0.07 * k, tuple(v * 0.6 for v in c))
    g.box(-0.98, -0.25, -0.98, 0.98, -0.22, 0.86, (0.06, 0.06, 0.09), skip="n")
    g.box(-0.75, -0.13, -1.55, 0.75, 0.13, -1.35, (0.10, 0.10, 0.14))
    for k in range(9):
        g.box(-0.66 + 0.15 * k, -0.15, -1.52, -0.56 + 0.15 * k, -0.13, -1.36, GOLD, GLOW, (0.9, 0.0), skip="n")


def shard(g):
    pts = [(math.cos(i * math.pi / 3) * 0.34, math.sin(i * math.pi / 3) * 0.34, 0) for i in range(6)]
    for i in range(6):
        a, b = pts[i], pts[(i + 1) % 6]
        k = 0.7 + 0.3 * (i % 2)
        g.poly([a, b, (0, 0, 0.75)], (k, k, k), GLOW, glow=(1.6, 0))
        g.poly([b, a, (0, 0, -0.75)], (k * 0.75,) * 3, GLOW, glow=(1.6, 0))


# name: (maker, faces meeting below this angle are shaded smooth)
def meter(g):
    """Parking meter: post, twin display head, coin plate."""
    c = (0.17, 0.18, 0.21)
    g.surf = S_METAL
    g.cyl(0, 0, 0, 0.05, 0.09, 0.09, c, 8)
    g.cyl(0, 0, 0.05, 1.08, 0.032, 0.032, c, 8, cap=False)
    g.surf = S_PAINT
    g.box(-0.105, -0.075, 1.08, 0.105, 0.075, 1.36, (0.07, 0.10, 0.16), skip="t")
    prof = [(0.105 * math.cos(math.pi * k / 6), 1.36 + 0.10 * math.sin(math.pi * k / 6)) for k in range(7)]
    g.prism(prof, -0.075, 0.075, (0.07, 0.10, 0.16))
    g.box(-0.07, -0.082, 1.27, 0.07, -0.075, 1.38, (0.45, 0.95, 0.60), GLOW, (0.7, 0.0), skip="n")
    g.box(-0.05, -0.084, 1.13, 0.05, -0.075, 1.23, CHROME, skip="n")


def ubox(g):
    """Signal and power cabinet: two doors, louvres, stickers."""
    c = (0.21, 0.24, 0.24)
    g.surf = S_PLASTER
    g.box(-0.52, -0.30, 0, 0.52, 0.30, 0.10, (0.30, 0.30, 0.31), skip="b")
    g.surf = S_PAINT
    g.box(-0.47, -0.25, 0.10, 0.47, 0.25, 1.32, c, skip="bt")
    g.box(-0.51, -0.29, 1.32, 0.51, 0.29, 1.39, (0.17, 0.19, 0.20))
    g.box(-0.006, -0.257, 0.16, 0.006, -0.25, 1.28, BLACK, skip="n")
    for a in (-0.24, 0.24):
        for k in range(5):
            g.box(a - 0.14, -0.262, 0.98 + 0.05 * k, a + 0.14, -0.25, 1.005 + 0.05 * k, (0.10, 0.11, 0.12), skip="n")
    g.surf = S_METAL
    g.box(0.04, -0.28, 0.66, 0.07, -0.25, 0.82, CHROME, skip="n")
    g.surf = S_PLASTER
    for a, z, w, h, cc in ((-0.30, 0.50, 0.09, 0.07, (0.60, 0.42, 0.06)), (0.27, 0.42, 0.12, 0.08, (0.55, 0.53, 0.48)), (0.16, 0.56, 0.06, 0.06, (0.45, 0.10, 0.20))):
        g.poly([(a - w, -0.254, z - h), (a + w, -0.254, z - h), (a + w, -0.254, z + h), (a - w, -0.254, z + h)], cc)


def mailbox(g):
    c = (0.035, 0.085, 0.24)
    g.surf = S_METAL
    for a in (-0.2, 0.2):
        for b in (-0.18, 0.18):
            g.box(a - 0.03, b - 0.03, 0, a + 0.03, b + 0.03, 0.16, BLACK, skip="bt")
    g.surf = S_PAINT
    g.box(-0.27, -0.25, 0.16, 0.27, 0.25, 0.98, c, skip="t")
    n = 8
    arc = [(0.25 * math.cos(math.pi * k / n), 0.98 + 0.27 * math.sin(math.pi * k / n)) for k in range(n + 1)]
    for a, b in zip(arc, arc[1:]):
        g.poly([(0.27, -a[0], a[1]), (0.27, -b[0], b[1]), (-0.27, -b[0], b[1]), (-0.27, -a[0], a[1])][::-1], c)
    g.poly([(0.27, y, z) for y, z in arc][::1], c)
    g.poly([(-0.27, y, z) for y, z in arc][::-1], c)
    g.surf = S_METAL
    g.box(-0.21, -0.275, 0.99, 0.21, -0.23, 1.02, CHROME, skip="n")
    g.surf = S_PLASTER
    g.poly([(-0.17, -0.254, 0.55), (0.17, -0.254, 0.55), (0.17, -0.254, 0.80), (-0.17, -0.254, 0.80)], (0.60, 0.60, 0.58))
    for z in (0.61, 0.67, 0.73):
        g.poly([(-0.13, -0.257, z), (0.13, -0.257, z), (0.13, -0.257, z + 0.02), (-0.13, -0.257, z + 0.02)], (0.05, 0.09, 0.26))


HOLO = (0.16, 0.82, 1.0)       # the hologram cyan, only on things that project


def terminal(g):
    """Street terminal: steel foot, black glass front, card reader, camera eye.

    The screen itself is drawn by scene/StreetTech.jsx, 0.54 x 1.16 m at 1.32 m.
    """
    shell = (0.055, 0.06, 0.07)
    g.surf = S_METAL
    g.box(-0.38, -0.18, 0, 0.38, 0.18, 0.04, CHROME, skip="b")
    g.prism([(-0.30, 0.04), (0.30, 0.04), (0.30, 1.98), (0.24, 2.04), (-0.24, 2.04), (-0.30, 1.98)], -0.09, 0.09, shell)
    for s in (-1, 1):
        g.box(s * 0.315 - 0.015, -0.10, 0.04, s * 0.315 + 0.015, 0.10, 1.99, CHROME, skip="b")
    g.box(-0.29, -0.098, 0.72, 0.29, -0.09, 1.92, BLACK, skip="n")
    g.box(-0.09, -0.125, 0.52, 0.09, -0.09, 0.64, CHROME, skip="n")
    g.surf = S_PAINT
    g.box(-0.07, -0.128, 0.575, 0.07, -0.125, 0.585, BLACK, skip="n")
    g.box(-0.27, -0.094, 0.30, 0.27, -0.09, 0.312, HOLO, GLOW, (1.3, 0.0), skip="n")
    g.cyl(0, 0, 2.04, 2.07, 0.075, 0.075, CHROME, 12)
    g.cyl(0, 0, 2.07, 2.11, 0.062, 0.045, BLACK, 12)
    g.cyl(0, 0, 2.11, 2.13, 0.045, 0.012, BLACK, 12)


def projector(g):
    """Low drum that throws a hologram over the pavement."""
    n = 24
    g.surf = S_METAL
    g.cyl(0, 0, 0.0, 0.07, 0.56, 0.55, (0.10, 0.105, 0.12), n)
    g.cyl(0, 0, 0.07, 0.13, 0.47, 0.44, CHROME, n)
    g.surf = S_PAINT
    ring = lambda r, z: [(r * math.cos(6.28319 * i / n), r * math.sin(6.28319 * i / n), z) for i in range(n)]
    a, b, c = ring(0.40, 0.133), ring(0.375, 0.133), ring(0.30, 0.11)
    for i in range(n):
        j = (i + 1) % n
        g.poly([a[i], a[j], b[j], b[i]], HOLO, GLOW, glow=(1.5, 0.0))
        g.poly([b[i], b[j], c[j], c[i]], BLACK)
    g.poly(c, BLACK)
    for k in range(3):
        t = 6.28319 * k / 3
        x, y = 0.16 * math.cos(t), 0.16 * math.sin(t)
        g.cyl(x, y, 0.11, 0.128, 0.055, 0.05, CHROME, 10)
        g.cyl(x, y, 0.128, 0.130, 0.036, 0.036, HOLO, 10, GLOW, (1.8, 0.0))


def barrier(g):
    """Road-works barricade: three striped rails and two flashing lamps."""
    g.surf = S_METAL
    for a in (-0.78, 0.78):
        g.beam((a, 0, 0.03), (a, 0, 1.30), 0.06, (0.30, 0.31, 0.33))
        g.beam((a, -0.42, 0.03), (a, 0.42, 0.03), 0.06, (0.30, 0.31, 0.33))
    g.surf = S_PAINT
    for z in (0.40, 0.76, 1.12):
        for k in range(6):
            a, b = -0.92 + 1.84 * k / 6, -0.92 + 1.84 * (k + 1) / 6
            c = (0.78, 0.22, 0.03) if k % 2 else (0.72, 0.71, 0.68)
            for d in (-0.045, 0.045):
                q = [(a, d, z - 0.1), (b, d, z - 0.1), (b, d, z + 0.1), (a, d, z + 0.1)]
                g.poly(q if d < 0 else q[::-1], c)
        g.poly([(-0.92, -0.045, z + 0.1), (0.92, -0.045, z + 0.1), (0.92, 0.045, z + 0.1), (-0.92, 0.045, z + 0.1)], (0.60, 0.40, 0.30))
    for a in (-0.78, 0.78):
        g.cyl(a, 0, 1.30, 1.34, 0.05, 0.05, BLACK, 8)
        g.cyl(a, 0, 1.34, 1.50, 0.075, 0.06, AMBER, 8, GLOW, (2.6, 2.0 + 0.5 * (a > 0)))


def cart(g):
    """Street vendor's cart with griddle, glass guard, menu lights, umbrella."""
    steel, red = (0.50, 0.51, 0.53), (0.46, 0.07, 0.05)
    g.surf = S_METAL
    g.box(-0.95, -0.42, 0.42, 0.95, 0.42, 1.0, steel, skip="t")
    g.box(-1.02, -0.50, 1.0, 1.02, 0.48, 1.05, CHROME)
    g.surf = S_PAINT
    for k in range(4):                 # picture panels along the front
        a = -0.90 + 0.46 * k
        g.poly([(a, -0.424, 0.50), (a + 0.42, -0.424, 0.50), (a + 0.42, -0.424, 0.94), (a, -0.424, 0.94)],
               ((1.0, 0.62, 0.20), (1.0, 0.86, 0.50), (1.0, 0.36, 0.22), (1.0, 0.72, 0.30))[k], GLOW, glow=(0.75, 0.0))
    for a in (-0.62, 0.62):
        wheel(g, a, -0.36, -1, 0.26)
        wheel(g, a, 0.36, 1, 0.26)
    g.surf = S_GLASS
    g.box(-0.90, -0.46, 1.05, 0.90, -0.44, 1.38, (0.10, 0.12, 0.14), skip="b")
    g.surf = S_METAL
    g.box(-0.80, -0.30, 1.05, -0.10, 0.30, 1.14, (0.10, 0.10, 0.11), skip="b")
    for k in range(6):                 # things on the griddle, buns and bottles
        g.cyl(-0.70 + 0.11 * k, -0.10 + 0.16 * (k % 2), 1.14, 1.18, 0.045, 0.045, (0.34, 0.13, 0.05), 7)
    g.surf = S_PLASTER
    g.box(0.05, -0.22, 1.05, 0.45, 0.22, 1.24, (0.52, 0.36, 0.16), skip="b")
    for k, c in enumerate(((0.60, 0.05, 0.04), (0.70, 0.48, 0.05), (0.60, 0.58, 0.52))):
        g.cyl(0.58 + 0.12 * k, 0.05, 1.05, 1.28, 0.04, 0.018, c, 7)
    g.surf = S_METAL
    g.beam((0, 0.40, 1.05), (0, 0.10, 2.36), 0.05, steel)
    m, R = 8, 1.28
    top = (0, 0, 2.72)
    ring = [(R * math.cos(2 * math.pi * k / m + 0.39), R * math.sin(2 * math.pi * k / m + 0.39), 2.28) for k in range(m)]
    g.surf = S_PLASTER
    for k in range(m):
        a, b = ring[k], ring[(k + 1) % m]
        c = red if k % 2 else (0.66, 0.60, 0.48)
        g.poly([a, b, top], c)
        g.poly([b, a, top], tuple(v * 0.6 for v in c))
        q = [(a[0], a[1], 2.12), (b[0], b[1], 2.12), b, a]
        g.poly(q, c)
        g.poly(q[::-1], tuple(v * 0.6 for v in c))
    for k in range(5):
        g.cyl(-0.8 + 0.4 * k, -0.52, 2.02, 2.09, 0.035, 0.035, WARM, 6, GLOW, (4.5, 0.0))
    g.surf = S_PAINT
    g.beam((-0.85, -0.52, 2.10), (0.85, -0.52, 2.10), 0.02, BLACK)


def rack(g):
    """Bicycle stand: one bent tube."""
    g.surf = S_METAL
    pts = [(0, -0.36, 0), (0, -0.36, 0.62), (0, -0.24, 0.80), (0, 0, 0.86), (0, 0.24, 0.80), (0, 0.36, 0.62), (0, 0.36, 0)]
    for a, b in zip(pts, pts[1:]):
        g.beam(a, b, 0.055, (0.36, 0.37, 0.40))
    for a in (-0.36, 0.36):
        g.cyl(0, a, 0, 0.02, 0.09, 0.09, (0.30, 0.31, 0.33), 8)


def bike(g):
    """Delivery e-bike, heading +X: frame in the colour of the instance."""
    n, r = 18, 0.335
    for x in (-0.54, 0.54):
        for rad, w, c, sf in ((r, 0.030, RUBBER, S_PLASTER), (r * 0.90, 0.016, CHROME, S_METAL)):
            g.surf = sf
            ri = rad * 0.90
            for i in range(n):
                a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n

                def at(t, q, y):
                    return (x + q * math.cos(t), y, r + q * math.sin(t))
                g.poly([at(a, rad, w), at(b, rad, w), at(b, rad, -w), at(a, rad, -w)][::-1], c)
                g.poly([at(a, rad, -w), at(b, rad, -w), at(b, ri, -w), at(a, ri, -w)], c)
                g.poly([at(a, rad, w), at(b, rad, w), at(b, ri, w), at(a, ri, w)][::-1], c)
        for k in range(5):
            t = math.pi * k / 5
            g.beam((x - r * 0.84 * math.cos(t), 0, r - r * 0.84 * math.sin(t)), (x + r * 0.84 * math.cos(t), 0, r + r * 0.84 * math.sin(t)), 0.008, CHROME)
        g.cyl(x, 0, r - 0.03, r + 0.03, 0.045, 0.045, BLACK, 6)
    g.surf = S_PAINT
    seat, crank, head, bars = (-0.20, 0, 0.80), (-0.06, 0, 0.30), (0.40, 0, 0.78), (0.36, 0, 1.02)
    for a, b, t in ((crank, seat, 0.045), (crank, head, 0.07), (seat, (0.38, 0, 0.86), 0.04), (crank, (-0.54, 0, r), 0.035), (seat, (-0.54, 0, r), 0.03)):
        g.beam(a, b, t, TINT)
    g.surf = S_METAL
    for y in (-0.05, 0.05):
        g.beam((0.40, y, 0.70), (0.54, y, r), 0.03, BLACK)
    g.beam((0.41, 0, 0.72), bars, 0.04, BLACK)
    g.beam((0.36, -0.31, 1.04), (0.36, 0.31, 1.04), 0.03, BLACK)
    g.beam(seat, (-0.23, 0, 0.94), 0.035, CHROME)
    g.cyl(-0.06, 0, 0.24, 0.36, 0.09, 0.09, BLACK, 10)
    g.beam((-0.06, -0.14, 0.18), (-0.06, 0.14, 0.42), 0.03, CHROME)
    g.surf = S_PLASTER
    g.box(-0.38, -0.08, 0.94, -0.10, 0.08, 1.0, BLACK)
    g.box(-0.12, -0.05, 0.42, 0.12, 0.05, 0.56, (0.10, 0.10, 0.12))       # battery
    g.box(0.52, -0.035, 0.80, 0.56, 0.035, 0.88, (1.0, 0.96, 0.86), GLOW, (4.0, 0.0))
    g.box(-0.76, -0.03, 0.70, -0.74, 0.03, 0.75, (1.0, 0.08, 0.05), GLOW, (3.0, 0.0))
    g.beam((-0.40, 0, 0.72), (-0.74, 0, 0.72), 0.03, BLACK)


MODELS = {
    **fleet(),
    "SM_Lamp": (lamp, 50), "SM_Signal": (signal, 40), "SM_Hydrant": (hydrant, 50), "SM_Bin": (litter_bin, 40), "SM_Newsbox": (newsbox, 0),
    "SM_Bag": (bag, 80), "SM_Crate": (crate, 0), "SM_Cone": (cone, 50), "SM_Barrel": (barrel, 40), "SM_Board": (board, 0),
    "SM_Vend": (vend, 0), "SM_Drone": (drone, 45), "SM_Ball": (ball, 80), "SM_Train": (train, 30),
    "SM_Cartridge": (cartridge, 0), "SM_Shard": (shard, 0),
    "SM_Meter": (meter, 40), "SM_Ubox": (ubox, 0), "SM_Mailbox": (mailbox, 35), "SM_Barrier": (barrier, 0),
    "SM_Terminal": (terminal, 35), "SM_Projector": (projector, 40),
    "SM_Cart": (cart, 0), "SM_Rack": (rack, 60), "SM_Bike": (bike, 45),
}


def build_props(body, glow, coll):
    out = []
    for name, (make, angle) in MODELS.items():
        g = Geo()
        make(g)
        ob = g.to_object(name, (body, glow), coll)
        if angle:                       # round what is meant to be round
            bpy.ops.object.select_all(action="DESELECT")
            ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.mesh.remove_doubles(threshold=0.0004)
            bpy.ops.object.mode_set(mode="OBJECT")
            bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle))
        out.append(ob)
    return out
