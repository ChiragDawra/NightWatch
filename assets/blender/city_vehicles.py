"""The vehicles of NightWatch: seven kinds, each in three levels of detail.

A car is described by a handful of curves (sill, shoulder, bonnet and boot
line, plan taper, outline of the glasshouse) and `body` skins them, so every
seam, lamp and handle can be laid on the very surface it belongs to. Front is
+X, the ground is z = 0, the driver sits at +Y (left).

What the prop shader reads besides the colour convention of city_props:
    S_WHEEL, S_RIM   turned about an axle: uv = (x / 16 + .5, axle height)
    S_GLASS          colour = the cabin behind it, see `cabin`
"""

import math

import numpy as np

from city_core import AMBER, GLOW, S_ASPHALT, S_METAL, S_PAINT, S_PAVE, S_PLASTER, S_SLAB

S_GLASS = S_ASPHALT
S_WHEEL, S_RIM = S_PAVE, S_SLAB     # ids no street object uses otherwise
TINT = (1.0, 1.0, 1.0)
BLACK = (0.020, 0.022, 0.027)
TRIM = (0.034, 0.036, 0.042)        # unpainted plastic
WELL = (0.008, 0.008, 0.010)
RUBBER = (0.026, 0.026, 0.030)
CHROME = (0.42, 0.44, 0.48)
PLATE = (0.46, 0.45, 0.40)
STRIPE = (0.10, 0.26, 0.42)
WHITE_LED = (0.92, 0.95, 1.0)
RED_LED = (1.0, 0.035, 0.03)
CYAN_LED = (0.10, 0.85, 1.0)
ACROSS = (-1, -0.72, -0.4, 0, 0.4, 0.72, 1)


def curve(pts):
    """Smooth interpolation through (x, value) that never overshoots."""
    p = np.array(sorted(pts), dtype=float)
    x, y = p[:, 0], p[:, 1]
    d = np.diff(y) / np.diff(x)
    m = np.concatenate(([d[0]], [0 if a * b <= 0 else 2 * a * b / (a + b) for a, b in zip(d, d[1:])], [d[-1]]))

    def f(q):
        q = min(max(q, x[0]), x[-1])
        i = min(int(np.searchsorted(x, q, side="right")) - 1, len(d) - 1)
        h = x[i + 1] - x[i]
        t = (q - x[i]) / h
        return float((2 * t**3 - 3 * t**2 + 1) * y[i] + (t**3 - 2 * t**2 + t) * h * m[i] + (3 * t**2 - 2 * t**3) * y[i + 1] + (t**3 - t**2) * h * m[i + 1])
    return f


def cabin(x, z, kind):
    """Colour of a pane: where the front seats are and what kind of cabin."""
    return (x / 16 + 0.5, z / 4, kind)


def sheet(g, rows, col, out, mat=0, glow=(0.0, 0.0)):
    """Quads between rows of points, turned to face `out`: a direction, or a
    function of the middle of a quad. col: a colour, or a function of (row,
    column) giving None, a colour, or a colour and a surface."""
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        for j in range(len(a) - 1):
            q = [a[j], a[j + 1], b[j + 1], b[j]]
            pts = [p for k, p in enumerate(q) if math.dist(p, q[k - 1]) > 1e-4]
            if len(pts) < 3:
                continue
            c = col(i, j) if callable(col) else col
            if c is None:
                continue
            if isinstance(c[0], tuple):
                c, g.surf = c
            v = np.array(pts)
            n = np.cross(v[1] - v[0], v[2] - v[0]) + (np.cross(v[2] - v[0], v[3] - v[0]) if len(v) > 3 else 0)
            if np.linalg.norm(n) < 1e-9:
                continue
            o = out(v.mean(axis=0)) if callable(out) else out
            g.poly(pts if float(np.dot(n, o)) > 0 else pts[::-1], c, mat, glow=glow)


# ---------------------------------------------------------------------- wheels
def wheel(g, x, y, s, r, lod, style="five", w=0.23):
    """Tyre with a rounded shoulder, rim, spokes, brake disc; s: side it faces."""
    n = (26, 14, 8)[lod]
    uv = [(x / 16 + 0.5, r)] * 40

    def ring(rad, d):
        return [(x + rad * math.cos(2 * math.pi * i / n), y + s * d, r + rad * math.sin(2 * math.pi * i / n)) for i in range(n)]

    def skin(prof, col, surf):
        g.surf = surf
        rings = [ring(*p) for p in prof]
        for a, b in zip(rings, rings[1:]):
            for i in range(n):
                j = (i + 1) % n
                q = [a[i], a[j], b[j], b[i]]
                g.poly(q if s < 0 else q[::-1], col, uv=uv[:4])

    def disc(rad, d, col, surf):
        g.surf = surf
        q = ring(rad, d)
        g.poly(q if s < 0 else q[::-1], col, uv=uv[:n])
    h = w / 2
    if lod == 2:
        skin([(r, -h), (r, h)], RUBBER, S_WHEEL)
        disc(r, h, RUBBER, S_WHEEL)
        disc(r * 0.66, h + 0.012, (0.20, 0.21, 0.23), S_RIM)
        return
    if lod == 1:
        skin([(r, -h), (r, h * 0.7), (r * 0.93, h), (r * 0.70, h)], RUBBER, S_WHEEL)
    else:
        skin([(r * 0.7, -h), (r * 0.95, -h), (r, -h * 0.72), (r, h * 0.72), (r * 0.965, h * 0.94), (r * 0.86, h * 1.04), (r * 0.72, h)], RUBBER, S_WHEEL)
        # grooves in the tread show that the wheel turns
        for i in range(0, n, 2):
            a = 2 * math.pi * (i + 0.5) / n
            c, d = math.cos(a), math.sin(a)
            q = [(x + r * 1.003 * c - t * d, y + s * e, r + r * 1.003 * d + t * c) for t, e in ((-0.012, -h * 0.66), (0.012, -h * 0.66), (0.012, h * 0.66), (-0.012, h * 0.66))]
            g.poly(q if s > 0 else q[::-1], WELL, uv=uv[:4])
    rim = r * 0.715
    skin([(rim, h), (rim * 0.985, h + 0.008), (rim * 0.93, h * 0.86), (rim * 0.90, h * 0.25)], (0.20, 0.205, 0.225), S_RIM)
    disc(rim * 0.90, h * 0.25, WELL, S_WHEEL)
    if lod == 0:
        disc(rim * 0.62, h * 0.34, (0.17, 0.17, 0.18), S_RIM)              # brake
    d0, d1 = h * 0.72, h * 0.93

    def spoke(a, half0, half1, col, r0=0.10, r1=0.94):
        c, d = math.cos(a), math.sin(a)

        def at(u, v, e):
            return (x + rim * (u * c - v * d), y + s * e, r + rim * (u * d + v * c))
        g.surf = S_RIM
        q = [at(r0, -half0, d1), at(r1, -half1, d0), at(r1, half1, d0), at(r0, half0, d1)]
        g.poly(q if s < 0 else q[::-1], col, uv=uv[:4])
        if lod == 0:
            for sg in (-1, 1):
                q = [at(r0, sg * half0, d1), at(r1, sg * half1, d0), at(r1, sg * half1, d0 - 0.05), at(r0, sg * half0, d1 - 0.05)]
                g.poly(q if (s < 0) == (sg > 0) else q[::-1], tuple(k * 0.5 for k in col), uv=uv[:4])
    if style == "aero":                 # a closed cover with three blades
        disc(rim * 0.95, d0 - 0.004, (0.15, 0.155, 0.17), S_RIM)
        for k in range(3):
            spoke(2 * math.pi * k / 3 + 0.4, 0.05, 0.13, (0.22, 0.225, 0.245), 0.22, 0.92)
    elif style == "steel":              # a pressed cap with slots
        disc(rim * 0.95, d0 - 0.004, (0.17, 0.175, 0.19), S_RIM)
        for k in range(8):
            spoke(2 * math.pi * k / 8, 0.035, 0.06, WELL, 0.52, 0.80)
    elif style == "ten":
        for k in range(10):
            spoke(2 * math.pi * k / 10, 0.045, 0.055, (0.24, 0.245, 0.265))
    else:
        for k in range(5):
            for t in (-0.13, 0.13):
                spoke(2 * math.pi * k / 5 + t, 0.05, 0.045, (0.25, 0.255, 0.275))
    hub = [(x + rim * 0.17 * math.cos(math.pi * i / 4), y + s * (d1 + 0.006), r + rim * 0.17 * math.sin(math.pi * i / 4)) for i in range(8)]
    g.surf = S_RIM
    g.poly(hub if s < 0 else hub[::-1], (0.10, 0.10, 0.11), uv=uv[:8])


