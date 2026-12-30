"""Generates the NightWatch city: 36 blocks, the wall and the outskirts.

    blender -b --factory-startup -P build_district.py -- [--quick] [--nobake] [--props]

Writes, below project/public:
    models/base.glb            ground, skyline ring, far mesh of every block
    models/city/<id>.glb       one block (0..5, 0..5) or one stretch of wall
    models/props.glb           instanced street objects, cars, train
    textures/windows.webp      window atlas
    textures/ground-light.webp top-down light map
    data/district.json         colliders, lights, places, props
    data/windows.bin           what each window of the far mesh shows
Then run `npm run district` in project/. Decision record: ADR-008.
"""

import json
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from city_core import *  # noqa: E402,F401,F403
from city_core import (AMBER, ASPHALT, AZURE, BRICK, CELLS, CHUNKS, COLL, COLS, CONC, CORAL, FAR, FAR_GLOW, FLOOR, FLYERS,  # noqa: E402
                       GLOW, GOLD, HALF, HERE, HERE_NOW, KERB, LAMPS, TECH, LIGHTS, LM_RANGE, METAL, PAINT, CITY, PINK, POIS, PROPS, PUB,
                       ROOFS, ROWS, S_ASPHALT, S_CONC, S_GRANITE, S_IRON, S_METAL, S_PAINT, S_PAVE, S_RUST, S_SLAB, SCREENS,
                       SEED, SIGNS, SLATE, STEAM, STONE, TAN, TOP, VIOLET, WALK, WALL, WARM, Geo, collide, gp, light, log, prop,
                       shifted, side, solid, top)
from city_parts import (BLADES, SECTORS, ac_unit, antenna, arcade, bench, billboard, building, bulkhead, container,  # noqa: E402
                        fire_barrel, flyers, gate, mast, newsstand, phone_booth, plain, poster_corner, rail_pier, rail_span, water_tower,
                        sagging_cable, screen, skybridge, stall, steam, string_lights, string_of_lanterns, tree, wall_piece,
                        dumpster, shelter)
from city_interiors import furnish  # noqa: E402
from city_landmarks import BUILD, CLEAR, HOLES, INSIDE, LOOKOUTS, PITS, ROOMS, STATIONS, STOPS, scaffold, stops  # noqa: E402
from city_props import build_props  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
QUICK = "--quick" in ARGS          # low-sample bake for look checks
EXPOSURE = 1.0
# brightness of each room; lamps in there are closer than any street lamp
ROOM_DIM = {"institute": 0.52, "station": 0.56, "exchange": 0.62, "watch": 0.62, "home": 0.62, "act": 0.66, "sentinel": 0.80, "cloud": 0.80}
BAKED = {}                         # chunk: (corner colours, first corner of each face)
CITYFACE = {}                      # chunk: face number after the glow faces are taken out


def build_atlas():
    """What is behind the windows: rendered rooms, a lobby, a shutter, adverts.

    Frames, curtains, side walls and glass are added by the runtime shader.
    """
    n, c = 2048, 256
    img = np.zeros((n, n, 3), dtype=np.float32)
    rs = np.random.RandomState(7)
    yy, xx = np.mgrid[0:c, 0:c] / (c - 1.0)

    def soft(a, b, v, w=0.012):
        return np.clip((v - a) / w, 0, 1) * np.clip((b - v) / w, 0, 1)

    def rect(x0, y0, x1, y1, X=xx, Y=yy, w=0.012):
        return (soft(x0, x1, X, w) * soft(y0, y1, Y, w))[..., None]

    def put(cx, cy, a):
        h, w = a.shape[:2]
        img[cy * c:cy * c + h, cx * c:cx * c + w] = np.clip(a, 0, 1)

    def disc(cx, cy, r, X=xx, Y=yy, sx=1.0):
        d = np.sqrt(((X - cx) / sx) ** 2 + (Y - cy) ** 2)
        return np.clip((r - d) / 0.015, 0, 1)[..., None]

    rooms = bpy.data.images.load(os.path.join(HERE, "rooms.webp"))     # build_rooms.py
    px = np.empty(n * n * 4, dtype=np.float32)
    rooms.pixels.foreach_get(px)
    img[:] = px.reshape(n, n, 4)[..., :3]
    put(0, 7, np.ones((c, c, 3)))
    a = np.ones((c, c, 3)) * 0.16 * (0.7 + 0.3 * np.sin(yy * 110))[..., None] * np.array((0.7, 0.8, 1.2))
    put(2, 7, a)                     # steel shutter
    # four billboard panels: abstract graphic-novel art
    pal = [((0.10, 0.02, 0.16), (1.0, 0.24, 0.42), (1.0, 0.72, 0.30)),
           ((0.03, 0.04, 0.16), (1.0, 0.62, 0.20), (0.62, 0.32, 1.0)),
           ((0.16, 0.03, 0.06), (1.0, 0.80, 0.40), (1.0, 0.28, 0.20)),
           ((0.04, 0.06, 0.15), (0.70, 0.40, 1.0), (1.0, 0.44, 0.50))]
    for i, (bg, fg, ac) in enumerate(pal):
        a = np.ones((c, c, 3)) * np.array(bg) * (0.8 + yy)[..., None]
        m = disc(0.62, 0.60, 0.27)
        a = a * (1 - m) + m * np.array(fg) * (0.65 + 0.35 * np.sign(np.sin(yy * 95)))[..., None]
        for k in range(7):
            x = 0.04 + 0.135 * k
            m = rect(x, 0, x + 0.115, 0.12 + 0.3 * rs.rand())
            a = a * (1 - m) + m * np.array(bg) * 0.4
        m = rect(0.07, 0.80, 0.42, 0.87)
        a = a * (1 - m) + m * np.array(ac)
        m = rect(0.07, 0.72, 0.30, 0.75)
        a = a * (1 - m) + m * np.array(ac) * 0.7
        put(4 + i, 7, a)

    im = bpy.data.images.new("T_WindowAtlas", n, n)
    px = np.ones((n, n, 4), dtype=np.float32)
    px[..., :3] = img
    im.pixels.foreach_set(px.ravel())
    im.pack()
    return im


# ------------------------------------------------------------ the district
def sector(c, r):
    if c in (2, 3):
        return "south" if r < 2 else "midtown" if r < 4 else "neon"
    if c < 2:
        return "market" if r < 3 else "old"
    return "depot" if r < 3 else "circuit"


def lots(blk, rs, kinds=4):
    """Split a block into building footprints."""
    x0, y0, x1, y1 = (blk[0] + 3, blk[1] + 3, blk[2] - 3, blk[3] - 3)
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    k = rs.randrange(kinds)
    a = 1.2
    if k == 0:
        return [(x0, y0, mx - a, my - a), (mx + a, y0, x1, my - a), (x0, my + a, mx - a, y1), (mx + a, my + a, x1, y1)]
    if k == 1:
        return [(x0, y0, x1, my - a), (x0, my + a, mx - a, y1), (mx + a, my + a, x1, y1)]
    if k == 2:
        return [(x0, y0, mx - a, y1), (mx + a, y0, x1, my - a), (mx + a, my + a, x1, y1)]
    return [(x0, y0, x0 + 20, y1 - 12), (x0, y1 - 9.6, x0 + 20, y1), (x0 + 22.4, y0, x1, my - a), (x0 + 22.4, my + a, x1, y1)]


# key: block, corner of the block, side with the big sheet, project index
POSTERS = {(2, 4): ("se", "e", 0), (0, 4): ("se", "s", 1), (5, 4): ("sw", "s", 2),
           (1, 0): ("ne", "n", 3), (4, 0): ("nw", "n", 4), (3, 1): ("nw", "w", 5)}
# block: (side, how far along, certificate)
VENDING = {(3, 2): ("s", 0.28, 0), (1, 3): ("s", 0.50, 1), (4, 3): ("w", 0.30, 2), (0, 2): ("e", 0.62, 3),
           (5, 2): ("w", 0.40, 4), (2, 5): ("s", 0.70, 5), (2, 0): ("n", 0.30, 6)}


# block: side with a bus shelter
SHELTERS = {(2, 1): "e", (3, 5): "w", (1, 2): "s", (4, 2): "w", (5, 3): "s", (3, 0): "n", (2, 5): "e"}


# block: side, which of its buildings, lifts of scaffolding
WORKS = {(3, 2): ("w", 0, 5), (2, 1): ("n", 1, 3)}


# block: (side, how far along) of a bicycle stand, of a street vendor
RACKS = {(4, 4): ("s", 0.80), (4, 2): ("n", 0.30), (1, 2): ("n", 0.72), (3, 4): ("s", 0.40), (0, 3): ("e", 0.50), (5, 3): ("w", 0.80), (2, 1): ("s", 0.60)}
CARTS = {(3, 4): ("w", 0.28), (1, 2): ("e", 0.62), (4, 2): ("n", 0.66), (2, 5): ("s", 0.40), (1, 4): ("e", 0.30)}


def lamp(x, y, rot):
    a = math.radians(rot)
    prop("lamp", x, y, rot)
    p = (x + 2.2 * math.cos(a), y + 2.2 * math.sin(a), KERB + 6.8)
    LAMPS.append(gp(p))
    light("SPOT", p, 520, (1.0, 0.74, 0.50), (0, 0, -1), angle=math.radians(140), blend=0.9)


