"""Building kit of the NightWatch city: facades, roofs, street furniture,
landmarks, the wall and what lies outside it.

Everything takes a `Geo` to append to and works in plain coordinates; use
`city_core.shifted` to move a finished piece somewhere else.
"""

import math
import random

from city_core import *  # noqa: F401,F403
from city_core import (AMBER, AZURE, BRICK, CITY, CONC, CORAL, DARK, FLOOR, FLYERS, GLOW, GOLD, KERB, LAMPS, LEAF,
                       METAL, MINT, PINK, PLUM, POIS, PROPS, ROOF, ROOFS, S_ASPHALT, S_BRICK, S_BRICK2, S_CONC, S_GRANITE,
                       S_IRON, S_LEAF, S_METAL, S_PAINT, S_PAVE, S_PLASTER, S_RUST, S_SHUTTER, S_SLAB, SCREENS, SIGNS, TECH,
                       SLATE, STEAM, STONE, TAN, VIOLET, WALL, WARM, WOOD, HERE_NOW, Geo, R, cell_uv, collide, g3, gp,
                       light, prop, shade, side, top, far_glow, far_wall)

# ------------------------------------------------------------------- styles
STYLES = {
    #          win w,  win h, reveal, bay,  lit,  sill, pier
    "brick":  (0.50, 0.58, 0.22, 3.1, 0.40, True, 0.0),
    "stone":  (0.46, 0.64, 0.30, 3.3, 0.36, True, 0.0),
    "ribbon": (0.90, 0.48, 0.18, 3.6, 0.34, False, 0.0),
    "deco":   (0.62, 0.74, 0.16, 3.0, 0.42, False, 0.34),
    "glass":  (0.92, 0.86, 0.08, 3.2, 0.38, False, 0.10),
    "loft":   (0.78, 0.68, 0.24, 4.4, 0.30, True, 0.0),
    "panel":  (0.74, 0.44, 0.14, 3.4, 0.42, False, 0.16),
    "slab":   (0.58, 0.60, 0.26, 3.2, 0.40, False, 0.0),
    # Midtown (city_landmarks.py)
    "curtain": (0.95, 0.76, 0.16, 2.7, 0.42, False, 0.24),   # corporate glass, steel mullions
    "bronze": (0.90, 0.82, 0.22, 3.1, 0.46, False, 0.34),    # bronze glass between dark fins
    "frame":  (0.84, 0.76, 0.62, 4.3, 0.50, False, 0.0),     # deep concrete grid
    "lab":    (0.88, 0.80, 0.30, 2.5, 0.48, False, 0.46),    # concrete fins
    "tall":   (0.46, 0.80, 0.42, 2.8, 0.40, False, 0.26),    # stone piers, bronze spandrels
    "crown":  (0.94, 0.90, 0.12, 2.4, 0.62, False, 0.16),    # glass top of the Legacy Tower
}
# how far apart the cross joints of a pier are (floors) and its half width
PIERS = {"deco": (1, 0.24), "lab": (2, 0.17), "tall": (2, 0.30), "bronze": (2, 0.13), "curtain": (2, 0.06), "crown": (3, 0.07)}
STYLE_SURF = {"brick": S_BRICK, "stone": S_GRANITE, "ribbon": S_CONC, "deco": S_PLASTER,
              "glass": S_METAL, "loft": S_BRICK2, "panel": S_METAL, "slab": S_CONC,
              "curtain": S_METAL, "bronze": S_METAL, "frame": S_CONC, "lab": S_CONC, "tall": S_GRANITE, "crown": S_METAL}

# What a neighbourhood is made of. ac/balcony/pipe/hang are chances.
SECTORS = {
    "midtown": dict(name="Midtown", looks=[("deco", SLATE), ("stone", STONE), ("glass", (0.15, 0.20, 0.27)), ("ribbon", CONC), ("deco", (0.36, 0.34, 0.40))],
                    neon=[AMBER, GOLD, PINK], ac=0.02, balcony=0.0, edge=0.10, hang=0.35, floors=(9, 17)),
    "neon": dict(name="Neon Row", looks=[("panel", (0.20, 0.21, 0.24)), ("glass", (0.13, 0.17, 0.24)), ("deco", PLUM), ("ribbon", SLATE)],
                 neon=[PINK, VIOLET, AMBER, AZURE], ac=0.04, balcony=0.0, edge=0.40, hang=0.7, floors=(9, 18)),
    "old": dict(name="Old Town", looks=[("brick", BRICK), ("brick", (0.36, 0.20, 0.22)), ("stone", TAN), ("loft", (0.44, 0.30, 0.24)), ("brick", (0.45, 0.30, 0.22))],
                neon=[AMBER, CORAL, GOLD], ac=0.10, balcony=0.35, edge=0.05, hang=0.4, floors=(5, 10)),
    "circuit": dict(name="Circuit", looks=[("glass", (0.12, 0.17, 0.24)), ("panel", (0.24, 0.245, 0.27)), ("slab", (0.36, 0.37, 0.40)), ("glass", (0.17, 0.19, 0.24))],
                    neon=[VIOLET, AZURE, PINK], ac=0.03, balcony=0.2, edge=0.30, hang=0.4, floors=(10, 19)),
    "depot": dict(name="The Depot", looks=[("loft", (0.42, 0.28, 0.22)), ("ribbon", (0.40, 0.38, 0.38)), ("loft", (0.36, 0.34, 0.34)), ("slab", (0.40, 0.38, 0.36))],
                  neon=[AMBER, CORAL, MINT], ac=0.07, balcony=0.0, edge=0.1, hang=0.25, floors=(4, 8)),
    "market": dict(name="Night Market", looks=[("brick", (0.40, 0.22, 0.20)), ("slab", (0.44, 0.38, 0.36)), ("stone", (0.48, 0.42, 0.40)), ("loft", BRICK)],
                   neon=[CORAL, PINK, GOLD, MINT], ac=0.14, balcony=0.45, edge=0.15, hang=0.9, floors=(5, 9)),
    "south": dict(name="Southgate", looks=[("slab", (0.42, 0.42, 0.48)), ("deco", SLATE), ("brick", (0.42, 0.26, 0.24)), ("stone", STONE), ("panel", (0.28, 0.26, 0.32))],
                  neon=[GOLD, PINK, VIOLET], ac=0.07, balcony=0.25, edge=0.10, hang=0.45, floors=(7, 13)),
}

SHOPS = [("NOODLES", CORAL), ("HOTEL", PINK), ("CAFE", AMBER), ("BYTE BAR", VIOLET), ("24H", MINT),
         ("RECORDS", PINK), ("DINER", CORAL), ("LAUNDRY", GOLD), ("BOOKS", AMBER), ("NULL", VIOLET),
         ("RAMEN", CORAL), ("KERNEL", GOLD), ("PIXEL", PINK), ("TEA", MINT), ("BAKERY", AMBER),
         ("REPAIRS", AZURE), ("PAWN", GOLD), ("ARC LAMPS", VIOLET), ("TAILOR", AMBER), ("OPTICS", AZURE)]
BLADES = [("HOTEL", PINK), ("CLOUD", VIOLET), ("BACKEND", AMBER), ("SECURITY", CORAL), ("AI/ML", PINK),
          ("CINEMA", GOLD), ("JAZZ", VIOLET), ("DEPLOY", MINT), ("RAMEN", CORAL), ("COMPILE", AMBER),
          ("\u96fb\u8133", PINK), ("\u591c\u5e02", CORAL), ("\u672a\u6765", VIOLET), ("\u30e9\u30fc\u30e1\u30f3", AMBER)]
HANGING = ["BAR", "24H", "TEA", "\u9152", "OPEN", "\u85ac", "SIM", "ATM", "\u9eba", "PHO", "GYM", "\u591c"]


def lit_cell(rs, style):
    r = rs.random()
    if style in ("ribbon", "glass", "panel", "curtain", "bronze", "frame", "lab", "crown") and r < (0.62 if style in ("ribbon", "glass", "panel") else 0.9):
        return cell_uv(rs.randrange(8), 2), 1.15
    if r < 0.86:
        return cell_uv(rs.randrange(8), rs.randrange(2)), 1.5
    return cell_uv(rs.randrange(8), 3), 1.3


def wbox(g, P, a0, a1, d0, d1, z0, z1, col, mat=CITY, glow=(0.0, 0.0), skip=""):
    """Box on a wall: a along it, d out of it. skip: any of f l r t b."""
    q = {"f": [P(a0, z0, d1), P(a1, z0, d1), P(a1, z1, d1), P(a0, z1, d1)],
         "t": [P(a0, z1, d1), P(a1, z1, d1), P(a1, z1, d0), P(a0, z1, d0)],
         "b": [P(a0, z0, d0), P(a1, z0, d0), P(a1, z0, d1), P(a0, z0, d1)],
         "r": [P(a1, z0, d1), P(a1, z0, d0), P(a1, z1, d0), P(a1, z1, d1)],
         "l": [P(a0, z0, d0), P(a0, z0, d1), P(a0, z1, d1), P(a0, z1, d0)]}
    for k, f in q.items():
        if k not in skip:
            g.poly(f, col, mat, glow=glow)


def framed(p0, u, n):
    def P(a, z, d=0.0):
        return (p0[0] + u[0] * a + n[0] * d, p0[1] + u[1] * a + n[1] * d, z)
    return P