def well(g, edge, x, r, s, depth):
    """The dark hollow behind a wheel arch."""
    g.surf = S_PLASTER
    back = [(p[0], p[1] - s * depth, p[2]) for p in edge]
    sheet(g, [edge, back], WELL, lambda c: (x - c[0], 0, r - c[2]))
    g.poly(back if s > 0 else back[::-1], WELL)


# ------------------------------------------------------------------------ body
class Shell:
    """The painted surface of a car, as functions."""

    PROF = staticmethod(curve([(0, 0.915), (0.10, 0.955), (0.30, 0.975), (0.58, 0.997), (0.70, 1.0), (0.77, 0.984), (0.90, 0.972), (1.0, 0.945)]))

    def __init__(self, c):
        self.__dict__.update(c)
        self.fs, self.fb, self.fd = curve(self.sill), curve(self.belt), curve(self.deck)
        self.arches = [(x, self.r + self.gap) for x in self.axles]

    def width(self, x):
        k = 1.0
        for d, c, e in ((x - (self.x1 - self.cf), self.cf, self.ef), ((self.x0 + self.cr) - x, self.cr, self.er)):
            if d > 0:
                k *= 1 - e * min(1, d / c) ** 2.7
        return self.w * k

    def y(self, x, z):
        lo, hi = self.fs(x), self.fb(x)
        return self.width(x) * Shell.PROF((z - lo) / (hi - lo))

    def warp(self, x, y, z):
        """Lean of nose and tail, seen from the side."""
        for end, d, c, k in ((1, x - (self.x1 - self.cf), self.cf, self.nose), (-1, (self.x0 + self.cr) - x, self.cr, self.tail)):
            if d > 0:
                t = (d / c) ** 2
                h = (z - self.fs(x)) / max(0.1, self.fd(x) - self.fs(x))
                x -= end * t * (k[0] * max(0, h - 0.42) ** 1.4 * 2.2 + k[1] * max(0, 0.34 - h) * 2.2)
        return (x, y, z)

    def side(self, x, z, s, off=0.0):
        return self.warp(x, s * (self.y(x, z) + off), z)

    def cap(self, u, z, end, off=0.0):
        """Point on the flat of the nose (end 1) or tail (-1); u runs -1..1."""
        x = self.x1 if end > 0 else self.x0
        w = self.y(x, z)
        return (self.warp(x, u * w, z)[0] + end * (off + self.bulge * (1 - u * u)), u * w, z)

    def top(self, x, k, s, off=0.0):
        """Bonnet and boot: k 0 at the shoulder, 1 on the centre line."""
        zb, zd = self.fb(x), self.fd(x)
        z = zb + (zd - zb) * (1 - (1 - k) ** 2.4) + off
        return self.warp(x, s * self.width(x) * 0.945 * (1 - k), z)

    def corner(self, y0, back, end, n=5):
        """A path from y0 on the nose or tail, round the corner, `back` metres along."""
        ze = self.x1 if end > 0 else self.x0
        out = [lambda s, z, off, u=y0 + (1 - y0) * i / (n - 1): self.cap(s * u, z, end, off) for i in range(n)]
        return out + [lambda s, z, off, q=ze - end * back * i / (n - 1): self.side(q, z, s, off) for i in range(1, n)]