def name_blades(g, x, y, c, r):
    """Street names on the signal mast of a block's north-east corner."""
    green, white = (0.03, 0.16, 0.10), (0.72, 0.74, 0.72)
    for along, z, name in ((0, 3.62, f"{c + 1} AV" if c < 5 else "RIM RD"), (1, 3.30, f"{40 + r} ST" if r < 5 else "WALL ST")):
        w = 0.17 * len(name) + 0.16
        a, b = (w / 2, 0.014) if along else (0.014, w / 2)
        ox, oy = (w / 2 + 0.12, 0) if along else (0, w / 2 + 0.12)
        g.surf = S_PAINT
        g.box(x + ox - a, y + oy - b, z - 0.12, x + ox + a, y + oy + b, z + 0.12, green, skip="")
        for s in (-1, 1):
            u = (-s, 0, 0) if along else (0, s, 0)
            o = (x + ox, y + oy + s * 0.018, z) if along else (x + ox + s * 0.018, y + oy, z)
            g.text(name, 0.13, o, u, (0, 0, 1), white, 0.0, mat=CITY)


def pavement(g, blk, foot, rs, key, c, r):
    """Slab, kerb, lamps, signals, parked cars and loose things of one block."""
    x0, y0, x1, y1 = blk
    b = f"{c}{r}"
    holes = HOLES.get(b, [])
    top(*blk, KERB, WALK, foot + holes, S_SLAB)
    dug = any(x0 < p[0] < x1 and y0 < p[1] < y1 for p in PITS)
    solid(x0, y0, x1, y1, holes if dug else [], -1, KERB, "g")
    clear = CLEAR.get(b, []) + [(x, y, 4.3) for x, y, _, at in STOPS.values() if at == b]
    if (c, r) in POSTERS:
        k = POSTERS[(c, r)][0]
        clear.append((x1 if "e" in k else x0, y1 if "n" in k else y0, 13.5))
    if (c, r) in VENDING:
        s, t, _ = VENDING[(c, r)]
        p0, p1, u, n, ln = side(*blk, s)
        clear.append((p0[0] + u[0] * ln * t, p0[1] + u[1] * ln * t, 2.6))
    if (c, r) in SHELTERS:
        p0, p1, u, n, ln = side(*blk, SHELTERS[(c, r)])
        t = 0.375 if (SHELTERS[(c, r)], c) in (("e", 2), ("w", 3)) else 0.55      # between two lamps
        x, y = p0[0] + u[0] * ln * t - n[0] * 1.2, p0[1] + u[1] * ln * t - n[1] * 1.2
        shelter(g, x, y, round(math.degrees(math.atan2(u[1], u[0]))) % 360, random.Random(c * 7 + r))
        clear.append((x, y, 3.3))

    for table, d in ((RACKS, 1.1), (CARTS, 1.5)):
        if (c, r) in table:
            s, t = table[(c, r)]
            p0, _, u, n, ln = side(*blk, s)
            x, y = p0[0] + u[0] * ln * t - n[0] * d, p0[1] + u[1] * ln * t - n[1] * d
            turn = math.degrees(math.atan2(u[1], u[0]))
            clear.append((x, y, 2.8))
            if table is CARTS:           # sells to the pavement, back to the road
                prop("cart", x, y, turn + 180)
                light("POINT", (x, y, 2.2), 130, WARM)
                continue
            for k in range(3):
                a, b = x + u[0] * (k - 1) * 0.95, y + u[1] * (k - 1) * 0.95
                prop("rack", a, b, turn)
                if rs.random() < 0.8:
                    prop("bike", a + u[0] * 0.22, b + u[1] * 0.22, turn + 90, c=rs.randrange(6))

    def free(x, y):
        return all(math.hypot(x - a, y - b) > d for a, b, d in clear)
    g.at()
    for s in "senw":
        p0, p1, u, n, ln = side(*blk, s)
        g.surf = S_GRANITE
        for i in range(10):
            a, b = ln * i / 10, ln * (i + 1) / 10
            g.poly([(p0[0] + u[0] * a, p0[1] + u[1] * a, 0), (p0[0] + u[0] * b, p0[1] + u[1] * b, 0),
                    (p0[0] + u[0] * b, p0[1] + u[1] * b, KERB), (p0[0] + u[0] * a, p0[1] + u[1] * a, KERB)], STONE)
        g.surf = S_PAINT

        def at(t, d):
            return p0[0] + u[0] * ln * t + n[0] * d, p0[1] + u[1] * ln * t + n[1] * d
        turn = math.degrees(math.atan2(u[1], u[0]))
        avenue = (s == "e" and c == 2) or (s == "w" and c == 3)
        for t in ((0.2, 0.55, 0.9) if avenue else (0.3, 0.8)):
            x, y = at(t, -0.7)
            if free(x, y):
                lamp(x, y, math.degrees(math.atan2(n[1], n[0])))
        kinds = {"depot": ("crate", "barrel", "barrier", "cone", "bag", "bin"), "market": ("crate", "bag", "crate", "bin", "board"),
                 "old": ("hydrant", "bin", "bag", "newsbox", "mailbox", "board"), "circuit": ("newsbox", "bin", "board", "hydrant", "ubox")}
        kinds = kinds.get(key, ("hydrant", "newsbox", "bin", "mailbox", "ubox", "board"))
        for t in (0.07, 0.13, 0.42, 0.48, 0.66, 0.71, 0.93):
            x, y = at(t, -0.95 - 0.25 * rs.random())
            if rs.random() < 0.55 and free(x, y):
                k = rs.choice(kinds)
                prop(k, x, y, turn + (rs.uniform(-25, 25) if k in ("bag", "crate", "cone", "barrel") else 0))
                if k in ("bag", "cone", "crate") and rs.random() < 0.6:
                    x, y = at(t + 0.02, -0.85 - 0.5 * rs.random())
                    prop(k, x, y, rs.uniform(0, 90))
        if not avenue:                     # kerbside parking
            for t in (0.16, 0.30, 0.44, 0.58, 0.72, 0.86):
                x, y = at(t, 1.25)
                if rs.random() < 0.42 and free(x, y):
                    prop(rs.choice(("car", "car", "car", "van")), x, y, turn, z=0.0, c=rs.randrange(7), t=int(rs.random() < 0.16))
                if key in ("midtown", "neon", "circuit"):          # one meter per bay
                    x, y = at(t + 0.055, -0.42)
                    if free(x, y):
                        prop("meter", x, y, turn + 180)
    for x, y, rot, ax in ((x1 - 0.8, y0 + 0.8, -90, "x"), (x0 + 0.8, y1 - 0.8, 90, "x"), (x1 - 0.8, y1 - 0.8, 0, "z"), (x0 + 0.8, y0 + 0.8, 180, "z")):
        prop("signal", x, y, rot, ax=ax)
    name_blades(g, x1 - 0.8, y1 - 0.8, c, r)
    for x, y, along in ((x1 - 3.4, y0, 1), (x0 + 3.4, y1, 1), (x0, y0 + 3.4, 0), (x1, y1 - 3.4, 0)):      # gutter drains
        d = -0.02 if (x, y) in ((x1 - 3.4, y0), (x0, y0 + 3.4)) else 0.02
        a, b = (0.5, 0.24) if along else (0.24, 0.5)
        x, y = (x, y + math.copysign(0.32, d)) if along else (x + math.copysign(0.32, d), y)
        TOP.surf = S_IRON
        TOP.poly([(x - a, y - b, 0.012), (x + a, y - b, 0.012), (x + a, y + b, 0.012), (x - a, y + b, 0.012)], (0.015, 0.016, 0.02))
        for k in range(6):
            t = -0.42 + 0.168 * k
            q = (x + t - 0.035, y - 0.2, x + t + 0.035, y + 0.2) if along else (x - 0.2, y + t - 0.035, x + 0.2, y + t + 0.035)
            TOP.poly([(q[0], q[1], 0.018), (q[2], q[1], 0.018), (q[2], q[3], 0.018), (q[0], q[3], 0.018)], (0.16, 0.165, 0.18))
    if (c, r) in VENDING:
        s, t, k = VENDING[(c, r)]
        p0, p1, u, n, ln = side(*blk, s)
        x, y = p0[0] + u[0] * ln * t - n[0] * 2.45, p0[1] + u[1] * ln * t - n[1] * 2.45
        prop("vend", x, y, math.degrees(math.atan2(u[1], u[0])), i=k)
        light("AREA", (x + n[0] * 0.8, y + n[1] * 0.8, KERB + 1.3), 260, (1.0, 0.62, 0.86), (n[0], n[1], -0.3), (1.0, 1.6))


def market_alley(g, blk, kit, rs):
    """Night market: five metres between two rows, everything hung overhead."""
    x0, y0, x1, y1 = blk[0] + 3, blk[1] + 3, blk[2] - 3, blk[3] - 3
    my = (y0 + y1) / 2
    foot = []
    for (a, b, f) in ((y0, my - 2.6, "n"), (my + 2.6, y1, "s")):
        for (c, d) in ((x0, x0 + 15.4), (x0 + 16.6, x1)):
            q = (c, a, d, b)
            foot.append(q)
            st, col = rs.choice(SECTORS["market"]["looks"])
            building(g, blk, *q, rs.randrange(5, 8), st, col, rs, front=f, kit=kit)
    for i in range(5):
        x = x0 + 3 + i * 7
        string_of_lanterns(g, (x, my - 2.6, 5.8), (x + 1.5, my + 2.6, 6.1), 6, 0.5, rs.choice((CORAL, AMBER, PINK)))
    for i, x in enumerate((x0 + 5, x0 + 12, x0 + 22, x0 + 29)):
        stall(g, x, my + (1.75 if i % 2 else -1.75), 180 if i % 2 == 0 else 0, rs, ((0.46, 0.12, 0.14), (0.14, 0.20, 0.42), (0.42, 0.28, 0.10), (0.30, 0.14, 0.36))[i])
    for x in (x0 + 8, x0 + 19, x0 + 31):
        steam(x, my)
    for i in range(3):
        sagging_cable(g, (x0 + 4 + 11 * i, my - 2.5, 8.5 + i), (x0 + 9 + 11 * i, my + 2.5, 9.6), 0.5)
    dumpster(g, x1 - 1.4, my + 1.9, 0, rs)
    prop("crate", x0 + 8.6, my - 1.9, 12)
    prop("bag", x0 + 17, my + 1.9, 40)
    prop("bin", x0 + 25.5, my - 2.0, 0)
    return foot


