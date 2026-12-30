"""Build the people of NightWatch: fourteen dressed characters and their clips.

    blender --background --factory-startup --python assets/blender/build_people.py -- [--only NAME,NAME] [--sheet DIR]

Two CC0 anatomical meshes (Blender Studio human base meshes) are dressed by
cutting and offsetting their own surface: trousers, shirts, coats, hair, hats.
Every look is written at three levels of detail with bone weights, a palette
slot per vertex and baked shade; colours are chosen at run time, so one look
can appear in several outfits. Motion comes from hero_motion.py.

Output: project/public/models/people.bin, a JSON header followed by the
buffers it describes. Read by project/src/game/people.js.

Space here: metres in the base mesh's own frame ("raw"), Z up, facing -Y, left
is +X. `turn()` converts to the game: Y up, facing +Z.
"""
import heapq
import json
import math
import os
import struct
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_hero as H  # noqa: E402
import hero_motion as M  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.join(H.PUB, "models", "people.bin")
T0 = time.time()
LOUD = "--loud" in ARGS
SIDES = ("L", "R")
BONES = ["Hips", "Spine", "Chest", "Neck", "Head"] + [f"{b}.{s}" for s in SIDES for b in ("Shoulder", "UpperArm", "Forearm", "Hand", "Thigh", "Shin", "Foot", "Toe")]
BRELLA, PHONE = len(BONES), len(BONES) + 1      # two loose bones: what the hands hold
# palette slots, coloured at run time
SKIN, HAIR, TOP, SHIRT, BOTTOM, SHOES, ACCENT, WHITE, DARK, LIPS, CLOTH, STRIP, GLOW = range(13)


def log(*a):
    print(f"[people {time.time() - T0:5.1f}s]", *a, flush=True)


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def smax(a, b, k):
    h = np.clip(0.5 + 0.5 * (a - b) / k, 0, 1)
    return b + (a - b) * h + k * h * (1 - h)


# ----------------------------------------------------------------------- body
# landmarks of the two meshes, left side, raw space; None is measured
MALE = {"SHO": (0.172, None, 1.352), "CLA": (0.022, -0.030, 1.372), "ELB": (0.291, None, 1.108), "WRI": (0.3755, None, 0.876), "PALM": (0.402, -0.105, 0.816),
        "HIP": (0.092, 0.002, 0.845), "KNE": (0.142, None, 0.445), "ANK": (0.171, 0.062, 0.078), "TOE": (0.200, -0.045, 0.022), "TIP": (0.222, -0.125, 0.018)}
FEMALE = {"SHO": (0.157, None, 1.308), "CLA": (0.020, -0.028, 1.330), "ELB": (0.237, None, 1.068), "WRI": (0.343, None, 0.855), "PALM": (0.372, -0.070, 0.795),
          "HIP": (0.088, 0.004, 0.835), "KNE": (0.106, None, 0.440), "ANK": (0.122, 0.042, 0.078), "TOE": (0.150, -0.050, 0.022), "TIP": (0.170, -0.122, 0.018)}
LEVELS = ([0, .078, .445, .845, .875, 1.135, 1.352, 1.395, 1.500, 1.684], [0, .078, .440, .835, .868, 1.105, 1.308, 1.352, 1.457, 1.641])
FACE = {"m": dict(eye=(0.0343, 1.573), brow=1.590, lip=1.497, lw=0.029), "f": dict(eye=(0.0340, 1.5342), brow=1.5515, lip=1.4655, lw=0.0255)}


class Body:
    def __init__(self, sex, twin=None):
        self.sex, self.f = sex, sex == "f"
        name = "GEO-body_female_realistic" if self.f else "GEO-body_male_realistic"
        with bpy.data.libraries.load(os.path.join(H.SRC, "human_base_meshes_bundle.blend"), link=False) as (_, b):
            b.objects = [name]
        o = b.objects[0]
        bpy.context.scene.collection.objects.link(o)
        o.modifiers[0].uv_smooth = "NONE"
        me = H.level(o, 1)
        bpy.data.objects.remove(o)
        self.V, self.F = H.coords(me), H.tris(me)
        self.E = H.edges(self.F)
        self.k = 0.955 if self.f else 1.0
        self.mark()
        self.W = twin.W if twin else self.weigh(me)          # both meshes share one vertex order
        self.flat = self.V.copy()
        self.curl()
        V = self.V
        ax = np.abs(V[:, 0])
        self.armT, self.armQ = self.along(("SHO", "ELB", "WRI"))
        self.legT, self.legQ = self.along(("HIP", "KNE", "ANK"))
        ix = BONES.index
        self.wa = sum(self.W[:, ix(f"{b}.{s}")] for b in ("UpperArm", "Forearm", "Hand") for s in SIDES)
        self.wl = sum(self.W[:, ix(f"{b}.{s}")] for b in ("Thigh", "Shin", "Foot", "Toe") for s in SIDES)
        Q = np.column_stack((ax, V[:, 1:]))
        near = lambda c, r, k=1.5: np.clip(k - np.linalg.norm((Q - c) / r, axis=1), 0, 1)
        # a tailor's dummy: the same figure without muscles or navel
        still = (V[:, 2] > self.z(1.42)) | ((self.armT > 1.95) & (self.wa > 0.5))
        D = H.lap(V, self.E, np.where(still, 0.0, 1.0), 36, 0.6)
        D = H.lap(D, self.E, near((0.09 * self.k, -0.11, self.z(1.20)), (0.10, 0.09, 0.10)), 60 if self.f else 40, 0.7)
        self.D = H.lap(D, self.E, near((0, -0.02, self.z(0.79)), (0.10, 0.16, 0.09)), 60, 0.7)
        # the head without ears, for hair and hoods
        self.bald = H.lap(V, self.E, np.clip(1.6 * near((0.085, -0.03, self.z(1.55)), (0.040, 0.055, 0.055), 1.06), 0, 1), 260, 0.95)
        self.kd, self.kdb = tree(V), tree(self.bald)

    def z(self, m):
        """Height on this body of a height given for the male one."""
        return np.interp(m, *LEVELS) if self.f else m

    def mark(self):
        V, src = self.V, FEMALE if self.f else MALE

        def deep(x, z):
            k = (np.hypot(V[:, 0] - x, V[:, 2] - z) < 0.022) & (V[:, 0] > 0)
            return (V[k, 1].min() + V[k, 1].max()) / 2
        self.J = J = {k: np.array((x, deep(x, z) if y is None else y, z)) for k, (x, y, z) in src.items()}
        J["KNE"][1] -= 0.006
        z = lambda m: float(self.z(m))
        self.head = {"Hips": (0, 0.012, z(0.875)), "Spine": (0, 0.018, z(0.985)), "Chest": (0, 0.022, z(1.135)), "Neck": (0, 0.036, z(1.395)), "Head": (0, -0.006, z(1.500))}
        self.tail = {"Hips": self.head["Spine"], "Spine": self.head["Chest"], "Chest": self.head["Neck"], "Neck": self.head["Head"], "Head": (0, -0.02, z(1.69))}
        self.par = {"Hips": None, "Spine": "Hips", "Chest": "Spine", "Neck": "Chest", "Head": "Neck"}
        for s, m in (("L", 1), ("R", -1)):
            for b, a, c, p in (("Shoulder", "CLA", "SHO", "Chest"), ("UpperArm", "SHO", "ELB", "Shoulder"), ("Forearm", "ELB", "WRI", "UpperArm"), ("Hand", "WRI", "PALM", "Forearm"),
                               ("Thigh", "HIP", "KNE", "Hips"), ("Shin", "KNE", "ANK", "Thigh"), ("Foot", "ANK", "TOE", "Shin"), ("Toe", "TOE", "TIP", "Foot")):
                n = f"{b}.{s}"
                self.head[n], self.tail[n] = J[a] * (m, 1, 1), J[c] * (m, 1, 1)
                self.par[n] = p if p in ("Chest", "Hips") else f"{p}.{s}"

    def weigh(self, me):
        """Bone heat, cached: it is the slow part."""
        path = os.path.join(H.CACHE, f"people_weights.npz")
        key = json.dumps([np.round(np.asarray(d[n], float), 5).tolist() for n in BONES for d in (self.head, self.tail)])
        if os.path.exists(path):
            z = np.load(path)
            if str(z["key"]) == key:
                return z["W"]
        ad = bpy.data.armatures.new("rig")
        arm = bpy.data.objects.new("rig", ad)
        ob = bpy.data.objects.new("body", me)
        for o in (arm, ob):
            bpy.context.scene.collection.objects.link(o)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="EDIT")
        for n in BONES:
            e = ad.edit_bones.new(n)
            e.head, e.tail = self.head[n], self.tail[n]
            if self.par[n]:
                e.parent = ad.edit_bones[self.par[n]]
        bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        arm.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        slot = [BONES.index(g.name) for g in ob.vertex_groups]
        W = np.zeros((len(me.vertices), len(BONES)))
        for v in me.vertices:
            for g in v.groups:
                W[v.index, slot[g.group]] = g.weight
        ok = W.sum(1) >= 0.05
        kd, good = tree(self.V[ok]), W[ok]
        for i in np.nonzero(~ok)[0]:
            W[i] = np.mean([good[j] for _, j, _ in kd.find_n(self.V[i], 4)], axis=0)
        W /= W.sum(1, keepdims=True)
        np.savez_compressed(path, W=W, key=key)
        for o in (arm, ob):
            bpy.data.objects.remove(o)
        log("weights, unreached:", int((~ok).sum()))
        return W

    def curl(self):
        """Bend the flat fingers into a hand at rest."""
        J, V = self.J, self.V
        d = J["PALM"] - J["WRI"]
        d = d / np.linalg.norm(d)
        across = np.array((0.25, -1.0, 0.18))
        across -= d * (across @ d)
        across /= np.linalg.norm(across)
        for s in (1, -1):
            m = np.array((s, 1, 1))
            P = V * m
            on = np.nonzero(self.W[:, BONES.index(f"Hand.{'L' if s > 0 else 'R'}")] > 0.3)[0]
            q = P[on] - J["PALM"]
            t, u = q @ d, q @ across
            hit = (t > -0.012) & (u < 0.036)
            for i, tt in zip(on[hit], t[hit]):
                p = P[i] - J["PALM"]
                for at, deg in ((0.056, 24), (0.030, 32), (-0.004, 24)):       # fingertips first: each joint carries the next
                    k = np.clip((tt - at) / 0.012, 0, 1) * deg
                    if k > 0:
                        c = d * at
                        p = c + np.array(Matrix.Rotation(-math.radians(k), 3, Vector(across)) @ Vector(p - c))
                V[i] = (p + J["PALM"]) * m

    def along(self, names):
        """Position along a limb (0 to 1, then 1 to 2) and the nearest axis point."""
        s = np.where(self.V[:, 0] < 0, -1, 1)
        P = self.V * np.column_stack((s, np.ones((len(s), 2))))
        a, b, c = (self.J[n] for n in names)
        out = None
        for i, (p, q) in enumerate(((a, b), (b, c))):
            d = q - p
            t = (P - p) @ d / (d @ d)
            t = np.minimum(t, 1) if i == 0 else np.maximum(t, 0)
            Q = p + d * t[:, None]
            r = np.linalg.norm(P - Q, axis=1)
            if out is None:
                out = r, t, Q
            else:
                k = r < out[0]
                out = r, np.where(k, t + 1, out[1]), np.where(k[:, None], Q, out[2])
        Q = out[2].copy()
        Q[:, 0] *= s
        return out[1], Q