def body(g, c, lod):
    b = Shell(c)
    clad = c.get("clad")
    # stations: even ones, and those that follow the wheel arches
    xs = set(np.round(np.linspace(b.x0, b.x1, (26, 13, 7)[lod]), 4))
    k = (12, 7, 3)[lod]
    for x, a in b.arches:
        xs = {q for q in xs if abs(q - x) > a + 0.02}
        xs |= {round(x + a * math.cos(math.pi * i / k), 4) for i in range(k + 1)}
    for e in ((b.x1 - 0.06, b.x1 - 0.15, b.x0 + 0.06, b.x0 + 0.15) if lod == 0 else (b.x1 - 0.12, b.x0 + 0.12)):
        xs.add(round(e, 4))
    xs = sorted(xs)

    def floor(x):
        for ax, a in b.arches:
            if abs(x - ax) < a - 1e-3:
                return b.r + math.sqrt(a * a - (x - ax) ** 2)
        return b.fs(x)
    fr = ([0, 0.10, 0.22, 0.42, 0.62, 0.70, 0.77, 0.90, 1.0], [0, 0.12, 0.45, 0.70, 0.77, 1.0], [0, 0.7, 1.0])[lod]
    skirt = 0.22 if clad else 0.12

    def paint(f):
        return (TRIM, S_PLASTER) if f <= skirt else (TINT, S_PAINT)
    for s in (-1, 1):
        rows = []
        for x in xs:
            lo, hi = b.fs(x), b.fb(x)
            rows.append([b.side(x, max(lo + (hi - lo) * f, floor(x)), s) for f in fr])
        sheet(g, rows, lambda i, j: paint(fr[j + 1]), (0, s, 0))
        # bonnet and boot, and the ledge the windows stand on
        ks = ([0, 0.05, 0.13, 0.32, 0.6, 1.0], [0, 0.06, 0.3, 1.0], [0, 0.12, 1.0])[lod]
        rows = [[b.top(x, q, s) for q in ks] for x in xs]
        g.surf = S_PAINT
        sheet(g, rows, lambda i, j: None if c["house"][3][0] + 0.10 < xs[i] and xs[i + 1] < c["house"][0][0] - 0.16 and ks[j] > 0.12 else TINT, (0, 0, 1))
        for x, a in b.arches:
            pts = [(x + a * math.cos(math.pi * i / k), b.r + a * math.sin(math.pi * i / k)) for i in range(k + 1)]
            pts = [(x + a, b.fs(x + a)), *pts, (x - a, b.fs(x - a))]
            edge = [b.side(px, pz, s) for px, pz in pts]
            well(g, edge, x, b.r, s, 0.30)
            if clad and lod < 2:
                g.surf = S_PLASTER
                ring = [b.side(x + (px - x) * 1.13, b.r + (pz - b.r) * (1.13 if pz > b.r else 1), s, 0.014) for px, pz in pts]
                sheet(g, [[(p[0], p[1] + s * 0.014, p[2]) for p in edge], ring], TRIM, (0, s, 0))
    # nose and tail
    us = ([-1, -0.86, -0.62, -0.3, 0, 0.3, 0.62, 0.86, 1], [-1, -0.6, 0, 0.6, 1], [-1, 0, 1])[lod]
    for end in (1, -1):
        x = b.x1 if end > 0 else b.x0
        lo, hi = b.fs(x), b.fb(x)
        sheet(g, [[b.cap(u, lo + (hi - lo) * f, end) for u in us] for f in fr], lambda i, j: paint(fr[i + 1]), (end, 0, 0))
        g.surf = S_PAINT
        crown = [b.warp(x, u * b.width(x) * 0.945, hi + (b.fd(x) - hi) * (1 - abs(u) ** 2.4)) for u in us]
        sheet(g, [[b.cap(u, hi, end) for u in us], crown], TINT, (end, 0, 1))
    g.surf = S_PLASTER                  # floor
    a, z = b.w * 0.72, b.fs(0) + 0.03
    g.poly([(b.x0 + 0.2, -a, z), (b.x0 + 0.2, a, z), (b.x1 - 0.2, a, z), (b.x1 - 0.2, -a, z)], WELL)
    return b


def outline(ctrl, m):
    """Points along a line through ctrl with rounded corners, and how far along."""
    p = [np.array(q, dtype=float) for q in ctrl]
    seg = [np.linalg.norm(b - a) for a, b in zip(p, p[1:])]
    tan = []
    for i in range(len(p)):
        a, b = p[max(0, i - 1)], p[min(len(p) - 1, i + 1)]
        d = (b - a) / np.linalg.norm(b - a)
        tan.append((d, seg[max(0, i - 1)], seg[min(len(seg) - 1, i)]))
    line, zone = [], []
    for i in range(len(seg)):
        for j in range(m):
            t = j / m
            k = min(seg[i], 1.0)
            t0, t1 = tan[i][0] * min(k, tan[i][1] * 1.4), tan[i + 1][0] * min(k, tan[i + 1][2] * 1.4)
            line.append((2 * t**3 - 3 * t**2 + 1) * p[i] + (t**3 - 2 * t**2 + t) * t0 + (3 * t**2 - 2 * t**3) * p[i + 1] + (t**3 - t**2) * t1)
            zone.append((i + t) / len(seg))
    return [*line, p[-1]], [*zone, 1.0]


def house(g, b, c, lod):
    """Windscreen, roof, rear screen, side windows with their pillars."""
    (ax, az), (bx, bz), (cx, cz), (dx, dz) = c["house"]
    pane = cabin(*c["seat"], c.get("kind", 0.0))
    top_z = max(bz, cz) + c.get("dome", 0.045)
    line, zone = outline([(ax, az), ((ax + bx) / 2 + 0.03, (az + bz) / 2 + 0.028), (bx, bz), ((bx + cx) / 2, top_z), (cx, cz), ((cx + dx) / 2 - 0.02, (cz + dz) / 2 + 0.03), (dx, dz)], (4, 2, 1)[lod])
    zb = b.fb((ax + dx) / 2)
    blind = c.get("blind")

    def half(x, z):
        yb = b.width(min(max(x, dx), ax)) * 0.945 - 0.012
        k = min(1, max(0, (z - zb) / (top_z - 0.04 - zb)))
        return yb + (c["roof"] - yb) * k ** 1.12

    def sweep(t):                       # screens curve back towards the pillars
        return -0.13 * max(0, 1 - t * 3) ** 0.8 if t < 0.34 else c.get("wrap", 0.10) * max(0, t * 3 - 2) ** 0.8
    vs = ([-1, -0.925, -0.5, 0, 0.5, 0.925, 1], [-1, -0.91, 0, 0.91, 1], [-1, 0, 1])[lod]
    rows, edge = [], []
    for (x, z), t in zip(line, zone):
        y = half(x, z)
        rows.append([(x + sweep(t) * v * v, y * v, z + 0.030 * (1 - v * v) * (1 if 0.3 < t < 0.7 else 0.4)) for v in vs])
        edge.append((x + sweep(t), z))

    def over(i, j):
        t = (zone[i] + zone[i + 1]) / 2
        if lod < 2 and j in (0, len(vs) - 2):
            return (TINT, S_PAINT)
        if t < 0.325 or (t > 0.675 and not blind):
            return (pane, S_GLASS)
        if c.get("glassroof") and 0.36 < t < 0.64:
            return ((0.012, 0.013, 0.017), S_PAINT)
        return (TINT, S_PAINT)
    sheet(g, rows, over, lambda q: (q[0] - (bx + cx) / 2 if abs(q[0] - (bx + cx) / 2) > (bx - cx) / 2 else 0, 0, q[2] - zb + 0.1))
    # sides: from the shoulder up to the outline
    top = curve(list({round(x, 4): z for x, z in edge}.items()))
    front, rear = max(e[0] for e in edge), min(e[0] for e in edge)
    marks = c["pillars"]
    st = set(np.round(np.linspace(rear, front, (17, 9, 5)[lod]), 4)) | {round(q, 4) for p in marks for q in p[:2]} | {round(e[0], 4) for e in edge}
    if lod == 0:
        st |= {round(q, 4) for q in (front - 0.05, front - 0.12, rear + 0.05, rear + 0.12)}
    st = sorted(q for q in st if rear <= q <= front)
    rail = 0.062
    for s in (-1, 1):
        rows = []
        for x in st:
            z0 = b.fb(min(max(x, dx), ax)) - 0.012
            z1 = max(top(x), z0)
            a = min(z0 + 0.034, z1)
            slope = min(0.16, rail * math.hypot(1, (top(min(x + 0.03, front)) - top(max(x - 0.03, rear))) / 0.06)) if lod < 2 else 0
            d = max(a, z1 - slope)
            zs = (z0, a, (a + d) / 2, d, z1) if lod == 0 else (z0, a, d, z1) if lod == 1 else (z0, d, z1)
            rows.append([(x, s * half(x, z), z) for z in zs])

        def col(i, j):
            mid = (st[i] + st[i + 1]) / 2
            if blind and mid < blind:
                return (TINT, S_PAINT)
            if j == 0 and lod < 2:
                return (CHROME, S_METAL) if c.get("chrome") else (BLACK, S_PAINT)
            if j == len(rows[0]) - 2 and lod < 2:
                return (TINT, S_PAINT)
            for lo, hi, kind in marks:
                if lo < mid < hi:
                    return (TINT if kind == "body" else BLACK, S_PAINT)
            return (pane, S_GLASS)
        sheet(g, rows, col, (0, s, 0))
    return half