HOOPS = []      # rim centres, for the ball game


def old_square(g, blk, kit, rs):
    """A row of brownstones over a small square with a ball court."""
    x0, y0, x1, y1 = blk[0] + 3, blk[1] + 3, blk[2] - 3, blk[3] - 3
    foot = [(x0, y1 - 9, x0 + 11, y1), (x0 + 11.4, y1 - 9, x0 + 22.6, y1), (x0 + 23, y1 - 9, x1, y1)]
    for q in foot:
        building(g, blk, *q, rs.randrange(4, 7), "brick", rs.choice((BRICK, (0.36, 0.20, 0.22), (0.45, 0.30, 0.22))), rs, front="s", kit=kit)
    cx0, cy0, cx1, cy1 = x0 - 1, y0 - 1, x0 + 16, y0 + 19
    TOP.surf = S_PAINT
    z = KERB + 0.02
    m = 5
    for i in range(m):
        for j in range(m):
            a, b = cx0 + (cx1 - cx0) * i / m, cy0 + (cy1 - cy0) * j / m
            TOP.poly([(a, b, z), (a + (cx1 - cx0) / m, b, z), (a + (cx1 - cx0) / m, b + (cy1 - cy0) / m, z), (a, b + (cy1 - cy0) / m, z)], (0.10, 0.17, 0.19))
    z += 0.01
    mx, my = (cx0 + cx1) / 2, (cy0 + cy1) / 2

    def line(a, b, c, d, col=PAINT):
        TOP.poly([(a, b, z), (c, b, z), (c, d, z), (a, d, z)], col)
    for a in (cx0 + 0.6, cx1 - 0.7):
        line(a, cy0 + 0.6, a + 0.1, cy1 - 0.6)
    for b in (cy0 + 0.6, my - 0.05, cy1 - 0.7):
        line(cx0 + 0.6, b, cx1 - 0.6, b + 0.1)
    for sg, b in ((1, cy0 + 0.7), (-1, cy1 - 0.7)):
        lo, hi = sorted((b, b + sg * 5.2))
        line(mx - 2.2, lo, mx + 2.2, hi, (0.34, 0.13, 0.10))
        g.at(mx, b - sg * 0.5, KERB, 0 if sg > 0 else 180)      # hoop, facing the court
        g.surf = S_METAL
        g.beam((0, 0, 0), (0, 0, 3.4), 0.16, METAL)
        g.beam((0, 0, 3.3), (0, 1.2, 3.5), 0.12, METAL)
        g.surf = S_PAINT
        g.box(-0.9, 1.2, 2.95, 0.9, 1.26, 4.05, (0.75, 0.75, 0.72))
        g.box(-0.32, 1.262, 3.05, 0.32, 1.27, 3.5, (0.5, 0.12, 0.10), skip="s")
        for k in range(8):
            p, q = k * math.pi / 4, (k + 1) * math.pi / 4
            g.beam((0.24 * math.cos(p), 1.55 + 0.24 * math.sin(p), 3.05), (0.24 * math.cos(q), 1.55 + 0.24 * math.sin(q), 3.05), 0.035, (0.75, 0.22, 0.08))
        g.at()
        collide(mx - 0.1, b - sg * 0.5 - 0.1, 0, mx + 0.1, b - sg * 0.5 + 0.1, 3.4, "p")
        HOOPS.append((mx, b - sg * 0.5 + sg * 1.55, KERB + 3.05))
    prop("ball", mx + 1.2, my + 2.0)
    prop("ball", mx - 2.4, my - 3.1)
    for tx, ty in ((x0 + 20, y0 + 2), (x0 + 20, y0 + 10), (x0 + 20, y0 + 18), (x1 - 2, y0 + 2), (x1 - 2, y0 + 18)):
        tree(g, tx, ty, rs, lights=True)
    foot.append((cx0, cy0, cx1, cy1))       # the court has its own paint
    for by, rot in ((y0 + 6, 90), (y0 + 14, 90)):
        bench(g, x0 + 21.5, by, rot)
        bench(g, x1 - 3.4, by, rot + 180)
    for i in range(3):
        string_lights(g, (x0 + 18, y0 + 1 + 9 * i, 5.2), (x1 + 1, y0 + 4 + 8 * i, 5.4), 16, 1.0)
    for a, b in ((x0 + 17, y0 - 1.6), (x0 + 17, y0 + 19.5)):
        light("POINT", (a, b, 5.5), 300, WARM)
    return foot


def depot_yard(g, blk, kit, rs):
    """Warehouse with a container yard, stacked high enough to climb."""
    x0, y0, x1, y1 = blk[0] + 3, blk[1] + 3, blk[2] - 3, blk[3] - 3
    foot = [(x0, y0, x0 + 15, y1)]
    building(g, blk, *foot[0], 4, "loft", (0.40, 0.28, 0.24), rs, front="e", kit=kit)
    cols = ((0.40, 0.12, 0.10), (0.12, 0.22, 0.38), (0.42, 0.28, 0.08), (0.16, 0.30, 0.24), (0.34, 0.33, 0.35))
    for i, (x, y, rot, n) in enumerate(((x0 + 22, y0 + 1.5, 0, 3), (x0 + 28.6, y0 + 1.5, 0, 2), (x0 + 22, y0 + 4.3, 0, 1), (x1 - 1.4, y0 + 10, 90, 3),
                                        (x1 - 1.4, y0 + 16.6, 90, 1), (x0 + 21.5, y1 - 1.5, 0, 2), (x0 + 28.2, y1 - 1.5, 0, 1), (x0 + 24, y0 + 15, 90, 2))):
        for k in range(n):
            container(g, x, y, KERB + 2.6 * k, rot, cols[(i + k * 2) % 5], open_=(i, k) == (4, 0))
    for x, y in ((x0 + 19, y0 + 9), (x0 + 19.9, y0 + 9.4), (x0 + 28, y0 + 20), (x0 + 29.1, y0 + 20.3), (x0 + 28.4, y0 + 21.3)):
        prop("crate", x, y, rs.uniform(0, 90))
    for x, y in ((x0 + 20, y0 + 22), (x0 + 20.8, y0 + 22.6), (x0 + 17.6, y0 + 28)):
        prop("barrel", x, y)
    dumpster(g, x0 + 16.2, y0 + 20, 90, rs)
    for x, y in ((x0 + 17.5, y0 + 5), (x0 + 30, y0 + 25)):
        light("SPOT", (x, y, 8.5), 1000, (1.0, 0.76, 0.52), (0.2, 0.2, -1), angle=math.radians(120), blend=0.8)
        g.at()
        g.surf = S_METAL
        g.beam((x, y, 0), (x, y, 8.6), 0.16, METAL)
        g.surf = S_PAINT
        g.cbox(x, y, 8.6, 0.9, 0.35, 0.2, WARM, GLOW, (5.0, 0.0))
        collide(x - 0.12, y - 0.12, 0, x + 0.12, y + 0.12, 8.6, "p")
    return foot


