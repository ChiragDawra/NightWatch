"""Shared mesh accumulator for the NightWatch world scripts.

Every piece of the district is appended to a `Geo`, which holds plain
Python lists and only becomes a Blender mesh once, in `to_object`. That keeps
300k-triangle generation to seconds instead of minutes of bpy.ops calls.

Two material slots exist on purpose (02_Standards/Materials_Standards.md,
"one shared material per surface type"):
  CITY  0  diffuse surface, lit by the Cycles bake into vertex colours
  GLOW  1  emissive surface: window atlas * tint * strength
A third slot holds the few panes that can be looked through (lobby fronts,
railings). They are drawn blended and take no part in the bake.
  GLASS 2
"""

import math

import bpy
import numpy as np

CITY, GLOW, GLASS = 0, 1, 2
ATLAS_N = 8  # the window atlas is ATLAS_N x ATLAS_N cells


def cell_uv(cx, cy, w=1, h=1, pad=0.012):
    """UV rect of an atlas cell, inset so mip levels don't bleed."""
    s = 1.0 / ATLAS_N
    p = pad * s
    return (cx * s + p, cy * s + p, (cx + w) * s - p, (cy + h) * s - p)


WHITE = cell_uv(0, 7, pad=0.35)


class Geo:
    base = (0.0, 0.0)    # world offset of everything built (city_core.shifted)

    def __init__(self):
        self.surf = 0    # surface id given to the faces that follow
        self.sf = []
        self.v = []
        self.f = []
        self.mat = []
        self.col = []    # per face rgb albedo / tint
        self.uv = []     # per face list of uv tuples
        self.glow = []   # per face (strength, seed)
        self.cells = []  # (first face, u margin, v0, v1) of each window surround
        self.t = (1.0, 0.0, 0.0, 0.0, 0.0)  # cos, sin, tx, ty, tz

    # -- transform ---------------------------------------------------------
    def at(self, x=0.0, y=0.0, z=0.0, rot=0.0):
        """Local frame for following calls: rotate about Z (degrees), move."""
        a = math.radians(rot)
        self.t = (math.cos(a), math.sin(a), x, y, z)
        return self

    def _p(self, p):
        c, s, tx, ty, tz = self.t
        return (p[0] * c - p[1] * s + tx, p[0] * s + p[1] * c + ty, p[2] + tz)

    def _w(self, p):
        q = self._p(p)
        return (q[0] + Geo.base[0], q[1] + Geo.base[1], q[2])

    # -- primitives --------------------------------------------------------
    def poly(self, pts, col, mat=CITY, uv=None, glow=(0.0, 0.0)):
        i = len(self.v)
        self.v.extend(self._w(p) for p in pts)
        self.sf.append(self.surf)
        self.f.append(tuple(range(i, i + len(pts))))
        self.mat.append(mat)
        self.col.append(col)
        if uv is None:
            u = (WHITE[0] + WHITE[2]) / 2
            w = (WHITE[1] + WHITE[3]) / 2
            uvs = [(u, w)] * len(pts)
        elif len(uv) == 4 and not isinstance(uv[0], tuple):
            uvs = [(uv[0], uv[1]), (uv[2], uv[1]), (uv[2], uv[3]), (uv[0], uv[3])]
        else:
            uvs = list(uv)
        self.uv.append(uvs)
        self.glow.append(glow)

    def box(self, x0, y0, z0, x1, y1, z1, col, mat=CITY, glow=(0.0, 0.0), skip=""):
        """Axis-aligned box in the local frame. skip: any of b t n s e w."""
        a, b, c, d = (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)
        e, f, g, h = (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)
        faces = {"s": (a, b, f, e), "e": (b, c, g, f), "n": (c, d, h, g),
                 "w": (d, a, e, h), "t": (e, f, g, h), "b": (d, c, b, a)}
        for k, q in faces.items():
            if k not in skip:
                self.poly(q, col, mat, glow=glow)

    def cbox(self, cx, cy, cz, sx, sy, sz, col, mat=CITY, glow=(0.0, 0.0), skip=""):
        self.box(cx - sx / 2, cy - sy / 2, cz - sz / 2,
                 cx + sx / 2, cy + sy / 2, cz + sz / 2, col, mat, glow, skip)

    def cyl(self, cx, cy, z0, z1, r0, r1, col, n=10, mat=CITY, glow=(0.0, 0.0),
            cap=True, cap_col=None):
        ring = [(math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n)) for i in range(n)]
        for i in range(n):
            a, b = ring[i], ring[(i + 1) % n]
            q = [(cx + a[0] * r0, cy + a[1] * r0, z0), (cx + b[0] * r0, cy + b[1] * r0, z0)]
            if r1 > 1e-4:
                q += [(cx + b[0] * r1, cy + b[1] * r1, z1), (cx + a[0] * r1, cy + a[1] * r1, z1)]
            else:
                q += [(cx, cy, z1)]
            self.poly(q, col, mat, glow=glow)
        if cap and r1 > 1e-4:
            self.poly([(cx + a[0] * r1, cy + a[1] * r1, z1) for a in ring],
                      cap_col or col, mat, glow=glow)

    def beam(self, a, b, th, col, mat=CITY, glow=(0.0, 0.0)):
        """Square bar between two points: cables, struts, ladder rails."""
        d = np.subtract(b, a).astype(float)
        ln = np.linalg.norm(d)
        if ln < 1e-6:
            return
        d /= ln
        ref = np.array((0, 0, 1.0)) if abs(d[2]) < 0.9 else np.array((1.0, 0, 0))
        s = np.cross(d, ref)
        s /= np.linalg.norm(s)
        u = np.cross(s, d)
        h = th / 2
        off = [(-h, -h), (h, -h), (h, h), (-h, h)]
        pa = [tuple(np.add(a, s * o[0] + u * o[1])) for o in off]
        pb = [tuple(np.add(b, s * o[0] + u * o[1])) for o in off]
        for i in range(4):
            j = (i + 1) % 4
            self.poly([pa[j], pa[i], pb[i], pb[j]], col, mat, glow=glow)

    def prism(self, prof, y0, y1, col, cap_col=None):
        """Extrude an XZ profile (counter-clockwise seen from -Y) along Y."""
        n = len(prof)
        for i in range(n):
            a, b = prof[i], prof[(i + 1) % n]
            self.poly([(a[0], y0, a[1]), (a[0], y1, a[1]), (b[0], y1, b[1]), (b[0], y0, b[1])], col)
        self.poly([(p[0], y0, p[1]) for p in prof], cap_col or col)
        self.poly([(p[0], y1, p[1]) for p in reversed(prof)], cap_col or col)

    # -- text --------------------------------------------------------------
    _glyphs = {}
    _font = None
    _cjk = None

    @classmethod
    def glyph_mesh(cls, s, weight=0.012):
        key = (s, weight)
        if key not in cls._glyphs:
            cu = bpy.data.curves.new("tmp_txt", "FONT")
            wide = any(ord(ch) > 0x2E80 for ch in s)
            if cls._cjk if wide else cls._font:
                cu.font = cls._cjk if wide else cls._font
            cu.body = s
            cu.align_x, cu.align_y = "CENTER", "CENTER"
            cu.resolution_u = 2
            cu.offset = weight
            ob = bpy.data.objects.new("tmp_txt", cu)
            bpy.context.scene.collection.objects.link(ob)
            dg = bpy.context.evaluated_depsgraph_get()
            me = ob.evaluated_get(dg).to_mesh()
            me.calc_loop_triangles()
            vs = [tuple(v.co) for v in me.vertices]
            ts = []
            for t in me.loop_triangles:
                a, b, c = (vs[i] for i in t.vertices)
                z = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
                if abs(z) > 1e-9:
                    ts.append((a, b, c) if z > 0 else (a, c, b))
            xs = [v[0] for v in vs] or [0]
            ys = [v[1] for v in vs] or [0]
            bpy.data.objects.remove(ob)
            bpy.data.curves.remove(cu)
            cls._glyphs[key] = (ts, min(xs), max(xs), min(ys), max(ys))
        return cls._glyphs[key]

    def text(self, s, size, origin, u, w, col, strength, seed=0.0, weight=0.012, mat=GLOW):
        """Flat text centred on `origin`; u = reading direction, w = up."""
        ts, x0, x1, y0, y1 = self.glyph_mesh(s, weight)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        k = size / 0.72  # cap height is ~0.72 of the font size
        for t in ts:
            self.poly([tuple(origin[i] + u[i] * (p[0] - cx) * k + w[i] * (p[1] - cy) * k
                             for i in range(3)) for p in t], col, mat, glow=(strength, seed))
        return (x1 - x0) * k, (y1 - y0) * k

    # -- output ------------------------------------------------------------
    def tris(self):
        return sum(len(f) - 2 for f in self.f)

    def split(self):
        """Separate CITY, GLOW and GLASS faces: walls need no UVs, glow needs no bake."""
        out = []
        for m in (CITY, GLOW, GLASS):
            g, remap = Geo(), {}
            for i, f in enumerate(self.f):
                if self.mat[i] != m:
                    continue
                remap[i] = len(g.f)
                k = len(g.v)
                g.v.extend(self.v[j] for j in f)
                g.f.append(tuple(range(k, k + len(f))))
                g.mat.append(0)
                for a in ("col", "uv", "glow", "sf"):
                    getattr(g, a).append(getattr(self, a)[i])
            g.cells = [(remap[c[0]], *c[1:]) for c in self.cells if c[0] in remap]
            out.append(g)
        return out

    def to_object(self, name, mats, coll, uvs=True):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        me.polygons.foreach_set("material_index", np.array(self.mat, dtype=np.int32))
        counts = np.array([len(f) for f in self.f])
        # alpha carries the surface id (city_core.S_*)
        col = np.repeat(np.array([(*c[:3], s / 15.0) for c, s in zip(self.col, self.sf)], dtype=np.float32), counts, axis=0)
        alb = me.color_attributes.new("Albedo", "FLOAT_COLOR", "CORNER")
        alb.data.foreach_set("color", col.ravel())
        if uvs:
            uv = me.uv_layers.new(name="UVMap")
            uv.data.foreach_set("uv", np.array([p for q in self.uv for p in q], dtype=np.float32).ravel())
            g = np.repeat(np.array(self.glow, dtype=np.float32), counts, axis=0)
            uv2 = me.uv_layers.new(name="Glow")
            uv2.data.foreach_set("uv", g.ravel())
        for m in mats:
            me.materials.append(m)
        me.update()
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        return ob