def tree(P):
    kd = KDTree(len(P))
    for i, p in enumerate(P):
        kd.insert(p, i)
    kd.balance()
    return kd


# ---------------------------------------------------------------------- parts
class Part:
    """A piece of a figure: a fine surface, and how to thin, colour and weigh it."""

    def __init__(self, V, F, slot, sizes, bone=None, weigh=None, splits=(), shade=1.0, hard=False, both=False):
        self.V, self.F, self.slot, self.sizes = np.asarray(V, float), np.asarray(F, int), slot, sizes
        self.bone, self.weigh, self.splits, self.shade, self.hard, self.both = bone, weigh, splits, shade, hard, both


def even(V, F, slot, gap):
    """Redraw the lines between slots through points about `gap` apart: (triangles, kept points).
    Distance is measured along the line, so both edges of a narrow strip survive."""
    side, near = {}, {}
    for t, f in enumerate(F.tolist()):
        for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
            side.setdefault((min(a, b), max(a, b)), []).append(t)
    for (a, b), t in side.items():
        if len({int(slot[i]) for i in t}) > 1:
            d = float(np.linalg.norm(V[a] - V[b]))
            near.setdefault(a, []).append((b, d))
            near.setdefault(b, []).append((a, d))

    def spread(seeds, reach, own, far):
        heap = [(0.0, i, i) for i in seeds]
        while heap:
            d, p, i = heapq.heappop(heap)
            if d < far.get(p, reach):
                far[p], own[p] = d, i
                for q, e in near[p]:
                    if d + e < far.get(q, reach):
                        heapq.heappush(heap, (d + e, q, i))
    keep, own, far = [], {}, {}
    ends = [p for p, q in near.items() if len(q) != 2]           # corners and loose ends first
    for p in ends + list(near):
        if p not in own:
            keep.append(p)
            spread([p], gap, own, far)
    own = {}
    spread(keep, 1e9, own, {})
    to = np.arange(len(V))
    for p, i in own.items():
        to[p] = i
    return to[F], keep


HEM = 100


def thin(V, F, slot, n, gap, hem=False):
    """Reduce to about n triangles; lines between two slots, and hems, hold their shape."""
    V, back = np.unique(np.round(V, 6), axis=0, return_inverse=True)
    F = back.ravel()[F]
    if hem:                                                  # the turned edge of a cloth ends in the only open rim there is
        rim = np.zeros(len(V), bool)
        rim[H.rim_of(F)] = True
        slot = slot + HEM * rim[F].any(1)
    F, line = even(V, F, slot, gap)
    ok = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
    F, slot = F[ok], slot[ok]
    if len(F) <= n:
        return V, F, slot % HEM
    me = bpy.data.meshes.new("t")
    me.from_pydata(V.tolist(), [], F.tolist())
    me.polygons.foreach_set("material_index", slot)
    ob = bpy.data.objects.new("t", me)
    bpy.context.scene.collection.objects.link(ob)
    md = ob.modifiers.new("d", "DECIMATE")
    if len(line):
        ob.vertex_groups.new(name="line").add([int(i) for i in line], 1.0, "REPLACE")
        md.vertex_group, md.vertex_group_factor, md.invert_vertex_group = "line", 1.0, True      # points in the group stay
    md.ratio = n / len(F)
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    out = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
    V2, F2 = H.coords(out), H.tris(out)
    s2 = np.empty(len(out.polygons), int)
    out.polygons.foreach_get("material_index", s2)
    if LOUD and len(line):
        kd = tree(V[line])
        log("   thin", len(F), "to", len(F2), "line points", len(line), "kept", sum(kd.find(p)[2] < 1e-4 for p in V2))
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    bpy.data.meshes.remove(out)
    return V2, F2, s2 % HEM


def cut(V, F, f):
    """Both sides of a patch split along f = 0: (inside, outside)."""
    v = f(V)
    return [H.clip(V, F, s * v)[:2] if ((s * v)[F] > 0).any() else (np.zeros((0, 3)), np.zeros((0, 3), int)) for s in (1, -1)]


def refine(V, F):
    """One round of smooth subdivision, for pieces modelled coarsely."""
    me = bpy.data.meshes.new("r")
    me.from_pydata(V.tolist(), [], F.tolist())
    ob = bpy.data.objects.new("r", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.modifiers.new("s", "SUBSURF").levels = 1
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    out = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
    V, F = H.coords(out), H.tris(out)
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    bpy.data.meshes.remove(out)
    return V, F


def grid(rows, cols, wrap):
    F = []
    for i in range(rows - 1):
        for j in range(cols if wrap else cols - 1):
            a, b = i * cols + j, i * cols + (j + 1) % cols
            F += [(a, b, b + cols), (a, b + cols, a + cols)]
    return np.array(F)


def outward(V, F):
    """Turn a closed piece's faces to point away from its middle."""
    c = V.mean(0)
    a, b, d = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    s = (np.cross(b - a, d - a) * ((a + b + d) / 3 - c)).sum()
    return V, F if s >= 0 else F[:, ::-1]


def facing(V, F, at, way):
    """Flip an open sheet so vertex `at` looks along `way`."""
    return F if H.normals(V, F)[at] @ np.asarray(way, float) > 0 else F[:, ::-1]


def tube(path, radius, n=8, flat=1.0, caps=True):
    """A round strip along points."""
    path = [np.asarray(p, float) for p in path]
    V, up, T = [], np.array((0.0, 0.0, 1.0)), []
    for i, p in enumerate(path):
        d = path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]
        d = d / max(np.linalg.norm(d), 1e-9)
        T.append(d)
        a = np.cross(d, up if abs(d[2]) < 0.9 else (0.0, 1.0, 0.0))
        a /= np.linalg.norm(a)
        b = np.cross(a, d)
        r = radius[i] if np.ndim(radius) else radius
        V += [p + (a * math.cos(t) + b * math.sin(t) * flat) * r for t in np.arange(n) * 2 * math.pi / n]
    F = grid(len(path), n, True).tolist()
    if caps:
        m, k = len(V), (len(path) - 1) * n
        V += [path[0], path[-1]]
        F += [(m, (j + 1) % n, j) for j in range(n)] + [(m + 1, k + j, k + (j + 1) % n) for j in range(n)]
    V, F = np.array(V), np.array(F)
    f = F[0]                                                 # judged on one face: a bent tube has no useful middle
    s = np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]) @ (V[f].mean(0) - (path[0] + path[1]) / 2)
    return V, F if s >= 0 else F[:, ::-1]