def build_blocks():
    blades = BLADES[:]
    screens = 0
    for ci, (cx0, cx1) in enumerate(COLS):
        for ri, (cy0, cy1) in enumerate(ROWS):
            blk = (cx0, cy0, cx1, cy1)
            key = sector(ci, ri)
            sec = SECTORS[key]
            rs = random.Random(SEED + ci * 10 + ri)
            HERE_NOW["block"] = f"{ci}{ri}"
            g = CHUNKS[HERE_NOW["block"]] = Geo()
            at = (ci, ri)
            if at == (2, 2):          # hero rooftop, where the story opens
                foot = [(-38, -33, -17, -12), (-51, -46, -40.5, -12), (-38, -46, -17, -35.5)]
                building(g, blk, *foot[0], 16, "brick", BRICK, rs, props=False, blade=("e", ("STAY UP", AMBER)), kit=sec)
                building(g, blk, *foot[1], 7, "stone", TAN, rs, kit=sec)
                building(g, blk, *foot[2], 9, "ribbon", CONC, rs, props=False, kit=sec)
                hz = ROOFS[-3][2]
                bulkhead(g, -33.5, -28.5, hz, 0, BRICK, rs)
                water_tower(g, -21.5, -28.5, hz, 1.15)
                ac_unit(g, -34, -18, hz, 90)
                collide(-35, -19, hz, -33, -17, hz + 1.4, "p")
                antenna(g, -36, -14.5, hz, 7)
                for k in range(4):
                    g.cyl(-29 + 1.6 * k, -31, hz, hz + 0.9, 0.18, 0.18, METAL, 6)
                POIS["roof"] = {"ledge": gp((-22, -12.2, hz + 0.95)), "z": round(hz, 2)}
            elif at in BUILD:         # the named buildings of Midtown
                foot = BUILD[at](g, blk, rs, POSTERS.get(at))
            elif at == (5, 1):
                foot = [(144, -104, 167, -70)]
                with shifted(58, -58):
                    arcade(g, (72, -49, 112, -9), sec)
            elif at == (4, 5):
                foot = [(90, 128, 109, 162), (75, 128, 87.6, 149)]
                building(g, blk, *foot[0], 12, "glass", (0.13, 0.18, 0.26), rs, setbacks=((2.5, 4),), kit=sec, edge=(VIOLET, ""))
                building(g, blk, *foot[1], 6, "panel", (0.24, 0.245, 0.27), rs, kit=sec)
                with shifted(58, 232):
                    phone_booth(g)
                for tx, ty in ((76, 152), (83, 152)):
                    tree(g, tx, ty, rs, lights=True)
                bench(g, 84, 161.5, 180)
            elif at == (0, 5):
                foot = [(-167, 128, -149, 162), (-146, 128, -133, 150)]
                building(g, blk, *foot[0], 8, "stone", STONE, rs, setbacks=((2.0, 3),), kit=sec)
                building(g, blk, *foot[1], 6, "brick", BRICK, rs, kit=sec)
                with shifted(-58, 174):
                    newsstand(g)
                tree(g, -145, 159, rs, lights=True)
            elif at == (1, 1):
                foot = market_alley(g, blk, sec, rs)
            elif at == (1, 4):
                foot = old_square(g, blk, sec, rs)
            elif at == (4, 1):
                foot = depot_yard(g, blk, sec, rs)
            else:
                foot = lots(blk, rs, 3 if at in POSTERS else 4)
                d = math.hypot((cx0 + cx1) / 2, (cy0 + cy1) / 2)
                looks = sec["looks"][:]
                rs.shuffle(looks)
                poster = POSTERS.get(at)
                back = random.Random(ci * 31 + ri)
                for p, q in zip(foot, foot[1:]):       # bins in the alley between two houses
                    if abs(q[0] - p[2] - 2.4) < 0.05 and p[1] == q[1] and back.random() < 0.75:
                        dumpster(g, p[2] + 0.75, p[1] + back.uniform(3, 8), 90, back)
                for i, q in enumerate(foot):
                    style, col = looks[i % len(looks)]
                    big = min(q[2] - q[0], q[3] - q[1])
                    lo, hi = sec["floors"]
                    fl = round(rs.uniform(lo, hi) * (1.0 if big > 13 else 0.75) + max(0, 90 - d) / 30)
                    sb = ((1.8, rs.choice((2, 3, 4))),) if big > 13 and style in ("deco", "stone", "glass") and rs.random() < 0.7 else ()
                    onto = "e" if ci == 2 else "w" if ci == 3 else None
                    faces = onto and ((onto == "e" and q[2] > blk[2] - 5) or (onto == "w" and q[0] < blk[0] + 5))
                    held = poster and (q[2] > blk[2] - 5 if "e" in poster[0] else q[0] < blk[0] + 5) and (q[3] > blk[3] - 5 if "n" in poster[0] else q[1] < blk[1] + 5)
                    bl = (onto, blades.pop(rs.randrange(len(blades)))) if faces and blades and not held else None
                    kit = {**sec, "awning": 0, "hang": 0} if held else sec
                    edge = (rs.choice(sec["neon"]), "") if rs.random() < sec["edge"] and style not in ("brick", "stone") else None
                    z, _ = building(g, blk, *q, fl, style, col, rs, setbacks=sb, blade=bl, shops=not held, kit=kit, edge=edge)
                    if held:
                        poster_corner(g, q, poster[0], poster[2], f"p{poster[2]}", rs, poster[1])
                    if key == "neon":  # screens over the crossing and the avenue
                        for s in ("e" if ci == 2 else "w", "s" if ri == 4 else "n"):
                            p0, p1, u, n, ln = side(*q, s)
                            edge_on = {"e": q[2] > blk[2] - 5, "w": q[0] < blk[0] + 5, "s": q[1] < blk[1] + 5, "n": q[3] > blk[3] - 5}[s]
                            if edge_on and ln > 12:
                                w = min(13.0, ln - 2.5)
                                h = w * 9 / 16
                                screen(g, ((p0[0] + p1[0]) / 2 + n[0] * 0.5, (p0[1] + p1[1]) / 2 + n[1] * 0.5, 7.0 + h / 2 + 3.6 * (screens % 2)), u, n, w, h, screens % 6)
                                screens += 1
                    elif rs.random() < 0.3 and big > 12 and not sb:
                        k = rs.randrange(4)
                        wd = min(12, q[3] - q[1] - 3)
                        cc = sec["neon"][k % len(sec["neon"])]
                        if ci >= 3:
                            billboard(g, q[0] + 1.4, (q[1] + q[3]) / 2, z, -90, wd, 5, k, cc)
                        else:
                            billboard(g, q[2] - 1.4, (q[1] + q[3]) / 2, z, 90, wd, 5, k, cc)
                    s = rs.choice("senw")
                    p0, p1, u, n, ln = side(*q, s)
                    if not held and rs.random() < 0.5 and ln > 9:
                        flyers(q, s, 0.35, KERB + 1.7, rs, FLYERS, 2)
            if at in WORKS:            # a facade under repair, scaffolded over the pavement
                s, k, levels = WORKS[at]
                p0, _, u, n, ln = side(*foot[k], s)
                scaffold(g, p0, u, n, ln, KERB, levels, rs)
            pavement(g, blk, foot, rs, key, ci, ri)
    stops()
    # things that span two blocks belong to the one on the west or south
    for (c, r), y, col, neon in (((3, 4), 75, SLATE, PINK), ((4, 3), 17, (0.24, 0.25, 0.28), VIOLET), ((4, 4), 75, (0.22, 0.24, 0.28), AZURE), ((1, 5), 133, (0.34, 0.24, 0.22), AMBER)):
        HERE_NOW["block"] = f"{c}{r}"
        skybridge(CHUNKS[f"{c}{r}"], COLS[c][1] - 3, COLS[c + 1][0] + 3, y, KERB + 4.8 + 3 * FLOOR, col, neon)
    HERE_NOW["block"] = "32"
    for x in (18, 28, 38):
        string_lights(CHUNKS["32"], (x, -12.1, 8.6), (x + 5, 14.9, 9.4), 22, 2.0)
    for c, r in ((0, 2), (0, 1), (0, 0), (0, 3)):      # lanterns and wires over the train street's neighbours
        g = CHUNKS[f"{c}{r}"]
        HERE_NOW["block"] = f"{c}{r}"
        y = ROWS[r][1]
        for x in (COLS[0][0] + 9, COLS[0][0] + 24):
            if r < 3:
                string_of_lanterns(g, (x, y - 3, 7.5), (x + 3, y + 21, 7.8), 9, 1.4)
            else:
                sagging_cable(g, (x, y - 3, 7.5), (x + 3, y + 21, 7.8), 1.4, 9)
    for x, y in ((-6, 12), (5, -52), (-4, 62), (8, 96), (-63, 58), (63, -4), (121, 58), (-121, -57), (-121, 116), (63, 116), (4, -120), (92, -56)):
        steam(x, y, 0.02)


def build_rail():
    lo = -230.0
    n = 32
    for i in range(n):
        a, b = lo + 460 * i / n, lo + 460 * (i + 1) / n
        m = (a + b) / 2
        r = min(range(6), key=lambda k: abs((ROWS[k][0] + ROWS[k][1]) / 2 - m))
        key = "n0" if m > WALL else "s0" if m < -WALL else f"0{r}"
        HERE_NOW["block"] = key
        rail_span(CHUNKS[key], a, b)
    for r, (y0, y1) in enumerate(ROWS):
        HERE_NOW["block"] = f"0{r}"
        for y in (y0 + 2, (y0 + y1) / 2, y1 - 2):
            rail_pier(CHUNKS[f"0{r}"], y)
    for key, ys in (("n0", (185, 205, 222)), ("s0", (-185, -205, -222))):
        HERE_NOW["block"] = key
        for y in ys:
            rail_pier(CHUNKS[key], y)