def facade(g, p0, u, n, width, z0, floors, style, col, rs, detail=2, lit=None, fh=FLOOR, kit=None, surf=None):
    ww, wh, rev, bay, plit, sill, pier = STYLES[style]
    plit = plit if lit is None else lit
    surf = STYLE_SURF[style] if surf is None else surf
    bays = max(1, round(width / bay))
    bw = width / bays
    P = framed(p0, u, n)
    trim = shade(col, 1.25)
    dark = shade(col, 0.62)
    kit = kit or {}
    rich = detail > 1
    tint = kit.get("tint", (1, 1, 1))
    spandrel = kit.get("span")
    first, shown = len(g.cells), []
    balcony = set()
    if rich and rs.random() < kit.get("balcony", 0) and style in ("brick", "stone", "slab", "frame") and bays > 2:
        k = rs.randrange(2, 4)
        o = rs.randrange(k)
        balcony = {i for i in range(bays) if i % k == o}
    for f in range(floors):
        a, b = z0 + f * fh, z0 + (f + 1) * fh
        fl = plit * rs.choice((0.35, 0.8, 1.0, 1.3, 1.9))
        for i in range(bays):
            x0, x1 = i * bw, (i + 1) * bw
            w0, w1 = x0 + bw * (1 - ww) / 2, x1 - bw * (1 - ww) / 2
            v0 = a + fh * (1 - wh) * 0.55
            v1 = v0 + fh * wh
            tone = 0.95 + 0.10 * rs.random()
            c = tuple(k * tone for k in col)
            span = tuple(k * tone for k in spandrel) if spandrel else dark if style in ("deco", "panel") else c
            g.surf = surf
            g.cells.append((len(g.f), (w0 - x0) / bw, (v0 - a) / fh, (v1 - a) / fh))
            g.poly([P(x0, a), P(x1, a), P(w1, v0), P(w0, v0)], span)
            g.poly([P(w0, v1), P(w1, v1), P(x1, b), P(x0, b)], span)
            g.poly([P(x0, a), P(w0, v0), P(w0, v1), P(x0, b)], c)
            g.poly([P(w1, v0), P(x1, a), P(x1, b), P(w1, v1)], c)
            d = -rev if detail else 0.0
            if detail:
                g.poly([P(w0, v0), P(w1, v0), P(w1, v0, d), P(w0, v0, d)], trim)
                g.poly([P(w0, v1, d), P(w1, v1, d), P(w1, v1), P(w0, v1)], c)
                g.poly([P(w0, v0), P(w0, v0, d), P(w0, v1, d), P(w0, v1)], c)
                g.poly([P(w1, v0, d), P(w1, v0), P(w1, v1), P(w1, v1, d)], c)
            on = rs.random() < fl
            if on:
                uv, st = lit_cell(rs, style)
                st *= 0.7 + 0.6 * rs.random()
            else:
                uv, st = cell_uv(rs.randrange(8), 4 + rs.randrange(2)), 1.0
            g.poly([P(w0, v0, d), P(w1, v0, d), P(w1, v1, d), P(w0, v1, d)], tint, GLOW,
                   uv, (st, round(rs.random(), 3) if on else 0.0))
            shown.append((int(uv[0] * 8) + 8 * int(uv[1] * 8), st))
            if not rich:
                continue
            g.surf = S_CONC if sill else S_PAINT
            if i in balcony and f > 0:
                e0, e1 = x0 + 0.1, x1 - 0.1
                wbox(g, P, e0, e1, 0, 1.15, a + 0.02, a + 0.18, trim, skip="")
                g.surf = S_PAINT
                rail = (0.10, 0.10, 0.13)
                for zz in (0.42, 0.72, 1.05):
                    g.beam(P(e0, a + zz, 1.1), P(e1, a + zz, 1.1), 0.045, rail)
                for e in (e0, e1):
                    g.beam(P(e, a + 1.05, 0.0), P(e, a + 1.05, 1.1), 0.045, rail)
                    g.beam(P(e, a + 0.18, 1.1), P(e, a + 1.05, 1.1), 0.05, rail)
                if rs.random() < 0.3:      # washing on the line
                    for q in range(3):
                        m0 = e0 + 0.3 + q * 0.75
                        cc = rs.choice(((0.5, 0.48, 0.45), (0.34, 0.12, 0.14), (0.14, 0.18, 0.34), (0.42, 0.34, 0.16)))
                        f4 = [P(m0, a + 0.95, 1.2), P(m0 + 0.55, a + 0.95, 1.2), P(m0 + 0.55, a + 1.75, 1.2), P(m0, a + 1.75, 1.2)]
                        g.poly(f4, cc)
                        g.poly(f4[::-1], cc)
            elif sill:
                o, t = 0.16, 0.14
                wbox(g, P, w0 - 0.12, w1 + 0.12, 0, o, v0 - t, v0, trim, skip="lr")
                if style == "stone" and f % 3 == 1:
                    wbox(g, P, w0 - 0.16, w1 + 0.16, 0, 0.2, v1 + 0.06, v1 + 0.24, trim, skip="lr")
            if f > 0 and i not in balcony and rs.random() < kit.get("ac", 0):
                m = (w0 + w1) / 2
                g.surf = S_METAL
                wbox(g, P, m - 0.42, m + 0.42, d, 0.42, v0 + 0.02, v0 + 0.52, (0.44, 0.45, 0.47))
                g.surf = S_PAINT
                wbox(g, P, m - 0.36, m + 0.36, 0.42, 0.43, v0 + 0.10, v0 + 0.44, (0.10, 0.11, 0.13), skip="lrtb")
        g.surf = surf
        if rich and ((style in ("stone", "brick", "loft") and f % 4 == 3) or (style == "slab" and f % 2 == 1)):
            band(g, p0, u, n, width, b - 0.18, 0.32, 0.2, trim)
    if pier and detail:
        g.surf = surf
        ztop = z0 + floors * fh
        step, half = PIERS.get(style, (2, 0.09))
        fin = kit.get("fin", trim)
        for i in range(0, bays + 1, 1 if style != "panel" else 2):
            x = min(max(i * bw, 0.25), width - 0.25)
            hw = half
            for k in range(0, floors, step):
                a, b = z0 + k * fh, z0 + min(floors, k + step) * fh
                wbox(g, P, x - hw, x + hw, 0, pier, a, b, fin, skip="tb")
            wbox(g, P, x - hw, x + hw, 0, pier, ztop - 0.01, ztop, fin, skip="flrb")
    far_wall(g, p0, u, width, z0, z0 + floors * fh, bays, floors, first, (ww, wh), shown)
    g.surf = S_PAINT


def band(g, p0, u, n, width, z, h, d, col, over=0.0):
    """Horizontal ledge, broken every few metres so it takes baked light."""
    k = max(1, int(width / 4))
    a0, a1 = -over, width + over
    P = framed(p0, u, n)
    for i in range(k):
        a, b = a0 + (a1 - a0) * i / k, a0 + (a1 - a0) * (i + 1) / k
        g.poly([P(a, z, d), P(b, z, d), P(b, z + h, d), P(a, z + h, d)], col)
        g.poly([P(a, z + h, d), P(b, z + h, d), P(b, z + h, 0), P(a, z + h, 0)], col)
        g.poly([P(a, z, 0), P(b, z, 0), P(b, z, d), P(a, z, d)], shade(col, 0.7))


def plain(g, p0, u, width, z0, z1, col, step=4.0):
    """Windowless wall, gridded so the vertex bake has somewhere to land."""
    k, m = max(1, int(width / step)), max(1, int((z1 - z0) / step))
    far_wall(g, p0, u, width, z0, z1, k, m, len(g.f))
    for i in range(k):
        for j in range(m):
            a, b = width * i / k, width * (i + 1) / k
            c, d = z0 + (z1 - z0) * j / m, z0 + (z1 - z0) * (j + 1) / m
            g.poly([(p0[0] + u[0] * a, p0[1] + u[1] * a, c), (p0[0] + u[0] * b, p0[1] + u[1] * b, c),
                    (p0[0] + u[0] * b, p0[1] + u[1] * b, d), (p0[0] + u[0] * a, p0[1] + u[1] * a, d)], col)


def alley_wall(g, p0, u, n, width, z0, z1, col, rs, surf):
    """Service side of a tower: blind wall, risers, extract units, a duct."""
    P = framed(p0, u, n)
    g.surf = surf
    plain(g, p0, u, width, z0, z1, shade(col, 0.85))
    g.surf = S_RUST if rs.random() < 0.4 else S_METAL
    for _ in range(max(1, int(width / 6))):
        a = 0.8 + (width - 1.6) * rs.random()
        h = z0 + (z1 - z0) * rs.uniform(0.5, 1.0)
        k = max(1, int((h - z0) / 7))
        for i in range(k):
            g.beam(P(a, z0 + (h - z0) * i / k, 0.16), P(a, z0 + (h - z0) * (i + 1) / k, 0.16), 0.16, (0.26, 0.24, 0.25))
    g.surf = S_METAL
    for _ in range(int(width * (z1 - z0) / 90)):
        a, z = 1 + (width - 2.4) * rs.random(), z0 + 3 + max(0, z1 - z0 - 5) * rs.random()
        wbox(g, P, a, a + 1.0, 0.1, 0.62, z, z + 0.72, (0.42, 0.43, 0.46), skip="")
        g.surf = S_PAINT
        wbox(g, P, a + 0.12, a + 0.72, 0.62, 0.63, z + 0.08, z + 0.64, (0.07, 0.08, 0.10), skip="lrtb")
        g.surf = S_METAL
    if width > 9 and z1 - z0 > 12:
        a = 1.4 + (width - 3) * rs.random()
        wbox(g, P, a, a + 0.7, 0.05, 0.65, z0 + 3.2, z1 - 1, (0.36, 0.37, 0.40), skip="tb")
    g.surf = S_PAINT