def box(c, h, r=0.02, taper=1.0):
    """A box with chamfered edges, centre and half size."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2)
    for v in bm.verts:
        k = taper if v.co.z > 0 else 1
        v.co = (v.co.x * h[0] * k, v.co.y * h[1] * k, v.co.z * h[2])
    if r:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=r, segments=2, profile=0.6, affect="EDGES")
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.verts.index_update()
    V = np.array([v.co for v in bm.verts]) + np.asarray(c, float)
    F = np.array([[v.index for v in f.verts] for f in bm.faces])
    bm.free()
    return V, F


def dome(c, r, low=0.0, rows=9, cols=20):
    """Upper part of an ellipsoid, open below; `low` is the lowest latitude (sine)."""
    V = []
    for i in range(rows):
        s = math.sin(math.asin(low) + (math.pi / 2 - math.asin(low)) * i / (rows - 1))
        q = math.sqrt(max(0.0, 1 - s * s)) + (0.004 if i == rows - 1 else 0)
        V += [(c[0] + r[0] * q * math.cos(t), c[1] + r[1] * q * math.sin(t), c[2] + r[2] * s) for t in np.arange(cols) * 2 * math.pi / cols]
    return outward(np.array(V), grid(rows, cols, True))


# ------------------------------------------------------------------- wardrobe
class Look:
    def __init__(self, body, name):
        self.b, self.name, self.parts = body, name, []
        self.sleeve, self.neck, self.T, self.cover = 1.93, 0.0, body.D, np.full(len(body.V), -1.0)

    def add(self, *a, **k):
        self.parts.append(Part(*a, **k))

    # -- layers cut from the body itself
    def patch(self, base, f, off, th=0.012, it=10):
        """The part of `base` where f > 0, moved out by off, with a turned hem."""
        V, F, _ = H.clip(base, self.b.F, f)
        if np.ndim(off):
            kd = self.b.kdb if base is self.b.bald else tree(base)
            off = np.array([off[kd.find(p)[1]] for p in V])
        return H.shell(H.trim(V, F, it), F, off, th)

    def collar(self, dz=0.0):
        """Positive below the line where a garment meets the neck."""
        b = self.b
        under = b.z(1.402) + dz + 0.36 * b.V[:, 1] - b.V[:, 2]
        wide = np.hypot(b.V[:, 0], (b.V[:, 1] - 0.012) * 0.92) - 0.079 * b.k + dz * 0.5          # shoulders rise past that line
        wide = wide - 0.2 * step(-0.050, -0.070, b.V[:, 1])      # but the chin does not
        return np.where(b.V[:, 2] > b.z(1.47), under, smax(under, wide, 0.012))

    def top(self, fit="shirt", sleeve=1.93, hem=0.90, neck=0.0, quilt=False, splits=(), size=(1100, 280, 78), slot=TOP):
        b = self.b
        off, arm, waist = {"shirt": (0.008, (0.056, 0.048, 0.038), (0.140, 0.112)), "jacket": (0.019, (0.066, 0.058, 0.048), (0.162, 0.132)),
                           "hoodie": (0.022, (0.070, 0.062, 0.046), (0.166, 0.136)), "puffer": (0.036, (0.082, 0.074, 0.054), (0.182, 0.158)),
                           "knit": (0.013, (0.060, 0.052, 0.040), (0.146, 0.118))}[fit]
        D, t = b.D, b.armT
        N = H.normals(D, b.F)
        d = np.full(len(D), off)
        if quilt:
            d = d + 0.011 * np.sqrt(np.abs(np.sin(math.pi * np.where(b.wa > 0.5, t * 0.25, D[:, 2]) / 0.062))) - 0.004
        # the torso hangs straight from the chest
        z = D[:, 2]
        c = np.column_stack((np.zeros(len(D)), np.full(len(D), -0.012), z))
        q = D - c
        r = np.hypot(q[:, 0], q[:, 1]) + 1e-9
        el = 1 / np.sqrt((q[:, 0] / r / (waist[0] * b.k)) ** 2 + (q[:, 1] / r / (waist[1] * b.k)) ** 2)
        body = (step(b.z(1.30), b.z(1.14), z) * (1 - b.wa))[:, None]
        T = D + N * d[:, None]
        T = T * (1 - body) + (c + q / r[:, None] * smax(r + d, el, 0.02)[:, None]) * body
        # sleeves keep a fuller tube than the arm in them
        u = D - b.armQ
        r = np.linalg.norm(u, axis=1) + 1e-9
        R = np.interp(t, (0, 1, 2), np.array(arm) * (0.93 if b.f else 1))
        full = b.armQ + u / r[:, None] * smax(r + d * 0.8, R, 0.012)[:, None]
        ka = (step(0.10, 0.42, t) * step(0.4, 0.8, b.wa))[:, None]
        T = H.lap(T * (1 - ka) + full * ka, b.E, 1.0, 2 if quilt else 5, 0.5)
        f = np.minimum(np.minimum(self.collar(neck), z - b.z(hem)), np.where(b.wa > 0.5, (sleeve - t) * 0.24, 1.0))
        self.sleeve, self.neck, self.T = sleeve, neck, T
        self.add(*self.patch(T, f, 0.0), slot, size, splits=splits)
        self.under = len(self.parts) - 1, f

    def bottom(self, fit="straight", waist=0.985, cuff=1.985, size=(700, 190, 58), slot=BOTTOM):
        b = self.b
        off, leg = {"straight": (0.008, (0.092, 0.072, 0.067)), "slim": (0.006, (0.084, 0.060, 0.049)), "work": (0.013, (0.098, 0.082, 0.080)), "tights": (0.003, (0, 0, 0))}[fit]
        D, t = b.D, b.legT
        T = D + H.normals(D, b.F) * off
        u = D - b.legQ
        u[:, 2] = 0
        r = np.linalg.norm(u, axis=1) + 1e-9
        R = np.interp(t, (0, 1, 2), np.array(leg) * (0.96 if b.f else 1))
        stack = 0.006 * np.sin(np.clip((t - 1.72) / 0.22, 0, 1) * math.pi * 3) * (fit != "tights")       # cloth gathers above the shoe
        rr = smax(r + off, R, 0.014) + stack
        full = np.column_stack((b.legQ[:, 0] + u[:, 0] / r * rr, b.legQ[:, 1] + u[:, 1] / r * rr, D[:, 2]))
        k = (step(0.12, 0.40, t) * step(0.4, 0.8, b.wl))[:, None]
        T = T * (1 - k) + full * k
        low = (D[:, 2] < b.z(0.80)) & (b.wl > 0.4) & (np.abs(D[:, 0]) > 0.001)                             # legs never cross the middle
        T[low, 0] = np.sign(D[low, 0]) * np.maximum(T[low, 0] * np.sign(D[low, 0]), 0.003)
        T = H.lap(T, b.E, (D[:, 2] < b.z(0.98)).astype(float), 3, 0.5)
        f = np.minimum(b.z(waist) - D[:, 2], np.where(b.wl > 0.5, (cuff - t) * 0.37, 1.0))
        self.add(*self.patch(T, np.where(b.wa > 0.4, -1, f), 0.0), slot, size)

    def shoes(self, boot=False, size=(260, 96, 30), sole=DARK):
        """Shoes built on a last, sized from the feet inside them."""
        b, J = self.b, self.b.J
        a = (J["TIP"] - J["ANK"]) * (1, 1, 0)
        a /= np.linalg.norm(a)
        side = np.array((-a[1], a[0], 0))
        P = b.V[(b.V[:, 0] > 0) & (b.wl > 0.5) & (b.V[:, 2] < 0.07)] - J["ANK"]
        u, w = P @ a, P @ side
        u0, u1 = u.min() - 0.010, u.max() + 0.010
        V, n = [], 16
        t = np.array((0.0, 0.035, 0.12, 0.25, 0.40, 0.55, 0.70, 0.82, 0.91, 0.97, 1.0))
        top = np.interp(t, (0, 0.12, 0.30, 0.42, 0.58, 0.75, 0.90, 1.0), (0.052, 0.092, 0.100, 0.090, 0.070, 0.052, 0.042, 0.022))
        for k, h in zip(t, top):
            near = np.abs(u - (u0 + (u1 - u0) * np.clip(k, 0.06, 0.90))) < 0.02
            lo, hi = w[near].min(), w[near].max()
            c, r = (lo + hi) / 2, (hi - lo) / 2 + 0.006
            r *= math.sqrt(max(0.05, 1 - max(0, (0.12 - k) / 0.13) ** 2)) * math.sqrt(max(0.06, 1 - max(0, (k - 0.80) / 0.21) ** 2.4))
            for q in np.arange(n) * 2 * math.pi / n:
                x, z = math.cos(q), math.sin(q)
                x, z = np.sign(x) * abs(x) ** 0.62, np.sign(z) * abs(z) ** 0.8
                zz = -0.0206 + (h + 0.0206) * (1 + z) / 2
                V.append(J["ANK"] * (1, 1, 0) + a * (u0 + (u1 - u0) * k) + side * (c + x * r * (1.05 if zz < 0.004 else 1 - 0.30 * step(0.03, 0.10, zz))) + (0, 0, zz))
        F = grid(len(t), n, True).tolist()
        m = len(V)
        V += [np.mean(V[:n], axis=0), np.mean(V[-n:], axis=0)]
        F += [(m, (j + 1) % n, j) for j in range(n)] + [(m + 1, m - n + j, m - n + (j + 1) % n) for j in range(n)]
        V, F = outward(np.array(V), np.array(F))
        V, F = refine(V, F)
        leg = lambda z: np.array((*(J["ANK"] + (J["KNE"] - J["ANK"]) * (z - J["ANK"][2]) / (J["KNE"][2] - J["ANK"][2]))[:2], z))
        hi = 0.215 if boot else 0.128
        Q, G = tube([leg(0.055), leg(0.09), leg((0.09 + hi) / 2), leg(hi)], [0.052, 0.058, 0.060, 0.064] if boot else [0.050, 0.047, 0.046, 0.047], 14)

        def bend(P):
            x = np.abs(P[:, 0])
            k = step(0.62, 0.78, ((np.column_stack((x, P[:, 1:])) - J["ANK"]) @ a - u0) / (u1 - u0))
            up = step(0.075, 0.125, P[:, 2]) * (1 - k)
            W, s = np.zeros((len(P), len(BONES))), P[:, 0] > 0
            for q, on in (("L", s), ("R", ~s)):
                W[:, BONES.index(f"Toe.{q}")], W[:, BONES.index(f"Foot.{q}")], W[:, BONES.index(f"Shin.{q}")] = k * on, (1 - k) * (1 - up) * on, up * on
            return W
        for m in ((1, 1, 1), (-1, 1, 1)):
            fl = 1 if m[0] > 0 else -1
            self.add(V * m, F[:, ::fl], SHOES, size, weigh=bend, splits=[(lambda q: 0.004 - q[:, 2], sole, 0.9)])
            self.add(Q * m, G[:, ::fl], SHOES, (84, 28, 10), weigh=bend)

    def skin(self, face=(1500, 340, 92), beard=False):
        b, V = self.b, self.b.V
        keep = lambda f: H.clip(V, b.F, f)[:2]
        self.add(*keep(np.where(b.wa > 0.3, -1, np.minimum(-self.collar(self.neck) + 0.022, 0.012 - self.cover))), SKIN, face, splits=self.features(beard))
        for s in (1, -1):
            f = np.where((b.wa > 0.5) & (V[:, 0] * s > 0), (b.armT - self.sleeve + 0.10) * 0.24, -1)
            self.add(*keep(f), SKIN, (420 if self.sleeve > 1.6 else 540, 90, 14))

    def features(self, beard):
        p = FACE[self.b.sex]
        (ex, ez), w = p["eye"], p["lw"]

        def oval(cx, cz, a, c, pw=2.0):
            return lambda q: np.where(q[:, 1] < -0.095, 1 - np.abs((np.abs(q[:, 0]) - cx) / a) ** pw - np.abs((q[:, 2] - cz) / c) ** pw, -1.0)

        def brow(q):
            t = (np.abs(q[:, 0]) - 0.017) / 0.034
            mid = p["brow"] + 0.0045 * np.sin(np.clip(t, 0, 1) * 2.4) - 0.001
            h = (0.0040 if self.b.sex == "m" else 0.0028) * (1.15 - 0.75 * np.clip(t, 0, 1))
            return np.where(q[:, 1] < -0.09, np.minimum(h - np.abs(q[:, 2] - mid), np.minimum(t, 1 - t) * 0.034), -0.01)

        def lips(q):
            x, d = q[:, 0] / w, q[:, 2] - p["lip"]
            up, dn = 0.0070 * (1 - x * x) + 0.0008 - 0.0016 * np.exp(-(x * 6) ** 2), 0.0092 * (1 - x * x)
            return np.where(q[:, 1] < -0.11, np.minimum(np.minimum(up - d, d + dn), (1 - np.abs(x)) * w), -0.01)
        out = [(oval(ex, ez, 0.0135, 0.0056, 1.7), WHITE, 0.62), (oval(ex, ez + 0.0004, 0.0056, 0.0058), DARK, 0.8), (brow, HAIR, 0.8), (lips, LIPS, 1.0)]
        if beard:
            def jaw(q):
                y, z = q[:, 1], p["lip"]
                line = np.interp(y, (-0.15, -0.115, -0.08, -0.05, -0.03), (z + 0.021, z + 0.020, z + 0.022, z + 0.05, z + 0.075))
                return np.minimum(np.minimum(line - q[:, 2], q[:, 2] - np.interp(y, (-0.15, -0.115, -0.085, -0.055, -0.030), (z - 0.056, z - 0.054, z - 0.040, z - 0.012, z + 0.030))), -0.022 - y)
            out.insert(3, (jaw, HAIR, 0.75))
        return out

    # -- hair and hats
    def line(self, front=1.627, ears=False):
        """Positive above the hairline, which can run over the ears."""
        b = self.b
        y, z = b.V[:, 1], b.V[:, 2]
        hl = np.interp(y, (-0.150, -0.120, -0.085, -0.062, -0.046, -0.032, 0.004, 0.020, 0.050), (front, front - 0.010, 1.603, 1.575, 1.553, *((1.535, 1.520, 1.490, 1.460) if ears else (1.603, 1.600, 1.520, 1.470))))
        return np.where(z > b.z(1.44), z - b.z(hl), -1)

    def rim(self, front, side, back):
        """Positive above the edge of a hat."""
        b = self.b
        return np.where(b.V[:, 2] > b.z(1.5), b.V[:, 2] - b.z(np.interp(b.V[:, 1], (-0.15, -0.05, 0.05), (front, side, back))), -1)

    def crown(self, f, off, slot=HAIR, size=(420, 120, 36), th=0.010):
        if slot == HAIR:
            off = off * (0.18 + 0.82 * step(0.0, 0.022, f))
            th = 0.004
        self.cover = np.maximum(self.cover, f)
        self.add(*self.patch(self.b.bald, f, off, th, 8), slot, size, bone="Head")

    def hair(self, kind):
        b = self.b
        x, y, z = b.bald.T
        high = step(b.z(1.60), b.z(1.67), z)
        rough = np.sin(x * 190 + 3 * np.sin(y * 90)) * np.sin(y * 150 + 2) * 0.0022
        if kind == "crop":
            self.crown(self.line(), 0.005 + 0.004 * high)
        elif kind == "short":
            self.crown(self.line(), 0.008 + 0.017 * high * (1 + 0.5 * step(-0.05, -0.14, y)) + rough)
        elif kind == "curly":
            self.crown(self.line(1.620), 0.020 + 0.018 * high + 0.006 * np.sin(x * 230) * np.sin(y * 210) * np.sin(z * 220), size=(620, 150, 40))
        elif kind == "bun":
            self.crown(self.line(1.622), 0.008 + 0.004 * high)
            self.add(*dome((0, 0.075, b.z(1.625)), (0.036, 0.034, 0.036), -0.98, 9, 14), HAIR, (180, 60, 16), bone="Head", shade=0.95)
        elif kind == "tail":
            self.crown(self.line(1.622), 0.008 + 0.005 * high)
            a = b.z(1.60)
            self.add(*tube([(0, 0.050, a), (0, 0.092, a + 0.006), (0.004, 0.112, a - 0.05), (0.006, 0.108, a - 0.13), (0.002, 0.098, a - 0.20), (0, 0.094, a - 0.245)],
                           [0.016, 0.024, 0.030, 0.027, 0.018, 0.004], 9), HAIR, (150, 60, 16), weigh=self.hang)
        else:                                                # bob and long: a curtain from the crown round the back
            self.crown(self.line(1.622, True), 0.015 + 0.006 * high + rough * 0.5)
            bob = kind == "bob"
            low = b.z(1.462 if bob else 1.335)
            P, cols = [], 25
            for i, zz in enumerate(np.linspace(b.z(1.592), low, 9)):
                u = i / 8
                rx = np.interp(zz, (low, b.z(1.47), b.z(1.56), b.z(1.63)), (0.096 if bob else 0.112, 0.094, 0.091, 0.086))
                for t in np.linspace(-1, 1, cols):
                    a = t * math.radians(112 - 14 * u)
                    wave = 1 + 0.03 * math.sin(t * 34 + u * 3)
                    back = 0.103 + (0.010 if bob else 0.030 * step(0.45, 1.0, u))
                    P.append((math.sin(a) * rx * wave, -0.040 + math.cos(a) * back * wave * (1 if abs(a) < 1.57 else 0.8), zz + 0.012 * u * math.cos(t * 9)))
            P = np.array(P)
            F = facing(P, grid(9, cols, False), cols * 4 + 12, (0, 1, 0))
            self.add(*H.shell(P, F, 0.003, 0.012), HAIR, (420, 110, 26), weigh=self.hang, shade=0.95)

    def hang(self, P):
        """Hair that falls past the neck follows the back."""
        b = self.b
        w = np.zeros((len(P), len(BONES)))
        k = step(b.z(1.50), b.z(1.38), P[:, 2])
        w[:, BONES.index("Head")], w[:, BONES.index("Neck")], w[:, BONES.index("Chest")] = 1 - k, k * 0.45, k * 0.55
        return w

    def shroud(self, off, slot, oval=(0.071, 0.098), size=(700, 180, 48), th=0.012):
        """A hood or headscarf: everything but the face."""
        b = self.b
        V = b.bald
        face = np.sqrt((V[:, 0] / oval[0]) ** 2 + ((V[:, 2] - b.z(1.557)) / oval[1]) ** 2) - 1
        f = np.minimum(np.where(V[:, 1] < -0.045, face * 0.08, 0.08), V[:, 2] - b.z(1.385) - 0.36 * V[:, 1])
        U = H.lap(V, b.E, (V[:, 2] > b.z(1.38)).astype(float), 26, 0.6)
        f = np.where(V[:, 2] < b.z(1.46), np.minimum(f, 0.098 * b.k - np.hypot(V[:, 0], V[:, 1] - 0.005)), f)      # tucked in at the shoulders
        self.cover = np.maximum(self.cover, f)
        P, F, _ = H.clip(U, b.F, np.where(b.wa > 0.3, -1, f))
        P = H.trim(P, F, 12)
        o = off + 0.012 * step(b.z(1.60), b.z(1.68), P[:, 2]) + 0.012 * step(0.0, 0.05, P[:, 1])
        self.add(*H.shell(P, F, o, th), slot, size)

    def beanie(self, slot=ACCENT):
        b = self.b
        f = self.rim(1.622, 1.600, 1.560)
        self.crown(f, 0.015 + 0.007 * step(0.034, 0.028, f) + 0.014 * step(b.z(1.65), b.z(1.685), b.V[:, 2]), slot, (420, 110, 32), 0.014)

    def cap(self, slot=ACCENT):
        b = self.b
        self.crown(self.rim(1.628, 1.612, 1.590), 0.011 + 0.014 * step(b.z(1.63), b.z(1.68), b.V[:, 2]), slot, (340, 100, 30))
        P, n = [], 13
        for i in range(4):
            for j in range(n):
                a = (j / (n - 1) - 0.5) * 2.3
                P.append((math.sin(a) * 0.078 * (1 - 0.05 * i), -0.051 - math.cos(a) * (0.092 + 0.024 * i), b.z(1.634) - 0.007 * i - 0.022 * math.sin(a) ** 2))
        P = np.array(P)
        self.add(*H.shell(P, facing(P, grid(4, n, False), n + 6, (0, 0, 1)), 0.002, 0.005), slot, (120, 40, 10), bone="Head", shade=0.85)

    def helmet(self, slot=ACCENT, brim=True):
        b = self.b
        c = (0, -0.045, b.z(1.612))
        self.add(*H.shell(*dome(c, (0.112, 0.138, 0.106), 0.02, 9, 22), 0.0, 0.010), slot, (330, 100, 30), bone="Head")
        if brim:
            P = np.array([(c[0] + math.cos(t) * r * 0.112, c[1] + math.sin(t) * r * 0.138 * (1.12 if math.sin(t) < 0 and r > 1.05 else 1), c[2] + 0.004 - (r - 1) * 0.04)
                          for r in (1.0, 1.14) for t in np.arange(22) * math.pi / 11])
            self.add(*H.shell(P, facing(P, grid(2, 22, True), 0, (0, 0, 1)), 0.002, 0.006), slot, (90, 44, 0), bone="Head", shade=0.9)
            self.add(*box((0, c[1], c[2] + 0.106), (0.020, 0.100, 0.006), 0.004), slot, (44, 12, 0), bone="Head", hard=True)
        else:
            for x in (-0.05, 0, 0.05):
                self.add(*box((x, c[1] + 0.004, c[2] + 0.108 - abs(x) * 0.42), (0.011, 0.085, 0.004), 0.002), DARK, (44, 12, 0), bone="Head", hard=True)
        for s in (-1, 1):
            self.add(*tube([(s * 0.092, -0.050, c[2] - 0.01), (s * 0.080, -0.075, c[2] - 0.07), (s * 0.048, -0.105, b.z(1.462)), (0, -0.115, b.z(1.452))], 0.0045, 5), DARK, (40, 0, 0), bone="Head")

    # -- added pieces
    def girth(self, m, flare=1.0):
        """Half width, half depth and middle of a tube that clears both legs."""
        at = (0.40, 0.58, 0.82, 0.90, 1.02)
        g = (1 + (flare - 1) * np.clip((0.95 - m) / 0.5, 0, 1)) * self.b.k
        return np.interp(m, at, (0.228, 0.216, 0.200, 0.184, 0.158)) * g, np.interp(m, at, (0.140, 0.138, 0.146, 0.140, 0.126)) * g, np.interp(m, (0.40, 0.82, 1.02), (0.006, -0.012, -0.010))

    def skirt(self, z0, z1, flare=1.0, slot=TOP, size=(420, 130, 40), splits=()):
        """Coat tails, a skirt or a dress: a tube round both legs."""
        n, V = 32, []
        for m in np.linspace(z0, z1, 9):
            a, d, c = self.girth(m, flare)
            for t in np.arange(n) * 2 * math.pi / n:
                fold = 1 + 0.028 * step(0.75, 0.45, m) * math.sin(t * 8 + 1)
                V.append((math.sin(t) * a * fold, c - math.cos(t) * d * fold, self.b.z(m)))
        self.add(*H.shell(*outward(np.array(V), grid(9, n, True)), 0.0, 0.010), slot, size, weigh=self.drape, splits=splits)

    def drape(self, P):
        """Cloth round the legs moves with whichever is nearer."""
        b = self.b
        w = np.zeros((len(P), len(BONES)))
        k = step(b.z(0.95), b.z(0.68), P[:, 2]) * 0.96
        s = step(-0.075, 0.075, P[:, 0])
        up = step(b.z(0.94), b.z(1.05), P[:, 2])
        for n, v in (("Hips", (1 - k) * (1 - up)), ("Spine", (1 - k) * up), ("Thigh.L", k * s), ("Thigh.R", k * (1 - s))):
            w[:, BONES.index(n)] = v
        return w

    def collar_ring(self, slot, r=0.012, z=1.418, tall=0.030, lean=0.0, size=(120, 40, 12)):
        """A band round the neck: shirt collar, jacket collar, scarf."""
        b, n, V = self.b, 24, []
        c = np.array((0.0, 0.012))
        P = b.V[(b.wa < 0.3) & (np.abs(b.V[:, 2] - 0.33 * (b.V[:, 1] - 0.012) - b.z(z)) < 0.015)]
        a, q = np.arctan2(P[:, 0], c[1] - P[:, 1]), np.hypot(P[:, 0], P[:, 1] - c[1])
        ts = np.arange(n) * 2 * math.pi / n
        R = np.array([min(np.quantile(q[np.abs((a - t + math.pi) % (2 * math.pi) - math.pi) < 0.25], 0.8), 0.090 * b.k) for t in ts])
        R = (R + np.roll(R, 1) + np.roll(R, -1)) / 3
        for u in (0, 1 / 3, 2 / 3, 1):
            for t, k in zip(ts, R):
                x, y, w = math.sin(t), -math.cos(t), k + r + lean * (1 - u)
                V.append((x * w, y * w + c[1] - 0.006 * u, b.z(z) + 0.33 * y * w + tall * (u - 0.35)))
        self.add(*H.shell(*outward(np.array(V), grid(4, n, True)), 0.0, 0.007), slot, size)

    def hood_down(self, slot=TOP):
        b, P, R = self.b, [], []
        for t in np.linspace(-2.35, 2.35, 13):
            k = math.cos(t / 2)
            P.append((math.sin(t) * 0.094 * b.k, 0.016 + math.cos(t) * (0.082 + 0.026 * k), b.z(1.400) + 0.026 * math.cos(t) - 0.012 * (1 - k)))
            R.append(0.018 + 0.030 * k * k)
        self.add(*tube(P, R, 9, 0.85), slot, (200, 60, 16), bone="Chest", shade=0.95)

    def surface(self, x, z, front=True, lift=0.006):
        """A point on the dressed torso, seen from the front or the back."""
        T = self.T
        y = T[(np.abs(T[:, 0] - x) < 0.02) & (np.abs(T[:, 2] - z) < 0.02) & (self.b.wa < 0.5), 1]
        return np.array((x, y.min() - lift if front else y.max() + lift, z)) if len(y) else np.array((x, -0.1 if front else 0.1, z))

    def shoulder(self, x, lift):
        T = self.T
        k = (np.abs(T[:, 0] - x) < 0.02) & (self.b.wa < 0.6) & (self.b.V[:, 2] < self.b.z(1.45))
        return np.array((x, 0.016, T[k, 2].max() + lift))

    def ribbon(self, pts, w, slot, bone=None, size=(60, 24, 0), th=0.004):
        """A flat strap through points; its width runs across the body."""
        V, high = [], self.b.z(1.375)
        for i, p in enumerate(pts):
            d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
            a = np.cross(d, (p[0] * 0.8, p[1] + 0.012, 0.9 if p[2] > high else 0.05))
            a = a / max(np.linalg.norm(a), 1e-9)
            V += [p - a * w, p + a * w]
        V = np.array(V)
        m = 2 * (len(pts) // 2)
        self.add(*H.shell(V, facing(V, grid(len(pts), 2, False), m, (V[m][0], V[m][1] + 0.012, 0.2)), th / 2, th), slot, size, bone=bone)

    def straps(self, slot, x=0.092, w=0.017):
        z, x = self.b.z, x * self.b.k
        for s in (-1, 1):
            at = lambda q, m, front: self.surface(s * q, z(m), front)
            self.ribbon([at(x * 0.95, 1.30, False), at(x, 1.35, False), self.shoulder(s * x, 0.007), at(x, 1.33, True), at(x * 1.04, 1.26, True), at(x * 1.15, 1.18, True), at(x * 1.38, 1.09, True)], w, slot, "Chest")

    def backpack(self, slot=ACCENT, big=False):
        z = self.b.z
        y = self.surface(0, z(1.18), False)[1]
        if big:                                              # an insulated delivery box
            self.add(*box((0, y + 0.150, z(1.215)), (0.205, 0.150, 0.215), 0.018), slot, (180, 44, 12), bone="Chest", hard=True)
            self.add(*box((0, y + 0.150, z(1.215) + 0.150), (0.208, 0.153, 0.010), 0.004), STRIP, (44, 12, 12), bone="Chest", hard=True)
        else:
            self.add(*box((0, y + 0.066, z(1.185)), (0.140, 0.070, 0.205), 0.045, 0.90), slot, (260, 70, 20), bone="Chest")
            self.add(*box((0, y + 0.142, z(1.120)), (0.105, 0.022, 0.100), 0.020), slot, (120, 30, 0), bone="Chest", shade=0.85)
        self.straps(DARK if big else slot)

    def vest(self, slot=ACCENT, lift=0.010):
        """High-visibility vest over whatever is worn."""
        b, zz = self.b, self.b.z
        x, z = np.abs(b.V[:, 0]), b.V[:, 2]
        arm = H.lap(b.wa[:, None], b.E, 1.0, 14, 0.6)[:, 0]      # the armhole runs round the shoulder joint
        f = np.minimum(np.minimum(self.collar(-0.028), z - zz(0.885)), (0.42 - arm) * 0.14)
        f = np.where(b.V[:, 1] < -0.02, np.minimum(f, x - 0.42 * (z - zz(1.24))), f)
        i, g = self.under                                    # what the vest hides is not worn at all
        self.parts[i].V, self.parts[i].F = self.patch(self.T, np.minimum(np.minimum(g, 0.03 - f), z - zz(1.0)), 0.0)
        band = lambda a, c: (lambda q: np.minimum(q[:, 2] - zz(a), zz(c) - q[:, 2]))
        rail = lambda q: np.minimum(0.020 - np.abs(np.abs(q[:, 0]) - 0.098), q[:, 2] - zz(1.12))
        self.add(*self.patch(self.T + H.normals(self.T, b.F) * lift, f, 0.0, 0.006), slot, (1050, 260, 60), splits=[(band(0.93, 0.972), STRIP, 1), (band(1.078, 1.12), STRIP, 1), (rail, STRIP, 1)])

    def apron(self, slot=ACCENT):
        b, z, V, cols = self.b, self.b.z, [], 13
        rows = np.linspace(1.235, 0.56, 14)
        for m in rows:
            half = np.interp(m, (0.56, 0.95, 1.02, 1.235), (0.175, 0.170, 0.115, 0.095)) * b.k
            a, d, c = self.girth(m)
            for x in np.linspace(-half, half, cols):
                y = c - d * math.sqrt(max(0.05, 1 - (x / (a + 0.01)) ** 2)) - 0.010
                if m > 0.86:
                    on = self.surface(x, z(m), True, 0.010)[1]
                    y = min(y, on) if m < 1.0 else on
                V.append((x, y, z(m)))
        V = np.array(V)
        F = grid(len(rows), cols, False)
        V = H.lap(V, H.edges(F), 1.0, 4, 0.5)
        pocket = lambda q: np.minimum(np.minimum(z(0.90) - q[:, 2], q[:, 2] - z(0.76)), 0.09 - np.abs(q[:, 0]))
        self.add(*H.shell(V, facing(V, F, cols * 3 + 6, (0, -1, 0)), 0.003, 0.006), slot, (330, 100, 28), weigh=self.drape_up, splits=[(pocket, slot, 0.80)])
        for s in (-1, 1):
            self.ribbon([self.surface(s * 0.086, z(1.23)), self.surface(s * 0.082, z(1.31)), self.shoulder(s * 0.070, 0.004)], 0.008, slot, "Chest", (30, 12, 0))

    def drape_up(self, P):
        k = step(self.b.z(1.0), self.b.z(1.18), P[:, 2])[:, None]
        w = self.drape(P) * (1 - k)
        w[:, BONES.index("Chest")] += k[:, 0]
        return w

    def badge(self, slot=DARK):
        """Lanyard and card."""
        z = self.b.z
        for s in (-1, 1):
            self.ribbon([self.surface(s * x, z(m)) for x, m in ((0.060, 1.372), (0.046, 1.31), (0.022, 1.20), (0.004, 1.135))], 0.0045, slot, "Chest", (24, 0, 0), 0.002)
        self.add(*box(self.surface(0, z(1.095), True, 0.010), (0.028, 0.003, 0.040), 0), WHITE, (12, 12, 0), bone="Chest", hard=True)

    def phones(self, slot=DARK):
        """Headphones worn round the head."""
        z = self.b.z(1.565)
        self.add(*tube([(math.sin(t) * 0.100, -0.030, z + 0.012 + math.cos(t) * 0.133) for t in np.linspace(-1.45, 1.45, 11)], 0.0075, 6), slot, (110, 40, 0), bone="Head")
        for s in (-1, 1):
            self.add(*box((s * 0.101, -0.030, z), (0.015, 0.034, 0.040), 0.013), ACCENT, (110, 24, 8), bone="Head")

    def specs(self):
        ex, ez = FACE[self.b.sex]["eye"]
        for s in (-1, 1):
            c = np.array((s * ex, -0.151, ez - 0.002))
            ring = [c + (math.cos(t) * 0.021, 0.012 * max(0, s * math.cos(t)), math.sin(t) * 0.0165) for t in np.linspace(0, 2 * math.pi, 13)]
            self.add(*tube(ring, 0.0018, 4, caps=False), DARK, (96, 0, 0), bone="Head")
            self.add(*tube([c + (s * 0.021, 0.012, 0.004), (s * 0.079, -0.085, ez + 0.002), (s * 0.084, -0.028, ez + 0.002)], 0.0019, 4), DARK, (24, 0, 0), bone="Head")
        self.add(*tube([(-0.013, -0.153, ez), (0, -0.156, ez + 0.003), (0.013, -0.153, ez)], 0.0018, 4), DARK, (16, 0, 0), bone="Head")

    def tie(self):
        V = []
        for m, w in ((1.372, 0.013), (1.33, 0.010), (1.27, 0.016), (1.20, 0.020), (1.13, 0.022)):
            p = self.surface(0, self.b.z(m), True, 0.004)
            V += [p - (w, 0, 0), p - (0, 0.006, 0), p + (w, 0, 0)]
        V = np.array(V)
        self.add(V, facing(V, grid(5, 3, False), 7, (0, -1, 0)), ACCENT, (16, 8, 0), bone="Chest")

    def belt(self, slot=DARK, z=0.965):
        T, V = self.T[(np.abs(self.T[:, 2] - self.b.z(z)) < 0.03) & (self.b.wa < 0.4)], []
        a = np.arctan2(T[:, 0], -(T[:, 1] + 0.012))
        for h in (-0.020, 0.020):
            for t in np.arange(28) * math.pi / 14:
                near = np.abs((a - t + math.pi) % (2 * math.pi) - math.pi) < 0.16
                q = np.hypot(T[near, 0], T[near, 1] + 0.012).max() + 0.008
                V.append((math.sin(t) * q, -0.012 - math.cos(t) * q, self.b.z(z) + h))
        V = np.array(V)
        self.add(*H.shell(*outward(V, grid(2, 28, True)), 0.004, 0.008), slot, (110, 40, 12), bone="Hips")

    def radio(self):
        p = self.surface(0.088 * self.b.k, self.b.z(1.31), True, 0.018)
        self.add(*box(p, (0.018, 0.013, 0.034), 0.004), DARK, (44, 12, 0), bone="Chest", hard=True)
        self.add(*tube([p + (0.010, 0, 0.03), p + (0.012, 0, 0.09)], 0.003, 4), DARK, (16, 0, 0), bone="Chest")

    def held(self):
        """Umbrella and phone, each on a bone of its own that can be put away."""
        n, r, h = 8, 0.53, 0.60
        m = 2 * n
        V = [(0, 0, h + 0.155)]
        for u in (0.25, 0.5, 0.75, 1.0):
            for j in range(m):
                t, k = j * math.pi / n, 0.945 if j % 2 else 1
                V.append((math.cos(t) * r * u * k, math.sin(t) * r * u * k, h + 0.155 * (1 - u ** 2.1) - (0.012 * u * u if j % 2 else 0)))
        F = [(0, 1 + j, 1 + (j + 1) % m) for j in range(m)] + (grid(4, m, True) + 1).tolist()
        V, F = np.array(V, float), np.array(F)
        self.add(V, facing(V, F, 0, (0, 0, 1)), CLOTH, (112, 48, 14), bone=BRELLA, both=True)
        self.add(*tube([(0, 0, -0.09), (0, 0, h + 0.19)], 0.006, 5), DARK, (30, 12, 6), bone=BRELLA)
        self.add(*tube([(0, 0, -0.10), (0, 0, 0.03)], 0.012, 6), DARK, (24, 0, 0), bone=BRELLA)
        self.add(*box((0, 0, 0), (0.036, 0.0045, 0.075), 0.003), DARK, (44, 12, 0), bone=PHONE, hard=True)
        self.add(np.array([(-0.032, -0.0050, -0.068), (0.032, -0.0050, -0.068), (0.032, -0.0050, 0.068), (-0.032, -0.0050, 0.068)]), np.array([(0, 1, 2), (0, 2, 3)]), GLOW, (2, 2, 0), bone=PHONE, hard=True)


def lapels(look, low=1.13, wide=0.066):
    """The open front of a jacket: shirt in the gap, a soft edge either side."""
    z = look.b.z
    side = lambda k, more: (lambda q: wide * np.clip((q[:, 2] - z(low)) / (z(1.40) - z(low)), -1, 1.2) + more * step(z(low), z(1.30), q[:, 2]) - k * q[:, 0])
    front = lambda q: -0.015 - q[:, 1]
    return [((front, side(1, 0.030), side(-1, 0.030)), TOP, 0.72), ((front, side(1, 0), side(-1, 0)), SHIRT, 1.0)]


def zipper(w=0.0045, slot=DARK):
    return [((lambda q: -0.02 - q[:, 1], lambda q: w - q[:, 0], lambda q: w + q[:, 0]), slot, 1.0)]


def build(bodies):
    """All the looks. game/people.js refers to them by name."""
    out = []

    def look(sex, name):
        out.append(Look(bodies[sex], name))
        return out[-1]

    def done(k, **skin):
        k.skin(**skin)
        k.held()
    a = look("m", "suit")
    a.bottom("straight", 0.985)
    a.top("jacket", 1.92, 0.80, splits=lapels(a))
    a.collar_ring(SHIRT, 0.007, 1.420, 0.034)
    a.tie()
    a.shoes()
    a.hair("short")
    done(a)

    a = look("f", "coat")
    a.bottom("slim")
    a.top("jacket", 1.92, 0.975, splits=lapels(a, 1.20, 0.058))
    a.skirt(1.02, 0.47, splits=zipper(0.003, TOP))
    a.belt(TOP, 0.990)
    a.collar_ring(ACCENT, 0.016, 1.418, 0.048, 0.010, (200, 60, 16))
    a.shoes(boot=True)
    a.hair("bob")
    done(a)

    a = look("m", "hoodie")
    a.bottom("straight")
    a.top("hoodie", 1.92, 0.87, splits=zipper())
    a.hood_down()
    a.collar_ring(SHIRT, 0.004, 1.404, 0.020)
    a.backpack()
    a.shoes(sole=WHITE)
    a.hair("curly")
    a.specs()
    done(a)

    a = look("f", "bomber")
    a.bottom("slim")
    a.top("jacket", 1.93, 0.92, splits=zipper())
    a.collar_ring(TOP, 0.012, 1.412, 0.030)
    a.badge()
    a.shoes(sole=WHITE)
    a.hair("bun")
    a.phones()
    done(a)

    a = look("m", "student")
    a.bottom("slim")
    a.top("jacket", 1.90, 0.90, splits=lapels(a, 0.86, 0.060))
    a.collar_ring(TOP, 0.013, 1.414, 0.030, 0.006)
    a.backpack()
    a.shoes(sole=WHITE)
    a.hair("crop")
    a.beanie()
    done(a)

    a = look("f", "puffer")
    a.bottom("slim")
    a.top("puffer", 1.92, 0.88, quilt=True, splits=zipper(), size=(1300, 320, 84))
    a.collar_ring(TOP, 0.022, 1.420, 0.055, 0.006, (200, 60, 16))
    a.shoes(boot=True)
    a.hair("long")
    done(a)

    a = look("m", "guard")
    a.bottom("work")
    a.top("jacket", 1.92, 0.90, splits=zipper())
    a.collar_ring(TOP, 0.010, 1.414, 0.032)
    a.belt()
    a.radio()
    a.badge()
    a.shoes(boot=True)
    a.hair("crop")
    a.cap()
    done(a)

    a = look("m", "builder")
    a.bottom("work")
    a.top("hoodie", 1.92, 0.87, size=(760, 200, 56))
    a.hood_down()
    a.vest()
    a.shoes(boot=True)
    a.hair("crop")
    a.helmet()
    done(a, beard=True)

    a = look("f", "courier")
    a.bottom("slim")
    a.top("jacket", 1.93, 0.88, splits=zipper(0.006, STRIP))
    a.collar_ring(TOP, 0.013, 1.418, 0.045)
    a.backpack(big=True)
    a.shoes(sole=WHITE)
    a.hair("tail")
    a.helmet(brim=False)
    done(a)

    a = look("m", "vendor")
    a.bottom("straight")
    a.top("knit", 1.22, 0.88)
    a.apron()
    a.shoes()
    a.hair("crop")
    a.cap()
    done(a, beard=True)

    a = look("f", "keeper")
    a.bottom("straight")
    a.top("knit", 1.90, 0.88)
    a.apron()
    a.shoes()
    a.shroud(0.010, SHIRT)
    done(a)

    a = look("m", "elder")
    a.bottom("straight")
    a.top("jacket", 1.92, 0.975, splits=lapels(a, 1.12, 0.060))
    a.skirt(1.02, 0.44, splits=zipper(0.003, TOP))
    a.belt(TOP, 0.990)
    a.collar_ring(ACCENT, 0.014, 1.420, 0.045, 0.012, (200, 60, 16))
    a.shoes()
    a.hair("short")
    a.specs()
    done(a, beard=True)

    a = look("f", "dress")
    a.bottom("tights", 0.90)
    a.top("jacket", 1.90, 0.95, splits=lapels(a, 0.80, 0.085))
    a.skirt(0.966, 0.50, 1.12, slot=SHIRT)
    a.collar_ring(TOP, 0.012, 1.412, 0.026, 0.006)
    a.shoes(boot=True)
    a.hair("long")
    done(a)

    a = look("m", "raincoat")
    a.bottom("straight")
    a.top("jacket", 1.93, 0.975, splits=zipper(0.004, STRIP))
    a.skirt(1.02, 0.52, 1.04, splits=zipper(0.004, STRIP))
    a.belt(TOP, 0.990)
    a.shroud(0.020, TOP, (0.074, 0.104))
    a.shoes(boot=True)
    done(a)
    return out


# --------------------------------------------------------------------- export
def turn(P):
    """Raw space to the game's: Y up, facing +Z."""
    return np.column_stack((P[:, 0] * H.S, P[:, 2] * H.S + H.LIFT, -(P[:, 1] - H.BACK) * H.S))