def build_edge():
    """The city wall, its gates, and the outskirts behind them."""
    for s in "nesw":
        for k in range(3):
            CHUNKS[f"{s}{k}"] = Geo()
    T = WALL + 2.4

    def put(s, a, b, **kw):
        cuts = [a] + [v for v in (-65.0, 65.0) if a < v < b] + [b]
        for c, d in zip(cuts, cuts[1:]):
            m = (c + d) / 2
            key = f"{s}{0 if m < -65 else 1 if m < 65 else 2}"
            HERE_NOW["block"] = key
            wall_piece(CHUNKS[key], c, d, s, **kw)
    for s in "ns":
        put(s, -T, -126)
        put(s, -126, -116, z1=7.6)
        put(s, -116, -17.2)
        put(s, 17.2, T)
        HERE_NOW["block"] = f"{s}1"
        gate(CHUNKS[f"{s}1"], s, 14)
    for s in "ew":
        put(s, -WALL, -12.2)
        put(s, 12.2, WALL)
        HERE_NOW["block"] = f"{s}1"
        gate(CHUNKS[f"{s}1"], s, 9)

    rs = random.Random(41)
    cols = ((0.36, 0.13, 0.10), (0.12, 0.20, 0.34), (0.38, 0.27, 0.09), (0.18, 0.28, 0.22), (0.30, 0.29, 0.31))

    def on(key):
        HERE_NOW["block"] = key
        CHUNKS[key].at()
        return CHUNKS[key]
    # north: stacked containers, someone's home, and the way back to Punjab
    g = on("n0")
    for i, (x, y, rot, n) in enumerate(((-168, 201, 0, 2), (-160, 203, 0, 1), (-148, 200.5, 0, 3), (-141, 205, 90, 1), (-92, 202, 0, 2), (-84, 201, 0, 1))):
        for k in range(n):
            container(g, x, y, 2.6 * k, rot, cols[(i * 2 + k) % 5], open_=(i, k) == (1, 0))
    fire_barrel(g, -155, 201)
    g = on("n1")
    fire_barrel(g, 9, 201.5)
    fire_barrel(g, -10.5, 203)
    g.surf = S_RUST
    for x in (24, 32, 40):
        g.beam((x, 206.5, 0), (x, 206.5, 9), 0.3, (0.24, 0.2, 0.19))
        g.beam((x, 209.5, 0), (x, 206.5, 7), 0.2, (0.24, 0.2, 0.19))
    g.surf = S_IRON
    g.box(21, 206.2, 3.6, 43, 206.5, 9.4, (0.10, 0.11, 0.16))
    collide(21, 206.1, 3.6, 43, 206.6, 9.4, "p")
    g.surf = S_PAINT
    for t, z, h, cc in (("BASE", 8.3, 1.0, AMBER), ("30.4849 N  76.5946 E", 6.7, 0.95, GOLD), ("RAJPURA, PUNJAB", 5.0, 1.0, CORAL)):
        g.text(t, h, (32, 206.1, z), (1, 0, 0), (0, 0, 1), cc, 2.2, 0.31 if h > 0.97 else 0.0)
    light("AREA", (32, 204.8, 6.5), 1400, AMBER, (0, -1, -0.5), (18, 4))
    g = on("n2")
    for x, y, rot in ((84, 202, 12), (92, 203, -30), (120, 201, 90), (128, 204, 70)):
        prop("car", x, y, rot, z=0.0, c=4, w=1)
    fire_barrel(g, 106, 202)
    # east: radio mast
    g = on("e2")
    mast(g, 204, 96)
    container(g, 201, 112, 0, 90, cols[1], open_=True)
    g = on("e1")
    for i, (x, y, rot, n) in enumerate(((201, 30, 90, 2), (204, 40, 90, 1), (201, -34, 90, 1))):
        for k in range(n):
            container(g, x, y, 2.6 * k, rot, cols[(i + k * 3) % 5])
    fire_barrel(g, 200, 6)
    g = on("e0")
    water_tower(g, 203, -110, 0, 1.6)
    container(g, 202, -80, 0, 90, cols[3])
    fire_barrel(g, 201, -92)
    # south: scrap and one tired sign
    g = on("s0")
    for i, (x, y, rot, n) in enumerate(((-160, -201, 0, 2), (-150, -203, 0, 1), (-100, -202, 0, 3))):
        for k in range(n):
            container(g, x, y, 2.6 * k, rot, cols[(i * 3 + k) % 5])
    g = on("s1")
    fire_barrel(g, -8, -202)
    g.surf = S_CONC
    plain(g, (44, -205), (-1, 0), 22, 0, 5.0, (0.30, 0.30, 0.33))
    plain(g, (22, -205.4), (1, 0), 22, 0, 5.0, (0.30, 0.30, 0.33))
    g.surf = S_PAINT
    collide(22, -205.4, 0, 44, -205, 5.0, "p")
    g.text("SIGNAL LOST", 1.5, (33, -204.9, 2.7), (-1, 0, 0), (0, 0, 1), VIOLET, 2.6, 0.6)
    light("AREA", (33, -203.6, 2.8), 900, VIOLET, (0, 1, -0.6), (12, 2))
    g = on("s2")
    for x, y, rot in ((96, -202, 5), (103, -204, 100), (140, -201, 160)):
        prop("car", x, y, rot, z=0.0, c=3, w=1)
    container(g, 120, -202, 0, 0, cols[0], open_=True)
    fire_barrel(g, 112, -201)
    # west: pylons and cables along the line
    for key, ys in (("w0", (-150, -100)), ("w1", (-50, 0, 50)), ("w2", (100, 150))):
        g = on(key)
        for y in ys:
            x = 206
            g.surf = S_RUST
            for sx in (-1, 1):
                g.beam((-x + sx * 1.1, y, 0), (-x + sx * 0.3, y, 17), 0.22, (0.26, 0.25, 0.26))
            for z in (12.5, 15.5):
                g.beam((-x - 3, y, z), (-x + 3, y, z), 0.18, (0.26, 0.25, 0.26))
                for sx in (-2.8, 2.8):
                    sagging_cable(g, (-x + sx, y, z - 0.2), (-x + sx, y + 50, z - 0.2), 1.6, 5)
            g.surf = S_PAINT
            collide(-x - 1.0, y - 0.3, 0, -x + 1.0, y + 0.3, 16, "p")
            light("POINT", (-x + 3, y, 5), 200, CORAL)
        fire_barrel(g, -200, ys[0] + 14)
    for _ in range(26):
        s = rs.choice("nesw")
        a, d = rs.uniform(-185, 185), rs.uniform(198.5, 209)
        if abs(a) < 13 or -127 < a < -115:
            continue
        x, y = {"n": (a, d), "s": (a, -d), "e": (d, a), "w": (-d, a)}[s]
        prop(rs.choice(("crate", "barrel", "bag", "cone")), x, y, rs.uniform(0, 90), z=0.0)


def build_ground():
    e = HALF
    blocks = [(a, c, b, d) for a, b in COLS for c, d in ROWS]
    W = WALL
    top(-W, -W, W, W, 0.0, ASPHALT, blocks, S_ASPHALT)
    dirt = (0.150, 0.140, 0.135)
    n = 12
    for q in ((-e, W, e, e), (-e, -e, e, -W), (W, -W, e, W), (-e, -W, -W, W)):
        for i in range(n):                 # split, so the light has corners to land on
            if q[2] - q[0] > q[3] - q[1]:
                a, b = q[0] + (q[2] - q[0]) * i / n, q[0] + (q[2] - q[0]) * (i + 1) / n
                top(a, q[1], b, q[3], 0.0, dirt, (), S_PAVE)
            else:
                a, b = q[1] + (q[3] - q[1]) * i / n, q[1] + (q[3] - q[1]) * (i + 1) / n
                top(q[0], a, q[2], b, 0.0, dirt, (), S_PAVE)
    lift = 0.02
    TOP.surf = S_PAINT

    def mark(x0, y0, x1, y1, c=PAINT):
        TOP.poly([(x0, y0, lift), (x1, y0, lift), (x1, y1, lift), (x0, y1, lift)], c)
    vs = [(COLS[i][1], COLS[i + 1][0]) for i in range(5)]
    hs = [(ROWS[i][1], ROWS[i + 1][0]) for i in range(5)]
    yel = (0.75, 0.50, 0.12)
    for a, b in vs:
        m = (a + b) / 2
        for y0, y1 in ROWS:
            for d in (-0.22, 0.12):
                mark(m + d, y0 + 3.5, m + d + 0.1, y1 - 3.5, yel)
            if b - a > 20:
                for lx in (m - 6.6, m + 6.6):
                    y = y0 + 4
                    while y < y1 - 5:
                        mark(lx - 0.07, y, lx + 0.07, y + 2.2)
                        y += 5
    for a, b in hs:
        m = (a + b) / 2
        for x0, x1 in COLS:
            x = x0 + 4
            while x < x1 - 5:
                mark(x, m - 0.07, x + 2.2, m + 0.07, yel)
                x += 5
    for c in (-182, 182):                  # perimeter road
        v = -160
        while v < 160:
            mark(c - 0.07, v, c + 0.07, v + 2.2, yel)
            mark(v, c * 0.986 - 0.07, v + 2.2, c * 0.986 + 0.07, yel)
            v += 5
    for a, b in vs:                        # zebra crossings on every approach
        for y in [r[0] + 0.6 for r in ROWS] + [r[1] - 3.2 for r in ROWS]:
            x = a + 0.7
            while x < b - 0.8:
                mark(x, y, x + 0.55, y + 2.6)
                x += 1.15
    for a, b in hs:
        for x in [c[0] + 0.6 for c in COLS] + [c[1] - 3.2 for c in COLS]:
            y = a + 0.7
            while y < b - 0.8:
                mark(x, y, x + 2.6, y + 0.55)
                y += 1.15
    rs = random.Random(77)
    TOP.surf = S_RUST
    for _ in range(60):                    # manholes, and gullies along the kerb
        if rs.random() < 0.5:
            a, b = rs.choice(vs)
            x, y = (a + b) / 2 + rs.uniform(-6, 6), rs.uniform(-165, 165)
        else:
            a, b = rs.choice(hs)
            x, y = rs.uniform(-170, 170), (a + b) / 2 + rs.uniform(-6, 6)
        TOP.poly([(x + 0.42 * math.cos(i * math.pi / 6), y + 0.42 * math.sin(i * math.pi / 6), lift) for i in range(12)], (0.09, 0.09, 0.10))
    for x0, x1 in COLS:
        for y0, y1 in ROWS:
            for x, y, w, d in ((x0 + 6, y0 - 0.35, 0.9, 0.35), (x1 - 7, y1 + 0.35, 0.9, 0.35), (x0 - 0.35, y1 - 6, 0.35, 0.9), (x1 + 0.35, y0 + 6, 0.35, 0.9)):
                mark(x - w / 2, y - d / 2, x + w / 2, y + d / 2, (0.03, 0.03, 0.035))
    TOP.surf = S_PAINT


