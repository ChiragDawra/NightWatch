"""Shared state and small helpers of the NightWatch city generator.

`build_district.py` lays the city out and bakes it, `city_parts.py` knows how
to build a tower, a kiosk or a wall, and both write into the lists below.

World measure (ADR-008), distance from the centre along either axis:
    0 .. 194    the city, 36 blocks                 90 %
    194         the wall
    194 .. 210  the outskirts                       to 97.5 %
    210 .. 216  returns the player to the street    last 2.5 %
"""

import math
import os
import random
import sys
import time
from contextlib import contextmanager

from geo import CITY, GLASS, GLOW, WHITE, Geo, cell_uv  # noqa: F401 - re-exported

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
PUB = os.path.join(REPO, "project", "public")
SEED = 20261227
R = random.Random(SEED)
T0 = time.time()

HALF = 216.0        # lightmap covers +-HALF metres
WALL = 194.0
EDGE = 210.5
LM_RANGE = 4.0      # lightmap value 1.0 means this much light

COLS = [(-170, -130), (-112, -72), (-54, -14), (14, 54), (72, 112), (130, 170)]
ROWS = [(-165, -125), (-107, -67), (-49, -9), (9, 49), (67, 107), (125, 165)]
KERB = 0.18
FLOOR = 3.6

# Surface ids. They travel in vertex colour alpha (id / 15); the runtime looks
# the scanned texture up by id. PAINT, METAL and POLISH (honed stone) have no scan.
(S_PAINT, S_PLASTER, S_BRICK, S_BRICK2, S_CONC, S_GRANITE, S_SHUTTER, S_IRON,
 S_RUST, S_PAVE, S_ASPHALT, S_SLAB, S_METAL, S_LEAF, S_POLISH) = range(15)

# Palette: cool night base, warm light. Cyan is reserved for UI/holograms
# (01_Knowledge/Design_Language.md), so no world light uses it.
BRICK = (0.42, 0.22, 0.19)
TAN = (0.50, 0.41, 0.33)
CONC = (0.40, 0.42, 0.49)
SLATE = (0.25, 0.28, 0.33)
PLUM = (0.28, 0.245, 0.27)
STONE = (0.55, 0.53, 0.52)
DARK = (0.09, 0.10, 0.13)
METAL = (0.22, 0.24, 0.29)
WOOD = (0.30, 0.19, 0.13)
ASPHALT = (0.115, 0.125, 0.155)
WALK = (0.33, 0.35, 0.41)
ROOF = (0.20, 0.21, 0.26)
PAINT = (0.80, 0.80, 0.76)
LEAF = (0.10, 0.22, 0.20)

AMBER = (1.0, 0.56, 0.16)
WARM = (1.0, 0.74, 0.42)
PINK = (1.0, 0.16, 0.42)
CORAL = (1.0, 0.27, 0.16)
VIOLET = (0.56, 0.26, 1.0)
GOLD = (1.0, 0.80, 0.36)
MINT = (0.42, 1.0, 0.50)
AZURE = (0.20, 0.42, 1.0)

CHUNKS = {}
TOP = Geo()          # all upward surfaces, lit by the lightmap
COLL = []            # colliders
SIGNS = []           # emissive rects the wet street reflects
LAMPS = []           # lamp heads (halo sprites at runtime)
LIGHTS = []          # bake lights
ROOFS = []           # (x, y, z, rect)
FAR = []             # walls of the far mesh, see far_wall
FAR_GLOW = []        # (block, four corners, colour, strength) of the far mesh
PROPS = []           # loose and solid street objects, instanced at runtime
SCREENS = []         # advertising screens, drawn from content.js at runtime
STEAM = []           # grates that breathe
FLYERS = []          # loose sheets on ordinary walls
CELLS = {}
POIS = {}
HERE_NOW = {"block": "00"}
# Midtown (ADR-009)
ROOMS = {}           # walk-in interiors: key -> Geo, exported one by one
INSIDE = {}          # key -> what the runtime has to know about the room
CLEAR = {}           # block -> [(x, y, radius)] kept free of street clutter
PITS = []            # (x0, y0, x1, y1, z) where the ground lies lower
HOLES = {}           # block -> openings in its pavement
TECH = []            # digital displays drawn live: where, facing, size
STATIONS = []        # subway entrances that take you elsewhere
LOOKOUTS = []        # rooftops worth finding


def log(*a):
    print(f"[district {time.time() - T0:6.1f}s]", *a)
    sys.stdout.flush()