def crease(V, F, deg=38):
    """Split vertices and give flat pieces their own normals."""
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    un = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    keys = [tuple(k) for k in np.round(V, 5)]
    share = {}
    for i, f in enumerate(F):
        for v in f:
            share.setdefault(keys[v], []).append(i)
    P, N, G, seen, lim = [], [], [], {}, math.cos(math.radians(deg))
    for i, f in enumerate(F):
        t = []
        for v in f:
            n = fn[[j for j in share[keys[v]] if un[j] @ un[i] > lim]].sum(0)
            n = n / max(np.linalg.norm(n), 1e-12)
            k = (*keys[v], *np.round(n, 2))
            if k not in seen:
                seen[k] = len(P)
                P.append(V[v])
                N.append(n)
            t.append(seen[k])
        G.append(t)
    return np.array(P), np.array(G), np.array(N)


def finish(look, level):
    """One level of detail: (positions, normals, slot, shade, joints, weights, triangles)."""
    b, out = look.b, []
    for p in look.parts:
        n = p.sizes[level]
        if not n:
            continue
        cuts, tag, V, F = [(p.slot, p.shade)], np.zeros(len(p.F), int), p.V, p.F
        for f, slot, shade in p.splits if level < 2 else ():
            if level == 1 and slot in (WHITE, LIPS) and p.slot == SKIN:
                continue
            old, new = tag, np.full(len(tag), len(cuts))
            for g in f if isinstance(f, tuple) else (f,):    # inside every one of them; what falls out keeps its colour
                Vs, Fs, Ts, Ns, at = [], [], [], [], 0
                for k, m in {(int(a), int(c)) for a, c in zip(old, new)}:
                    here = F[(old == k) & (new == m)]
                    for (P, G), t in zip(cut(V, here, g) if m == len(cuts) else ((V, here),), (m, k)):
                        if len(G):
                            Vs.append(P)
                            Fs.append(G + at)
                            Ts.append(np.full(len(G), k))
                            Ns.append(np.full(len(G), t))
                            at += len(P)
                V, F, old, new = np.concatenate(Vs), np.concatenate(Fs), np.concatenate(Ts), np.concatenate(Ns)
            tag = new
            cuts.append((slot, shade * p.shade))
        if not p.hard:
            V, F, tag = thin(V, F, tag, n, (0.0040, 0.010, 1)[level] if p.slot == SKIN else (0.026, 0.06, 1)[level], p.slot != SKIN and level < 2)
        pieces = [(V, F[tag == k], *cuts[k]) for k in np.unique(tag)]
        fine = None if p.hard else (tree(p.V), H.normals(p.V, p.F))
        for P, G, slot, shade in pieces:
            used, G = np.unique(G, return_inverse=True)          # hems leave spare vertices behind
            P, G = P[used], G.reshape(-1, 3)
            if p.hard:
                P, G, N = crease(P, G)
            else:
                own = H.normals(P, G)
                N = np.zeros_like(P)
                for i, q in enumerate(P):
                    # the fine surface knows the true slope, but not across a hem
                    hit = [fine[1][j] / (d + 1e-4) for _, j, d in fine[0].find_n(q, 4) if fine[1][j] @ own[i] > 0.2]
                    N[i] = sum(hit) if hit else own[i]
                N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
            W = np.zeros((len(P), len(BONES) + 2))
            if p.bone is not None:
                W[:, p.bone if isinstance(p.bone, int) else BONES.index(p.bone)] = 1
            else:
                W[:, :-2] = p.weigh(P) if p.weigh else np.array([sum(b.W[j] / (d + 1e-4) for _, j, d in b.kd.find_n(q, 7)) for q in P])
            out.append((P, N, np.full(len(P), slot), np.full(len(P), shade), W, G))
            if p.both:
                out.append((P, -N, np.full(len(P), slot), np.full(len(P), shade * 0.55), W, G[:, ::-1]))
    P, N, slot, shade, W = (np.concatenate([o[i] for o in out]) for i in range(5))
    at = np.cumsum([0] + [len(o[0]) for o in out])
    F = np.concatenate([o[5] + a for o, a in zip(out, at)])
    loose = W[:, BRELLA] + W[:, PHONE] > 0.5
    shade = shade * occlusion(P, N, F, loose, 40 if level == 0 else 24)
    J = np.argsort(-W, axis=1)[:, :4]
    w = np.take_along_axis(W, J, 1)
    w[w < 0.02 * w[:, :1]] = 0
    w /= w.sum(1, keepdims=True)
    q = np.floor(w * 255 + 0.5).astype(int)
    q[:, 0] += 255 - q.sum(1)
    pos = turn(P)
    pos[loose] = np.column_stack((P[loose, 0], P[loose, 2], -P[loose, 1]))      # held things keep their own origin
    return pos, np.column_stack((N[:, 0], N[:, 2], -N[:, 1])), slot, shade, J, q, F