def seam(g, b, s, x0, z0, x1, z1, w=0.009, n=7, off=0.0035):
    """A shut line on the flank."""
    h = math.hypot(x1 - x0, z1 - z0)
    ux, uz = -(z1 - z0) / h * w / 2, (x1 - x0) / h * w / 2
    g.surf = S_PLASTER
    pts = [(x0 + (x1 - x0) * i / n, z0 + (z1 - z0) * i / n) for i in range(n + 1)]
    sheet(g, [[b.side(x + ux, z + uz, s, off), b.side(x - ux, z - uz, s, off)] for x, z in pts], WELL, (0, s, 0))


def strip(g, path, s, end, lo, hi, off, col, mat=0, glow=(0.0, 0.0)):
    """A band along a path round a corner, between heights lo and hi."""
    n = max(1, len(path) - 1)

    def at(f, i):
        return f(i / n) if callable(f) else f
    g.surf = S_PAINT
    sheet(g, [[p(s, at(lo, i), off), p(s, at(hi, i), off)] for i, p in enumerate(path)], col, (end, s, 0), mat, glow)


def mirror(g, b, half, x, z, s, lod):
    y = half(x, z) + 0.115
    if lod:
        a, d = sorted((s * (y - 0.10), s * (y + 0.10)))
        g.surf = S_PAINT
        g.box(x - 0.05, a, z - 0.06, x + 0.07, d, z + 0.06, TINT)
        return
    rings = []
    for i in range(7):
        t = -1 + i / 3
        k = max(0.0, 1 - abs(t) ** 2.8) ** 0.5
        rings.append([(x + 0.085 * k * math.cos(a) * (0.6 if math.cos(a) < 0 else 1), s * (y + 0.105 * t), z + 0.068 * k * math.sin(a)) for a in [math.pi * q / 5 for q in range(11)]])
    g.surf = S_PAINT
    sheet(g, rings, TINT, lambda c: (c[0] - x, c[1] - s * y, c[2] - z))
    g.surf = S_METAL
    q = [(x - 0.054, s * (y + 0.080 * u), z + 0.048 * v) for u, v in ((-1, -0.7), (-0.8, -1), (0.8, -1), (1, -0.6), (1, 0.7), (0.8, 1), (-0.8, 1), (-1, 0.8))]
    g.poly(q[::-1] if s > 0 else q, (0.30, 0.32, 0.36))
    g.surf = S_PLASTER
    g.beam((x + 0.02, s * (half(x, z - 0.07) - 0.01), z - 0.075), (x + 0.02, s * (y - 0.03), z - 0.035), 0.035, TRIM)