def build_backdrop():
    """Skyline ring: tinted boxes, UV in window units, windows done in-shader."""
    g = Geo()
    rs = random.Random(3)
    x = -430
    while x < 420:
        y = -430
        while y < 420:
            r = max(abs(x + 12), abs(y + 12))
            on_avenue = abs(x + 12) < 24 or abs(y + 12) < 18 or abs(x + 133) < 18
            if r > 250 and math.hypot(x, y) < 440 and not on_avenue and rs.random() < 0.88:
                w, d = rs.uniform(18, 27), rs.uniform(18, 27)
                h = rs.uniform(34, 82) + max(0, 60 - abs(r - 330) * 0.5) * rs.random()
                if rs.random() < 0.12:
                    h += 55
                c = rs.choice(((0.016, 0.030, 0.085), (0.022, 0.028, 0.080), (0.013, 0.028, 0.066), (0.028, 0.028, 0.082)))
                tiers = [(x, y, x + w, y + d, 0, h)]
                if h > 80:
                    tiers.append((x + 4, y + 4, x + w - 4, y + d - 4, h, h + rs.uniform(10, 26)))
                seed = rs.random()
                for q in tiers:
                    for s in "senw":
                        p0, p1, u, n, ln = side(*q[:4], s)
                        if n[0] * (q[0] + q[2]) + n[1] * (q[1] + q[3]) > 60:
                            continue               # never seen from inside
                        nu, nv = round(ln / 3.0), round((q[5] - q[4]) / 3.6)
                        k = 1.0 + 0.55 * (n[0] * -0.5 + n[1] * -0.6)
                        cc = tuple(v * k for v in c)
                        o = math.floor(seed * 97) + "senw".index(s) * 31
                        g.poly([(*p0, q[4]), (*p1, q[4]), (*p1, q[5]), (*p0, q[5])], cc, uv=[(o, 0), (o + nu, 0), (o + nu, nv), (o, nv)], glow=(1.0, seed))
            y += 30
        x += 30
    e, o = HALF, 520             # ground beyond the lightmap
    for q in ((-o, -o, o, -e), (-o, e, o, o), (-o, -e, -e, e), (e, -e, o, e)):
        g.poly([(q[0], q[1], -0.02), (q[2], q[1], -0.02), (q[2], q[3], -0.02), (q[0], q[3], -0.02)], (0.018, 0.026, 0.055), glow=(0, 0))
    return g


# ----------------------------------------------------------- seen from afar
WIN_W = 256