def occlusion(P, N, F, loose, rays):
    bvh = BVHTree.FromPolygons(P.tolist(), F[~loose[F[:, 0]]].tolist())
    dirs = []
    for i in range(rays):
        z = math.sqrt(1 - (i + 0.5) / rays)
        r, t = math.sqrt(1 - z * z), i * 2.39996
        dirs.append((r * math.cos(t), r * math.sin(t), z))
    out = np.ones(len(P))
    for i in np.nonzero(~loose)[0]:
        n = Vector(N[i])
        t = n.orthogonal().normalized()
        c = n.cross(t)
        o = Vector(P[i]) + n * 0.006
        s = 0
        for x, y, z in dirs:
            hit = bvh.ray_cast(o, t * x + c * y + n * z, 0.30)
            s += 1 if hit[0] is None else (hit[3] / 0.30) ** 0.7
        out[i] = 0.30 + 0.70 * s / rays
    return out


# ---------------------------------------------------------------------- clips
CALM = {"Shoulder": 0.35, "Forearm": 0.72, "Hand": 0.12}


def clips(body):
    """Local rotations per bone, plus the pelvis, for everything people do."""
    J = H.joints(body.flat)
    B = H.bones(J)
    M.B.update(B)
    M.J.update(J)
    M.ORDER[:] = list(B)
    M.L_UP, M.L_FO = np.linalg.norm(J["ELB"] - J["SHO"]), np.linalg.norm(J["WRI"] - J["ELB"])
    ease = lambda p: {**p, "lx": p["lx"] - 0.055, "rx": p["rx"] - 0.055, "ax": p["ax"] - 0.055, "bx": p["bx"] - 0.045, "ay": p["ay"] * 0.6, "by": p["by"] * 0.6, "ak": 0.12, "bk": 0.12}
    S = {**ease(M.IDLE), "pq": 0, "sy": 0, "hy": 0}
    talk = {**S, "lx": 0.10, "ly": 0.20, "lz": -0.36, "le": 0.35, "rx": 0.08, "ry": 0.26, "rz": -0.30, "re": 0.35, "lc": 0.25, "rc": 0.20}
    TALK = [(0, talk), (0.7, {**talk, "rx": 0.16, "ry": 0.31, "rz": -0.20, "sy": 5, "hp": -5, "rc": 0.1}), (1.5, {**talk, "rx": 0.05, "rz": -0.33, "lx": 0.17, "ly": 0.26, "lz": -0.26, "sy": -5, "hp": 0, "hy": 4}),
            (2.3, {**talk, "lx": 0.20, "ly": 0.30, "lz": -0.20, "rx": 0.18, "ry": 0.30, "rz": -0.22, "hp": -4, "sp": 1}), (3.2, {**talk, "sr": 2, "hy": -5}),
            (4.1, {**talk, "rx": 0.10, "ry": 0.34, "rz": -0.14, "rc": 0.35, "sy": 4, "hp": 3}), (5.0, talk)]
    phone = {**S, "hy": -4, "hp": 24, "sp": 7, "rx": -0.09, "ry": 0.25, "rz": -0.235, "re": 0.10, "rc": 0.55, "lx": 0.12, "lz": -0.50, "lc": 0.4}
    guard = {**S, "sp": 1, "hp": -2, "lx": -0.12, "ly": 0.20, "lz": -0.44, "le": 0.45, "rx": -0.15, "ry": 0.175, "rz": -0.45, "re": 0.45, "lc": 0.6, "rc": 0.6, "ax": 0.17, "bx": 0.17, "ay": 0.02, "by": 0.0}
    wave = {**S, "rx": 0.24, "ry": 0.16, "rz": 0.22, "re": 0.75, "rc": 0.05}
    jump = {**S, "pz": 0.90, "py": -0.10, "pp": -4, "sp": 10, "hp": -8, "lx": 0.16, "ly": 0.30, "lz": 0.02, "le": 0.6, "rx": 0.14, "ry": 0.32, "rz": 0.05, "re": 0.6, "lc": 0.05, "rc": 0.05, "ax": 0.17, "ay": 0.12, "bx": 0.17, "by": -0.22, "bz": 0.12, "bp": 24}
    sit = {**S, "pz": 0.545, "py": -0.02, "pp": -4, "sp": 12, "hp": -4, "lx": 0.02, "ly": 0.36, "lz": -0.36, "le": 0.5, "rx": 0.02, "ry": 0.34, "rz": -0.37, "re": 0.5, "ax": 0.13, "ay": 0.46, "bx": 0.15, "by": 0.42, "bz": 0.095, "ak": 0.2, "bk": 0.2}
    brella = {**S, "rx": -0.02, "ry": 0.24, "rz": -0.20, "re": 0.12, "rc": 0.9}
    walk, meta = M.cycle("02_01", lo=0.8, hi=1.4, curl=0.36, arms=0.92)
    calm, slow = M.cycle("02_01", lo=0.8, hi=1.4, curl=0.36, arms=0.62, stride=0.92)
    stand = [M.solve(ease(M.idle(k / 60))) for k in range(61)]
    # name: frames, seconds, loops, metres a second, keep every nth frame
    sets = {"walk": (walk, None, True, meta["speed"], 1), "stroll": (calm, None, True, slow["speed"], 1), "stand": (stand, 8.0, True, 0, 1),
            "talk": (M.keyed(TALK, True), None, True, 0, 2), "phone": (M.keyed(M.sway(phone, 4.0, hp=3, sp=-1.5, rz=0.006), True), None, True, 0, 6),
            "guard": (M.keyed(M.sway(guard, 5.0, hy=16, sp=1.5, px=0.012), True), None, True, 0, 6),
            "wave": (M.keyed([(0, S), (0.35, wave), (0.55, {**wave, "rx": 0.34}), (0.75, wave), (0.95, {**wave, "rx": 0.34}), (1.15, wave), (1.6, S)], False), None, False, 0, 2),
            "startle": (M.keyed([(0, S), (0.14, jump), (0.45, {**jump, "lz": -0.06, "rz": -0.04}), (1.0, S)], False), None, False, 0, 1),
            "sit": (M.keyed(M.sway(sit, 6.0, hy=22, sp=2, hp=-3), True), None, True, 0, 6), "brella": (M.keyed(M.sway(brella, 1.0), True), None, True, 0, 30)}
    hip = np.array(B["Hips"][0])
    head, data = {}, []
    for name, (frames, dur, loop, speed, keep) in sets.items():
        prev, rows = {}, []
        for D in frames[::keep]:
            h = D["Hips"][1] - hip
            row = [h[0], h[2], -h[1]]
            for n in BONES:
                p = body.par[n]
                q = Matrix((D[p][0].T if p else np.eye(3)) @ D[n][0]).to_quaternion()
                if speed and n[:-2] in CALM:
                    q = Quaternion().slerp(q if q.w >= 0 else -q, CALM[n[:-2]])
                if n in prev and prev[n].dot(q) < 0:
                    q.negate()
                prev[n] = q
                row += [q.x, q.z, -q.y, q.w]
            rows.append(row)
        head[name] = dict(n=len(rows), dur=round(dur or (len(rows) - 1) * keep / M.FPS, 4), loop=loop, speed=speed, at=sum(len(d) for d in data))
        data.append(np.array(rows))
    log("clips", {k: (v["n"], v["dur"], v["speed"]) for k, v in head.items()})
    return head, np.concatenate(data)