def details(g, b, c, half, lod):
    n = (5, 3, 2)[lod]
    x1, x0 = b.x1, b.x0
    h1, h0 = c["lamp"], c["tail_lamp"]          # low, high, inner edge, metres round the corner
    for s in (-1, 1):
        path = b.corner(h1[2], h1[3], 1, n)
        strip(g, path, s, 1, lambda t: h1[0] + (h1[1] - h1[0]) * 0.42 * t ** 1.5, h1[1], 0.006, (0.05, 0.055, 0.065))
        strip(g, path[: n + (2 if lod == 0 else 0)], s, 1, h1[1] - 0.026, h1[1] - 0.008, 0.011, WHITE_LED, GLOW, (5.0, 0.0))
        if lod == 0:                            # two projectors under the light line
            for u in (h1[2] + 0.13, h1[2] + 0.33):
                zc = (h1[0] + h1[1]) / 2 - 0.012
                q = [b.cap(s * (u + 0.042 * math.cos(a)), zc + 0.030 * math.sin(a), 1, 0.012) for a in [math.pi * i / 5 for i in range(10)]]
                g.poly(q if s > 0 else q[::-1], WHITE_LED, GLOW, glow=(7.5, 0.0))
        elif lod == 1:
            strip(g, path[1:3], s, 1, h1[0] + 0.02, h1[1] - 0.035, 0.010, WHITE_LED, GLOW, (6.0, 0.0))
        path = b.corner(h0[2], h0[3], -1, n)
        strip(g, path, s, -1, h0[0], h0[1], 0.006, (0.10, 0.008, 0.010))
        strip(g, path, s, -1, h0[1] - 0.030, h0[1] - 0.008, 0.011, RED_LED, GLOW, (3.6, 0.0))
        if lod == 0:
            strip(g, path[:n], s, -1, h0[0] + 0.010, h0[0] + 0.026, 0.011, RED_LED, GLOW, (2.2, 0.0))
    if lod == 2:
        return
    if c.get("lightbar"):                       # one line of light across the tail
        sheet(g, [[b.cap(u, z, -1, 0.010) for u in [q * h0[2] for q in ACROSS]] for z in (h0[1] - 0.026, h0[1] - 0.010)], RED_LED, (-1, 0, 0), GLOW, (2.6, 0.0))
    if c.get("nosebar"):
        sheet(g, [[b.cap(u, z, 1, 0.010) for u in [q * h1[2] for q in ACROSS]] for z in (h1[1] - 0.020, h1[1] - 0.010)], c["nosebar"], (1, 0, 0), GLOW, (2.0, 0.0))

    def panel(u, z0, z1, end, off, col, surf=S_PLASTER, k=1.0):
        g.surf = surf
        sheet(g, [[b.cap(q * u * k, z0, end, off) for q in ACROSS], [b.cap(q * u, z1, end, off) for q in ACROSS]], col, (end, 0, 0))
    lo = b.fs(x1)
    if c.get("grille"):
        z0, z1, u = c["grille"]
        panel(u, z0, z1, 1, 0.005, WELL, k=0.9)
        for i in range(5 if lod == 0 else 0):
            z = z0 + (z1 - z0) * (i + 0.5) / 5
            panel(u * 0.97, z - 0.006, z + 0.006, 1, 0.012, CHROME if c.get("chrome") else (0.10, 0.105, 0.115), S_METAL)
    panel(0.62, lo + 0.045, lo + 0.125, 1, 0.007, WELL, k=0.94)
    panel(0.24, lo + 0.135, lo + 0.235, 1, 0.018, PLATE, S_PAINT)
    z = c.get("plate", h0[0] - 0.17)
    panel(0.36, z - 0.02, z + 0.15, -1, 0.004, TRIM)
    panel(0.24, z + 0.005, z + 0.115, -1, 0.012, PLATE, S_PAINT)
    panel(0.66, b.fs(x0) + 0.03, b.fs(x0) + 0.11, -1, 0.006, WELL)
    for s in (-1, 1):
        mirror(g, b, half, *c["mirror"], s, lod)
    if lod:
        return
    for s in (-1, 1):                           # shut lines, handles, a line of light along the sill
        for x, lean in c["seams"]:
            lo = b.fs(x) + 0.10
            for ax, a in b.arches:
                if abs(x - ax) < a:
                    lo = b.r + math.sqrt(a * a - (x - ax) ** 2) + 0.01
            seam(g, b, s, x, lo, x + lean, b.fb(x))
        for x in c["handles"]:
            z = b.fb(x) - 0.115
            g.surf = S_METAL if c.get("chrome") else S_PAINT
            rows = [[b.side(q, z + e, s, o) for e, o in ((-0.013, 0.002), (-0.011, 0.020), (0.011, 0.020), (0.013, 0.002))] for q in (x, x + 0.02, x + 0.17, x + 0.19)]
            sheet(g, rows, CHROME if c.get("chrome") else TINT, (0, s, 0))
        if c.get("sill_line"):
            xa, xb = b.axles[0] + b.r + b.gap + 0.06, b.axles[1] - b.r - b.gap - 0.06
            z = b.fs(0) + 0.075
            sheet(g, [[b.side(xa + (xb - xa) * i / 6, z + e, s, 0.006) for e in (-0.004, 0.004)] for i in range(7)], c["sill_line"], (0, s, 0), GLOW, (1.3, 0.0))
    if c.get("charge"):                         # the charge flap, with a small ring of light
        x, z, s = c["charge"]
        sheet(g, [[b.side(x + r * math.cos(a), z + r * math.sin(a), s, 0.006) for r in (0.050, 0.058)] for a in [math.pi * i / 7 for i in range(15)]], CYAN_LED, (0, s, 0), GLOW, (1.8, 0.0))
    ax, az = c["house"][0]                      # bonnet lines, wipers, aerial
    for s in (-1, 1):
        g.surf = S_PLASTER
        rows = [[b.top(ax - 0.05 + (x1 - 0.16 - ax) * i / 5, 0.10 + 0.004 * e, s, 0.003) for e in (-1, 1.6)] for i in range(6)]
        sheet(g, rows, WELL, (0, 0, 1))
        g.beam((ax - 0.02, s * 0.05 + 0.12, az + 0.022), (ax - 0.24, s * 0.47 + 0.12, az + 0.105), 0.012, WELL)
    if not c.get("blind") and c.get("kind") != 0.8:
        cx, cz = c["house"][2]
        g.surf = S_PAINT
        g.prism([(cx + 0.02, cz + 0.035), (cx + 0.24, cz + 0.045), (cx + 0.07, cz + 0.115), (cx + 0.03, cz + 0.11)], -0.012, 0.012, TINT)