@contextmanager
def shifted(dx, dy):
    """Everything built inside lands dx, dy further on."""
    old = Geo.base
    Geo.base = (old[0] + dx, old[1] + dy)
    try:
        yield
    finally:
        Geo.base = old


def g3(p):
    """Direction, Blender to three.js."""
    return [round(p[0], 3), round(p[2], 3), round(-p[1], 3)]


def gp(p):
    """Position, Blender to three.js."""
    return g3((p[0] + Geo.base[0], p[1] + Geo.base[1], p[2]))


def collide(x0, y0, z0, x1, y1, z1, kind="b"):
    """kind: b building (tether can attach), p prop, g ground, w city wall."""
    bx, by = Geo.base
    COLL.append([round(v, 2) for v in (x0 + bx, z0, -y1 - by, x1 + bx, z1, -y0 - by)] + [kind])


def solid(x0, y0, x1, y1, holes, z0, z1, kind="b"):
    """Collider of a rect minus holes, as few boxes as the cuts allow."""
    ys = sorted({y0, y1, *[min(max(v, y0), y1) for h in holes for v in (h[1], h[3])]})
    for c, d in zip(ys, ys[1:]):
        if d - c < 0.02:
            continue
        x = x0
        for h in sorted(h for h in holes if h[1] < (c + d) / 2 < h[3]):
            if h[0] - x > 0.02:
                collide(x, c, z0, h[0], d, z1, kind)
            x = max(x, h[2])
        if x1 - x > 0.02:
            collide(x, c, z0, x1, d, z1, kind)


def light(kind, p, power, col, n=None, size=(1, 1), angle=None, blend=0.6):
    p = (p[0] + Geo.base[0], p[1] + Geo.base[1], p[2])
    LIGHTS.append((kind, p, power, col, n, size, angle, blend))


def prop(kind, x, y, rot=0.0, z=KERB, **extra):
    """An object that is not baked: it can be hit, knocked or used."""
    p = gp((x, y, z))
    PROPS.append({"k": kind, "p": p, "r": round(math.radians(rot) % (2 * math.pi), 3), **extra})


def far_wall(g, p0, u, w, z0, z1, nx, ny, first, win=None, lit=None):
    """Remember a wall for the far mesh, which shows a block from a distance.

    Its light is read back from the finished bake: `first` is the first window
    bay in g.cells when the wall has windows (win = width, height share) or
    the first face of a plain grid. `lit` holds (atlas cell, strength) by bay.
    """
    if w * (z1 - z0) < 14:
        return
    FAR.append({"b": HERE_NOW["block"], "p": (p0[0] + Geo.base[0], p0[1] + Geo.base[1]), "u": u, "w": w, "z": (z0, z1),
                "n": (nx, ny), "first": first, "win": win, "lit": lit})


def far_glow(pts, col, strength):
    FAR_GLOW.append((HERE_NOW["block"], [(p[0] + Geo.base[0], p[1] + Geo.base[1], p[2]) for p in pts], col, strength))


def side(x0, y0, x1, y1, s):
    """(start, end, u, n) of one wall of a rect, walked counter-clockwise."""
    p = {"s": ((x0, y0), (x1, y0)), "e": ((x1, y0), (x1, y1)),
         "n": ((x1, y1), (x0, y1)), "w": ((x0, y1), (x0, y0))}[s]
    d = (p[1][0] - p[0][0], p[1][1] - p[0][1])
    ln = math.hypot(*d)
    u = (d[0] / ln, d[1] / ln)
    return p[0], p[1], u, (u[1], -u[0]), ln


def top(x0, y0, x1, y1, z, col, holes=(), surf=S_CONC):
    """Upward rect minus holes, so the lightmap projection never overlaps."""
    xs = sorted({x0, x1, *[min(max(v, x0), x1) for h in holes for v in (h[0], h[2])]})
    ys = sorted({y0, y1, *[min(max(v, y0), y1) for h in holes for v in (h[1], h[3])]})
    TOP.surf = surf
    for a, b in zip(xs, xs[1:]):
        for c, d in zip(ys, ys[1:]):
            if b - a < 1e-4 or d - c < 1e-4:
                continue
            mx, my = (a + b) / 2, (c + d) / 2
            if any(h[0] < mx < h[2] and h[1] < my < h[3] for h in holes):
                continue
            TOP.poly([(a, c, z), (b, c, z), (b, d, z), (a, d, z)], col)


def shade(c, k):
    return tuple(min(1.0, v * k) for v in c)