def build_far(objs):
    """One mesh for every block at a distance: flat walls carrying the light
    of the finished bake, and a small map saying what each window shows."""
    ids = list(CHUNKS)
    recs = sorted((r for r in FAR), key=lambda r: -r["n"][1] if r["win"] else 1)
    x = y = shelf = 0
    texels = {(0, 0): (0, 0, 0, 0)}
    x = 1
    shelf = 1
    for r in recs:
        if not r["win"]:
            r["o"] = None
            continue
        nx, ny = r["n"]
        if x + nx > WIN_W:
            x, y, shelf = 0, y + shelf, 0
        r["o"] = (x, y)
        ww, wh = r["win"]
        for k, (cell, st) in enumerate(r["lit"]):
            texels[(x + k % nx, y + k // nx)] = (cell, min(255, round(st * 90)), round(ww * 255), round(wh * 255))
        x += nx
        shelf = max(shelf, ny)
    h = y + shelf
    px = np.zeros((h, WIN_W, 4), dtype=np.uint8)
    for (a, b), v in texels.items():
        px[b, a] = v
    with open(os.path.join(PUB, "data", "windows.bin"), "wb") as f:
        f.write(px.tobytes())
    log("far windows", WIN_W, "x", h, "for", len(texels))

    V, F, C, U0, U1 = [], [], [], [], []

    def quad(p, c, uv, id_, glow):
        i = len(V)
        V.extend(p)
        F.append((i, i + 1, i + 2, i + 3))
        C.extend(c)
        U0.extend(uv)
        U1.extend([(id_, glow)] * 4)
    for r in recs:
        res, start = BAKED[r["b"]]
        cityface = CITYFACE[r["b"]]
        nx, ny = r["n"]
        if r["win"]:
            cells = CELLS[r["b"]]

            def corner(i, j, c):
                f0 = int(cells[r["first"] + j * nx + i][0])
                return res[start[f0] + (0 if c == 0 else 1)] if c < 2 else res[start[f0 + 1] + (2 if c == 2 else 3)]
        else:
            def corner(i, j, c):
                return res[start[cityface[r["first"] + i * ny + j]] + c]
        gx, gy = max(1, round(r["w"] / 13)), max(1, round((r["z"][1] - r["z"][0]) / 11))
        gx, gy = min(gx, nx), min(gy, ny)
        xs = [round(nx * i / gx) for i in range(gx + 1)]
        ys = [round(ny * j / gy) for j in range(gy + 1)]
        ox, oy = r["o"] or (0, 0)

        def P(i, j):
            a = r["w"] * i / nx
            return (r["p"][0] + r["u"][0] * a, r["p"][1] + r["u"][1] * a, r["z"][0] + (r["z"][1] - r["z"][0]) * j / ny)
        for a, b in zip(xs, xs[1:]):
            for c, d in zip(ys, ys[1:]):
                uv = [(ox + a, oy + c), (ox + b, oy + c), (ox + b, oy + d), (ox + a, oy + d)] if r["win"] else [(0.5, 0.5)] * 4
                quad([P(a, c), P(b, c), P(b, d), P(a, d)],
                     [corner(a, c, 0), corner(b - 1, c, 1), corner(b - 1, d - 1, 2), corner(a, d - 1, 3)], uv, ids.index(r["b"]), 0.0)
    for b, p, col, st in FAR_GLOW:
        quad(p, [(*(math.sqrt(v) for v in col), 1.0)] * 4, [(0.5, 0.5)] * 4, ids.index(b), st)
    me = bpy.data.meshes.new("SM_Far")
    me.from_pydata(V, [], F)
    at = me.color_attributes.new("Albedo", "FLOAT_COLOR", "CORNER")
    at.data.foreach_set("color", np.array(C, dtype=np.float32).ravel())
    for n, u in (("UVMap", U0), ("Glow", U1)):
        me.uv_layers.new(name=n).data.foreach_set("uv", np.array(u, dtype=np.float32).ravel())
    me.materials.append(objs["back"])
    me.update()
    ob = bpy.data.objects.new("SM_Far", me)
    objs["coll"].objects.link(ob)
    log("far mesh", len(F) * 2, "tris")
    return ob


# --------------------------------------------------------- Blender plumbing
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    try:
        p = bpy.context.preferences.addons["cycles"].preferences
        p.compute_device_type = "METAL"
        p.get_devices()
        for d in p.devices:
            d.use = d.type == "METAL"
        sc.cycles.device = "GPU"
    except Exception as e:  # noqa: BLE001 - any failure just means CPU bake
        log("GPU unavailable, baking on CPU:", e)
    sc.view_settings.view_transform = "Standard"
    f = os.path.join(bpy.utils.resource_path("LOCAL"), "datafiles", "fonts", "Inter.woff2")
    if os.path.exists(f):
        Geo._font = bpy.data.fonts.load(f)
    f = os.path.join(os.path.dirname(f), "Noto Sans CJK Regular.woff2")
    if os.path.exists(f):
        Geo._cjk = bpy.data.fonts.load(f)
    w = bpy.data.worlds.new("Night")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground")
    bg.inputs[0].default_value = (0.10, 0.20, 0.52, 1)
    bg.inputs[1].default_value = 0.30


def coll(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def materials(atlas):
    city = bpy.data.materials.new("MAT_City")
    city.use_nodes = True
    nt = city.node_tree
    b = nt.nodes["Principled BSDF"]
    a = nt.nodes.new("ShaderNodeVertexColor")
    a.layer_name = "Albedo"
    b.inputs["Roughness"].default_value = 1.0
    b.inputs["Specular IOR Level"].default_value = 0.0
    nt.links.new(a.outputs["Color"], b.inputs["Base Color"])

    glow = bpy.data.materials.new("MAT_Glow")
    glow.use_nodes = True
    nt = glow.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0, 0, 0, 1)
    b.inputs["Specular IOR Level"].default_value = 0.0
    a = nt.nodes.new("ShaderNodeVertexColor")
    a.layer_name = "Albedo"
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = atlas
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    g = nt.nodes.new("ShaderNodeUVMap")
    g.uv_map = "Glow"
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
    mx.inputs["Factor"].default_value = 1.0
    nt.links.new(uv.outputs[0], t.inputs[0])
    nt.links.new(g.outputs[0], sep.inputs[0])
    nt.links.new(a.outputs["Color"], mx.inputs[6])
    nt.links.new(t.outputs["Color"], mx.inputs[7])
    nt.links.new(mx.outputs[2], b.inputs["Emission Color"])
    nt.links.new(sep.outputs[0], b.inputs["Emission Strength"])

    ground = bpy.data.materials.new("MAT_Ground")
    ground.use_nodes = True
    nt = ground.node_tree
    b = nt.nodes["Principled BSDF"]
    a = nt.nodes.new("ShaderNodeVertexColor")
    a.layer_name = "Albedo"
    b.inputs["Roughness"].default_value = 1.0
    b.inputs["Specular IOR Level"].default_value = 0.0
    nt.links.new(a.outputs["Color"], b.inputs["Base Color"])
    back = bpy.data.materials.new("MAT_Backdrop")
    body = bpy.data.materials.new("MAT_Prop")
    body.use_nodes = True
    return city, glow, ground, back, body


def add_lights(c):
    sun = bpy.data.lights.new("Moon", "SUN")
    sun.energy, sun.angle, sun.color = 0.85, math.radians(1.5), (0.42, 0.62, 1.0)
    ob = bpy.data.objects.new("Moon", sun)
    ob.rotation_euler = Vector((0.55, 0.62, -0.78)).to_track_quat("-Z", "Y").to_euler()
    c.objects.link(ob)
    for i, (kind, p, power, col, n, size, angle, blend) in enumerate(LIGHTS):
        d = bpy.data.lights.new(f"L_{i:03d}", kind)
        d.energy, d.color = power, col
        if kind == "AREA":
            d.shape, d.size, d.size_y = "RECTANGLE", max(0.2, size[0]), max(0.2, size[1])
        elif kind == "SPOT":
            d.spot_size, d.spot_blend, d.shadow_soft_size = angle, blend, 0.25
        else:
            d.shadow_soft_size = 0.3
        ob = bpy.data.objects.new(d.name, d)
        ob.location = p
        if n is not None:
            ob.rotation_euler = Vector(n).to_track_quat("-Z", "Y" if abs(n[2]) < 0.9 * Vector(n).length else "X").to_euler()
        c.objects.link(ob)


def select(obs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]


def weld_colors(me, lit, alb, passes=1, keep=0.35):
    """Average light over corners that share position, facing and paint.

    Every quad is baked on its own, so neighbours disagree by the sampling
    noise and walls look patched. Averaging hides the seams, and equal colours
    let the exporter share vertices (roughly halves the file). What noise is
    left is evened out along the edges of each flat face: `passes` rounds, in
    which neighbours count less the more they differ (`keep`, in log light),
    so shadow edges stay.
    """
    n = len(me.loops)
    vi = np.empty(n, dtype=np.int64)
    me.loops.foreach_get("vertex_index", vi)
    co = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    nor = np.empty(len(me.polygons) * 3, dtype=np.float32)
    me.polygons.foreach_get("normal", nor)
    cnt = np.empty(len(me.polygons), dtype=np.int32)
    me.polygons.foreach_get("loop_total", cnt)
    key = np.concatenate([np.round(co.reshape(-1, 3)[vi] * 200), np.round(np.repeat(nor.reshape(-1, 3), cnt, axis=0) * 8)], axis=1).astype(np.int32)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    m = inv.max() + 1
    c = np.bincount(inv, minlength=m)[:, None]
    base = np.maximum(alb, 1e-3)
    irr = lit / base
    mean = np.stack([np.bincount(inv, irr[:, i], m) for i in range(3)], axis=1) / c
    # rounded things (domes, dishes, pipes) are flat facets: share light across
    # edges that bend by less than 46 degrees, so they read as curves
    first = np.unique(inv, return_index=True)[1]
    at, face = np.unique(key[first, :3], axis=0, return_inverse=True)[1].ravel(), np.repeat(nor.reshape(-1, 3), cnt, axis=0)[first]
    order = np.argsort(at, kind="stable")
    total, count = mean.copy(), np.ones((m, 1))
    for d in range(1, 9):
        a, b = order[:-d], order[d:]
        ok = (at[a] == at[b]) & ((face[a] * face[b]).sum(axis=1) > 0.695)
        a, b = a[ok], b[ok]
        for x, y in ((a, b), (b, a)):
            for i in range(3):
                total[:, i] += np.bincount(x, mean[y, i], m)
            count[:, 0] += np.bincount(x, minlength=m)
    mean = total / count
    end = np.cumsum(cnt)
    nxt = np.arange(n) + 1
    nxt[end - 1] = end - cnt
    p = co.reshape(-1, 3)[vi]
    near = np.linalg.norm(p - p[nxt], axis=1) < 1.7
    a, b = inv[near], inv[nxt[near]]
    a, b = np.concatenate([a, b]), np.concatenate([b, a])
    for _ in range(passes):
        lum = np.log(mean.mean(axis=1) + 1e-3)
        w = np.exp(-0.5 * ((lum[a] - lum[b]) / keep) ** 2)
        tot = np.bincount(a, w, m)[:, None]
        around = np.stack([np.bincount(a, w * mean[b, i], m) for i in range(3)], axis=1)
        share = np.minimum(tot, 4) / 4 * 0.6
        mean = mean * (1 - share) + around / np.maximum(tot, 1e-6) * share
    return mean[inv] * base


def bake_vertex(obs):
    sc = bpy.context.scene
    sc.cycles.samples = 24 if QUICK else 112
    sc.render.bake.target = "VERTEX_COLORS"
    for o in obs:
        a = o.data.color_attributes.new("Bake", "FLOAT_COLOR", "CORNER")
        o.data.color_attributes.active_color = a
        o.data.color_attributes.render_color_index = list(o.data.color_attributes).index(a)
    select(obs)
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT", "COLOR"})
    log("vertex bake done")
    for o in obs:
        me = o.data
        n = len(me.loops)
        bk = np.empty(n * 4, dtype=np.float32)
        me.color_attributes["Bake"].data.foreach_get("color", bk)
        alb = np.empty(n * 4, dtype=np.float32)
        me.color_attributes["Albedo"].data.foreach_get("color", alb)
        bk, alb = bk.reshape(-1, 4), alb.reshape(-1, 4)
        # Window surrounds: corners touching the reveal sample its occlusion
        # and make flat walls look quilted, so re-derive the light there from
        # the four clean corners of the bay.
        start = np.empty(len(me.polygons), dtype=np.int32)
        me.polygons.foreach_get("loop_start", start)
        cells = CELLS[o.name]
        if len(cells):
            f0 = cells[:, 0].astype(int)
            s = [start[f0 + k] for k in range(4)]     # bottom, top, left, right
            irr = bk[:, :3] / np.maximum(alb[:, :3], 1e-3)
            bl, br = irr[s[0]], irr[s[0] + 1]
            tr, tl = irr[s[1] + 2], irr[s[1] + 3]
            mu, v0, v1 = (cells[:, i:i + 1] for i in (1, 2, 3))

            def at(u, v):
                return (bl * (1 - u) + br * u) * (1 - v) + (tl * (1 - u) + tr * u) * v
            q = {"w0v0": at(mu, v0), "w1v0": at(1 - mu, v0), "w0v1": at(mu, v1), "w1v1": at(1 - mu, v1)}
            for loop, key in ((s[0] + 2, "w1v0"), (s[0] + 3, "w0v0"), (s[1], "w0v1"), (s[1] + 1, "w1v1"),
                              (s[2] + 1, "w0v0"), (s[2] + 2, "w0v1"), (s[3], "w1v0"), (s[3] + 3, "w1v1")):
                bk[loop, :3] = q[key] * alb[loop, :3]
        # floor of sky ambient keeps corner samples buried in another
        # surface from turning into black triangles
        lit = np.maximum(bk[:, :3] * EXPOSURE, alb[:, :3] * np.array((0.022, 0.036, 0.075)))
        dim = ROOM_DIM.get(o.name[3:]) if o.name.startswith("IN_") else None
        if dim:                          # hold bright walls below white, lift corners
            lit *= dim * (lit.max(axis=1, keepdims=True) + 0.05) ** -0.35
        lit = weld_colors(me, lit, alb[:, :3], *((4, 0.7) if dim else (1, 0.35)))
        res = np.ones((n, 4), dtype=np.float32)
        res[:, :3] = np.sqrt(np.clip(lit, 0, 1))
        res[:, 3] = alb[:, 3]            # surface id
        BAKED[o.name] = (res, start)
        me.color_attributes["Bake"].data.foreach_set("color", res.ravel())
        me.color_attributes.remove(me.color_attributes["Albedo"])
        bm = bmesh.new()                 # shared corners now carry one colour
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
        bm.to_mesh(me)
        bm.free()


def bake_ground(ob, mat):
    sc = bpy.context.scene
    size = 1024 if QUICK else 2048
    im = bpy.data.images.new("T_GroundLight", size, size, float_buffer=True, is_data=True)
    nt = mat.node_tree
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = im
    nt.nodes.active = t
    sc.cycles.samples = 32 if QUICK else 128
    sc.render.bake.target = "IMAGE_TEXTURES"
    sc.render.bake.margin = 4
    select([ob])
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"})
    log("ground bake done")
    px = np.empty(size * size * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    px = px.reshape(size, size, 4)[..., :3] * EXPOSURE
    k = np.array([1, 4, 6, 4, 1], dtype=np.float32) / 16     # settle bake noise
    for ax in (0, 1, 0, 1):
        pad = np.pad(px, [(2, 2) if i == ax else (0, 0) for i in range(3)], mode="edge")
        px = sum(k[i] * np.take(pad, range(i, i + size), axis=ax) for i in range(5))
    enc = np.ones((size, size, 4), dtype=np.float32)
    enc[..., :3] = np.sqrt(np.clip(px / LM_RANGE, 0, 1))
    out = bpy.data.images.new("ground-light", size, size, is_data=True)
    out.pixels.foreach_set(enc.ravel())
    save(out, "ground-light.webp", 88)


def save(im, name, q):
    sc = bpy.context.scene
    st = sc.render.image_settings
    st.file_format, st.quality, st.color_mode = "WEBP", q, "RGB"
    os.makedirs(os.path.join(PUB, "textures"), exist_ok=True)
    im.file_format = "WEBP"
    im.filepath_raw = os.path.join(PUB, "textures", name)
    im.save(quality=q)


def export(obs, name, uv=True, normals=False, uv_bits=12):
    os.makedirs(os.path.dirname(os.path.join(PUB, "models", name)), exist_ok=True)
    select(obs)
    bpy.ops.export_scene.gltf(
        filepath=os.path.join(PUB, "models", name), export_format="GLB", use_selection=True,
        export_normals=normals, export_texcoords=uv, export_materials="EXPORT", export_image_format="NONE",
        export_vertex_color="ACTIVE", export_animations=False, export_apply=False,
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
        export_draco_position_quantization=14, export_draco_color_quantization=8, export_draco_texcoord_quantization=uv_bits)
    return os.path.getsize(os.path.join(PUB, "models", name)) / 1e6


def bounds(g):
    v = np.array(g.v)
    lo, hi = v.min(axis=0), v.max(axis=0)
    return [round(float(a), 1) for a in (lo[0], -hi[1], hi[0], -lo[1])]


# game x, z of people who stand and talk (project/src/content.js): keep clear
STANDING = ((25.4, 91.2), (-79.4, 24.6), (-94.4, 24.4), (84.6, -68.6), (89.6, 21.6), (17.2, -37.2), (131.4, -35.6), (-33.4, -15.0), (-16.4, -26.4))


def place_tech():
    """Hologram projectors by the project buildings, terminals by two guarded
    doors and way-finding totems at the stations, wherever the pavement is free."""
    def free(x, z, r):
        if not any(a + 0.7 < x < b - 0.7 for a, b in COLS) or not any(a + 0.7 < z < b - 0.7 for a, b in ROWS):
            return False
        for x0, y0, z0, x1, y1, z1, *_ in COLL:
            if y1 > 0.4 and y0 < 2.4 and x0 - r < x < x1 + r and z0 - r < z < z1 + r:
                return False
        if any(x0 - r < x < x1 + r and -y1 - r < z < -y0 + r for x0, y0, x1, y1, _ in PITS):
            return False
        return all(math.hypot(p["p"][0] - x, p["p"][2] - z) > r + (2.4 if p["k"] in ("car", "van") else 0.45) for p in PROPS) \
            and all(math.hypot(a - x, b - z) > r + 0.8 for a, b in STANDING)

    def put(kind, at, spots, r, out):
        for x, z in spots:
            if free(x, z, r):
                prop(kind, x, -z, math.degrees(math.atan2(*out(x, z))), at=at)
                log(kind, at, round(x, 1), round(z, 1))
                return
        log("no room for", kind, at)

    for key in ("institute", "sentinel", "watch", "act", "exchange", "cloud"):
        px, _, pz = POIS[key]["pos"]
        o = (px - POIS[key]["look"][0], pz - POIS[key]["look"][2])
        k = math.hypot(*o)
        o = (o[0] / k, o[1] / k)
        s = (o[1], -o[0])
        spots = lambda ds, es: [(px + s[0] * d * g + o[0] * e, pz + s[1] * d * g + o[1] * e) for d in ds for e in es for g in (1, -1)]
        put("projector", key, spots((3.8, 4.4, 5.0, 5.8, 6.6, 7.6, 8.8, 10.0), (0.4, -0.4, 1.2, 2.0, -1.2, 3.0)), 1.1, lambda x, z: o)
        if key in ("sentinel", "cloud"):
            put("terminal", key, spots((2.4, 2.8, 3.2, 3.7, 4.3, 5.0), (-0.9, -0.4, 0.2, 0.8)), 0.6, lambda x, z: o)
    for st in STATIONS:
        px, _, pz = st["pos"]
        ring = [(px + d * math.cos(t * 0.5236), pz + d * math.sin(t * 0.5236)) for d in (1.9, 2.5, 3.2, 4.0, 5.0, 6.5) for t in range(12)]
        put("terminal", "st:" + st["id"], ring, 0.65, lambda x, z: (px - x, pz - z))


def main():
    reset()
    atlas = build_atlas()
    save(atlas, "windows.webp", 88)
    small = atlas.copy()
    small.scale(1024, 1024)
    save(small, "windows-low.webp", 86)
    city, glow, ground, back, body = materials(atlas)
    glass = bpy.data.materials.new("MAT_Glass")
    if "--props" in ARGS:            # street objects only
        pobs = build_props(body, glow, coll("COL_Props"))
        log("props", round(export(pobs, "props.glb", normals=True), 2), "MB,", {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in pobs})
        return
    build_blocks()
    build_edge()
    build_rail()
    build_ground()
    furnish()
    place_tech()
    blocks = coll("COL_District")
    obs, glows, chunks = [], [], []
    panes = Geo()                    # everything that can be looked through
    for n, g in CHUNKS.items():
        c, e, t = g.split()
        k = len(panes.v)
        panes.v += t.v
        panes.f += [tuple(i + k for i in f) for f in t.f]
        for a in ("mat", "col", "uv", "glow", "sf"):
            getattr(panes, a).extend(getattr(t, a))
        CITYFACE[n] = np.cumsum(np.array(g.mat) == CITY) - 1
        obs.append(c.to_object(n, (city,), blocks, uvs=False))
        CELLS[n] = np.array(c.cells, dtype=np.float64).reshape(-1, 4)
        glows.append(e.to_object(n + "_Glow", (glow,), blocks))
        chunks.append({"id": n, "box": bounds(g), "tris": g.tris()})
    log("district", sum(c["tris"] for c in chunks), "tris,", len(ROOFS), "buildings,", len(COLL), "colliders,", len(LIGHTS), "lights,",
        len(SIGNS), "signs,", len(PROPS), "props,", len(SCREENS), "screens")
    log("tris by chunk", {c["id"]: c["tris"] for c in chunks})
    inner, lit = [], []
    for k, g in ROOMS.items():
        c, e, _ = g.split()
        CELLS["IN_" + k] = np.zeros((0, 4))
        inner.append(c.to_object("IN_" + k, (city,), blocks, uvs=False))
        lit.append(e.to_object("IN_" + k + "_Glow", (glow,), blocks))
    glass_ob = panes.to_object("SM_Glass", (glass,), blocks)
    glass_ob.hide_render = True      # light passes through it
    log("glass", panes.tris(), "tris, rooms", sum(g.tris() for g in ROOMS.values()), "tris")
    gob = TOP.to_object("SM_Ground", (ground,), blocks)
    co = np.empty(len(gob.data.vertices) * 3, dtype=np.float32)
    gob.data.vertices.foreach_get("co", co)
    li = np.empty(len(gob.data.loops), dtype=np.int32)
    gob.data.loops.foreach_get("vertex_index", li)
    uv = (co.reshape(-1, 3)[li][:, :2] + HALF) / (2 * HALF)
    gob.data.uv_layers["UVMap"].data.foreach_set("uv", uv.astype(np.float32).ravel())
    log("ground", TOP.tris(), "tris")
    sky = coll("COL_Backdrop")
    bob = build_backdrop().to_object("SM_Backdrop", (back,), sky)
    add_lights(coll("COL_BakeLights"))
    sky.hide_render = True           # the ring must not shadow the moon

    os.makedirs(os.path.join(PUB, "data"), exist_ok=True)
    if "--nobake" in ARGS:
        for o in obs + inner:        # flat preview: colours without light
            me = o.data
            a = np.empty(len(me.loops) * 4, dtype=np.float32)
            me.color_attributes["Albedo"].data.foreach_get("color", a)
            a = a.reshape(-1, 4)
            a[:, :3] = np.sqrt(np.clip(a[:, :3] * 0.4, 0, 1))
            start = np.empty(len(me.polygons), dtype=np.int32)
            me.polygons.foreach_get("loop_start", start)
            me.color_attributes["Albedo"].data.foreach_set("color", a.ravel())
            me.color_attributes["Albedo"].name = "Bake"
            BAKED[o.name] = (a, start)
    else:
        bake_vertex(obs + inner)
        bake_ground(gob, ground)
    far = build_far({"back": back, "coll": sky})

    for o in [gob, bob, glass_ob] + glows + lit:
        at = o.data.color_attributes
        a = np.empty(len(o.data.loops) * 4, dtype=np.float32)
        at["Albedo"].data.foreach_get("color", a)
        a = a.reshape(-1, 4)
        a[:, :3] = np.sqrt(np.clip(a[:, :3], 0, 1))
        at["Albedo"].data.foreach_set("color", a.ravel())
    size = [export([a, b], f"city/{a.name}.glb") for a, b in zip(obs, glows)]
    log("city", round(sum(size), 2), "MB, largest", round(max(size), 2))
    glass_ob.hide_render = False
    log("base", round(export([gob, bob, far, glass_ob], "base.glb", uv_bits=16), 2), "MB")
    size = {k: round(export([a, b], f"inside/{k}.glb"), 2) for k, a, b in zip(ROOMS, inner, lit)}
    log("rooms", size, "MB")

    pc = coll("COL_Props")
    pobs = build_props(body, glow, pc)
    log("props", round(export(pobs, "props.glb", normals=True), 2), "MB,", {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in pobs})
    pc.hide_render = True

    high = [gp((x, y, z + 3.4)) for x, y, z, q in ROOFS if z > 24 and math.hypot(x, y) > 45]
    pick = random.Random(12).sample(high, 7)
    for v in INSIDE.values():        # to game axes
        x0, y0, x1, y1 = v["room"]
        v["room"] = [round(a, 2) for a in (x0, v["z"], -y1, x1, v["z"] + v["h"], -y0)]
        v["doors"] = [{"p": gp((*c, v["z"])), "w": w} for c, w in v["doors"]]
    data = {
        "inside": INSIDE, "pits": [[round(a, 2) for a in (x0, -y1, x1, -y0, z)] for x0, y0, x1, y1, z in PITS],
        "stations": STATIONS, "lookouts": LOOKOUTS, "tech": TECH,
        "half": HALF, "wall": WALL, "edge": EDGE, "lmRange": LM_RANGE, "kerb": KERB, "chunks": chunks,
        "colliders": COLL, "signs": SIGNS, "lamps": LAMPS, "pois": POIS, "props": PROPS, "screens": SCREENS, "steam": STEAM, "flyers": FLYERS,
        "sectors": [{"id": k, "name": SECTORS[k]["name"], "at": [round(sum(b) / len(b), 1) for b in zip(*[((COLS[c][0] + COLS[c][1]) / 2, -(ROWS[r][0] + ROWS[r][1]) / 2)
                     for c in range(6) for r in range(6) if sector(c, r) == k])], "r": 26 if k == "midtown" else 0} for k in SECTORS],
        "shards": pick + [gp(p) for p in ((-121, -29, 24), (63, 87, 26), (204, 96, 37), (-160, 203, 4.6), (120, -202, 4.8))],
        "hoops": [gp(p) for p in HOOPS],
        "rings": [gp(p) for p in ((0, -88, 20), (0, -58, 25), (0, -28, 21), (0, 2, 26), (0, 32, 21), (4, 58, 25), (34, 58, 27), (61, 56, 24), (63, 28, 27), (66, 0, 23),
                                  (94, 0, 26), (119, -4, 24), (121, -32, 27), (117, -58, 24), (90, -58, 27), (60, -58, 22), (30, -58, 26))],
    }
    with open(os.path.join(PUB, "data", "district.json"), "w") as f:
        json.dump(data, f, separators=(",", ":"))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "NightWatch_District.blend"), compress=True)
    log("done")


main()