# ----------------------------------------------------------------------- fleet
CARS = {
    # long, low, black car: chrome waistline, thin lamps
    "Sedan": dict(x0=-2.42, x1=2.42, w=0.945, r=0.345, gap=0.045, axles=(-1.47, 1.46), cf=0.62, cr=0.62, ef=0.30, er=0.24, nose=(0.22, 0.10), tail=(0.12, 0.10), bulge=0.035,
                  sill=[(-2.42, 0.34), (-1.9, 0.24), (0, 0.20), (1.9, 0.22), (2.42, 0.27)], belt=[(-2.42, 0.93), (-1.4, 0.96), (0, 0.925), (1.2, 0.865), (2.0, 0.78), (2.42, 0.69)],
                  deck=[(-2.42, 0.97), (-1.7, 1.045), (0, 1.02), (1.05, 0.985), (1.9, 0.87), (2.42, 0.73)], house=[(1.12, 0.965), (0.30, 1.385), (-0.72, 1.385), (-1.78, 1.030)], roof=0.565, seat=(-0.02, 1.13),
                  pillars=[(-1.95, -1.42, "body"), (-0.30, -0.21, "black"), (0.72, 0.76, "black")], seams=[(0.92, 0.02), (-0.27, 0.0), (-1.10, -0.10)], handles=[-0.20, -1.12], mirror=(0.60, 1.02),
                  lamp=(0.555, 0.655, 0.50, 0.34), tail_lamp=(0.78, 0.885, 0.42, 0.30), lightbar=True, grille=(0.36, 0.61, 0.40), chrome=True, glassroof=True, wheel="ten"),
    # small upright hatchback
    "Hatch": dict(x0=-1.98, x1=2.02, w=0.895, r=0.315, gap=0.05, axles=(-1.24, 1.28), cf=0.62, cr=0.40, ef=0.34, er=0.20, nose=(0.20, 0.08), tail=(0.05, 0.08), bulge=0.05,
                  sill=[(-1.98, 0.34), (-1.5, 0.23), (0, 0.20), (1.5, 0.22), (2.02, 0.28)], belt=[(-1.98, 0.98), (-1.2, 0.98), (0, 0.92), (1.0, 0.88), (1.7, 0.83), (2.02, 0.77)],
                  deck=[(-1.98, 1.00), (-1.5, 1.02), (0, 1.00), (0.95, 0.99), (1.65, 0.91), (2.02, 0.81)], house=[(1.06, 0.975), (0.34, 1.44), (-1.36, 1.43), (-1.90, 1.005)], roof=0.585, seat=(0.05, 1.18),
                  pillars=[(-2.1, -1.36, "body"), (-0.34, -0.26, "black"), (0.68, 0.72, "black")], seams=[(0.88, 0.02), (-0.31, 0.0), (-1.02, -0.08)], handles=[-0.24, -1.02], mirror=(0.58, 1.04),
                  lamp=(0.60, 0.735, 0.52, 0.34), tail_lamp=(0.76, 0.95, 0.60, 0.20), grille=(0.42, 0.56, 0.44), wheel="five", wrap=0.06),
    # tall five-door that works as the city cab
    "Cab": dict(x0=-2.26, x1=2.28, w=0.93, r=0.355, gap=0.055, axles=(-1.36, 1.42), cf=0.60, cr=0.46, ef=0.30, er=0.20, nose=(0.16, 0.12), tail=(0.06, 0.10), bulge=0.04,
                sill=[(-2.26, 0.42), (-1.8, 0.30), (0, 0.26), (1.8, 0.29), (2.28, 0.34)], belt=[(-2.26, 1.06), (-1.3, 1.08), (0, 1.03), (1.1, 0.99), (1.9, 0.94), (2.28, 0.87)],
                deck=[(-2.26, 1.08), (-1.8, 1.10), (0, 1.10), (1.1, 1.10), (1.85, 1.02), (2.28, 0.91)], house=[(1.22, 1.085), (0.48, 1.60), (-1.52, 1.60), (-2.14, 1.09)], roof=0.605, seat=(0.10, 1.32),
                pillars=[(-2.4, -1.62, "body"), (-0.32, -0.23, "black"), (0.84, 0.88, "black"), (-1.14, -1.08, "black")], seams=[(1.02, 0.02), (-0.28, 0.0), (-1.10, -0.04)], handles=[-0.21, -1.10], mirror=(0.74, 1.17),
                lamp=(0.70, 0.835, 0.50, 0.36), tail_lamp=(0.84, 1.03, 0.62, 0.22), grille=(0.44, 0.68, 0.46), clad=True, wheel="steel", wrap=0.07),
    # electric crossover: closed nose, light line, flush wheels
    "Ev": dict(x0=-2.30, x1=2.32, w=0.94, r=0.36, gap=0.04, axles=(-1.44, 1.46), cf=0.72, cr=0.56, ef=0.34, er=0.26, nose=(0.26, 0.10), tail=(0.12, 0.10), bulge=0.05,
               sill=[(-2.30, 0.38), (-1.8, 0.26), (0, 0.21), (1.8, 0.24), (2.32, 0.30)], belt=[(-2.30, 1.02), (-1.3, 1.02), (0, 0.955), (1.2, 0.90), (1.9, 0.82), (2.32, 0.72)],
               deck=[(-2.30, 1.06), (-1.7, 1.08), (0, 1.05), (1.2, 1.03), (1.9, 0.91), (2.32, 0.76)], house=[(1.34, 0.995), (0.36, 1.475), (-0.92, 1.47), (-2.06, 1.085)], roof=0.575, seat=(0.04, 1.21),
               pillars=[(-2.3, -1.62, "body"), (-0.30, -0.22, "black"), (0.86, 0.90, "black")], seams=[(0.98, 0.02), (-0.26, 0.0), (-1.12, -0.10)], handles=[-0.19, -1.12], mirror=(0.72, 1.08),
               lamp=(0.60, 0.675, 0.46, 0.46), tail_lamp=(0.90, 0.965, 0.40, 0.36), lightbar=True, nosebar=WHITE_LED, glassroof=True, wheel="aero", charge=(-1.96, 0.86, 1), sill_line=CYAN_LED),
    # driverless cab: the length of a hatchback, both ends alike
    "Robo": dict(x0=-2.08, x1=2.08, w=0.93, r=0.34, gap=0.04, axles=(-1.36, 1.36), cf=0.62, cr=0.62, ef=0.30, er=0.30, nose=(0.10, 0.10), tail=(0.10, 0.10), bulge=0.06,
                 sill=[(-2.08, 0.32), (0, 0.22), (2.08, 0.32)], belt=[(-2.08, 0.90), (0, 0.905), (2.08, 0.90)], deck=[(-2.08, 0.95), (-1.6, 1.0), (1.6, 1.0), (2.08, 0.95)],
                 house=[(1.84, 0.965), (1.22, 1.70), (-1.22, 1.70), (-1.84, 0.965)], roof=0.64, seat=(-0.42, 1.26), kind=0.8, wrap=0.13,
                 pillars=[(-0.045, 0.045, "black"), (-1.12, -1.05, "black"), (1.05, 1.12, "black")], seams=[(1.02, 0.0), (0.0, 0.0), (-1.02, 0.0)], handles=[], mirror=(1.32, 1.12),
                 lamp=(0.66, 0.755, 0.48, 0.42), tail_lamp=(0.66, 0.755, 0.48, 0.42), lightbar=True, nosebar=CYAN_LED, wheel="aero", charge=(-1.80, 0.80, 1), sill_line=CYAN_LED, plate=0.42),
    # delivery van: steep screen, blind load bay
    "Van": dict(x0=-2.70, x1=2.70, w=1.0, r=0.36, gap=0.055, axles=(-1.72, 1.80), cf=0.56, cr=0.20, ef=0.26, er=0.05, nose=(0.10, 0.10), tail=(0.0, 0.05), bulge=0.03,
                sill=[(-2.70, 0.40), (-2.2, 0.32), (0, 0.27), (2.2, 0.32), (2.70, 0.38)], belt=[(-2.70, 1.14), (0, 1.14), (1.4, 1.11), (2.2, 1.05), (2.70, 0.97)],
                deck=[(-2.70, 1.16), (0, 1.18), (1.7, 1.20), (2.3, 1.12), (2.70, 1.01)], house=[(1.98, 1.165), (1.12, 2.10), (-2.52, 2.14), (-2.665, 1.14)], roof=0.86, seat=(0.72, 1.62), kind=0.3, wrap=0.02, dome=0.03,
                pillars=[(1.46, 1.52, "black")], blind=0.38, seams=[(1.58, 0.0), (0.42, 0.0), (-0.78, 0.0)], handles=[0.50, -0.70], mirror=(1.40, 1.44),
                lamp=(0.76, 0.93, 0.54, 0.30), tail_lamp=(0.78, 1.10, 0.80, 0.02), grille=(0.52, 0.72, 0.46), clad=True, wheel="steel", plate=0.58),
}