def rest(body):
    return np.round(turn(np.array([body.head[n] for n in BONES], float)), 5).tolist()


def write(bodies, looks, anim, frames):
    blob = bytearray()

    def put(a, kind):
        blob.extend(bytes(-len(blob) % 4))
        at = len(blob)
        blob.extend(np.asarray(a).astype(kind).tobytes())
        return at
    par = bodies["m"].par
    head = dict(bones=BONES, parent=[BONES.index(par[n]) if par[n] else -1 for n in BONES], rest={s: rest(b) for s, b in bodies.items()}, clips=anim, stride=3 + 4 * len(BONES), looks=[])
    head["frames"] = put(np.clip(frames * 16384, -32767, 32767).round(), "<i2")
    for k in looks:
        lods = []
        for pos, nor, slot, shade, J, w, F in k.done:
            z = np.zeros(len(pos))
            lods.append(dict(v=len(pos), i=int(F.size), pos=put(np.column_stack((pos / 2.0 * 32767, z)).round(), "<i2"), nor=put(np.column_stack((nor * 127, z)).round(), "i1"),
                             tone=put(np.column_stack((slot, np.clip(shade * 160, 0, 255).round())), "u1"), joint=put(J, "u1"), weight=put(w, "u1"), index=put(F, "<u2")))
        head["looks"].append(dict(name=k.name, sex=k.b.sex, lods=lods))
    text = json.dumps(head, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    with open(OUT, "wb") as f:
        f.write(b"NWPL" + struct.pack("<I", len(text)) + text + blob)
    log("wrote", OUT, round(os.path.getsize(OUT) / 1e6, 2), "MB")


# -------------------------------------------------------------- contact sheet
TONES = {SKIN: (0.62, 0.42, 0.31), HAIR: (0.09, 0.06, 0.045), TOP: (0.20, 0.25, 0.34), SHIRT: (0.70, 0.70, 0.68), BOTTOM: (0.13, 0.14, 0.17), SHOES: (0.10, 0.08, 0.07), ACCENT: (0.55, 0.26, 0.10),
         WHITE: (0.85, 0.84, 0.82), DARK: (0.05, 0.05, 0.055), LIPS: (0.50, 0.25, 0.21), CLOTH: (0.12, 0.13, 0.16), STRIP: (0.9, 0.92, 0.85), GLOW: (0.6, 0.8, 1.0)}
VARY = {"coat": {TOP: (0.42, 0.30, 0.19)}, "hoodie": {TOP: (0.28, 0.33, 0.30)}, "puffer": {TOP: (0.45, 0.12, 0.10)}, "guard": {TOP: (0.07, 0.08, 0.11), ACCENT: (0.06, 0.07, 0.10)}, "builder": {ACCENT: (0.95, 0.42, 0.05), TOP: (0.2, 0.2, 0.22)},
        "keeper": {ACCENT: (0.16, 0.30, 0.24), SHIRT: (0.30, 0.20, 0.32), TOP: (0.6, 0.55, 0.48)}, "vendor": {ACCENT: (0.75, 0.73, 0.70), TOP: (0.35, 0.10, 0.09)}, "elder": {HAIR: (0.55, 0.54, 0.52), TOP: (0.16, 0.15, 0.14)},
        "dress": {SHIRT: (0.10, 0.28, 0.27), TOP: (0.10, 0.10, 0.11)}, "raincoat": {TOP: (0.75, 0.55, 0.08)}, "courier": {TOP: (0.10, 0.42, 0.36), ACCENT: (0.10, 0.42, 0.36)}}


def pose_at(head, frames, body, name, t):
    c = head[name]
    row = frames[c["at"] + int(round(t * (c["n"] - 1)))]
    R0, rot, pos = np.array(rest(body)), [], []
    for i, n in enumerate(BONES):
        x, y, z, w = row[3 + 4 * i:7 + 4 * i]
        q = np.array(Quaternion((w, x, y, z)).to_matrix())
        p = BONES.index(body.par[n]) if body.par[n] else -1
        rot.append(q if p < 0 else rot[p] @ q)
        pos.append(R0[i] + row[:3] if p < 0 else pos[p] + rot[p] @ (R0[i] - R0[p]))
    return rot, pos, R0


def sheet(looks, head, frames, path, pose, high, mid, gap=0.95, spin=24, levels=(0,), px=1900):
    """Workbench render of every look, posed, to judge by eye."""
    sc = bpy.context.scene
    for o in list(sc.collection.objects):
        bpy.data.objects.remove(o)
    n, hand = 0, BONES.index("Hand.R")
    for level in levels:
        for i, k in enumerate(looks):
            clip, t = pose[i % len(pose)]
            rot, pos, R0 = pose_at(head, frames, k.b, clip, t)
            P, N, slot, shade, J, w, F = k.done[level]
            A = np.zeros_like(P)
            grip = pos[hand] + rot[hand] @ np.array((-0.02, -0.075, 0.02))
            for c in range(4):
                for b in np.unique(J[:, c]):
                    s = J[:, c] == b
                    if b < len(BONES):
                        q = (P[s] - R0[b]) @ rot[b].T + pos[b]
                    else:
                        q = grip + P[s] * (b == (BRELLA if clip == "brella" else PHONE if clip == "phone" else -1))
                    A[s] += q * (w[s, c:c + 1] / 255)
            me = bpy.data.meshes.new(k.name)
            me.from_pydata(np.column_stack((A[:, 0], -A[:, 2], A[:, 1])).tolist(), [], F.tolist())
            tone = {**TONES, **VARY.get(k.name, {})}
            me.color_attributes.new("Col", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.array([(*(np.array(tone[int(a)]) * min(1.2, h)), 1) for a, h in zip(slot, shade)]).ravel())
            ob = bpy.data.objects.new(k.name, me)
            for q in me.polygons:
                q.use_smooth = True
            B = np.zeros_like(N)
            for c in range(4):
                for b in np.unique(J[:, c]):
                    q = J[:, c] == b
                    B[q] += N[q] @ (rot[b].T if b < len(BONES) else np.eye(3)) * w[q, c:c + 1]
            B /= np.maximum(np.linalg.norm(B, axis=1, keepdims=True), 1e-9)
            me.normals_split_custom_set_from_vertices([(a, -c, b) for a, b, c in B])
            sc.collection.objects.link(ob)
            ob.location, ob.rotation_euler = (n * gap, 0, 0), (0, 0, math.radians(spin))
            n += 1
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera, cam.data.type, cam.data.ortho_scale = cam, "ORTHO", n * gap
    cam.location, cam.rotation_euler = ((n - 1) * gap / 2, -8, mid), (math.pi / 2, 0, 0)
    sc.render.engine, sc.view_settings.view_transform = "BLENDER_WORKBENCH", "Standard"
    sc.display.shading.light, sc.display.shading.color_type = "STUDIO", "VERTEX"
    sc.render.resolution_x, sc.render.resolution_y = px, int(px * high / (n * gap))
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    log("sheet", path)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bodies = {"m": Body("m")}
    bodies["f"] = Body("f", bodies["m"])
    log("bodies ready")
    anim, frames = clips(bodies["m"])
    looks = build(bodies)
    if "--only" in ARGS:
        looks = [k for k in looks if k.name in ARGS[ARGS.index("--only") + 1].split(",")]
    log(len(looks), "looks cut")
    for k in looks:
        k.done = [finish(k, i) for i in range(3)]
        log(k.name, [(len(d[0]), len(d[6])) for d in k.done])
    if "--only" not in ARGS:
        write(bodies, looks, anim, frames)
    if "--sheet" in ARGS:
        to = lambda n: os.path.join(ARGS[ARGS.index("--sheet") + 1], n)
        half = max(1, (len(looks) + 1) // 2)
        poses = [("stand", 0), ("walk", 0.0), ("stroll", 0.25), ("talk", 0.45), ("phone", 0.2), ("guard", 0), ("brella", 0)]
        for i, part in enumerate((looks[:half], looks[half:])):
            if part:
                sheet(part, anim, frames, to(f"people{i}.png"), poses, 2.12, 1.02)
                sheet(part, anim, frames, to(f"faces{i}.png"), [("stand", 0)], 0.62, 1.60, gap=0.42, spin=16)
                sheet(part, anim, frames, to(f"backs{i}.png"), [("walk", 0.3)], 2.12, 1.02, spin=205)
        sheet(looks[:1] * 6, anim, frames, to("strip.png"), [("walk", i / 6) for i in range(6)], 2.12, 1.02, spin=80)
        sheet(looks[:7], anim, frames, to("levels.png"), [("walk", 0.1)], 2.12, 1.02, levels=(1, 2))


if __name__ == "__main__":
    main()