# -------------------------------------------------------------------- signs
def sign_quad(c, u, w, h):
    return [(c[0] + u[0] * a * w / 2, c[1] + u[1] * a * w / 2, c[2] + b * h / 2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def sign_rec(c, u, n, w, h, col, strength):
    far_glow(sign_quad(c, u, w, h), col, 0.42 * strength)
    SIGNS.append({"c": gp(c), "n": g3((*n, 0)), "u": g3((*u, 0)), "w": round(w / 2, 2),
                  "h": round(h / 2, 2), "col": [round(v * strength, 3) for v in col]})
    light("AREA", (c[0] + n[0] * 0.5, c[1] + n[1] * 0.5, c[2]), 24 * w * h * strength ** 0.5 + 55,
          col, (n[0], n[1], -0.25), (w, h))


def lit_face(g, at, w, h, col, strength=0.62):
    """Face of a lightbox: brighter where the tubes run, dim along its rim.

    at(x, y) gives a point of the face, x and y counted from its lower left.
    """
    deep = tuple(c ** 1.6 for c in col)
    m = max(3, round(w / 0.9))
    ys = (0.0, 0.2, 0.8, 1.0)
    for i in range(m):
        for j in range(3):
            q = [at(w * (i + a) / m, h * ys[j + b]) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
            k = strength * (1.0 if j == 1 else 0.62) * (0.70 if i in (0, m - 1) else 1.0 if i % 2 else 0.90)
            g.poly(q, deep, GLOW, glow=(k, 0.0))


INKS = ((1.0, 0.96, 0.90), 1.5)


def hang_sign(g, P, a, z, s, col, rs, u, n):
    """Small lightbox on a bracket, readable from both ways along the street."""
    w = 0.62 + 0.42 * len(s) if ord(s[0]) < 0x2E80 else 1.05
    h = 0.85
    d0, d1 = 0.45, 0.45 + w
    g.surf = S_METAL
    g.beam(P(a, z + h / 2 + 0.12, 0), P(a, z + h / 2 + 0.12, d1), 0.07, DARK)
    t = 0.11
    lo, hi = z - h / 2, z + h / 2
    g.poly([P(a - t, hi, d1), P(a + t, hi, d1), P(a + t, hi, d0), P(a - t, hi, d0)], DARK)
    g.poly([P(a - t, lo, d0), P(a + t, lo, d0), P(a + t, lo, d1), P(a - t, lo, d1)], DARK)
    g.poly([P(a - t, lo, d1), P(a + t, lo, d1), P(a + t, hi, d1), P(a - t, hi, d1)], DARK)
    seed = rs.random() if rs.random() < 0.2 else 0.0
    for sg in (1, -1):
        e = a + sg * t
        q = [P(e, lo, d1), P(e, lo, d0), P(e, hi, d0), P(e, hi, d1)]
        dark = len(s) % 2
        if dark:                 # black face, coloured letters
            g.poly(q if sg > 0 else [q[1], q[0], q[3], q[2]], (0.03, 0.03, 0.035))
        else:
            lit_face(g, lambda x, y: P(e, lo + y, d1 - x if sg > 0 else d0 + x), d1 - d0, h, col)
        m = P(e + sg * 0.012, z, (d0 + d1) / 2)
        ud = (-n[0] * sg, -n[1] * sg, 0)
        g.text(s, 0.44 if ord(s[0]) < 0x2E80 else 0.62, m, ud, (0, 0, 1), *((col, 1.9) if dark else INKS), seed)
    light("POINT", P(a, z, d1 + 0.5), 26, col)
    g.surf = S_PAINT


def screen(g, c, u, n, w, h, k, power=1.0):
    """Advertising screen; the picture is drawn at runtime from content.js."""
    P = framed((c[0], c[1]), u, n)
    g.surf = S_METAL
    wbox(g, P, -w / 2 - 0.35, w / 2 + 0.35, 0, 0.4, c[2] - h / 2 - 0.35, c[2] + h / 2 + 0.35, DARK)
    g.surf = S_PAINT
    col = [(1.0, 0.36, 0.62), (0.62, 0.40, 1.0), (1.0, 0.66, 0.34), (0.40, 0.52, 1.0), (1.0, 0.40, 0.34), (0.70, 0.62, 1.0)][k % 6]
    f = (c[0] + n[0] * 0.43, c[1] + n[1] * 0.43, c[2])
    far_glow(sign_quad(f, u, w, h), col, 0.8)
    SCREENS.append({"c": gp(f), "u": g3((*u, 0)), "n": g3((*n, 0)), "w": round(w, 2), "h": round(h, 2), "k": k})
    SIGNS.append({"c": gp(f), "n": g3((*n, 0)), "u": g3((*u, 0)), "w": round(w / 2, 2), "h": round(h / 2, 2), "col": [round(v * 1.2, 3) for v in col]})
    light("AREA", (c[0] + n[0] * 1.0, c[1] + n[1] * 1.0, c[2]), 26 * w * h * power + 80, col, (n[0], n[1], -0.35), (w, h))


# --------------------------------------------------------------- storefront
def storefront(g, p0, u, n, width, z0, h, col, rs, shop=None, kit=None, surf=S_GRANITE):
    kit = kit or {}
    bays = max(1, round(width / 4.8))
    bw = width / bays
    door = rs.randrange(bays)
    P = framed(p0, u, n)
    dk = shade(col, 0.7)
    row = rs.randrange(4)
    first, shown = len(g.cells), []
    for i in range(bays):
        x0, x1 = i * bw, (i + 1) * bw
        w0, w1 = x0 + 0.45, x1 - 0.45
        v0, v1 = z0 + 0.5, z0 + h - 1.25
        g.surf = surf
        g.cells.append((len(g.f), (w0 - x0) / bw, (v0 - z0) / h, (v1 - z0) / h))
        g.poly([P(x0, z0), P(x1, z0), P(w1, v0), P(w0, v0)], dk)
        g.poly([P(w0, v1), P(w1, v1), P(x1, z0 + h), P(x0, z0 + h)], dk)
        g.poly([P(x0, z0), P(w0, v0), P(w0, v1), P(x0, z0 + h)], col)
        g.poly([P(w1, v0), P(x1, z0), P(x1, z0 + h), P(w1, v1)], col)
        d = -0.35
        g.poly([P(w0, v0), P(w1, v0), P(w1, v0, d), P(w0, v0, d)], dk)
        g.poly([P(w0, v1, d), P(w1, v1, d), P(w1, v1), P(w0, v1)], dk)
        g.poly([P(w0, v0), P(w0, v0, d), P(w0, v1, d), P(w0, v1)], dk)
        g.poly([P(w1, v0, d), P(w1, v0), P(w1, v1), P(w1, v1, d)], dk)
        wbox(g, P, x0 - 0.16 if i else x0, x0 + 0.24, 0, 0.12, z0, z0 + h - 0.45, shade(col, 1.1), skip="b")
        st = 0.0
        if i != door and rs.random() < 0.20:      # shut for the night
            g.surf = S_SHUTTER
            sc = rs.choice(((0.30, 0.33, 0.36), (0.34, 0.22, 0.20), (0.20, 0.27, 0.34)))
            m = 3
            for k in range(m):
                a, b = w0 + (w1 - w0) * k / m, w0 + (w1 - w0) * (k + 1) / m
                g.poly([P(a, v0, d), P(b, v0, d), P(b, v1, d), P(a, v1, d)], sc)
            wbox(g, P, w0, w1, d, d + 0.3, v1 - 0.32, v1, shade(sc, 0.8), skip="lrt")
            shown.append((58, 0.0))
        else:
            if i == door:
                uv, st = cell_uv(1, 7), 1.7
            else:
                uv, st = cell_uv(2 * ((row + (i % 2)) % 4), 6, 2, 1), 1.7
            g.poly([P(w0, v0, d), P(w1, v0, d), P(w1, v1, d), P(w0, v1, d)], (1, 1, 1), GLOW, uv, (st, 0.0))
            shown.append((int(uv[0] * 8) + 8 * int(uv[1] * 8), st))
        g.surf = S_PAINT
        if st > 1.1 and rs.random() < kit.get("awning", 0.6):        # striped awning
            ac = rs.choice(((0.45, 0.10, 0.13), (0.13, 0.17, 0.36), (0.40, 0.25, 0.10), (0.25, 0.12, 0.34), (0.08, 0.24, 0.20)))
            m = 6
            for k in range(m):
                a, b = w0 + (w1 - w0) * k / m, w0 + (w1 - w0) * (k + 1) / m
                cc = ac if k % 2 else (0.55, 0.53, 0.50)
                g.poly([P(a, v1 - 0.55, 1.5), P(b, v1 - 0.55, 1.5), P(b, v1 + 0.15, 0.03), P(a, v1 + 0.15, 0.03)], cc)
                g.poly([P(a, v1 - 0.80, 1.5), P(b, v1 - 0.80, 1.5), P(b, v1 - 0.55, 1.5), P(a, v1 - 0.55, 1.5)], cc)
                g.poly([P(a, v1 + 0.10, 0.03), P(b, v1 + 0.10, 0.03), P(b, v1 - 0.60, 1.48), P(a, v1 - 0.60, 1.48)], dk)
        if rs.random() < kit.get("hang", 0) * 0.6:
            hang_sign(g, P, x0 + 0.05 + 0.5 * rs.random(), z0 + h - 0.6, rs.choice(HANGING), rs.choice(kit.get("neon", [AMBER])), rs, u, n)
    far_wall(g, p0, u, width, z0, z0 + h, bays, 1, first, (1 - 0.9 / bw, 1 - 1.75 / h), shown)
    light("AREA", P(width / 2, z0 + h * 0.45, 0.9), 24 * width, WARM, (n[0], n[1], -0.7), (width * 0.8, 2.2))
    g.surf = S_CONC
    band(g, p0, u, n, width, z0 + h - 0.4, 0.4, 0.35, shade(col, 1.2))
    g.surf = S_PAINT
    if rs.random() < 0.55:
        for i in range(bays + 1):
            a, zz = min(max(i * bw, 0.35), width - 0.35), z0 + h - 0.95
            g.surf = S_IRON
            g.beam(P(a, zz, 0.12), P(a, zz + 0.22, 0.42), 0.04, (0.05, 0.05, 0.055))
            g.beam(P(a, zz + 0.22, 0.42), P(a, zz + 0.12, 0.62), 0.04, (0.05, 0.05, 0.055))
            g.surf = S_PAINT
            wbox(g, P, a - 0.13, a + 0.13, 0.50, 0.76, zz + 0.02, zz + 0.12, (0.06, 0.065, 0.07), skip="b")
            wbox(g, P, a - 0.10, a + 0.10, 0.53, 0.73, zz + 0.005, zz + 0.02, WARM, GLOW, (2.6, 0.0), skip="t")
    if shop:
        s, sc = shop
        if rs.random() < 0.45 and width > 7:      # printed lightbox instead of tube letters
            w = min(width - 1.5, len(s) * 1.15 + 2)
            m = width / 2
            zc = z0 + h + 0.62
            g.surf = S_METAL
            wbox(g, P, m - w / 2 - 0.08, m + w / 2 + 0.08, 0, 0.3, zc - 0.62, zc + 0.62, DARK)
            g.surf = S_PAINT
            lit_face(g, lambda x, y: P(m - w / 2 + x, zc - 0.54 + y, 0.31), w, 1.08, sc)
            g.text(s, min(0.8, w / (len(s) * 0.95)), P(m, zc, 0.34), (*u, 0), (0, 0, 1), *INKS, 0.0)
            sign_rec(P(m, zc, 0.36), u, n, w, 1.1, sc, 0.5)
        else:
            wall_sign(g, s, P(width / 2, z0 + h + 0.55, 0.0), u, n, min(1.15, width / (len(s) * 1.15)), sc,
                      3.2, seed=rs.random() if rs.random() < 0.3 else 0.0)


# ----------------------------------------------------------------- building
def building(g, blk, x0, y0, x1, y1, floors, style, col, rs, shops=True, setbacks=(), props=True,
             blade=None, ground=4.8, crown=True, detail=None, front="", kit=None, edge=None):
    """One tower: storefront base, shaft, optional setback tiers, roof."""
    kit = kit or {}
    bx0, by0, bx1, by1 = blk
    street = {"s": y0 - by0 < 5, "n": by1 - y1 < 5, "w": x0 - bx0 < 5, "e": bx1 - x1 < 5}
    street.update({k: True for k in front})
    z = KERB
    rect = (x0, y0, x1, y1)
    surf = STYLE_SURF[style]
    if style == "brick" and rs.random() < 0.4:
        surf = S_BRICK2
    base_surf = rs.choice((S_GRANITE, S_PLASTER, S_CONC))
    tiers = [(rect, floors)]
    for inset, fl in setbacks:
        a = tiers[-1][0]
        tiers.append(((a[0] + inset, a[1] + inset, a[2] - inset, a[3] - inset), fl))
    used = False
    for i, (q, fl) in enumerate(tiers):
        base = ground if i == 0 else 0.0
        h = base + fl * FLOOR
        for s in "senw":
            p0, p1, u, n, ln = side(*q, s)
            det = (2 if street[s] else 1) if detail is None else detail
            if i == 0:
                if street[s]:
                    shop = None
                    if shops and not used and rs.random() < 0.8:
                        shop = SHOPS.pop(0)
                        SHOPS.append(shop)
                        used = rs.random() < 0.6
                    storefront(g, p0, u, n, ln, z, ground, col, rs, shop, kit, base_surf)
                else:
                    g.surf = surf
                    plain(g, p0, u, ln, z, z + ground, shade(col, 0.75))
            if street[s] or i > 0 or ln > 14:
                facade(g, p0, u, n, ln, z + base, fl, style, col, rs, det, None if street[s] else 0.2, kit=kit, surf=surf)
            else:
                alley_wall(g, p0, u, n, ln, z + base, z + h, col, rs, surf)
            if crown:
                g.surf = S_CONC if style != "glass" else S_METAL
                band(g, p0, u, n, ln, z + h - 0.7, 0.7, 0.42, shade(col, 1.2), 0.42)
                band(g, p0, u, n, ln, z + h - 1.15, 0.3, 0.2, col, 0.2)
                if det > 1 and style in ("brick", "stone", "loft", "deco"):
                    Q, m = framed(p0, u, n), max(4, round(ln / 1.15))
                    for e in range(m + 1):
                        a = 0.12 + (ln - 0.24) * e / m
                        wbox(g, Q, a - 0.11, a + 0.11, 0, 0.36, z + h - 1.08, z + h - 0.70, shade(col, 1.12), skip="tr" if e else "t")
                if det > 1 and style in ("brick", "loft") and ln > 8:      # rainwater pipes with their hoppers
                    Q = framed(p0, u, n)
                    g.surf = S_IRON
                    for a in (0.55, ln - 0.55) if ln > 20 else (0.55,):
                        for j in range(0, fl, 2):
                            g.beam(Q(a, z + base + j * FLOOR, 0.13), Q(a, z + base + min(fl, j + 2) * FLOOR - (1.3 if j + 2 >= fl else 0), 0.13), 0.13, (0.11, 0.115, 0.12))
                        wbox(g, Q, a - 0.17, a + 0.17, 0, 0.30, z + h - 1.50, z + h - 1.15, (0.12, 0.125, 0.13), skip="")
                g.surf = S_PAINT
        collide(*q[:2], z if i else 0, *q[2:], z + h)
        if edge:                                 # light tubes down the corners
            for (ex, ey) in ((q[0], q[1]), (q[2], q[1]), (q[2], q[3]), (q[0], q[3])):
                if edge[1] != "all" and (ex + ey * 3 + i) % 2 < 1:
                    continue
                for px, py in ((0.17, 0), (0, 0.17)):
                    far_glow([(ex - px, ey - py, z + base), (ex + px, ey + py, z + base), (ex + px, ey + py, z + h), (ex - px, ey - py, z + h)], edge[0], 0.55)
                k = max(1, int((h - base) / 12))
                cx, cy = (q[0] + q[2]) / 2, (q[1] + q[3]) / 2
                ox, oy = ex + 0.12 * math.copysign(1, ex - cx), ey + 0.12 * math.copysign(1, ey - cy)
                for j in range(k):
                    a = z + base + (h - base) * j / k
                    g.beam((ox, oy, a + 0.15), (ox, oy, z + base + (h - base) * (j + 1) / k - 0.15), 0.08, edge[0], GLOW, (1.7, 0.0))
        z += h
        nxt = [tiers[i + 1][0]] if i + 1 < len(tiers) else []
        top(*q, z, ROOF, nxt)
        g.surf = S_CONC
        parapet(g, *q, z, col, solid=True)
        g.surf = S_PAINT
    q = tiers[-1][0]
    if style in ("brick", "loft") and floors > 4:
        for s in "senw":
            if street[s] and rs.random() < 0.6:
                p0, p1, u, n, ln = side(*rect, s)
                if ln > 9:
                    fire_escape(g, p0, u, n, ln, KERB + ground, min(floors, 9))
                break
    if blade:
        s, label = blade
        p0, p1, u, n, ln = side(*rect, s)
        t, bc = label
        k = 1.5
        blade_sign(g, t, (p0[0] + u[0] * 1.2, p0[1] + u[1] * 1.2), u, n,
                   min(KERB + ground + 2.5 + len(t) * k * 1.4, KERB + ground + floors * FLOOR - 1), k, bc, 3.4)
    if props:
        roof_props(g, *q, z, col, rs)
    ROOFS.append(((q[0] + q[2]) / 2 + Geo.base[0], (q[1] + q[3]) / 2 + Geo.base[1], z, q))
    return z, q


# --------------------------------------------------------------- street kit
def string_of_lanterns(g, a, b, n=7, sag=0.9, col=CORAL):
    prev = None
    for i in range(n + 1):
        t = i / n
        p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t - sag * 4 * t * (1 - t))
        if prev:
            g.beam(prev, p, 0.03, DARK)
        if 0 < i < n:
            g.at(p[0], p[1], p[2] - 0.42)
            for (r0, r1, z0, z1) in ((0.12, 0.24, -0.26, -0.1), (0.24, 0.24, -0.1, 0.1), (0.24, 0.12, 0.1, 0.26)):
                g.cyl(0, 0, z0, z1, r0, r1, col, 8, GLOW, (1.7, 0.0), cap=False)
            g.at()
        prev = p
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2 - sag - 0.6)
    light("POINT", m, 210, col)


def stall(g, x, y, rot, rs, col):
    """Market stall: counter, crates of stock, a striped canopy and a bulb."""
    g.at(x, y, KERB, rot)
    g.surf = S_IRON
    g.box(-1.4, -0.45, 0, 1.4, 0.35, 0.95, shade(col, 0.45), skip="b")
    g.surf = S_PAINT
    g.box(-1.5, -0.55, 0.95, 1.5, 0.45, 1.02, WOOD)
    for k in range(6):
        cc = rs.choice(((0.5, 0.2, 0.08), (0.44, 0.36, 0.08), (0.12, 0.30, 0.12), (0.46, 0.10, 0.10)))
        g.box(-1.35 + 0.46 * k, -0.4, 1.02, -0.97 + 0.46 * k, 0.25, 1.16 + 0.1 * rs.random(), cc, skip="b")
    for a in (-1.45, 1.45):
        g.beam((a, 0.55, 0), (a, 0.55, 2.5), 0.07, DARK)
        g.beam((a, -1.0, 0), (a, -1.0, 2.15), 0.07, DARK)
    for k in range(6):
        a = -1.6 + 3.2 * k / 6
        cc = col if k % 2 else (0.52, 0.50, 0.47)
        q = [(a, -1.25, 2.12), (a + 3.2 / 6, -1.25, 2.12), (a + 3.2 / 6, 0.7, 2.6), (a, 0.7, 2.6)]
        g.poly(q, cc)
        g.poly([(p[0], p[1], p[2] - 0.03) for p in q[::-1]], shade(cc, 0.6))
    g.box(-0.9, -0.12, 2.05, 0.9, 0.0, 2.10, WARM, GLOW, (3.2, 0.0), skip="t")
    p = g._p((0, -0.4, 1.9))
    g.at()
    light("POINT", p, 48, WARM)
    c, s = abs(math.cos(math.radians(rot))), abs(math.sin(math.radians(rot)))
    ex, ey = 1.5 * c + 0.5 * s, 1.5 * s + 0.5 * c
    collide(x - ex, y - ey, 0, x + ex, y + ey, KERB + 1.05, "p")


def dumpster(g, x, y, rot, rs):
    g.at(x, y, KERB, rot)
    c = rs.choice(((0.10, 0.22, 0.16), (0.14, 0.18, 0.30), (0.30, 0.16, 0.10)))
    g.surf = S_RUST
    g.prism([(-0.95, 0.12), (0.95, 0.12), (0.95, 1.05), (-0.95, 1.3)], -0.55, 0.55, c)
    g.surf = S_PAINT
    g.box(-1.0, -0.6, 1.2, 1.0, 0.6, 1.26, shade(c, 0.5), skip="b")
    g.at()
    v = rot % 180 == 0
    collide(x - (1 if v else 0.6), y - (0.6 if v else 1), 0, x + (1 if v else 0.6), y + (0.6 if v else 1), 1.45, "p")


def shelter(g, x, y, rot, rs):
    """Bus shelter open to the road, sheets pasted inside its back panel."""
    g.at(x, y, KERB, rot)
    g.surf = S_METAL
    for a in (-2.0, 2.0):
        g.beam((a, 0.6, 0), (a, 0.6, 2.5), 0.1, DARK)
        g.beam((a, -0.5, 0), (a, -0.5, 2.5), 0.08, DARK)
    g.box(-2.2, -0.75, 2.5, 2.2, 0.8, 2.62, DARK)
    g.box(-1.95, 0.57, 0.35, 1.95, 0.63, 2.2, METAL)
    g.surf = S_PLASTER
    g.box(-1.5, 0.12, 0.45, 1.5, 0.5, 0.52, WOOD)
    g.surf = S_METAL
    for a in (-1.2, 1.2):
        g.box(a - 0.04, 0.2, 0, a + 0.04, 0.45, 0.45, DARK, skip="tb")
    g.surf = S_PAINT
    g.box(-1.9, -0.05, 2.46, 1.9, 0.05, 2.5, (0.9, 0.92, 1.0), GLOW, (2.6, 0.0), skip="t")
    g.box(-2.2, -0.78, 2.5, 2.2, -0.75, 2.62, AZURE, GLOW, (1.6, 0.0), skip="n")
    # next-bus display across one end, read from both ways along the pavement
    g.surf = S_METAL
    g.box(1.56, -0.56, 2.02, 1.68, 0.50, 2.42, (0.05, 0.05, 0.055))
    face = [g._p((1.62 + s * 0.066, -0.03, 2.22)) for s in (1, -1)]
    g.surf = S_PAINT
    p = g._p((0, 0, 2.3))
    a = math.radians(rot)
    u, n = (math.cos(a), math.sin(a)), (math.sin(a), -math.cos(a))
    g.at()
    for q, s in zip(face, (1, -1)):
        TECH.append({"k": "bus", "c": gp(q), "n": g3((u[0] * s, u[1] * s, 0)), "w": 1.0, "h": 0.34, "at": len(TECH) // 2})
    light("POINT", p, 70, (0.86, 0.90, 1.0))
    v = rot % 180 == 0
    ex, ey = (2.2, 0.75) if v else (0.75, 2.2)
    collide(x - ex, y - ey, KERB + 2.45, x + ex, y + ey, KERB + 2.65, "p")
    b = (x - n[0] * 0.6, y - n[1] * 0.6)
    ex, ey = (2.05, 0.08) if v else (0.08, 2.05)
    collide(b[0] - ex, b[1] - ey, 0, b[0] + ex, b[1] + ey, 2.4, "p")
    for k in range(3):
        c = [b[i] + n[i] * 0.05 + u[i] * (k - 1) * 1.15 for i in (0, 1)]
        FLYERS.append([*gp((c[0], c[1], KERB + 1.45)), round(n[0], 3), round(-n[1], 3), 0.80, 1.08, "P", (rs.randrange(6) + k) % 6, round(rs.uniform(-0.03, 0.03), 3)])


def subway(g, x, y, rot):
    """Station stair: railing, glowing globe posts and a lit sign."""
    g.at(x, y, KERB, rot)
    g.surf = S_METAL
    c = (0.10, 0.20, 0.17)
    for a in (-1.1, 1.1):
        g.box(-3.0, a - 0.05, 0, 3.0, a + 0.05, 1.05, c, skip="b")
    g.box(-3.05, -1.1, 0, -2.95, 1.1, 1.05, c, skip="b")
    g.surf = S_CONC
    for k in range(6):
        g.box(2.6 - 0.9 * k - 0.45, -1.0, 0.0, 2.6 - 0.9 * k + 0.45, 1.0, 0.012, (0.05 * (6 - k) / 6 + 0.01,) * 3, skip="bsenw")
    g.surf = S_PAINT
    for a in (-1.1, 1.1):
        g.beam((3.0, a, 0), (3.0, a, 2.2), 0.1, c)
        g.cyl(3.0, a, 2.2, 2.6, 0.2, 0.2, MINT, 8, GLOW, (1.8, 0.0))
    p = g._p((3.0, 0, 2.4))
    rails = [[g._p(q) for q in r] for r in (((-3.05, -1.16, 0), (3.05, -1.04, 0)), ((-3.05, 1.04, 0), (3.05, 1.16, 0)), ((-3.05, -1.1, 0), (-2.95, 1.1, 0)))]
    a = math.radians(rot)
    n = (math.cos(a), math.sin(a))
    u = (-n[1], n[0])
    g.at()
    m = (x + n[0] * 3.0, y + n[1] * 3.0, KERB + 2.95)
    wall_sign(g, "METRO", (m[0] - n[0] * 0.3, m[1] - n[1] * 0.3, m[2]), u, n, 0.42, MINT, 2.6)
    light("POINT", p, 170, MINT)
    for q, r in rails:
        collide(min(q[0], r[0]), min(q[1], r[1]), 0, max(q[0], r[0]), max(q[1], r[1]), KERB + 1.25, "p")      # too high to step onto


def steam(x, y, z=KERB):
    STEAM.append(gp((x, y, z)))


# ----------------------------------------------------------- poster corners
def poster_corner(g, q, corner, idx, key, rs, main):
    """Construction hoarding round a building corner, pasted over with posters.

    q: the building; corner: two of n s e w; main: the side with the big sheet.
    """
    g.at()
    x0, y0, x1, y1 = q
    cx, cy = x1 if "e" in corner else x0, y1 if "n" in corner else y0
    slots = []
    ln, hh = 9.6, 3.1
    ply = [(0.13, 0.32, 0.24), (0.16, 0.22, 0.38), (0.13, 0.32, 0.24), (0.34, 0.24, 0.16)][idx % 4]
    for s in corner:
        p0, p1, u, n, full = side(*q, s)
        at_end = math.hypot(p1[0] - cx, p1[1] - cy) < 0.1
        o = (cx, cy)
        d = (-u[0], -u[1]) if at_end else u          # away from the corner

        def P(a, z, k=0.0):
            return (o[0] + d[0] * a + n[0] * k, o[1] + d[1] * a + n[1] * k, z)
        # boards
        g.surf = S_PAINT
        m = 8
        for i in range(m):
            a, b = -0.55 + (ln + 0.55) * i / m, -0.55 + (ln + 0.55) * (i + 1) / m
            f = [P(a, KERB, 0.55), P(b, KERB, 0.55), P(b, KERB + hh, 0.55), P(a, KERB + hh, 0.55)]
            t = [P(a, KERB + hh, 0.55), P(b, KERB + hh, 0.55), P(b, KERB + hh, 0), P(a, KERB + hh, 0)]
            cc = shade(ply, 0.85 + 0.3 * rs.random())
            g.poly(f if not at_end else f[::-1], cc)
            g.poly(t if not at_end else t[::-1], cc)
        for zz in (0.02, hh - 0.10):
            g.beam(P(-0.55, KERB + zz + 0.05, 0.58), P(ln, KERB + zz + 0.05, 0.58), 0.12, WOOD)
        e = [P(ln, KERB, 0.55), P(ln, KERB, 0), P(ln, KERB + hh, 0), P(ln, KERB + hh, 0.55)]
        g.poly(e if not at_end else e[::-1], ply)
        a0, a1 = P(-0.55, 0, 0), P(ln, 0, 0.58)
        collide(min(a0[0], a1[0]), min(a0[1], a1[1]), 0, max(a0[0], a1[0]), max(a0[1], a1[1]), KERB + hh, "p")
        # shed roof on poles above the pavement
        g.surf = S_IRON
        r = [P(-2.9, KERB + 4.0, 2.9), P(ln, KERB + 4.0, 2.9), P(ln, KERB + 4.0, 0), P(-2.9 if s == main else 0, KERB + 4.0, 0)]
        rim = 0.45
        k = 4
        for i in range(k):
            a, b = -2.9 + (ln + 2.9) * i / k, -2.9 + (ln + 2.9) * (i + 1) / k
            f = [P(a, KERB + 4.0, 2.9), P(b, KERB + 4.0, 2.9), P(b, KERB + 4.0 + rim, 2.9), P(a, KERB + 4.0 + rim, 2.9)]
            g.poly(f if not at_end else f[::-1], (0.30, 0.24, 0.10))
        if s == main:
            for z, flip in ((4.0, True), (4.0 + rim, False)):
                f = [P(-2.9, KERB + z, 2.9), P(ln, KERB + z, 2.9), P(ln, KERB + z, 0), P(-2.9, KERB + z, 0)]
                g.poly(f if at_end == flip else f[::-1], (0.24, 0.22, 0.20))
        else:
            for z, flip in ((4.0, True), (4.0 + rim, False)):
                f = [P(0, KERB + z, 2.9), P(ln, KERB + z, 2.9), P(ln, KERB + z, 0), P(0, KERB + z, 0)]
                g.poly(f if at_end == flip else f[::-1], (0.24, 0.22, 0.20))
        g.surf = S_RUST
        for a in (-2.7, 1.6, 5.6, ln - 0.2):
            if a < 0 and s != main:
                continue
            c = P(a, 0, 2.7)
            g.beam((c[0], c[1], 0.1), (c[0], c[1], KERB + 4.0), 0.09, (0.34, 0.32, 0.30))
            collide(c[0] - 0.08, c[1] - 0.08, 0, c[0] + 0.08, c[1] + 0.08, KERB + 4.0, "p")
        g.surf = S_PAINT
        for a in (1.6, 5.2, 8.6):                     # caged work lamps
            c = P(a, KERB + 3.82, 1.4)
            g.cbox(c[0], c[1], c[2], 0.22, 0.22, 0.16, WARM, GLOW, (4.6, 0.0))
            light("SPOT", (c[0], c[1], c[2] - 0.1), 420, WARM, (-n[0] * 0.75, -n[1] * 0.75, -1), angle=math.radians(125), blend=0.8)
        # sheets, big one first then two rows of repeats
        def slot(a, z, w, h, kind, k, tilt, lift=0.0):
            c = P(a, z, 0.63 + lift)
            slots.append([*gp(c), *[round(v, 3) for v in (n[0], -n[1])], w, h, kind, k, round(tilt, 3)])
        big = 2.6 if s == main else 3.0
        slot(big, KERB + 1.62, 1.85, 2.5, "P", idx, 0.0, 0.03)
        for i in range(7):
            a = 0.25 + i * 1.28
            if abs(a - big) < 1.45:
                continue
            for r2, z in ((0, 0.95), (1, 2.25)):
                if rs.random() < 0.92:
                    own = rs.random() < 0.55
                    slot(a + rs.uniform(-0.05, 0.05), KERB + z + rs.uniform(-0.06, 0.06), 0.98, 1.32, "P" if own else "F",
                         idx if own else rs.randrange(8), rs.uniform(-0.05, 0.05), 0.012 * rs.random())
    collide(min(cx, cx + (2.9 if "e" in corner else -2.9)), cy if "n" in corner else cy - 2.9, KERB + 4.0,
            max(cx, cx + (2.9 if "e" in corner else -2.9)), cy + 2.9 if "n" in corner else cy, KERB + 4.45, "p")
    for s in corner:                                  # shed roofs can be stood on
        p0, p1, u, n, full = side(*q, s)
        at_end = math.hypot(p1[0] - cx, p1[1] - cy) < 0.1
        d = (-u[0], -u[1]) if at_end else u
        a0 = (cx, cy)
        a1 = (cx + d[0] * ln + n[0] * 2.9, cy + d[1] * ln + n[1] * 2.9)
        collide(min(a0[0], a1[0]), min(a0[1], a1[1]), KERB + 4.0, max(a0[0], a1[0]), max(a0[1], a1[1]), KERB + 4.45, "p")
    p0, p1, u, n, full = side(*q, main)
    at_end = math.hypot(p1[0] - cx, p1[1] - cy) < 0.1
    d = (-u[0], -u[1]) if at_end else u

    def P(a, z, k=0.0):
        return (cx + d[0] * a + n[0] * k, cy + d[1] * a + n[1] * k, z)
    POIS[key] = {"pos": gp(P(2.6, KERB, 2.1)), "look": gp(P(2.6, KERB + 1.6, 0.6)), "cam": gp(P(2.6, KERB + 1.7, 3.6)),
                 "beacon": gp(P(2.6, KERB, 2.1)), "sheet": gp(P(2.6, KERB + 1.62, 0.66)), "n": g3((*n, 0)), "slots": slots}


def flyers(q, s, a, z, rs, out, count=3):
    """A few loose sheets on an ordinary wall; decoration and a pointer."""
    p0, p1, u, n, ln = side(*q, s)
    for i in range(count):
        c = (p0[0] + u[0] * (a + i * 0.72) + n[0] * 0.16, p0[1] + u[1] * (a + i * 0.72) + n[1] * 0.16, z + rs.uniform(-0.12, 0.12))
        k = rs.random() < 0.45
        out.append([*gp(c), *[round(v, 3) for v in (n[0], -n[1])], 0.62, 0.84, "P" if k else "F", rs.randrange(6 if k else 8), round(rs.uniform(-0.06, 0.06), 3)])


# --------------------------------------------------------- bridges and rail
def skybridge(g, xa, xb, y, z, col, neon):
    """Glazed footbridge between two towers across a side street."""
    h, w = 3.2, 3.6
    g.at()
    k = max(2, int((xb - xa) / 3.2))
    for s, yy, u, n in (("s", y - w / 2, (1, 0), (0, -1)), ("n", y + w / 2, (-1, 0), (0, 1))):
        p0 = (xa, yy) if s == "s" else (xb, yy)
        P = framed(p0, u, n)
        for i in range(k):
            a, b = (xb - xa) * i / k, (xb - xa) * (i + 1) / k
            g.surf = S_METAL
            g.poly([P(a, z), P(b, z), P(b, z + 0.7), P(a, z + 0.7)], col)
            g.poly([P(a, z + h - 0.6), P(b, z + h - 0.6), P(b, z + h), P(a, z + h)], col)
            g.poly([P(a + 0.1, z + 0.7, -0.06), P(b - 0.1, z + 0.7, -0.06), P(b - 0.1, z + h - 0.6, -0.06), P(a + 0.1, z + h - 0.6, -0.06)],
                   (1, 1, 1), GLOW, cell_uv(i % 8, 2), (1.2, 0.0))
            wbox(g, P, a - 0.08, a + 0.08, 0, 0.1, z, z + h, shade(col, 1.3), skip="tb")
        g.beam(P(0, z - 0.02, 0.1), P(xb - xa, z - 0.02, 0.1), 0.12, neon, GLOW, (3.0, 0.0))
    g.surf = S_METAL
    for i in range(k):
        a, b = xa + (xb - xa) * i / k, xa + (xb - xa) * (i + 1) / k
        g.poly([(a, y - w / 2, z + h), (b, y - w / 2, z + h), (b, y + w / 2, z + h), (a, y + w / 2, z + h)], shade(col, 0.9))
        g.poly([(a, y + w / 2, z), (b, y + w / 2, z), (b, y - w / 2, z), (a, y - w / 2, z)], shade(col, 0.6))
    g.surf = S_PAINT
    light("AREA", ((xa + xb) / 2, y, z - 0.3), 500, neon, (0, 0, -1), (xb - xa, 1.0))
    collide(xa, y - w / 2, z, xb, y + w / 2, z + h, "b")


RAIL_X, RAIL_Z = -121.0, 9.0


def rail_span(g, y0, y1):
    """One stretch of the elevated line, about 14 m long."""
    x = RAIL_X
    g.at()
    k = 3
    steel = (0.20, 0.24, 0.24)
    g.surf = S_RUST
    for i in range(k):
        a, b = y0 + (y1 - y0) * i / k, y0 + (y1 - y0) * (i + 1) / k
        for sx in (-3.2, 3.2):
            g.box(x + sx - 0.18, a, RAIL_Z - 0.9, x + sx + 0.18, b, RAIL_Z + 0.35, steel, skip="sn")
        g.box(x - 3.0, a, RAIL_Z - 0.25, x + 3.0, b, RAIL_Z, (0.17, 0.16, 0.16), skip="snew")
        g.box(x - 0.95, a, RAIL_Z, x - 0.83, b, RAIL_Z + 0.16, (0.45, 0.44, 0.44), skip="snb")
        g.box(x + 0.83, a, RAIL_Z, x + 0.95, b, RAIL_Z + 0.16, (0.45, 0.44, 0.44), skip="snb")
        m = (a + b) / 2
        g.box(x - 3.2, m - 0.15, RAIL_Z - 0.85, x + 3.2, m + 0.15, RAIL_Z - 0.3, steel, skip="ew")
        g.surf = S_PAINT
        for t in (0.25, 0.75):
            yy = a + (b - a) * t
            g.box(x - 1.35, yy - 0.13, RAIL_Z, x + 1.35, yy + 0.13, RAIL_Z + 0.06, (0.14, 0.11, 0.09), skip="b")
        g.surf = S_RUST
    for sx in (-3.2, 3.2):
        g.beam((x + sx, y0, RAIL_Z + 1.25), (x + sx, y1, RAIL_Z + 1.25), 0.07, steel)
        for t in (0.1, 0.5, 0.9):
            yy = y0 + (y1 - y0) * t
            g.beam((x + sx, yy, RAIL_Z + 0.35), (x + sx, yy, RAIL_Z + 1.25), 0.06, steel)
    g.surf = S_PAINT
    collide(x - 3.4, y0, RAIL_Z - 0.9, x + 3.4, y1, RAIL_Z, "b")


def rail_pier(g, y):
    x = RAIL_X
    g.at()
    g.surf = S_RUST
    steel = (0.19, 0.23, 0.23)
    for sx in (-1, 1):
        for i in range(3):
            a, b = 0.0 + 8.1 * i / 3, 8.1 * (i + 1) / 3
            g.beam((x + sx * 0.45, y, a), (x + sx * 0.45, y, b), 0.42, steel)
        g.beam((x + sx * 0.5, y, 6.2), (x + sx * 3.1, y, 8.2), 0.3, steel)
    g.box(x - 3.4, y - 0.3, 7.7, x + 3.4, y + 0.3, 8.12, steel)
    g.surf = S_CONC
    g.box(x - 1.0, y - 0.7, 0, x + 1.0, y + 0.7, 0.7, (0.42, 0.41, 0.40), skip="b")
    g.surf = S_PAINT
    for k in range(4):
        g.box(x - 1.02, y - 0.72 + 0.36 * k, 0.72, x + 1.02, y - 0.55 + 0.36 * k, 0.74, (0.7, 0.5, 0.08) if k % 2 else DARK, skip="b")
    collide(x - 1.0, y - 0.7, 0, x + 1.0, y + 0.7, 8.1, "p")


# ----------------------------------------------------- the wall and outside
def wall_piece(g, a, b, s, z1=11.0, rs=R, z0=0.0, words=None):
    """City wall from a to b along side s (n e s w), 2.4 m thick."""
    g.at()
    W, t = WALL, 2.4
    r = {"n": (a, W, b, W + t), "s": (a, -W - t, b, -W), "e": (W, a, W + t, b), "w": (-W - t, a, -W, b)}[s]
    c = (0.34, 0.35, 0.40)
    inner = {"n": "s", "s": "n", "e": "w", "w": "e"}[s]
    for f in "senw":
        p0, p1, u, n, ln = side(*r, f)
        P = framed(p0, u, n)
        g.surf = S_CONC
        plain(g, p0, u, ln, z0, z1, shade(c, 1.0 if f == inner else 0.7), 5.0)
        if f not in (inner, s) or z0 > 0:
            continue
        k = max(1, round(ln / 9.7))
        for i in range(k + 1):
            x = min(max(ln * i / k, 0.6), ln - 0.6)
            for (za, zb, d) in ((0, 4.0, 0.9), (4.0, z1 + 0.7, 0.5)):
                wbox(g, P, x - 0.55, x + 0.55, 0, d, za, zb, shade(c, 1.12), skip="b")
        g.surf = S_METAL
        for i in range(k):
            x0, x1 = ln * i / k + 1.0, ln * (i + 1) / k - 1.0
            wbox(g, P, x0, x1, 0, 0.14, z1 - 3.2, z1 - 1.4, (0.13, 0.13, 0.17))
            g.surf = S_PAINT
            cc = AMBER if f == inner else CORAL
            for j in range(5):                      # chevrons pointing back in
                m = x0 + (x1 - x0) * (j + 0.5) / 5
                g.beam(P(m - 0.4, z1 - 2.85, 0.18), P(m, z1 - 2.3, 0.18), 0.10, cc, GLOW, (2.4, 3.0 + 0.1 * j))
                g.beam(P(m, z1 - 2.3, 0.18), P(m - 0.4, z1 - 1.75, 0.18), 0.10, cc, GLOW, (2.4, 3.0 + 0.1 * j))
            g.surf = S_METAL
        light("AREA", P(ln / 2, z1 - 2.3, 0.8), 14 * ln, AMBER if f == inner else CORAL, (n[0], n[1], -0.8), (ln * 0.9, 1.2))
    if z0 == 0:
        top(*r, z1, (0.30, 0.31, 0.35))
        g.surf = S_METAL
        for p in ((r[0], r[1]), (r[0], r[3])) if s in "ns" else ((r[0], r[1]), (r[2], r[1])):
            q = (r[2], p[1]) if s in "ns" else (p[0], r[3])
            g.beam((*p, z1 + 1.0), (*q, z1 + 1.0), 0.07, (0.2, 0.2, 0.24))
    g.surf = S_PAINT
    if words:
        p0, p1, u, n, ln = side(*r, inner if words[1] == "in" else s)
        wall_sign(g, words[0], (p0[0] + u[0] * ln / 2, p0[1] + u[1] * ln / 2, 5.6), u, n, 1.6, words[2], 2.8)
    collide(*r[:2], z0, *r[2:], z1, "b")


def gate(g, s, half):
    """Opening in the wall: towers either side, a beam above, a warning."""
    g.at()
    W, t = WALL, 2.4
    for sg in (-1, 1):
        a = sg * (half + 1.6)
        r = {"n": (a - 1.6, W - 1.2, a + 1.6, W + t + 1.2), "s": (a - 1.6, -W - t - 1.2, a + 1.6, -W + 1.2),
             "e": (W - 1.2, a - 1.6, W + t + 1.2, a + 1.6), "w": (-W - t - 1.2, a - 1.6, -W + 1.2, a + 1.6)}[s]
        g.surf = S_CONC
        for f in "senw":
            p0, p1, u, n, ln = side(*r, f)
            plain(g, p0, u, ln, 0, 17, (0.38, 0.39, 0.45))
            g.surf = S_PAINT
            P = framed(p0, u, n)
            wbox(g, P, ln / 2 - 0.12, ln / 2 + 0.12, 0, 0.1, 1.5, 15.5, CORAL, GLOW, (2.6, 0.0))
            g.surf = S_CONC
        g.box(*r[:2], 17, *r[2:], 17.1, (0.3, 0.3, 0.34), skip="bsenw")
        g.surf = S_PAINT
        collide(*r[:2], 0, *r[2:], 17, "b")
        g.cbox((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, 17.6, 0.5, 0.5, 0.9, (1.0, 0.14, 0.10), GLOW, (4.5, 2.0))
        light("POINT", ((r[0] + r[2]) / 2 * (1 - 3 / W), (r[1] + r[3]) / 2 * (1 - 3 / W), 9), 900, CORAL)
    r = {"n": (-half, W, half, W + t), "s": (-half, -W - t, half, -W), "e": (W, -half, W + t, half), "w": (-W - t, -half, -W, half)}[s]
    g.surf = S_METAL
    for f in "senw":
        p0, p1, u, n, ln = side(*r, f)
        plain(g, p0, u, ln, 10.5, 14.5, (0.16, 0.16, 0.21), 4)
    g.box(*r[:2], 10.4, *r[2:], 10.5, (0.12, 0.12, 0.15), skip="tsenw")
    g.box(*r[:2], 14.5, *r[2:], 14.6, (0.2, 0.2, 0.24), skip="bsenw")
    g.surf = S_PAINT
    collide(*r[:2], 10.4, *r[2:], 14.6, "b")
    inner = {"n": "s", "s": "n", "e": "w", "w": "e"}[s]
    for f, text, col in ((inner, "CITY LIMIT", CORAL), (s, "NIGHTWATCH", AMBER)):
        p0, p1, u, n, ln = side(*r, f)
        wall_sign(g, text, (p0[0] + u[0] * ln / 2, p0[1] + u[1] * ln / 2, 12.5), u, n, 1.9 if half > 10 else 1.3, col, 3.2)


def container(g, x, y, z, rot, col, open_=False):
    g.at(x, y, z, rot)
    g.surf = S_IRON
    m = 3
    for i in range(m):
        a, b = -3.05 + 6.1 * i / m, -3.05 + 6.1 * (i + 1) / m
        g.poly([(a, -1.22, 0), (b, -1.22, 0), (b, -1.22, 2.6), (a, -1.22, 2.6)], col)
        g.poly([(b, 1.22, 0), (a, 1.22, 0), (a, 1.22, 2.6), (b, 1.22, 2.6)], col)
        g.poly([(a, -1.22, 2.6), (b, -1.22, 2.6), (b, 1.22, 2.6), (a, 1.22, 2.6)], shade(col, 0.9))
    g.poly([(-3.05, 1.22, 0), (-3.05, -1.22, 0), (-3.05, -1.22, 2.6), (-3.05, 1.22, 2.6)], shade(col, 0.8))
    g.surf = S_PAINT
    if open_:                                        # someone lives here
        g.poly([(2.8, -1.2, 0.05), (2.8, 1.2, 0.05), (2.8, 1.2, 2.5), (2.8, -1.2, 2.5)], (1, 1, 1), GLOW, cell_uv(4, 0), (1.5, 0.0))
        p = g._p((4.2, 0, 1.6))
        g.at()
        light("POINT", p, 160, WARM)
        g.at(x, y, z, rot)
    else:
        g.surf = S_RUST
        g.poly([(3.05, -1.22, 0), (3.05, 1.22, 0), (3.05, 1.22, 2.6), (3.05, -1.22, 2.6)], shade(col, 0.8))
        for a in (-0.7, -0.25, 0.25, 0.7):
            g.beam((3.1, a, 0.1), (3.1, a, 2.5), 0.05, (0.5, 0.5, 0.5))
    g.surf = S_PAINT
    g.at()
    v = rot % 180 == 0
    ex, ey = (3.05, 1.22) if v else (1.22, 3.05)
    collide(x - ex, y - ey, z, x + ex, y + ey, z + 2.6, "p")


def mast(g, x, y):
    """Radio mast in the outskirts: climbable by line, blinking."""
    g.at()
    g.surf = S_RUST
    h = 34
    c = (0.42, 0.14, 0.12)
    for (a, b) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        g.beam((x + a * 1.5, y + b * 1.5, 0), (x + a * 0.35, y + b * 0.35, h), 0.16, c)
    for k in range(9):
        z0, z1 = h * k / 9, h * (k + 1) / 9
        r0, r1 = 1.5 - 1.15 * k / 9, 1.5 - 1.15 * (k + 1) / 9
        cc = c if k % 2 else (0.5, 0.48, 0.46)
        for (a, b, e, d) in ((-1, -1, 1, -1), (1, -1, 1, 1), (1, 1, -1, 1), (-1, 1, -1, -1)):
            g.beam((x + a * r0, y + b * r0, z0), (x + e * r1, y + d * r1, z1), 0.07, cc)
            g.beam((x + a * r1, y + b * r1, z1), (x + e * r1, y + d * r1, z1), 0.07, cc)
    g.surf = S_PAINT
    for z in (h * 0.5, h):
        g.cbox(x, y, z + 0.3, 0.4, 0.4, 0.4, (1.0, 0.12, 0.10), GLOW, (5.0, 2.0))
    collide(x - 1.0, y - 1.0, 0, x + 1.0, y + 1.0, h * 0.62, "b")
    collide(x - 0.45, y - 0.45, h * 0.62, x + 0.45, y + 0.45, h, "b")


def fire_barrel(g, x, y):
    prop("barrel", x, y, 0, z=0.0, fire=1)
    light("POINT", (x, y, 1.4), 260, (1.0, 0.42, 0.12))


def sagging_cable(g, a, b, sag=1.4, n=6, th=0.045):
    prev = None
    for i in range(n + 1):
        t = i / n
        p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t - sag * 4 * t * (1 - t))
        if prev:
            g.beam(prev, p, th, (0.05, 0.05, 0.06))
        prev = p


# ------------------------------------------------- roofs, trees, landmarks
def wall_sign(g, s, c, u, n, size, col, strength=3.0, box=True, frame=METAL, seed=0.0):
    """Lettering on a wall: dark backing box, emissive face text."""
    w, h = Geo.glyph_mesh(s)[2] - Geo.glyph_mesh(s)[1], 0.72
    k = size / 0.72
    w = w * k
    o = 0.35 if box else 0.12
    g.surf = S_PAINT
    if box:
        pw, ph = w / 2 + size * 0.45, size * 0.5 + size * 0.38
        base = [(c[0] + u[0] * a, c[1] + u[1] * a) for a in (-pw, pw)]
        for (d0, z0, z1, cc) in ((0.28, c[2] - ph, c[2] + ph, DARK),):
            f = [(*base[0], z0), (*base[1], z0), (*base[1], z1), (*base[0], z1)]
            out = [(p[0] + n[0] * d0, p[1] + n[1] * d0, p[2]) for p in f]
            g.poly(out, cc)
            for i in range(4):
                j = (i + 1) % 4
                g.poly([f[i], f[j], out[j], out[i]], frame)
        # thin tube border
        for (a, b) in (((-pw, -ph), (pw, -ph)), ((pw, -ph), (pw, ph)), ((pw, ph), (-pw, ph)), ((-pw, ph), (-pw, -ph))):
            q = [(c[0] + u[0] * e[0] * 0.95 + n[0] * 0.33, c[1] + u[1] * e[0] * 0.95 + n[1] * 0.33, c[2] + e[1] * 0.9) for e in (a, b)]
            g.beam(q[0], q[1], 0.07, col, GLOW, (strength * 0.7, seed))
    g.text(s, size, (c[0] + n[0] * o, c[1] + n[1] * o, c[2]), (*u, 0), (0, 0, 1), col, strength, seed)
    sign_rec((c[0] + n[0] * o, c[1] + n[1] * o, c[2]), u, n, w, size, col, strength * 0.55)


def blade_sign(g, s, p, u, n, z_top, size, col, strength=3.0, seed=0.0):
    """Vertical sign sticking out from a wall, letters stacked on both faces."""
    h = len(s) * size * 1.32 + size * 0.5
    d0, d1 = 0.35, 0.35 + size * 1.45
    c = [(p[0] + n[0] * d, p[1] + n[1] * d) for d in (d0, d1)]
    t = 0.16
    a = [(c[0][0] - u[0] * t, c[0][1] - u[1] * t), (c[1][0] - u[0] * t, c[1][1] - u[1] * t),
         (c[1][0] + u[0] * t, c[1][1] + u[1] * t), (c[0][0] + u[0] * t, c[0][1] + u[1] * t)]
    z0 = z_top - h
    lo = [(*q, z0) for q in a]
    hi = [(*q, z_top) for q in a]
    # `a` runs clockwise or counter-clockwise depending on the wall; fix it
    area = sum(a[i][0] * a[(i + 1) % 4][1] - a[(i + 1) % 4][0] * a[i][1] for i in range(4))
    if area < 0:
        lo.reverse()
        hi.reverse()
    for i in range(4):
        j = (i + 1) % 4
        g.poly([lo[i], lo[j], hi[j], hi[i]], DARK)
    g.poly(hi, DARK)
    g.poly(lo[::-1], DARK)
    mx, my = (c[0][0] + c[1][0]) / 2, (c[0][1] + c[1][1]) / 2
    for sg in (1, -1):
        fn = (u[0] * sg, u[1] * sg)
        fu = (-fn[1], fn[0])
        for i, ch in enumerate(s):
            z = z_top - size * 0.9 - i * size * 1.32
            g.text(ch, size, (mx + fn[0] * (t + 0.05), my + fn[1] * (t + 0.05), z), (*fu, 0), (0, 0, 1), col, strength, seed)
        sign_rec((mx + fn[0] * 0.3, my + fn[1] * 0.3, z_top - h / 2), fu, fn, size, h, col, strength * 0.5)
    for e in c:
        g.beam((e[0], e[1], z0), (e[0], e[1], z_top), 0.09, col, GLOW, (strength * 0.7, seed))
    for z in (z0 + 0.4, z_top - 0.4):
        g.beam((p[0], p[1], z), (c[0][0], c[0][1], z), 0.12, METAL)


def parapet(g, x0, y0, x1, y1, z, col, h=0.95, t=0.4, solid=True):
    cap = tuple(min(1, c * 1.25) for c in col)
    for (a, b, c, d) in ((x0, y0, x1, y0 + t), (x0, y1 - t, x1, y1), (x0, y0 + t, x0 + t, y1 - t), (x1 - t, y0 + t, x1, y1 - t)):
        n = max(1, int(max(c - a, d - b) / 4))
        for i in range(n):
            if c - a > d - b:
                g.box(a + (c - a) * i / n, b, z, a + (c - a) * (i + 1) / n, d, z + h, cap, skip="b" + ("" if i == 0 else "w") + ("" if i == n - 1 else "e"))
            else:
                g.box(a, b + (d - b) * i / n, z, c, b + (d - b) * (i + 1) / n, z + h, cap, skip="b" + ("" if i == 0 else "s") + ("" if i == n - 1 else "n"))
        if solid:
            collide(a, b, z, c, d, z + h)


def water_tower(g, x, y, z, s=1.0):
    g.surf = S_RUST
    g.at()
    r = 1.7 * s
    for a in (45, 135, 225, 315):
        c, d = math.cos(math.radians(a)) * r * 0.8, math.sin(math.radians(a)) * r * 0.8
        g.beam((x + c * 1.15, y + d * 1.15, z), (x + c, y + d, z + 3.2 * s), 0.2, METAL)
        e, f = math.cos(math.radians(a + 90)) * r * 0.8, math.sin(math.radians(a + 90)) * r * 0.8
        g.beam((x + c * 1.12, y + d * 1.12, z + 0.5), (x + e, y + f, z + 2.8 * s), 0.09, METAL)
    g.cyl(x, y, z + 3.1 * s, z + 3.3 * s, r * 1.12, r * 1.12, METAL, 14)
    g.cyl(x, y, z + 3.3 * s, z + 4.8 * s, r, r * 0.98, WOOD, 14, cap=False)
    g.cyl(x, y, z + 4.8 * s, z + 6.4 * s, r * 0.98, r * 0.94, WOOD, 14, cap=False)
    for k in (3.9, 5.2, 6.2):
        g.cyl(x, y, z + k * s, z + (k + 0.1) * s, r * 1.03, r * 1.03, METAL, 14, cap=False)
    g.cyl(x, y, z + 6.4 * s, z + 8.0 * s, r * 1.14, 0.0, (0.20, 0.17, 0.19), 14)
    collide(x - r * 0.9, y - r * 0.9, z + 3.1 * s, x + r * 0.9, y + r * 0.9, z + 6.8 * s, "b")
    g.surf = S_PAINT


def ac_unit(g, x, y, z, rot, s=1.0):
    g.surf = S_METAL
    g.at(x, y, z, rot)
    c = (0.42, 0.44, 0.49)
    g.box(-1.1 * s, -0.8 * s, 0.25, 1.1 * s, 0.8 * s, 1.5 * s, c, skip="b")
    for a in (-0.95, 0.75):
        g.box(a * s, -0.7 * s, 0, (a + 0.2) * s, 0.7 * s, 0.25, DARK, skip="bt")
    g.cyl(-0.45 * s, 0, 1.5 * s, 1.62 * s, 0.5 * s, 0.5 * s, METAL, 10, cap_col=DARK)
    for k in range(4):
        z0 = 0.45 + 0.24 * k
        g.box(0.2 * s, -0.83 * s, z0, 1.0 * s, -0.8 * s, z0 + 0.09, DARK, skip="bnt")
    g.at()
    g.surf = S_PAINT


def bulkhead(g, x, y, z, rot, col, rs):
    g.at(x, y, z, rot)
    g.surf = S_PLASTER
    g.prism([(-1.4, 0), (1.4, 0), (1.4, 2.2), (-1.4, 2.9)], -1.5, 1.5, tuple(c * 0.9 for c in col))
    g.surf = S_PAINT
    g.poly([(1.43, -0.5, 0.05), (1.43, 0.5, 0.05), (1.43, 0.5, 1.95), (1.43, -0.5, 1.95)], (1, 1, 1), GLOW, cell_uv(1, 7), (1.3, 0.0))
    g.box(1.4, -0.12, 2.0, 1.6, 0.12, 2.14, WARM, GLOW, (3.0, 0.0))
    p = g._p((2.3, 0, 1.8))
    g.at()
    light("POINT", p, 60, WARM)
    collide(x - 1.5, y - 1.5, z, x + 1.5, y + 1.5, z + 2.5, "p")


def antenna(g, x, y, z, h):
    g.at()
    g.beam((x, y, z), (x, y, z + h), 0.13, METAL)
    for k in (0.55, 0.7, 0.85):
        w = 0.9 * (1.2 - k)
        g.beam((x - w, y, z + h * k), (x + w, y, z + h * k), 0.06, METAL)
    g.cbox(x, y, z + h, 0.22, 0.22, 0.22, (1.0, 0.12, 0.10), GLOW, (4.0, 2.0))


def billboard(g, x, y, z, rot, w, h, cell, col):
    """Roof billboard on legs; faces local -Y."""
    g.at(x, y, z, rot)
    for a in (-w * 0.38, 0, w * 0.38):
        g.beam((a, 0.3, 0), (a, 0.3, 2.2 + h), 0.2, METAL)
        g.beam((a, 2.2, 0), (a, 0.35, 2.0 + h * 0.7), 0.14, METAL)
    g.box(-w / 2, 0, 2.2, w / 2, 0.25, 2.2 + h, DARK)
    # the art cell is square, so tile it across the panel
    n = max(1, round(w / h))
    for i in range(n):
        a, b = -w / 2 + 0.2 + (w - 0.4) * i / n, -w / 2 + 0.2 + (w - 0.4) * (i + 1) / n
        g.poly([(a, -0.04, 2.4), (b, -0.04, 2.4), (b, -0.04, 2.0 + h), (a, -0.04, 2.0 + h)], (1, 1, 1), GLOW,
               cell_uv(4 + (cell + i) % 4, 7), (1.5, 0.0))
    for a in (-w * 0.35, 0, w * 0.35):
        g.beam((a, 0, 2.1), (a, -1.1, 1.9), 0.07, METAL)
        g.box(a - 0.25, -1.3, 1.86, a + 0.25, -1.05, 1.98, WARM, GLOW, (2.5, 0.0))
    c, u, nn = g._p((0, -0.1, 2.2 + h / 2)), None, None
    rad = math.radians(rot)
    u, nn = (math.cos(rad), math.sin(rad)), (math.sin(rad), -math.cos(rad))
    g.at()
    sign_rec(c, u, nn, w, h, col, 0.9)
    ext = abs(math.cos(rad)) * w / 2 + 0.3, abs(math.sin(rad)) * w / 2 + 0.3
    collide(x - ext[0], y - ext[1], z + 2.2, x + ext[0], y + ext[1], z + 2.2 + h, "b")


def roof_props(g, x0, y0, x1, y1, z, col, rs, tower=True):
    w, d = x1 - x0, y1 - y0
    spots = [(x0 + w * a, y0 + d * b) for a in (0.24, 0.76) for b in (0.24, 0.76)]
    rs.shuffle(spots)
    if min(w, d) < 7:
        return
    x, y = spots.pop()
    bulkhead(g, x, y, z, rs.choice((0, 90, 180, 270)), col, rs)
    if tower and min(w, d) > 10 and rs.random() < 0.6:
        x, y = spots.pop()
        water_tower(g, x, y, z, 0.85 + 0.3 * rs.random())
    for x, y in spots:
        if rs.random() < 0.75:
            ac_unit(g, x, y, z, rs.choice((0, 90, 180)), 0.8 + 0.4 * rs.random())
            collide(x - 1, y - 1, z, x + 1, y + 1, z + 1.4, "p")
        if rs.random() < 0.4:
            antenna(g, x + 1.6, y + 1.2, z, 3 + 4 * rs.random())
    for _ in range(3):
        px, py = x0 + 1 + (w - 2) * rs.random(), y0 + 1 + (d - 2) * rs.random()
        g.cyl(px, py, z, z + 0.7 + 0.6 * rs.random(), 0.16, 0.16, METAL, 6)
    if min(w, d) > 9:
        roof_use(g, x0, y0, x1, y1, z, random.Random(round(x0 * 31 + y0 * 7 + z)))


def roof_use(g, x0, y0, x1, y1, z, rs):
    """What the middle of a roof is for, so no two neighbours look alike."""
    import city_landmarks as kit         # that module builds on this one
    ym, xm = (y0 + y1) / 2, (x0 + x1) / 2
    a, b = x0 + 2.2, x1 - 2.2
    use = rs.choice(("plant", "comms", "garden", "solar", "works", "garden"))
    if use == "plant":
        kit.hvac(g, xm, ym, z, 0)
        kit.pipes(g, (a, ym + 1.5), (b, ym + 1.5), z, 2)
        kit.vent(g, a + 0.4, ym - 0.6, z, 1.5)
        if b - a > 9:
            kit.vent(g, b - 0.4, ym - 0.6, z, 1.9, 0.36)
    elif use == "comms":
        for k, r in enumerate((0.95, 0.6, 0.75)[: 2 + (b - a > 8)]):
            kit.dish(g, a + 0.8 + (b - a - 1.6) * k / 2, ym + 0.5 * (k % 2), z, rs.choice((200, 225, 250)), r, rs.uniform(25, 45), 0.8)
        antenna(g, xm + 0.9, ym - 0.9, z, 6 + 3 * rs.random())
    elif use == "garden":
        for k in range(2):
            kit.planter(g, a, ym - 1.5 + 2.3 * k, a + (b - a) * 0.6, ym - 0.7 + 2.3 * k, z, rs, 0.5, rs.choice(((0.34, 0.22, 0.13), kit.RAW)), 4)
        kit.cafe_set(g, b - 1.0, ym, z, rs)
        kit.rail(g, [(x0 + 0.5, y0 + 0.5), (x1 - 0.5, y0 + 0.5)], z + 0.02)
    elif use == "solar":
        kit.solar(g, a, ym - 1.7, b, ym + 1.7, z, 2)
        kit.rail(g, [(x1 - 0.5, y0 + 0.5), (x1 - 0.5, y1 - 0.5)], z + 0.02)
    else:
        kit.shed(g, xm, ym, z, 2.6, 2.2, 2.3, rs.choice(((0.30, 0.31, 0.33), (0.20, 0.26, 0.24), (0.34, 0.22, 0.17))), rs.choice("se"))
        kit.vent(g, a + 0.4, ym, z, 1.4, 0.36)
        prop("crate", xm + 2.2, ym + 0.2, 20, z)


def fire_escape(g, p0, u, n, width, z0, floors):
    """Zig-zag stair on a street wall."""
    c = (0.14, 0.13, 0.17)
    a0 = width * 0.5 - 2.2
    a1 = a0 + 4.4

    def P(a, d, z):
        return (p0[0] + u[0] * a + n[0] * d, p0[1] + u[1] * a + n[1] * d, z)
    for f in range(1, floors):
        z = z0 + f * FLOOR + 0.35
        for d0, d1 in ((0.05, 1.25),):
            q = [P(a0, d1, z), P(a1, d1, z), P(a1, d0, z), P(a0, d0, z)]
            g.poly(q, c)
            g.poly([(p[0], p[1], p[2] - 0.08) for p in reversed(q)], c)
            g.poly([P(a0, d1, z - 0.08), P(a1, d1, z - 0.08), q[1], q[0]], c)
        for h in (0.5, 1.0):
            g.beam(P(a0, 1.22, z + h), P(a1, 1.22, z + h), 0.05, c)
        for a in (a0, (a0 + a1) / 2, a1):
            g.beam(P(a, 1.22, z), P(a, 1.22, z + 1.0), 0.05, c)
        for a in (a0, a1):
            g.beam(P(a, 0.05, z + 1.0), P(a, 1.22, z + 1.0), 0.05, c)
        if f < floors - 1:
            s, e = (a0 + 0.5, a1 - 0.5) if f % 2 else (a1 - 0.5, a0 + 0.5)
            for d in (0.45, 0.85):
                g.beam(P(s, d, z), P(e, d, z + FLOOR), 0.08, c)
            for k in range(1, 9):
                t = k / 9
                g.beam(P(s + (e - s) * t, 0.45, z + FLOOR * t), P(s + (e - s) * t, 0.85, z + FLOOR * t), 0.05, c)


def ico(g, x, y, z, r, col, rs):
    t = (1 + 5 ** 0.5) / 2
    vs = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    k = r / math.sqrt(1 + t * t)
    vs = [(x + a * k * (0.85 + 0.3 * rs.random()), y + b * k * (0.85 + 0.3 * rs.random()), z + c * k * (0.8 + 0.2 * rs.random())) for a, b, c in vs]
    for f in ((0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
              (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)):
        g.poly([vs[i] for i in f], tuple(c * (0.85 + 0.3 * rs.random()) for c in col))


def limb(g, a, b, r0, r1, col, n=6):
    """Round tapering branch from a to b."""
    d = [b[i] - a[i] for i in range(3)]
    k = math.sqrt(sum(c * c for c in d)) or 1.0
    d = [c / k for c in d]
    s = (-d[1], d[0], 0.0) if abs(d[2]) < 0.999 else (1.0, 0.0, 0.0)
    k = math.sqrt(sum(c * c for c in s))
    s = [c / k for c in s]
    t = (d[1] * s[2] - d[2] * s[1], d[2] * s[0] - d[0] * s[2], d[0] * s[1] - d[1] * s[0])
    ring = [(math.cos(i * 6.28319 / n), math.sin(i * 6.28319 / n)) for i in range(n)]
    lo, hi = ([tuple(p[i] + (s[i] * c + t[i] * e) * r for i in range(3)) for c, e in ring] for p, r in ((a, r0), (b, r1)))
    for i in range(n):
        j = (i + 1) % n
        g.poly([lo[i], lo[j], hi[j], hi[i]], col)


def tree(g, x, y, rs, lights=False):
    """Street tree in winter: forking bare limbs, some wound with lights."""
    g.at()
    z = KERB
    g.surf = S_GRANITE
    g.box(x - 0.7, y - 0.7, z, x + 0.7, y + 0.7, z + 0.16, (0.3, 0.3, 0.34), skip="b")
    g.surf = S_LEAF
    bark = (0.105, 0.082, 0.070)
    tips = []

    def grow(a, d, ln, r, depth):
        """One limb: two bent segments, then two or three smaller limbs."""
        for _ in range(2):
            d = [d[0] + rs.uniform(-0.16, 0.16), d[1] + rs.uniform(-0.16, 0.16), d[2] + rs.uniform(-0.02, 0.10)]
            k = ln / 2 / math.sqrt(sum(c * c for c in d))
            b = (a[0] + d[0] * k, a[1] + d[1] * k, a[2] + d[2] * k)
            if depth > 1:
                limb(g, a, b, r * 0.66, r * 0.55, bark, 4 + depth)
            else:
                g.beam(a, b, r, bark)
            if depth < 3:
                tips.append((a, b))
            a, r = b, r * 0.80
        if depth == 0:
            return
        turn = rs.uniform(0, 6.28)
        n = 3 if depth == 3 or rs.random() < 0.35 else 2
        for i in range(n):
            t = turn + i * 6.283 / n + rs.uniform(-0.4, 0.4)
            s = rs.uniform(0.55, 0.85)
            grow(a, [d[0] * 0.55 + s * math.cos(t), d[1] * 0.55 + s * math.sin(t), d[2] * 0.75 + rs.uniform(0.05, 0.35)], ln * rs.uniform(0.60, 0.78), r * 0.82, depth - 1)
    grow((x, y, z + 0.1), [rs.uniform(-0.05, 0.05), rs.uniform(-0.05, 0.05), 1.0], 2.5, 0.20, 3)
    g.surf = S_PAINT
    if lights:
        for a, b in tips:
            for k in range(2):
                u = (k + rs.random()) / 2
                p = [a[i] + (b[i] - a[i]) * u + rs.uniform(-0.05, 0.05) for i in range(3)]
                g.cbox(*p, 0.045, 0.045, 0.045, WARM, GLOW, (6.0, 0.0))
        light("POINT", (x, y, z + 3.4), 120, WARM)
    collide(x - 0.3, y - 0.3, 0, x + 0.3, y + 0.3, 3, "p")


def bench(g, x, y, rot):
    g.at(x, y, KERB, rot)
    for k in range(3):
        g.box(-0.9, -0.3 + 0.2 * k, 0.45, 0.9, -0.14 + 0.2 * k, 0.51, WOOD)
    for k in range(2):
        g.box(-0.9, 0.32, 0.65 + 0.2 * k, 0.9, 0.38, 0.79 + 0.2 * k, WOOD)
    for a in (-0.7, 0.7):
        g.box(a - 0.05, -0.3, 0, a + 0.05, 0.36, 0.45, METAL, skip="b")
        g.box(a - 0.05, 0.30, 0.45, a + 0.05, 0.36, 1.0, METAL, skip="b")
    g.at()


def string_lights(g, a, b, n=14, sag=1.6):
    prev = None
    for i in range(n + 1):
        t = i / n
        p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t - sag * 4 * t * (1 - t))
        if prev:
            g.beam(prev, p, 0.035, DARK)
        if 0 < i < n:
            g.cbox(p[0], p[1], p[2] - 0.09, 0.075, 0.075, 0.11, WARM, GLOW, (3.6, 0.0))
        prev = p
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2 - sag - 0.4)
    light("POINT", m, 260, WARM)


def arcade(g, blk, kit=None):
    """Tech stack: an arcade front with a rack of six giant cartridges."""
    rs = random.Random(9)
    q = (86, -46, 109, -12)
    building(g, blk, *q, 4, "ribbon", PLUM, rs, shops=False, ground=5.5, front="w", kit={**(kit or {}), "ac": 0}, edge=(PINK, "all"))
    p0, p1, u, n, ln = side(*q, "w")   # faces an open forecourt
    wall_sign(g, "ARCADE", (86, -29, 14.2), u, n, 3.0, PINK, 3.8, seed=0.0)
    for k in range(18):          # chase bulbs under the sign
        yy = -13 - k * 1.88
        g.cbox(85.5, yy, 11.0, 0.22, 0.22, 0.22, GOLD, GLOW, (4.0, 3.0 + (k % 3) / 10))
    slots = []
    for i in range(6):
        yy = -14.5 - i * 5.8
        g.at()
        g.cyl(79.5, yy, KERB, KERB + 0.5, 1.5, 1.35, (0.16, 0.15, 0.22), 12)
        g.cyl(79.5, yy, KERB + 0.5, KERB + 0.56, 1.1, 1.1, (VIOLET if i % 2 else PINK), 12, GLOW, (1.8, 0.0))
        light("POINT", (79.5, yy, 1.4), 140, VIOLET if i % 2 else PINK)
        collide(78.4, yy - 1.1, 0, 80.6, yy + 1.1, KERB + 0.5, "p")
        slots.append(gp((79.5, yy, KERB + 2.5)))
    POIS["arcade"] = {"pos": gp((75.6, -29, KERB)), "look": gp((80, -29, 3.2)), "cam": gp((63, -29, 5.4)),
                      "beacon": gp((75.2, -29, KERB)), "slots": slots}


def phone_booth(g):
    """Contact: a lit phone booth on the corner by the avenue."""
    x, y = 21, -73
    c = (0.42, 0.07, 0.10)
    g.at(x, y, KERB)
    g.box(-0.95, -0.95, 0, 0.95, 0.95, 0.18, c)
    for a in (-0.85, 0.85):
        for b in (-0.85, 0.85):
            g.box(a - 0.09, b - 0.09, 0.18, a + 0.09, b + 0.09, 3.0, c, skip="bt")
    g.box(-1.0, -1.0, 3.0, 1.0, 1.0, 3.5, c)
    g.box(-0.8, -0.8, 3.5, 0.8, 0.8, 3.66, c)
    for z in (0.95, 1.7, 2.45):
        g.box(-0.82, 0.80, z, 0.82, 0.86, z + 0.05, c)
        g.box(-0.82, -0.86, z, 0.82, -0.80, z + 0.05, c)
        g.box(0.80, -0.82, z, 0.86, 0.82, z + 0.05, c)
    g.box(-0.6, -0.6, 2.9, 0.6, 0.6, 2.98, WARM, GLOW, (3.5, 0.0), skip="t")
    g.box(0.45, -0.38, 1.0, 0.8, 0.38, 2.2, (0.12, 0.13, 0.18))
    g.at()
    for s, u, n in (("s", (1, 0), (0, -1)), ("w", (0, -1), (-1, 0)), ("n", (-1, 0), (0, 1)), ("e", (0, 1), (1, 0))):
        g.text("PHONE", 0.3, (x + n[0] * 1.02, y + n[1] * 1.02, KERB + 3.25), (*u, 0), (0, 0, 1), WARM, 3.0)
    light("POINT", (x, y, KERB + 2.6), 420, WARM)
    collide(x - 0.4, y - 0.9, 0, x + 0.95, y + 0.9, 3.8, "p")
    POIS["phone"] = {"pos": gp((x - 2.6, y, KERB)), "look": gp((x + 0.4, y, KERB + 1.6)), "cam": gp((x - 5.6, y + 1.6, KERB + 2.1)),
                     "beacon": gp((x - 2.6, y, KERB)), "screen": gp((x + 0.42, y, KERB + 1.62))}


def newsstand(g):
    """Field log: hackathons, printed as front pages on a kiosk."""
    x, y = -77, -14.5
    g.at(x, y, KERB)
    c = (0.12, 0.20, 0.22)
    g.box(-3.2, 0.6, 0, 3.2, 1.8, 3.0, c, skip="b")
    g.box(-3.2, -0.6, 0, 3.2, 0.6, 1.0, c, skip="b")
    for a in (-3.2, 3.0):
        g.box(a, -0.6, 1.0, a + 0.2, 0.6, 3.0, c, skip="bt")
    g.prism([(-3.7, 3.0), (3.7, 3.0), (3.5, 3.35), (-3.5, 3.35)], -1.7, 2.0, (0.45, 0.12, 0.14))
    for k in range(9):
        a = -3.6 + 0.8 * k
        g.poly([(a, -1.72, 2.75), (a + 0.8, -1.72, 2.75), (a + 0.8, -1.72, 3.05), (a, -1.72, 3.05)], (0.5, 0.12, 0.14) if k % 2 else (0.6, 0.57, 0.52))
    g.box(-2.8, -0.5, 2.86, 2.8, 0.3, 2.94, WARM, GLOW, (3.0, 0.0), skip="t")
    for k in range(7):
        g.box(-2.9 + 0.84 * k, -0.45, 1.0, -2.2 + 0.84 * k, 0.4, 1.0 + 0.08 + 0.12 * (k % 3), (0.62, 0.60, 0.55), skip="b")
    g.at()
    wall_sign(g, "FIELD LOG", (x, y - 1.4, KERB + 4.0), (1, 0), (0, -1), 0.75, GOLD, 3.2)
    light("AREA", (x, y - 0.6, KERB + 2.8), 300, WARM, (0, -0.4, -1), (5, 0.8))
    collide(x - 3.2, y - 0.6, 0, x + 3.2, y + 1.8, KERB + 3.3, "p")
    slots = [gp((x - 2.4 + 1.2 * i, y + 0.52, KERB + 2.05)) for i in range(5)]
    POIS["log"] = {"pos": gp((x, y - 4.0, KERB)), "look": gp((x, y + 0.5, KERB + 1.9)), "cam": gp((x, y - 4.6, KERB + 2.2)),
                   "beacon": gp((x, y - 4.0, KERB)), "slots": slots, "slot": [1.08, 1.45], "normal": [0, 0, 1]}