def car(g, name, lod):
    c = CARS[name]
    b = body(g, c, lod)
    half = house(g, b, c, lod)
    details(g, b, c, half, lod)
    w = 0.25 if name == "Van" else 0.23
    for x in c["axles"]:
        for s in (-1, 1):
            wheel(g, x, s * (b.width(x) * 0.965 - w / 2 - 0.012), s, c["r"], lod, c["wheel"], w)
    if name == "Van" and lod < 2:
        g.surf = S_PLASTER
        g.box(-2.706, -0.004, 0.62, -2.66, 0.004, 1.98, WELL, skip="e")
        for s in (-1, 1):                       # a painted band along the load bay
            g.surf = S_PAINT
            sheet(g, [[(x, s * (half(x, z) + 0.004), z) for z in (1.30, 1.42)] for x in (-2.48, -1.0, 0.30)], STRIPE, (0, s, 0))
            if lod == 0:
                g.surf = S_PLASTER
                g.text("NIGHT FREIGHT", 0.21, (-1.05, s * (half(-1, 1.66) + 0.008), 1.72), (-s, 0, 0), (0, 0, 1), STRIPE, 0.0, mat=0)
    if name == "Robo":                          # sensors: one drum, four corner eyes
        z, n = 1.735, (20, 12, 6)[lod]
        g.surf = S_PAINT
        g.cyl(0, 0, z, z + 0.05, 0.30, 0.27, BLACK, n)
        g.surf = S_METAL
        g.cyl(0, 0, z + 0.05, z + 0.19, 0.145, 0.135, (0.05, 0.052, 0.06), n)
        if lod < 2:
            g.cyl(0, 0, z + 0.105, z + 0.125, 0.150, 0.150, CYAN_LED, n, GLOW, (2.4, 0.0), cap=False)
            g.surf = S_PAINT
            for sx in (-1, 1):
                for sy in (-1, 1):
                    g.cbox(sx * 1.20, sy * 0.52, 1.735, 0.16, 0.12, 0.07, BLACK)
        if lod == 0:
            for s in (-1, 1):
                g.text("AUTO", 0.17, (0.62, s * (b.y(0.62, 0.72) + 0.006), 0.70), (-s, 0, 0), (0, 0, 1), CYAN_LED, 1.5)
    if name == "Cab":
        sign(g, lod)
        for s in (-1, 1) if lod == 0 else ():
            g.surf = S_PLASTER
            g.text("NW CAB", 0.17, (0.42, s * (b.y(0.42, 0.74) + 0.006), 0.76), (-s, 0, 0), (0, 0, 1), BLACK, 0.0, mat=0)
            for i in range(9):                  # chequers along the doors
                for j in range(2):
                    if (i + j) % 2 == 0:
                        x, z = -0.98 + i * 0.062, 0.70 + j * 0.055
                        sheet(g, [[b.side(q, e, s, 0.004) for e in (z, z + 0.055)] for q in (x, x + 0.062)], BLACK, (0, s, 0))


def sign(g, lod):
    """The lit sign on a cab: its number, and a narrow screen on each side."""
    g.surf = S_PAINT
    z = 1.645
    g.box(-0.42, -0.36, z, 0.18, 0.36, z + 0.045, BLACK, skip="b")
    g.prism([(-0.36, z + 0.04), (0.12, z + 0.04), (0.02, z + 0.30), (-0.26, z + 0.30)], -0.31, 0.31, BLACK)
    if lod == 2:
        g.box(0.02, -0.28, z + 0.09, 0.09, 0.28, z + 0.24, AMBER, GLOW, (2.6, 0.0), skip="wb")
        g.box(-0.33, -0.28, z + 0.09, -0.26, 0.28, z + 0.24, AMBER, GLOW, (2.6, 0.0), skip="eb")
        return
    k = 0.10 / 0.26
    for s in (1, -1):                           # front and back faces lean
        a = ((0.12 if s > 0 else -0.36) - s * k * 0.13 + s * 0.006, 0, z + 0.17)
        up = (-s * k / math.hypot(1, k), 0, 1 / math.hypot(1, k))
        q = [(a[0] + up[0] * v, s * u, a[2] + up[2] * v) for u, v in ((-0.29, -0.105), (0.29, -0.105), (0.29, 0.105), (-0.29, 0.105))]
        g.poly(q, (1.0, 0.62, 0.14), GLOW, glow=(0.42, 0.0))
        g.text("TAXI" if s > 0 else "4N17", 0.150, (a[0] + s * 0.006, 0, a[2]), (0, s, 0), up, (1.0, 0.78, 0.36), 4.6)
        q = [(x, s * 0.316, h) for x, h in ((-0.30, z + 0.08), (0.06, z + 0.08), (-0.01, z + 0.27), (-0.23, z + 0.27))]
        g.poly(q if s < 0 else q[::-1], (0.10, 0.62, 0.95), GLOW, glow=(0.7, 0.0))


# ------------------------------------------------------------------------- bus
def bus(g, lod):
    """Electric city bus, 10.4 m: lit windows, wide doors on the kerb side (-Y)."""
    L, W, R = 5.2, 1.27, 0.46
    axles = (-2.75, 3.05)
    a = R + 0.07
    cr = 0.34
    kk = (6, 3, 1)[lod]
    glass = [(-4.55, -3.45), (-3.37, -2.2), (-2.12, -0.95), (-0.87, 0.3), (0.38, 1.55), (1.63, 2.8), (2.88, 3.72)]
    doors = [(3.92, 4.80), (-0.55, 0.75)]
    pane = cabin(3.7, 2.05, 0.6)

    def lean(z):                                # the sides come in a little towards the roof
        return 0.03 * max(0, z - 1.1) / 1.8
    for s in (-1, 1):
        gaps = [(p, q, "glass") for p, q in glass]
        if s < 0:
            gaps = [(p, q, k) for p, q, k in gaps if not any(p < e + 0.02 and q > d - 0.02 for d, e in doors)] + [(d, e, "door") for d, e in doors] + [(0.83, 1.55, "glass")]
        else:
            gaps.append((3.95, 4.72, "glass"))
        xs = {-L + cr, L - cr} | {q for p in gaps for q in p[:2]}
        for x in axles:
            xs |= {round(x + a * math.cos(math.pi * i / (kk * 2)), 4) for i in range(kk * 2 + 1)}
        xs = sorted(xs)

        def floor(x):
            for ax in axles:
                if abs(x - ax) < a - 1e-3:
                    return R + math.sqrt(a * a - (x - ax) ** 2)
            return 0.30
        zs = (0.30, 0.42, 0.98, 1.10, 2.42, 2.62, 2.92)

        def col(i, j):
            mid = (xs[i] + xs[i + 1]) / 2
            kind = next((k for p, q, k in gaps if p < mid < q), None)
            if j == 0:
                return (TRIM, S_PLASTER)
            if kind == "door" and j < 4:
                return (pane, S_GLASS)
            if j == 2:
                return (STRIPE, S_PAINT)
            if j == 3:
                return (pane, S_GLASS) if kind else (BLACK, S_PAINT)
            return (BLACK, S_PAINT) if j == 4 else (TINT, S_PAINT)
        sheet(g, [[(x, s * (W - lean(z)), max(z, floor(x))) for z in zs] for x in xs], col, (0, s, 0))
        for x in axles:
            pts = [(x + a * math.cos(math.pi * i / (kk * 2)), R + a * math.sin(math.pi * i / (kk * 2))) for i in range(kk * 2 + 1)]
            pts = [(x + a, 0.30), *pts, (x - a, 0.30)]
            well(g, [(p, s * W, q) for p, q in pts], x, R, s, 0.4)
            wheel(g, x, s * (W - 0.17), s, R, lod, "steel", 0.28)
        for p, q, k in gaps if lod == 0 else ():
            if k == "door":                     # two leaves, rails and a lit step
                g.surf = S_PLASTER
                m = (p + q) / 2
                for x in (p + 0.03, m, q - 0.03):
                    y0, y1 = sorted((s * (W - 0.03), s * (W + 0.012)))
                    g.box(x - 0.022, y0, 0.42, x + 0.022, y1, 2.46, BLACK, skip="tb")
                g.surf = S_METAL
                for x in (m - 0.09, m + 0.09):
                    g.beam((x, s * (W + 0.03), 0.95), (x, s * (W + 0.03), 1.75), 0.022, AMBER)
                y0, y1 = sorted((s * (W - 0.01), s * (W + 0.014)))
                g.box(p + 0.05, y0, 0.395, q - 0.05, y1, 0.412, WHITE_LED, GLOW, (1.6, 0.0))
    # ends: rounded corners between flat faces
    for end in (1, -1):
        prof = [(0.30, 0.0), (0.42, 0.02), (0.98, 0.02), (1.10, 0.0), (2.42, -0.12 if end > 0 else -0.03), (2.62, -0.14 if end > 0 else -0.03), (2.92, -0.20 if end > 0 else -0.05)]
        path = [(L - cr + cr * math.sin(math.pi / 2 * i / kk), W - cr + cr * math.cos(math.pi / 2 * i / kk)) for i in range(kk + 1)]
        path = [*path, (L + 0.03, 0.0), *[(x, -y) for x, y in reversed(path)]]
        rows = [[(end * (x + back * min(1, (x - L + cr) / cr)), y * (1 - lean(z) / W), z) for x, y in path] for z, back in prof]

        def face(i, j):
            if i == 0:
                return (TRIM, S_PLASTER)
            if i == 2:
                return (STRIPE, S_PAINT)
            if i == 3:
                return (pane, S_GLASS) if end > 0 or kk - 1 < j < kk + 2 else (BLACK, S_PAINT)
            return (BLACK, S_PAINT) if i == 4 else (TINT, S_PAINT)
        sheet(g, rows, face, lambda c: (end, c[1] / W * 0.9, 0))
        x, sx = end * (L + 0.054), end * (L + 0.012)
        for s in (-1, 1):
            c, k = (WHITE_LED, 6.0) if end > 0 else (RED_LED, 3.4)
            g.surf = S_PAINT
            sheet(g, [[(x, s * 0.62, z), (sx, s * 1.05, z)] for z in (0.56, 0.72)], (0.04, 0.042, 0.05), (end, 0, 0))
            sheet(g, [[(x + end * 0.012, s * 0.64, z), (sx + end * 0.012, s * 1.03, z)] for z in (0.655, 0.70)], c, (end, 0, 0), GLOW, (k, 0.0))
        g.surf = S_PAINT
        x0, x1 = sorted((end * (L + 0.02), end * (L + 0.05)))
        g.box(x0, -0.26, 0.44, x1, 0.26, 0.55, PLATE)
    # where it is going, in amber diodes
    fx = L - 0.10
    if lod < 2:
        g.text("17 MIDTOWN", 0.150, (fx + 0.02, 0, 2.52), (0, 1, 0), (-0.10, 0, 1), AMBER, 3.4)
        for s in (-1, 1):
            g.text("17", 0.14, (3.3 if s < 0 else 4.3, s * (W - 0.015), 2.52), (-s, 0, 0), (0, 0, 1), AMBER, 3.0)
        g.text("17", 0.15, (-L - 0.012, 0, 2.52), (0, -1, 0), (0, 0, 1), AMBER, 3.0)
    else:
        g.box(fx - 0.02, -0.5, 2.46, fx + 0.04, 0.5, 2.58, AMBER, GLOW, (1.8, 0.0), skip="w")
    # roof with battery packs and an air unit
    g.surf = S_PAINT
    y, x0, x1 = W - 0.03, -L + 0.05, L - 0.20
    rim = [(x0 + cr * 0.6, -y), (x1 - cr * 0.6, -y), (x1, -y + cr), (x1, y - cr), (x1 - cr * 0.6, y), (x0 + cr * 0.6, y), (x0, y - cr), (x0, -y + cr)]
    a1 = [(px * 0.97, py * 0.83, 3.03) for px, py in rim]
    sheet(g, [[(px, py, 2.915) for px, py in rim + rim[:1]], a1 + a1[:1]], TINT, (0, 0, 1))
    g.poly(a1, TINT)
    g.surf = S_PLASTER
    g.poly([(-L + 0.2, -1.0, 0.32), (-L + 0.2, 1.0, 0.32), (L - 0.2, 1.0, 0.32), (L - 0.2, -1.0, 0.32)], WELL)
    if lod == 2:
        return
    for x, l, h in ((-3.0, 1.7, 0.24), (-0.6, 2.2, 0.20), (2.3, 1.3, 0.26)):
        g.cbox(x, 0, 3.03 + h / 2, l, 1.5, h, (0.32, 0.33, 0.35), skip="b")
        for i in range(int(l / 0.22) if lod == 0 else 0):
            g.cbox(x - l / 2 + 0.14 + i * 0.22, 0, 3.035 + h, 0.05, 1.3, 0.02, TRIM, skip="b")
    for s in (-1, 1):                           # mirrors on long arms
        g.beam((L - 0.12, s * (W - 0.22), 2.40), (L + 0.24, s * (W + 0.05), 2.30), 0.035, BLACK)
        g.cbox(L + 0.25, s * (W + 0.07), 2.06, 0.10, 0.20, 0.42, BLACK)


def fleet():
    """name: (builder, smoothing angle) of every vehicle at every level."""
    out = {}
    for lod in range(3):
        tail = str(lod) if lod else ""
        for name in CARS:
            out[f"SM_{name}{tail}"] = (lambda g, n=name, d=lod: car(g, n, d), 40)
        out[f"SM_Bus{tail}"] = (lambda g, d=lod: bus(g, d), 40)
    return out
