"""Build the NightWatch avatar: body, suit, textures, rig.

    blender --background --factory-startup --python assets/blender/build_hero.py -- [--size 2048] [--notex] [--sheet DIR [--clips A,B]]

The finished model is cached in source/cache, so `--motion` rebuilds only the
animation, `--paint` only the textures and `--lite` only the phone's model.

Starts from a CC0 anatomical mesh (Blender Studio human base meshes), turns it
into an original masked character, and hands the rig to hero_motion.py for
animation. Writes project/public/models/hero.glb, hero-lite.glb and the
textures/hero-*.webp set. Source assets are described in 04_World/Asset_Registry.md.

Space: metres, Z up, the character faces -Y, its left is +X.
"""
import json
import math
import os
import sys
import time

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REPO = os.path.dirname(os.path.dirname(HERE))
PUB = os.path.join(REPO, "project", "public")
SRC = os.path.join(HERE, "source")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SIZE = int(ARGS[ARGS.index("--size") + 1]) if "--size" in ARGS else 2048
T0 = time.time()

S, LIFT, BACK = 1.07, 0.022, 0.03          # base mesh to hero space
BODY, BOOT, SOLE, GAUNT, DEVICE, BELT, HOOD, VISOR, PLATE, MASK = range(10)


def log(*a):
    print(f"[hero {time.time() - T0:5.1f}s]", *a, flush=True)


def H(x, y, z):
    return np.array((x * S, (y - BACK) * S, z * S + LIFT))


# ------------------------------------------------------------------ mesh help
def normals(V, F):
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    n = np.cross(b - a, c - a)
    N = np.zeros_like(V)
    for i in range(3):
        np.add.at(N, F[:, i], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def edges(F):
    e = np.sort(np.concatenate((F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]])), axis=1)
    return np.unique(e, axis=0)


def lap(V, E, w, it, lam=0.5):
    """Laplacian smoothing with a per-vertex weight."""
    V = V.copy()
    if np.ndim(w) and it > 4 and (np.asarray(w) > 0).mean() < 0.4:      # work on the affected region only
        on = np.asarray(w) > 0
        E = E[on[E].any(1)]
        ids = np.unique(E)
        if len(ids) < len(V):
            back = np.zeros(len(V), int)
            back[ids] = np.arange(len(ids))
            V[ids] = lap(V[ids], back[E], np.asarray(w)[ids], it, lam) if len(ids) else V[ids]
            return V
    deg = np.bincount(E.ravel(), minlength=len(V)).astype(float)
    k = (np.asarray(w) * lam)[:, None] if np.ndim(w) else w * lam
    for _ in range(it):
        s = np.zeros_like(V)
        np.add.at(s, E[:, 0], V[E[:, 1]])
        np.add.at(s, E[:, 1], V[E[:, 0]])
        V += k * (s / np.maximum(deg, 1)[:, None] - V)
    return V


def clip(V, F, f):
    """Keep the part of a triangle mesh where f > 0, cut exactly on f = 0."""
    s = f > 0
    k = s[F].sum(1)
    out = [tuple(t) for t in F[k == 3]]
    P, Q, cut = list(V), list(f), {}

    def mid(i, j):
        key = (min(i, j), max(i, j))
        if key not in cut:
            u = f[i] / (f[i] - f[j])
            cut[key] = len(P)
            P.append(V[i] + (V[j] - V[i]) * u)
            Q.append(0.0)
        return cut[key]
    for t in F[(k > 0) & (k < 3)]:
        poly = []
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            if s[a]:
                poly.append(a)
            if s[a] != s[b]:
                poly.append(mid(a, b))
        out += [(poly[0], poly[i], poly[i + 1]) for i in range(1, len(poly) - 1)]
    F2 = np.array(out)
    used, inv = np.unique(F2, return_inverse=True)
    return np.array(P)[used], inv.reshape(F2.shape), np.array(Q)[used]


def rim_of(F):
    """Directed boundary edges of an open patch."""
    e = np.concatenate((F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]))
    _, first, cnt = np.unique(np.sort(e, axis=1), axis=0, return_index=True, return_counts=True)
    return e[first[cnt == 1]]


def trim(V, F, it=14):
    """Even out a cut edge by sliding rim vertices along the rim only."""
    r = rim_of(F)
    on = np.zeros(len(V), bool)
    on[r] = True
    return lap(V, r, on.astype(float), it, 0.5)


def shell(V, F, off, th):
    """Turn an open patch into a plate: outer skin plus a rolled rim."""
    N = normals(V, F)
    rim = rim_of(F)
    n = len(V)
    off = np.asarray(off)[:, None] if np.ndim(off) else off
    P = np.concatenate((V + N * off, V + N * (off - th)))
    G = np.concatenate((F, np.stack((rim[:, 1], rim[:, 0], rim[:, 0] + n), 1), np.stack((rim[:, 1], rim[:, 0] + n, rim[:, 1] + n), 1)))
    return P, G


def obj(name, V, F, rid, edge=None):
    used, F = np.unique(F, return_inverse=True)
    V, F = V[used], F.reshape(-1, 3)
    edge = None if edge is None else np.asarray(edge)[used]
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], [tuple(int(i) for i in f) for f in F])
    me.validate()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    tag(ob, rid, edge)
    return ob


def tag(ob, rid, edge=None):
    a = ob.data.attributes.new("rid", "FLOAT", "POINT")
    a.data.foreach_set("value", np.full(len(ob.data.vertices), rid, np.float32))
    a = ob.data.attributes.new("rim", "FLOAT", "POINT")
    a.data.foreach_set("value", np.full(len(ob.data.vertices), 1.0, np.float32) if edge is None else np.asarray(edge, np.float32))


def coords(me):
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def tris(me):
    me.calc_loop_triangles()
    t = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", t)
    return t.reshape(-1, 3)


def apply(ob, kind, **k):
    m = ob.modifiers.new(kind, kind)
    for a, b in k.items():
        setattr(m, a, b)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    ob.modifiers.clear()
    old = ob.data
    ob.data = me
    bpy.data.meshes.remove(old)
    return ob


def reduce(ob, tri):
    n = len(tris(ob.data))
    return apply(ob, "DECIMATE", ratio=min(1, tri / n)) if n > tri else ob


def join(obs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    obs[0].name = name
    return obs[0]


# ----------------------------------------------------------------------- body
def load_body():
    with bpy.data.libraries.load(os.path.join(SRC, "human_base_meshes_bundle.blend"), link=False) as (_, b):
        b.objects = ["GEO-body_male_realistic"]
    o = b.objects[0]
    bpy.context.scene.collection.objects.link(o)
    o.modifiers[0].uv_smooth = "NONE"
    return o


def level(o, n):
    o.modifiers[0].levels = o.modifiers[0].render_levels = n
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    return bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)


def soften(V, F):
    """Face, ears and skin detail disappear under a tight mask and suit."""
    E = edges(F)
    x, y, z = np.abs(V[:, 0]), V[:, 1], V[:, 2]

    def blob(c, r):
        return np.clip(1.6 - 1.6 * np.sqrt(((x - c[0]) / r[0]) ** 2 + ((y - c[1]) / r[1]) ** 2 + ((z - c[2]) / r[2]) ** 2), 0, 1)
    ear = blob((0.085, -0.03, 1.55), (0.040, 0.055, 0.055))
    face = blob((0.0, -0.13, 1.555), (0.085, 0.075, 0.085))
    V = lap(V, E, ear, 420, 0.95)
    V = lap(V, E, face, 90, 0.8)
    x, y, z = np.abs(V[:, 0]), V[:, 1], V[:, 2]
    body = blob((0.09, -0.12, 1.20), (0.05, 0.05, 0.05)) + blob((0, -0.12, 1.006), (0.04, 0.05, 0.04)) + blob((0, -0.10, 0.80), (0.10, 0.09, 0.09)) + blob((0, 0.05, 0.86), (0.07, 0.09, 0.12))
    V = lap(V, E, np.clip(body, 0, 1), 60, 0.8)
    nail = (z < 0.86) & (z > 0.70) & (x > 0.33)
    return lap(V, E, 0.55 * nail, 14, 0.6)


# ---------------------------------------------------------------- suit pieces
def arm_frame(J, side):
    """Origin at the wrist, u toward the elbow, w out of the back of the hand."""
    e, w = J["ELB"].copy(), J["WRI"].copy()
    mid = J["Middle1"] - w
    lat = J["Index1"] - J["Little1"]
    out = np.cross(lat, mid)                  # left hand: away from the body
    out /= np.linalg.norm(out)
    if out[0] < 0:
        out = -out
    u = (e - w) / np.linalg.norm(e - w)
    out -= u * (out @ u)
    out /= np.linalg.norm(out)
    v = np.cross(out, u)
    return w, u, v, out


def bevel_box(c, ax, r, b):
    """Chamfered box: centre, three axes, half sizes, chamfer."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2)
    for v in bm.verts:
        v.co = Vector(np.array(v.co) * r)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=b, segments=2, profile=0.6, affect="EDGES")
    bmesh.ops.triangulate(bm, faces=bm.faces)
    V = np.array([v.co for v in bm.verts]) @ np.array(ax) + c
    F = np.array([[v.index for v in f.verts] for f in bm.faces])
    bm.free()
    return V, F


def merge(parts):
    V, F, n = [], [], 0
    for v, f in parts:
        V.append(v)
        F.append(np.asarray(f) + n)
        n += len(v)
    return np.concatenate(V), np.concatenate(F)


def mirror(V, F):
    return V * np.array((-1, 1, 1)), F[:, ::-1]


def boots(V, F, J):
    top = H(0, 0, 0.255)[2]
    v, f, _ = clip(V, F, np.where(V[:, 0] > 0, top + 0.02 - V[:, 2], -1))
    n = normals(v, f)
    toe = np.clip((-0.02 - v[:, 1]) / 0.05, 0, 1)
    v = v + n * (0.007 + 0.006 * toe)[:, None]
    # cap the ankle so the volume is closed, then fuse the toes into one box
    rim = rim_of(f)
    c = len(v)
    v = np.concatenate((v, v[rim[:, 0]].mean(0, keepdims=True)))
    f = np.concatenate((f, np.stack((rim[:, 1], rim[:, 0], np.full(len(rim), c)), 1)))
    ob = obj("boot", v, f, BOOT)
    apply(ob, "REMESH", mode="VOXEL", voxel_size=0.0048, use_smooth_shade=True)
    v, f = coords(ob.data), tris(ob.data)
    bpy.data.objects.remove(ob)
    E = edges(f)
    toe = np.clip((-0.03 - v[:, 1]) / 0.05, 0, 1)
    v = lap(v, E, 0.25 + 0.75 * toe, 26, 0.7)
    v[:, 2] = np.maximum(v[:, 2], 0.020)
    v, f, _ = clip(v, f, top - v[:, 2])
    # sole: follow the footprint, wider at ball and heel
    low = v[v[:, 2] < 0.040][:, :2]
    c2 = np.array((low[:, 0].mean(), (low[:, 1].min() + low[:, 1].max()) / 2))
    d = low - c2
    ang, r = np.arctan2(d[:, 1], d[:, 0]), np.hypot(d[:, 0], d[:, 1])
    K = 56
    th = np.arange(K) / K * 2 * math.pi
    rad = np.array([r[np.abs(np.angle(np.exp(1j * (ang - t)))) < 0.10].max(initial=0.03) for t in th])
    for _ in range(3):
        rad = (np.roll(rad, 1) + 2 * rad + np.roll(rad, -1)) / 4
    dirs = np.stack((np.cos(th), np.sin(th)), 1)
    toeup = lambda p: 0.010 * np.clip((-0.13 - p[:, 1]) / 0.07, 0, 1) ** 2
    rings = []
    for off, z in ((-0.004, 0.0), (0.003, 0.004), (0.0065, 0.014), (0.0055, 0.025), (0.0005, 0.030), (-0.012, 0.031)):
        p = c2 + dirs * (rad + off)[:, None]
        rings.append(np.column_stack((p, z + toeup(p) * (1 if z < 0.02 else 0.5))))
    sv = np.concatenate(rings + [np.array([[c2[0], c2[1], 0.0]])])
    sf = []
    for a in range(len(rings) - 1):
        for i in range(K):
            j = (i + 1) % K
            sf += [(a * K + i, a * K + j, a * K + K + j), (a * K + i, a * K + K + j, a * K + K + i)]
    sf += [((i + 1) % K, i, len(sv) - 1) for i in range(K)]
    boot = reduce(obj("boot", v, f, BOOT, top - v[:, 2]), 2100)
    bv, bf = coords(boot.data), tris(boot.data)
    edge = top - bv[:, 2]
    bpy.data.objects.remove(boot)
    sf = np.array(sf)
    out = []
    for k in (lambda a, b: (a, b), mirror):
        out += [obj("Boot", *k(bv, bf), BOOT, edge), obj("Sole", *k(sv, sf), SOLE)]
    # cuff: a folded collar around the top
    cv, cf, ce = clip(V, F, np.where(V[:, 0] > 0, np.minimum(top + 0.004 - V[:, 2], V[:, 2] - (top - 0.034)), -1))
    cv = lap(trim(cv, cf), edges(cf), 1, 6)
    cv, cf = shell(cv, cf, 0.0125, 0.009)
    for k in (lambda a, b: (a, b), mirror):
        o = obj("Cuff", *k(cv, cf), BOOT, np.concatenate((ce, ce * 0)))
        out.append(reduce(o, 520))
    return out


def plates(V, F, J):
    out = []

    def both(name, v, f, rid, edge, n):
        for k in (lambda a, b: (a, b), mirror):
            o = obj(name, *k(v, f), rid, edge)
            out.append(reduce(o, n) if n else o)

    def plate(name, field, off, th, rid, n, sm=8, one=False):
        v, f, e = clip(V, F, field)
        inside = np.ones(len(v))
        inside[rim_of(f)] = 0
        v = trim(lap(v, edges(f), inside, sm, 0.5), f, 24)
        nv = normals(v, f)
        for i, q in enumerate(v):               # smoothing sinks curved plates: lift them clear again
            c, nn, _, _ = tree.find_nearest(Vector(q))
            s_ = float((Vector(q) - c) @ nn)
            if s_ < 0:
                v[i] = q - nv[i] * s_
        p, g = shell(v, f, off, th)
        edge = np.concatenate((e, e * 0))
        n = None
        if one:
            out.append(obj(name, p, g, rid, edge))
        else:
            both(name, p, g, rid, edge, n)
    tree = BVHTree.FromPolygons([tuple(q) for q in V], [tuple(int(i) for i in t) for t in F])
    x, y, z = V.T
    w, u, v_, o = arm_frame(J, 1)
    d = V - w
    t = d @ u
    armlen = np.linalg.norm(J["ELB"] - w)
    onarm = (np.linalg.norm(d - np.outer(t, u), axis=1) < 0.085) & (x > 0.24)
    # gauntlet: long on the outside of the forearm, cut back at the elbow crease
    lo, hi = 0.012, armlen * (0.70 + 0.10 * np.clip((d @ o) / 0.04, -1, 1))
    plate("Gauntlet", np.where(onarm, np.minimum(t - lo, hi - t), -1), 0.0062, 0.005, GAUNT, 1100)
    # web launcher: housing over the wrist, nozzle toward the palm, side rails
    ax = np.array((u, v_, o))
    skin = lambda s: float(((d @ o)[onarm & (np.abs(t - s) < 0.012)]).max())
    under = lambda s: float(((d @ o)[onarm & (np.abs(t - s) < 0.012)]).min())
    parts = [bevel_box(w + u * 0.070 + o * (skin(0.07) + 0.0095), ax, (0.034, 0.0165, 0.0075), 0.0035),
             bevel_box(w + u * 0.070 + o * (skin(0.07) + 0.0175), ax, (0.020, 0.0085, 0.0035), 0.002),
             bevel_box(w + u * 0.034 - o * (-under(0.034) + 0.0080), ax, (0.020, 0.0095, 0.0065), 0.003),
             bevel_box(w + u * 0.010 - o * (-under(0.02) + 0.0070), ax, (0.009, 0.0045, 0.0045), 0.0018),
             bevel_box(w + u * 0.070 + v_ * 0.031 + o * 0.004, ax, (0.026, 0.004, 0.010), 0.002),
             bevel_box(w + u * 0.070 - v_ * 0.031 + o * 0.004, ax, (0.026, 0.004, 0.010), 0.002)]
    dv, df = merge(parts)
    both("Launcher", dv, df, DEVICE, None, 900)
    # shoulder cap, elbow, knee and shin
    sh = J["SHO"]
    sd = V - (sh + np.array((0.018, 0, 0.012)))
    cap = 0.086 - np.sqrt((sd[:, 0] * 0.86) ** 2 + (sd[:, 1] * 1.02) ** 2 + ((sd[:, 2] + 0.020) * 0.80) ** 2)
    nx = normals(V, F)
    plate("Shoulder", np.where((x > 0.10) & (z > sh[2] - 0.13), np.minimum(cap, (nx[:, 0] * 0.8 + nx[:, 2] * 0.6 - 0.10) * 0.06), -1), 0.0050, 0.004, PLATE, 620, 18)
    kd = V - J["KNE"]
    knee = 0.062 - np.sqrt((kd[:, 0] * 1.15) ** 2 + (kd[:, 2] * 0.80) ** 2)
    plate("Knee", np.where((x > 0.02) & (kd[:, 1] < 0.0), knee, -1), 0.0060, 0.004, PLATE, 420, 24)
    sz = (z - H(0, 0, 0.262)[2]) / (J["KNE"][2] - 0.075 - H(0, 0, 0.262)[2])
    ax_x = J["ANK"][0] + (J["KNE"][0] - J["ANK"][0]) * np.clip(sz, 0, 1)
    shin = np.minimum(np.minimum(sz, 1 - sz) * 0.16, 0.040 + 0.006 * sz - np.abs(x - ax_x))
    plate("Shin", np.where((x > 0.02) & (nx[:, 1] < 0.1) & (z < 0.5) & (z > 0.2), shin, -1), 0.0052, 0.004, PLATE, 520, 16)
    # chest yoke: one plate over collarbones and shoulder blades
    fz = 1.327 + 0.42 * np.clip(np.abs(x) - 0.012, 0, 0.09) - 0.9 * np.clip(np.abs(x) - 0.125, 0, 1)
    bz = 1.300 + 0.55 * np.clip(np.abs(x) - 0.015, 0, 0.08) - 0.5 * np.clip(np.abs(x) - 0.115, 0, 1)
    fz = np.where(y < H(0, 0.0, 0)[1], fz, bz)
    neck = np.hypot(x / 1.05, y - H(0, 0.015, 0)[1]) - 0.074
    yoke = np.minimum(np.minimum((z - fz) * 0.9, 0.168 - np.abs(x) - 0.25 * (1.50 - z)), np.where(z > 1.44, neck, 1))
    plate("Yoke", np.where((z > 1.22) & (z < 1.56), yoke, -1), 0.0040, 0.0035, PLATE, 1900, 7, one=True)
    # belt with buckle and pouches
    bzc = 1.037 - 0.10 * (y + 0.03)
    band = np.where(np.abs(x) < 0.24, 0.0190 - np.abs(z - bzc), -1)
    hand = np.linalg.norm(V[:, None, 0] - 0, axis=1) if False else None
    _ = hand
    plate("Belt", band, 0.0060, 0.005, BELT, 1300, 10, one=True)
    ring = V[np.abs(z - bzc) < 0.012]
    ring = ring[np.abs(ring[:, 0]) < 0.24]
    c = np.array((0.0, (ring[:, 1].min() + ring[:, 1].max()) / 2))
    parts = []
    for a, (sx, sz_, sd_) in ((-90, (0.027, 0.0225, 0.0055)), (-38, (0.024, 0.027, 0.012)), (-142, (0.024, 0.027, 0.012)), (0, (0.021, 0.026, 0.012)), (180, (0.021, 0.026, 0.012)), (52, (0.027, 0.027, 0.013)), (128, (0.027, 0.027, 0.013))):
        q = np.array((math.cos(math.radians(a)), math.sin(math.radians(a))))
        rel = ring[:, :2] - c
        side = rel @ np.array((-q[1], q[0]))
        near = rel[np.abs(side) < 0.018]
        r = (near @ q).max()
        p = c + q * (r + sd_ * 0.85 + 0.004)
        zz = 1.037 - 0.10 * (p[1] + 0.03) - (0.006 if a != -90 else 0)
        parts.append(bevel_box(np.array((p[0], p[1], zz)), np.array(((-q[1], q[0], 0), (0, 0, 1), (q[0], q[1], 0))), (sx, sz_, sd_), 0.005))
    pv, pf = merge(parts)
    ob = obj("Pouches", pv, pf, BELT)
    out.append(ob)
    return out


def gauss(A, it, wrap):
    """Blur a grid; the second axis wraps when it is an angle."""
    for _ in range(it):
        P = np.pad(A, ((1, 1), (0, 0)), "edge")
        A = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
        P = np.pad(A, ((0, 0), (1, 1)), "wrap" if wrap else "edge")
        A = (P[:, :-2] + 2 * P[:, 1:-1] + P[:, 2:]) / 4
    return A


def grid(R, C, wrap, flip=False):
    i, j = np.meshgrid(np.arange(R - 1), np.arange(C if wrap else C - 1), indexing="ij")
    k = (j + 1) % C
    a, b, c, d = i * C + j, i * C + k, (i + 1) * C + k, (i + 1) * C + j
    f = np.concatenate((np.stack((a, d, c), -1).reshape(-1, 3), np.stack((a, c, b), -1).reshape(-1, 3)))
    return f[:, ::-1] if flip else f


def headgear(V, F):
    """Mask, visor, hood and cowl, all on clean parametric grids."""
    out = []
    eye = H(0, 0, 1.573)[2]
    tree = BVHTree.FromPolygons([tuple(v) for v in V], [tuple(int(i) for i in f) for f in F])

    def far(o, d):
        """Outermost hit along a ray, so mouth and ear hollows are ignored."""
        q = Vector(o) + Vector(d) * 0.5
        h = tree.ray_cast(q, -Vector(d), 0.5)
        return 0.0 if h[0] is None else 0.5 - h[3]

    # mask: the face seen from the front, sanded down to brow, nose and jaw
    R_, C_ = 34, 25
    zz, xx = np.linspace(eye + 0.075, H(0, 0, 1.424)[2], R_), np.linspace(-0.076, 0.076, C_)
    hc = H(0, -0.045, 1.60)
    A = np.array([[far((0, hc[1], z), (math.sin(x / 0.076 * 1.45), -math.cos(x / 0.076 * 1.45), 0)) for x in xx] for z in zz])
    A = gauss(np.maximum(A, 0.040), 9, False)
    ang = xx / 0.076 * 1.45
    crease = 0.0022 * np.exp(-((np.abs(ang)[None, :] - 0.62 - 1.6 * (zz[:, None] - eye + 0.05)) / 0.10) ** 2) * (zz[:, None] < eye - 0.03)
    A = A + 0.0032 - crease
    Q = np.stack((A * np.sin(ang)[None, :], hc[1] - A * np.cos(ang)[None, :], np.repeat(zz[:, None], C_, 1)), -1).reshape(-1, 3)
    f = grid(R_, C_, False)
    if normals(Q, f)[(R_ // 2) * C_ + C_ // 2][1] > 0:
        f = f[:, ::-1]
    out.append(obj("Mask", Q, f, MASK))

    # visor: a swept band standing off the mask, tapering to the temples
    a2, v2 = np.linspace(-1.30, 1.30, 41), np.linspace(-1, 1, 9)
    face = lambda a, z: np.array([[np.interp(zi, zz[::-1], np.array([np.interp(ai, ang, A[r]) for r in range(R_)])[::-1]) for ai, zi in zip(ra, rz)] for ra, rz in zip(a, z)])
    aa, vv = np.meshgrid(a2, v2)
    w = np.abs(aa) / 1.30
    half = 0.0205 * (1 - 0.72 * w ** 1.6) - 0.0065 * np.exp(-(aa / 0.12) ** 2)
    mid = eye + 0.004 + 0.012 * w ** 1.3
    Zv = mid + vv * half
    r = gauss(face(aa, Zv), 6, False) + 0.0035 + 0.0045 * (1 - vv ** 4) * (1 - w ** 6)
    Q = np.stack((r * np.sin(aa), hc[1] - r * np.cos(aa), Zv), -1).reshape(-1, 3)
    f = grid(9, 41, False)
    if normals(Q, f)[4 * 41 + 20][1] > 0:
        f = f[:, ::-1]
    p, g = shell(Q, f, 0.0, 0.006)
    e = np.minimum((1 - np.abs(vv)) * half, (1 - w) * 0.09).ravel()
    out.append(obj("Visor", p, g, VISOR, np.concatenate((e, e * 0))))

    # hood: rays from a spine inside the head, eased out into cloth
    U, W = 46, 60
    th = np.arange(W) / W * 2 * math.pi                      # 0 = left, pi/2 = back, -pi/2 = face
    low = H(0, 0, 1.398)[2]
    crown = np.linspace(0.03, math.pi / 2, 24)
    rows = [(hc[2], math.cos(c), math.sin(c)) for c in crown] + [(z, 0.0, 1.0) for z in np.linspace(hc[2], low, U - 23)[1:]]
    D_ = np.array([[(math.cos(t) * s_, math.sin(t) * s_, c_) for t in th] for _, c_, s_ in rows])
    O = np.array([[(0, hc[1] + 0.022 * np.clip((hc[2] - z) / 0.16, 0, 1), z)] * W for z, _, _ in rows])
    A = np.array([[far(O[i, j], D_[i, j]) for j in range(W)] for i in range(U)])
    neck = np.clip((hc[2] - 0.035 - O[..., 2]) / 0.10, 0, 1)
    A = np.minimum(A, 0.118 - 0.022 * neck)
    A = gauss(A, 9, True)
    pole = np.clip(np.arange(U) / 7, 0, 1)[:, None]          # one height where the rays meet
    A = A * pole + A[:6].mean() * (1 - pole)
    back = np.clip(np.sin(th), 0, 1)[None, :]
    fore = np.clip(-np.sin(th), 0, 1)[None, :]
    upness = D_[..., 2]
    A += 0.0165 + 0.010 * neck
    A += 0.020 * back * np.exp(-((upness - 0.45) / 0.42) ** 2) * (1 - neck)      # the point at the back
    A += 0.016 * fore * np.clip(upness * 1.4, 0, 1)                               # peak over the brow
    A += 0.0045 * np.sin(3 * th + 1.0)[None, :] * neck + 0.0036 * np.sin(5 * th[None, :] + 9 * neck) * neck
    A += 0.0030 * np.sin(np.linspace(0, 1, U)[:, None] * 34 + 2.2 * np.cos(2 * th)[None, :]) * back * (0.35 + 0.65 * neck)
    Q = (O + D_ * A[..., None])
    Q[..., 2] += 0.010 * np.clip(upness, 0, 1) ** 2
    f = grid(U, W, True)
    P = Q.reshape(-1, 3)
    if normals(P, f)[8 * W + W // 4] @ np.array((0, 1, 0.4)) < 0:
        f = f[:, ::-1]
    x, y, z = P.T
    ox = np.abs(x) / (0.0665 - 0.16 * np.clip(eye - 0.035 - z, 0, 0.3))
    oz = np.where(z > eye, (z - eye) / 0.069, (z - eye) / 0.155)
    hole = np.where(y < hc[1] - 0.004, (np.sqrt(ox ** 2 + oz ** 2) - 1) * 0.066, 0.06)
    P = np.concatenate((P, P[:W].mean(0, keepdims=True)))
    cap = np.stack((np.arange(W), (np.arange(W) + 1) % W, np.full(W, len(P) - 1)), 1)
    f = np.concatenate((f, cap if normals(P, cap)[-1][2] > 0 else cap[:, ::-1]))
    v, f, e = clip(P, f, np.append(hole, 0.06))
    v = trim(v, f, 20)
    roll = np.clip(1 - e / 0.012, 0, 1)[:, None]            # the hem rolls forward
    v = v + normals(v, f) * 0.003 * roll + np.array((0, -0.005, 0)) * roll
    n = normals(v, f)
    keep = (e < 0.034)[f].all(1)
    r = rim_of(f)
    hem = r[(e[r] < 1e-6).all(1)]
    k = len(v)
    G = np.concatenate((f, f[keep][:, ::-1] + k, np.stack((hem[:, 1], hem[:, 0], hem[:, 0] + k), 1), np.stack((hem[:, 1], hem[:, 0] + k, hem[:, 1] + k), 1)))
    out.append(obj("Hood", np.concatenate((v, v - n * 0.0055)), G, HOOD, np.concatenate((e, e * 0 - 0.01))))

    # cowl: rolled folds of the same cloth, resting on the collarbones
    A_, B_ = 72, 30
    th = np.arange(A_) / A_ * 2 * math.pi
    k = np.linspace(0, 1, B_)[:, None]
    t = th[None, :]
    turn = 2 * math.pi * (2.4 * k + 0.05 * np.sin(2 * t + 0.6) + 0.04 * np.sin(5 * t))
    fr, si = np.clip(-np.sin(t), 0, 1), np.abs(np.cos(t))
    r = 0.080 + 0.052 * k + (0.0105 + 0.004 * np.sin(3 * t + 2)) * np.sin(turn) * (0.4 + 0.6 * np.sin(math.pi * k)) + 0.004 * np.sin(7 * t + 6 * k)
    zc = H(0, 0, 1.436)[2] - 0.072 * k + 0.0125 * np.cos(turn) * np.sin(math.pi * np.clip(k * 1.1, 0, 1)) + 0.018 * np.clip(np.sin(t), 0, 1) * (1 - k) - 0.012 * fr * (0.4 + k) - 0.016 * si * k
    Q = np.stack((np.cos(t) * r * (1.0 + 0.10 * k), np.sin(t) * r - 0.022 + 0.010 * (1 - k), zc), -1).reshape(-1, 3)
    N = normals(V, F)
    for i, q in enumerate(Q):
        c, nn, j, _ = tree.find_nearest(Vector(q))
        nn = np.array(nn)
        s_ = (q - np.array(c)) @ nn
        if s_ < 0.012:
            Q[i] = q + nn * (0.012 - s_)
    f = grid(B_, A_, True)
    Q = lap(Q, edges(f), 1, 2, 0.4)
    if normals(Q, f)[A_ * 15:A_ * 16, 2].mean() < 0:
        f = f[:, ::-1]
    row = np.arange(B_ * A_) // A_
    e = np.minimum(row, B_ - 1 - row) * 0.0045
    p, g = shell(Q, f, 0.0, 0.006)
    out.append(obj("Cowl", p, g, HOOD, np.concatenate((e, e * 0 - 0.01))))
    _ = N
    return out


# ------------------------------------------------------------------- textures
CHAR = np.array((0.018, 0.020, 0.025))
KNIT = np.array((0.017, 0.029, 0.060))
DEEP = np.array((0.011, 0.014, 0.022))
SLATE = np.array((0.044, 0.064, 0.106))
CLOTH = np.array((0.017, 0.036, 0.080))
LEATHER = np.array((0.026, 0.028, 0.034))
STEEL = np.array((0.30, 0.34, 0.40))
GLASS = np.array((0.004, 0.006, 0.010))
CYAN = np.array((0.10, 0.78, 1.0))


def seg(u, v, pts):
    d = np.full(u.shape, 9.0, dtype=np.float32)
    for a, b in zip(pts, pts[1:]):
        a, b = np.array(a), np.array(b)
        ab = b - a
        t = np.clip(((u - a[0]) * ab[0] + (v - a[1]) * ab[1]) / (ab @ ab), 0, 1)
        d = np.minimum(d, np.hypot(u - a[0] - t * ab[0], v - a[1] - t * ab[1]))
    return d


def noise(P, s, seed=0):
    """Cheap smooth noise from rotated sines; seamless in space."""
    r = np.random.RandomState(seed)
    out = np.zeros(len(P))
    for i in range(6):
        k = r.normal(size=3)
        k *= s * (0.7 + 0.25 * i) / np.linalg.norm(k)
        out += np.sin(P @ k + r.uniform(0, 7)) / (1 + 0.3 * i)
    return out / 3.4


def surface(P, N, rid, rim, J):
    """Suit design at points P: colour, roughness, metal, glow, relief (m)."""
    s = np.sign(P[:, 0]) + (P[:, 0] == 0)
    q = P * np.stack((s, np.ones_like(s), np.ones_like(s)), 1)
    n = N * np.stack((s, np.ones_like(s), np.ones_like(s)), 1)
    x, y, z = q.T
    M = len(q)
    col = np.tile(KNIT, (M, 1))
    rough, metal, glow, h = np.full(M, 0.74), np.zeros(M), np.zeros(M), np.zeros(M)
    front, back = n[:, 1] < -0.12, n[:, 1] > 0.12
    w, u, v_, o = arm_frame(J, 1)
    d = q - w
    t = d @ u
    fore = np.linalg.norm(J["ELB"] - w)
    up = (J["SHO"] - J["ELB"]) / np.linalg.norm(J["SHO"] - J["ELB"])
    t2 = (q - J["ELB"]) @ up
    uplen = np.linalg.norm(J["SHO"] - J["ELB"])
    r1 = np.linalg.norm(d - np.outer(t, u), axis=1)
    arm = ((r1 < 0.10) & (x > 0.235) & (z < 1.36)) | ((np.linalg.norm(q - J["ELB"] - np.outer(t2, up), axis=1) < 0.085) & (x > 0.195) & (z < 1.40))
    body = rid == BODY
    trunk = body & ~arm & (z > 0.93)
    leg = body & ~arm & (z <= 0.93)

    def groove(dist, m, depth=0.0011, wd=0.0016, stitch=False):
        h[:] -= m * depth * np.exp(-(dist / wd) ** 2)
        rough[:] = np.where(m & (dist < wd), 0.85, rough)
        col[:] = np.where((m & (dist < wd * 1.1))[:, None], col * 0.45, col)
        if stitch:
            f = (np.sin((x + y * 0.7 + z * 1.3) * 1500) > 0.1) & (np.abs(dist - 0.0046) < 0.0007) & m
            h[:] += 0.00035 * f
            col[:] = np.where(f[:, None], col * 1.9, col)

    def line(dist, wd, m, k=1.0):
        g = np.clip((wd - dist) / 0.0011 + 0.5, 0, 1) * m * k
        h[:] += m * 0.0006 * np.exp(-(dist / (wd * 1.4)) ** 2)
        glow[:] = np.maximum(glow, g)

    # ---- body panels
    flank = trunk & (np.abs(n[:, 0]) > 0.62) & (z < 1.34)
    col[flank] = CHAR
    rib = flank & (z > 1.06)
    h += rib * 0.0011 * np.abs(np.sin(z * 260)) ** 0.7
    rough[flank] = 0.62
    inner = leg & (n[:, 0] < -0.30)
    col[inner] = CHAR
    sash = trunk & front & (np.abs(n[:, 0]) <= 0.62)
    col[sash & (z < 1.30)] = KNIT * 0.85
    # abdomen: a stack of soft plates
    ab = trunk & front & (x < 0.062) & (z > 1.075) & (z < 1.300)
    for zz in (1.120, 1.175, 1.232, 1.290):
        groove(np.abs(z - zz - 0.10 * x), ab, 0.0014, 0.0022)
    groove(np.abs(x - 0.062 - 0.05 * np.clip(1.18 - z, 0, 1)), trunk & front & (z > 1.06) & (z < 1.31), 0.0014, 0.0018, True)
    col[ab] = SLATE * 0.62
    rough[ab] = 0.50
    groove(np.where(np.abs(n[:, 0]) < 0.9, np.abs(np.abs(n[:, 0]) - 0.62) * 0.05, 9), trunk & (z < 1.34), 0.0009, 0.0014, True)
    spine = trunk & back & (x < 0.030) & (z > 1.06) & (z < 1.34)
    col[spine] = SLATE * 0.62
    rough[spine] = 0.5
    h += spine * 0.0016 * (np.abs(np.sin(z * 118)) > 0.35)
    groove(np.abs(x - 0.030), trunk & back & (z > 1.06) & (z < 1.34), 0.0012, 0.0016, True)
    # legs
    knee = np.exp(-(((z - J["KNE"][2]) / 0.06) ** 2))
    thigh = leg & (n[:, 0] > 0.35) & (z > J["KNE"][2] + 0.09)
    col[thigh] = SLATE * 0.72
    rough[thigh] = 0.52
    groove(np.abs(n[:, 0] - 0.35) * 0.06, leg & (z > J["KNE"][2] + 0.09), 0.0011, 0.0016, True)
    groove(np.abs(n[:, 0] + 0.30) * 0.06, leg, 0.0009, 0.0014, True)
    groove(np.abs(z - (J["KNE"][2] + 0.09) - 0.25 * np.clip(-n[:, 1], -1, 1) * 0.05), leg, 0.0011, 0.0016, True)
    line(seg(y, z, [(-0.030, 0.88), (-0.030, 0.74), (-0.008, 0.715), (-0.008, 0.62)]), 0.0017, leg & (n[:, 0] > 0.55))
    # arms
    outer = arm & (n @ o > 0.30)
    col[arm & ~outer] = CHAR
    col[outer & (t2 > 0.02)] = SLATE * 0.72
    rough[outer] = 0.52
    groove(np.abs(n @ o - 0.30) * 0.045, arm & (t > 0.0), 0.0010, 0.0015, True)
    line(np.abs(q @ v_ - J["ELB"] @ v_ - 0.004), 0.0015, arm & (n @ o > 0.7) & (t2 > 0.05) & (t2 < uplen * 0.62))
    # cloth creases where joints bend
    for c, axis, w1, dep, fr in ((J["ELB"], up, 0.055, 0.0022, 190), (J["KNE"], np.array((0, 0, 1.0)), 0.075, 0.0024, 150), (np.array((0.07, 0.02, 0.90)), np.array((0.35, 0, 0.94)), 0.075, 0.0024, 120),
                                 (np.array((0.09, 0.0, 1.10)), np.array((0, 0, 1.0)), 0.05, 0.0014, 170)):
        r = np.linalg.norm(q - c, axis=1)
        a = (q - c) @ axis
        wob = noise(P, 34, 3) * 1.6
        h += body * dep * np.exp(-(r / w1) ** 2) * (np.sin(a * fr + wob + 2.5 * np.arctan2(y - c[1], x - c[0])) * 0.6 + noise(P, 90, 5) * 0.4)
    # hands: grip panels, knuckle guards
    hand = arm & (t < 0.012)
    col[hand] = CHAR * 1.05
    rough[hand] = 0.60
    palm = hand & (n @ o < -0.25)
    col[palm] = LEATHER * 1.1
    rough[palm] = 0.46
    h += palm * 0.0005 * (np.sin(q @ v_ * 900) * np.sin(q @ u * 900) > 0)
    for k in ("Index", "Middle", "Ring", "Little"):
        for j, r in ((1, 0.0125), (2, 0.0085)):
            c = J[f"{k}{j}"]
            dk = np.linalg.norm((q - c) - np.outer((q - c) @ o, o), axis=1)
            m = hand & (n @ o > 0.2)
            h += m * 0.0014 * np.clip((r - dk) / 0.004, 0, 1)
            rough[m & (dk < r)] = 0.42
    # mask: matte panels split by fine seams
    zh = H(0, 0, 1.44)[2]
    mask = (body & (z > zh + 0.02)) | (rid == MASK)
    col[mask] = DEEP
    rough[mask] = 0.58
    eye = H(0, 0, 1.573)[2]
    groove(seg(x, z, [(0.0, eye - 0.030), (0.020, eye - 0.046), (0.034, eye - 0.082), (0.026, eye - 0.13)]), mask & front, 0.0011, 0.0013)
    groove(seg(x, z, [(0.012, eye + 0.030), (0.016, eye + 0.12)]), mask & front, 0.0009, 0.0012)
    jaw = mask & front & (x < 0.030) & (z < eye - 0.050) & (z > eye - 0.105)
    h += jaw * 0.0007 * np.abs(np.sin((z + x * 0.5) * 330))
    col[jaw] = CHAR

    # ---- pieces
    b = rid == BOOT
    col[b] = LEATHER
    rough[b] = 0.44 + 0.10 * noise(P[b], 60, 1)
    groove(np.abs(z - 0.085 - 0.35 * np.clip(-y - 0.02, -0.03, 0.10)), b & (z < 0.2), 0.0014, 0.0018, True)
    groove(np.abs(y + 0.100), b & (z < 0.11), 0.0012, 0.0016, True)
    lace = b & front & (np.abs(x - J["ANK"][0]) < 0.028) & (z > 0.095) & (z < 0.235)
    h += lace * 0.0022 * (np.abs(np.sin(z * 150)) > 0.55)
    col[lace] = CHAR * 1.6
    for c in ((J["ANK"][0], 0.020, 0.11), (J["KNE"][0], 0.0, 0.20)):
        r = np.abs(z - c[2])
        h += b * 0.0010 * np.exp(-(r / 0.035) ** 2) * np.sin(z * 260 + noise(P, 40, 2) * 3)
    line(np.abs(z - H(0, 0, 0.255)[2] + 0.015), 0.0013, b & (z > 0.262) & (np.abs(n[:, 2]) < 0.5) & (n[:, 0] > 0.2))
    so = rid == SOLE
    col[so] = CHAR * 0.7
    rough[so] = 0.8
    h += so * 0.0016 * (np.sin(y * 420) > 0.2) * (z < 0.022)
    line(np.abs(z - 0.020), 0.0014, so & (np.abs(n[:, 2]) < 0.6) & (y > 0.02), 0.8)

    g = rid == GAUNT
    col[g] = SLATE * 0.60
    rough[g] = 0.36
    metal[g] = 0.15
    for tt in (0.045, 0.110, 0.150):
        groove(np.abs(t - tt), g, 0.0016, 0.0016)
    groove(np.abs(np.abs(d @ v_) - 0.013), g & (n @ o > 0.3) & (t > 0.118), 0.0016, 0.0016)
    line(np.abs(rim - 0.0060), 0.0013, g & (t > 0.13))
    dv = rid == DEVICE
    col[dv] = STEEL * 0.42
    rough[dv] = 0.30
    metal[dv] = 0.85
    top = dv & (n @ o > 0.8)
    line(np.hypot(np.abs(t - 0.070) - 0.010, d @ v_), 0.0026, top)
    line(np.abs(d @ v_), 0.0012, top & (np.abs(t - 0.070) < 0.010))
    line(np.linalg.norm(q - (w + u * 0.001 - o * 0.034), axis=1), 0.0065, dv & (n @ u < -0.6))

    p = rid == PLATE
    col[p] = SLATE
    rough[p] = 0.40 + 0.05 * noise(P[p], 50, 4)
    metal[p] = 0.10
    groove(np.abs(rim - 0.0075), p, 0.0010, 0.0014)
    yk = p & (z > 1.24)
    ykf = yk & front
    # emblem: a watch face reduced to a hexagon and two hands
    ec = 1.402
    ang = np.arctan2(P[:, 0], z - ec)
    hexr = np.hypot(P[:, 0], z - ec) * np.cos((ang + math.pi / 6) % (math.pi / 3) - math.pi / 6)
    h += ykf * 0.0016 * np.clip((0.031 - hexr) / 0.003, 0, 1)
    col[ykf & (hexr < 0.030)] = CHAR * 0.8
    line(np.abs(hexr - 0.0285), 0.0022, ykf)
    line(np.minimum(seg(P[:, 0], z, [(0, ec), (0, ec + 0.019)]), seg(P[:, 0], z, [(0, ec), (0.012, ec - 0.007)])), 0.0020, ykf)
    line(seg(x, z, [(0.031, ec), (0.070, ec), (0.098, ec + 0.028), (0.128, ec + 0.028)]), 0.0015, ykf)
    groove(np.abs(x - 0.112 - 0.2 * (z - 1.40)), yk, 0.0012, 0.0016)
    ykb = yk & back
    groove(np.abs(x), ykb, 0.0012, 0.0016)
    line(seg(x, z, [(0.0, 1.345), (0.0, 1.415), (0.032, 1.447), (0.092, 1.447)]), 0.0018, ykb)
    line(seg(x, z, [(0.045, 1.370), (0.066, 1.392), (0.112, 1.392)]), 0.0014, ykb)
    shp = p & (x > 0.165) & (z > 1.24)
    line(np.abs(rim - 0.018), 0.0013, shp & (n[:, 2] < 0.75) & (z < 1.44), 0.7)
    kn = p & (z < 0.60)
    groove(np.abs(rim - 0.022), kn, 0.0013, 0.0016)
    line(np.abs(x - J["ANK"][0] - (J["KNE"][0] - J["ANK"][0]) * np.clip((z - 0.1) / 0.39, 0, 1)), 0.0013, kn & (z < 0.41) & front, 0.8)

    be = rid == BELT
    col[be] = LEATHER * 0.9
    rough[be] = 0.48
    bz = 1.037 - 0.10 * (P[:, 1] + 0.03)
    pouch = be & (rim > 0.9)
    groove(np.abs(z - bz - 0.006), pouch & (np.abs(x) > 0.035), 0.0016, 0.0015)
    buckle = pouch & front & (np.abs(x) < 0.033)
    col[buckle] = STEEL * 0.35
    metal[buckle], rough[buckle] = 0.85, 0.32
    line(np.abs(np.maximum(np.abs(P[:, 0]) / 1.35, np.abs(z - bz)) - 0.0125), 0.0014, buckle)
    groove(np.abs(rim - 0.0035), be & ~pouch, 0.0008, 0.0010, True)

    ho = rid == HOOD
    col[ho] = CLOTH * (0.95 + 0.10 * noise(P[ho], 25, 6))[:, None]
    rough[ho] = 0.86
    h += ho * (0.0014 * noise(P, 60, 7) + 0.0007 * noise(P, 150, 8))
    groove(np.abs(rim - 0.0085), ho, 0.0010, 0.0013, True)
    lin = ho & (rim < 0.0004)
    col[lin] = CLOTH * 0.35
    groove(np.abs(x), ho & (z > 1.60) & (y > -0.12), 0.0013, 0.0015, True)
    vi = rid == VISOR
    col[vi] = GLASS
    rough[vi] = 0.10
    a = np.arctan2(x, H(0, -0.045, 0)[1] - y) / 1.30
    zc = eye + 0.0030 + 0.012 * np.clip(a, 0, 1) ** 1.3 + 0.006 * np.clip(a, 0, 1)
    slit = np.maximum(np.abs(z - zc) - 0.0072 * (1 - 0.75 * np.clip(a, 0, 1) ** 1.2), np.maximum(0.0060 - x, (a - 0.86) * 0.06))
    glow = np.maximum(glow, np.clip(0.5 - slit / 0.0012, 0, 1) * (vi & (rim > 0.001)))
    metal[vi & (rim <= 0.0022)], rough[vi & (rim <= 0.0022)] = 0.8, 0.3
    col[vi & (rim <= 0.0022)] = STEEL * 0.25

    # ---- wear: scuffs lighten raised edges, grime settles low
    grime = np.clip(noise(P, 14, 9) * 0.5 + 0.5, 0, 1)
    col *= (0.86 + 0.28 * grime)[:, None]
    rough = np.clip(rough + 0.07 * noise(P, 40, 10), 0.06, 0.95)
    rough[vi & (rim > 0.0022)] = 0.09
    col = col * (1 - glow[:, None]) + CYAN * glow[:, None]
    return col, rough, metal, glow, h


def bake(ob, passes, size, spp=1):
    """Emission bakes of node outputs or attributes into ob's UVs."""
    sc = bpy.context.scene
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    mat = bpy.data.materials.new("bake")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    out, em, tex = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeTexImage")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    nt.links.new(em.outputs[0], out.inputs[0])
    nt.nodes.active = tex
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.render.bake.margin = 0
    res = {}
    for name in passes:
        im = bpy.data.images.new(name, size, size, float_buffer=True, is_data=True, alpha=True)
        im.generated_color = (0, 0, 0, 0)
        tex.image = im
        for l in list(em.inputs[0].links):
            nt.links.remove(l)
        if name == "pos":
            sock = geo.outputs["Position"]
        elif name == "nor":
            sock = geo.outputs["Normal"]
        else:
            at = nt.nodes.new("ShaderNodeAttribute")
            at.attribute_name = name
            sock = at.outputs["Fac"]
        nt.links.new(sock, em.inputs[0])
        sc.cycles.samples = spp
        bpy.ops.object.bake(type="EMIT")
        px = np.empty(size * size * 4, np.float32)
        im.pixels.foreach_get(px)
        res[name] = px.reshape(-1, 4)
        bpy.data.images.remove(im)
        log("baked", name)
    ob.data.materials.clear()
    bpy.data.materials.remove(mat)
    return res


def dilate(img, ok, it=10):
    """Bleed island borders outward so mip levels stay clean."""
    n = int(math.sqrt(len(ok)))
    A, m = img.reshape(n, n, -1).astype(np.float32), ok.reshape(n, n).copy()
    for _ in range(it):
        s, c = np.zeros_like(A), np.zeros((n, n), np.float32)
        for ax, d in ((0, 1), (0, -1), (1, 1), (1, -1)):
            mm = np.roll(m, d, ax)
            s += np.roll(A, d, ax) * mm[..., None]
            c += mm
        new = ~m & (c > 0)
        A[new] = s[new] / c[new][:, None]
        m |= new
    return A


def save(name, A, q=90):
    n = A.shape[0]
    os.makedirs(os.path.join(PUB, "textures"), exist_ok=True)
    for size, suffix in ((n, ""), (n // 2, "-1k")):
        B = A
        if size != n:
            B = (A[0::2, 0::2] + A[1::2, 0::2] + A[0::2, 1::2] + A[1::2, 1::2]) / 4
        im = bpy.data.images.new(name + suffix, size, size, is_data=True)
        px = np.ones((size * size, 4), np.float32)
        px[:, :3] = np.clip(B.reshape(size * size, -1), 0, 1)
        im.pixels.foreach_set(px.ravel())
        im.file_format = "WEBP"
        im.filepath_raw = os.path.join(PUB, "textures", f"{name}{suffix}.webp")
        im.save(quality=q)
        log(name + suffix, round(os.path.getsize(im.filepath_raw) / 1024), "KB")
        bpy.data.images.remove(im)


def occlusion(ob, P, N, ok, rays=22, step=4, reach=0.14):
    """Soft contact shading per texel, traced from just clear of the cloth.

    Layers of clothing lie within a millimetre of each other; rays that start
    on the surface hit the layer underneath and leave torn black patches.
    """
    me = ob.data
    tree = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(f.vertices) for f in me.polygons])
    n, m = SIZE, SIZE // step
    where = np.full(n * n, -1, np.int64)
    where[ok] = np.arange(len(P))
    cells = where.reshape(m, step, m, step).transpose(0, 2, 1, 3).reshape(m * m, -1)
    pick = cells.max(axis=1)
    k = np.arange(rays) + 0.5
    z, t = np.sqrt(1 - k / rays), k * 2.39996
    r = np.sqrt(k / rays)
    low = np.zeros(m * m, np.float32)
    for c in np.nonzero(pick >= 0)[0]:
        i = pick[c]
        nv = Vector(N[i])
        tv = nv.orthogonal().normalized()
        bv = nv.cross(tv)
        o = Vector(P[i]) + nv * 0.007
        shut = 0.0
        for q in range(rays):
            hit = tree.ray_cast(o, tv * (r[q] * math.cos(t[q])) + bv * (r[q] * math.sin(t[q])) + nv * z[q], reach)
            if hit[0] is not None:
                shut += 1 - hit[3] / reach
        low[c] = 1 - shut / rays
    A = dilate(low[:, None], pick >= 0, 6)[..., 0]
    A = np.repeat(np.repeat(A, step, 0), step, 1)
    for _ in range(3):
        for ax in (0, 1):
            A = (np.roll(A, 2, ax) + np.roll(A, 1, ax) + A + np.roll(A, -1, ax) + np.roll(A, -2, ax)) / 5
    log("occlusion traced")
    return A.reshape(-1)[ok]


def textures(high, J):
    b = bake(high, ("pos", "nor", "rid", "rim"), SIZE)
    nr = b["nor"][:, :3]
    ok = np.linalg.norm(nr, axis=1) > 0.3
    P = b["pos"][ok, :3].astype(np.float64)
    N = nr[ok] / np.linalg.norm(nr[ok], axis=1, keepdims=True)
    rid, rim, ao = np.round(b["rid"][ok, 0]).astype(int), b["rim"][ok, 0], occlusion(high, P, N, ok)
    a = np.where(np.abs(N[:, 2:3]) < 0.9, np.array([[0, 0, 1.0]]), np.array([[1.0, 0, 0]]))
    T = np.cross(a, N)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    B = np.cross(N, T)
    e = 0.0009
    out = [np.zeros((len(ok), k), np.float32) for k in (3, 3, 3, 1)]
    parts = np.array_split(np.arange(len(P)), max(1, len(P) // 400000))
    for I in parts:
        col, ro, me, gl, h = surface(P[I], N[I], rid[I], rim[I], J)
        # the rim attribute has no gradient off the surface, which is fine: its
        # grooves are carried by colour and roughness
        ht = surface(P[I] + T[I] * e, N[I], rid[I], rim[I], J)[4]
        hb = surface(P[I] + B[I] * e, N[I], rid[I], rim[I], J)[4]
        n = N[I] - T[I] * ((ht - h) / e)[:, None] - B[I] * ((hb - h) / e)[:, None]
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        cav = np.clip(1 + h * 180, 0.55, 1.12)
        idx = np.nonzero(ok)[0][I]
        srgb = np.where(col < 0.0031308, col * 12.92, 1.055 * np.clip(col, 1e-6, 1) ** (1 / 2.4) - 0.055)
        out[0][idx] = srgb
        out[1][idx] = n * 0.5 + 0.5
        out[2][idx] = np.stack((np.clip(ao[I] * cav, 0, 1), ro, me), 1)
        out[3][idx] = gl[:, None]
    log("painted", len(P), "texels,", round(ok.mean() * 100), "% of the sheet used")
    save("hero-color", dilate(out[0], ok))
    save("hero-normal", dilate(out[1], ok), 92)
    save("hero-orm", dilate(out[2], ok), 88)
    glow = dilate(np.repeat(out[3], 3, 1), ok)
    glow = (glow[0::2, 0::2] + glow[1::2, 0::2] + glow[0::2, 1::2] + glow[1::2, 1::2]) / 4
    save("hero-glow", glow, 88)


# ------------------------------------------------------------------------ rig
def joints(V):
    """Joint centres in hero space for the left side; mirrored for the right."""
    def at(x, z, r=0.03, m=None):
        k = (np.hypot(V[:, 0] - x, V[:, 2] - z) < r) & (V[:, 0] > 0)
        return (V[k, 1].min() + V[k, 1].max()) / 2

    def fin(y, z, r=0.0085):
        k = (np.hypot(V[:, 1] - y, V[:, 2] - z) < r) & (V[:, 0] > 0.32)
        return (x_(k), y, z)

    def x_(k):
        return (V[k, 0].min() + V[k, 0].max()) / 2
    J = {"SHO": (0.172, at(0.215, 1.27) + 0.006, 1.352), "CLA": (0.022, -0.030, 1.372), "ELB": (0.291, at(0.291, 1.108, 0.02), 1.108),
         "WRI": (0.3755, at(0.376, 0.876, 0.02), 0.876), "HIP": (0.092, 0.002, 0.845), "KNE": (0.142, at(0.142, 0.445, 0.02) - 0.006, 0.445),
         "ANK": (0.171, 0.062, 0.078), "TOE": (0.200, -0.045, 0.022), "TIP": (0.222, -0.125, 0.018)}
    F = {"Thumb": ((-0.107, 0.853), (-0.134, 0.846), (-0.1757, 0.808)), "Index": ((-0.122, 0.823), (-0.148, 0.784), (-0.167, 0.747)),
         "Middle": ((-0.105, 0.816), (-0.129, 0.769), (-0.1445, 0.722)), "Ring": ((-0.088, 0.812), (-0.0986, 0.763), (-0.113, 0.717)),
         "Little": ((-0.069, 0.808), (-0.063, 0.765), (-0.063, 0.724))}
    for k, pts in F.items():
        for i, (y, z) in enumerate(pts):
            J[f"{k}{i + 1}"] = fin(y, z, 0.011 if i == 0 else 0.0085)
    return {k: H(*v) for k, v in J.items()}


def bones(J):
    b = {"Root": ((0, 0, 0), (0, 0.2, 0), None),
         "Hips": (H(0, 0.012, 0.875), H(0, 0.018, 0.985), "Root"),
         "Spine": (H(0, 0.018, 0.985), H(0, 0.022, 1.135), "Hips"),
         "Chest": (H(0, 0.022, 1.135), H(0, 0.036, 1.395), "Spine"),
         "Neck": (H(0, 0.036, 1.395), H(0, -0.006, 1.500), "Chest"),
         "Head": (H(0, -0.006, 1.500), H(0, -0.020, 1.690), "Neck")}
    for sd, s in (("L", 1), ("R", -1)):
        m = np.array((s, 1, 1))
        g = lambda k: J[k] * m
        b.update({f"Shoulder.{sd}": (g("CLA"), g("SHO"), "Chest"), f"UpperArm.{sd}": (g("SHO"), g("ELB"), f"Shoulder.{sd}"),
                  f"Forearm.{sd}": (g("ELB"), g("WRI"), f"UpperArm.{sd}"), f"Hand.{sd}": (g("WRI"), g("Middle1"), f"Forearm.{sd}"),
                  f"Thigh.{sd}": (g("HIP"), g("KNE"), "Hips"), f"Shin.{sd}": (g("KNE"), g("ANK"), f"Thigh.{sd}"),
                  f"Foot.{sd}": (g("ANK"), g("TOE"), f"Shin.{sd}"), f"Toe.{sd}": (g("TOE"), g("TIP"), f"Foot.{sd}")})
        for f in ("Thumb", "Index", "Middle", "Ring", "Little"):
            b[f"{f}A.{sd}"] = (g(f + "1"), g(f + "2"), f"Hand.{sd}")
            b[f"{f}B.{sd}"] = (g(f + "2"), g(f + "3"), f"{f}A.{sd}")
    return {k: (np.array(v[0], float), np.array(v[1], float), v[2]) for k, v in b.items()}


def armature(B):
    ad = bpy.data.armatures.new("CH_NightWatch_Rig")
    ob = bpy.data.objects.new("CH_NightWatch", ad)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for n, (h, t, p) in B.items():
        e = ad.edit_bones.new(n)
        e.head, e.tail, e.roll = h, t, 0
        e.use_deform = n != "Root"
        if p:
            e.parent = ad.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in ob.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return ob


def bind(body, extras, arm, B):
    """Bone heat for the body; pieces copy the skin beneath them."""
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    names = [g.name for g in body.vertex_groups]
    W = np.zeros((len(body.data.vertices), len(names)))
    for v in body.data.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    empty = W.sum(1) < 0.05
    log("bone heat:", len(names), "groups,", int(empty.sum()), "vertices without weight")
    co = coords(body.data)
    kd = KDTree(len(co))
    for i, p in enumerate(co):
        if not empty[i]:
            kd.insert(p, i)
    kd.balance()

    def near(p, k):
        r = kd.find_n(p, k)
        w = np.array([1 / (d + 1e-4) for _, _, d in r])
        return (W[[i for _, i, _ in r]] * w[:, None]).sum(0) / w.sum()
    for i in np.nonzero(empty)[0]:
        W[i] = near(co[i], 4)
    rigid = {"Visor": "Head", "Mask": "Head", "Launcher": "Forearm", "Sole": "Foot", "Pouches": "Hips"}

    def write(ob, w):
        keep = np.argsort(w, axis=1)[:, :-4]
        w = w.copy()
        np.put_along_axis(w, keep, 0, axis=1)
        w[w < 0.015] = 0
        w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
        ob.vertex_groups.clear()
        for j, n in enumerate(names):
            g = ob.vertex_groups.new(name=n)
            for i in np.nonzero(w[:, j])[0]:
                g.add([int(i)], float(w[i, j]), "REPLACE")
    for ob in extras:
        c = coords(ob.data)
        kind = ob.name.split(".")[0]
        side = ".L" if c[:, 0].mean() > 0 else ".R"
        if kind in rigid:
            n = rigid[kind]
            w = np.zeros((len(c), len(names)))
            w[:, names.index(n if n in names else n + side)] = 1
            if kind == "Sole":     # bend at the ball of the foot
                k = np.clip((B["Toe" + side][0][1] + 0.012 - c[:, 1]) / 0.03, 0, 1)
                w[:, names.index("Toe" + side)], w[:, names.index("Foot" + side)] = k, 1 - k
        else:
            w = np.array([near(p, 10) for p in c])
            if kind == "Hood":
                k = np.clip((c[:, 2] - 1.555) / 0.05, 0, 1)[:, None]
                hd = np.zeros((1, len(names)))
                hd[0, names.index("Head")] = 1
                w = w * (1 - k) + hd * k
            f = tris(ob.data)
            w = lap(w, edges(f), 1, 6 if kind in ("Cowl", "Hood") else 2)
        write(ob, w)
    write(body, W)
    return names


def skin_uv(body, extras):
    """Pack the body's islands and the pieces into one square."""
    for o in extras:
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        o.data.uv_layers.new(name="UVMap")
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.002, area_weight=0.6)
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    for o in [body] + extras:
        o.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=0.0016, shape_method="CONCAVE", udim_source="CLOSEST_UDIM")
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = np.empty(len(body.data.loops) * 2, np.float32)
    body.data.uv_layers.active.data.foreach_get("uv", uv)
    log("uv", uv.reshape(-1, 2).min(0).round(3), uv.reshape(-1, 2).max(0).round(3))
    return uv


CACHE = os.path.join(SRC, "cache")


def model():
    """Body, pieces, UVs and weights. Saves the low and high meshes."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    src = load_body()
    lo, hi = level(src, 0), level(src, 2)
    Vh, Fh = coords(hi), tris(hi)
    n0 = len(lo.vertices)
    log("body", n0, "base,", len(Vh), "sculpted; base order kept:", bool(np.abs(Vh[:n0] - coords(lo)).max() < 0.02))
    m1 = level(src, 1)
    kd = KDTree(len(Vh))
    for i, q in enumerate(Vh):
        kd.insert(q, i)
    kd.balance()
    at, F1 = np.array([kd.find(q)[1] for q in coords(m1)]), tris(m1)
    J = joints(Vh)
    Vh = soften(Vh, Fh)
    Vh = np.column_stack((Vh[:, 0] * S, (Vh[:, 1] - BACK) * S, Vh[:, 2] * S + LIFT))
    log("mask and suit smoothed")
    extras = boots(Vh, Fh, J) + plates(Vh[at], F1, J) + headgear(Vh, Fh)
    log("pieces:", ", ".join(f"{o.name} {len(tris(o.data))}/{len(o.data.vertices)}" for o in extras))

    # low body: base cage on the sculpted surface, feet removed
    lo.vertices.foreach_set("co", Vh[:n0].ravel())
    body = bpy.data.objects.new("Body", lo)
    bpy.context.scene.collection.objects.link(body)
    uv = skin_uv(body, extras)
    src.data.uv_layers.active.data.foreach_set("uv", uv)
    hi2 = level(src, 2)
    hi2.vertices.foreach_set("co", Vh.ravel())
    bpy.data.objects.remove(src)
    arm = armature(bones(J))
    bind(body, extras, arm, bones(J))
    log("bound")

    cut, crown = H(0, 0, 0.225)[2], H(0, 0, 1.436)[2]         # hidden by the boots, by mask and hood
    for me in (lo, hi2):
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if all(f.calc_center_median().z < cut or f.calc_center_median().z > crown for f in v.link_faces)], context="VERTS")
        bm.to_mesh(me)
        bm.free()
        me.shade_smooth()
    tag(body, BODY)
    high = bpy.data.objects.new("High", hi2)
    bpy.context.scene.collection.objects.link(high)
    tag(high, BODY)
    copies = []
    for o in extras:
        o.data.shade_smooth()
        c = o.copy()
        c.data = o.data.copy()
        c.vertex_groups.clear()
        bpy.context.scene.collection.objects.link(c)
        copies.append(c)
    high = join([high] + copies, "High")
    for o in [body] + extras:
        o.parent = None
        o.modifiers.clear()
    hero = join([body] + extras, "SM_Hero")
    for a in ("rid", "rim", ".sculpt_mask", ".sculpt_face_set"):
        at = hero.data.attributes.get(a)
        if at:
            hero.data.attributes.remove(at)
    hero.data.materials.clear()
    hero.data.materials.append(bpy.data.materials.new("MAT_Hero"))
    hero.parent = arm
    hero.modifiers.new("Armature", "ARMATURE").object = arm
    bpy.context.scene["joints"] = json.dumps({k: list(v) for k, v in J.items()})
    log("hero", len(hero.data.vertices), "vertices,", len(tris(hero.data)), "triangles")
    os.makedirs(CACHE, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(CACHE, "hero_model.blend"), compress=False)


def export(arm, hero, p):
    bpy.ops.object.select_all(action="DESELECT")
    hero.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.gltf(
        filepath=p, export_format="GLB", use_selection=True, export_normals=True, export_texcoords=True,
        export_materials="EXPORT", export_image_format="NONE", export_vertex_color="NONE", export_animations=True,
        export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_optimize_animation_size=True,
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
        export_draco_position_quantization=14, export_draco_texcoord_quantization=14)
    log(os.path.basename(p), round(os.path.getsize(p) / 1024), "KB,", len(tris(hero.data)), "tris")


def lite(goal=20000):
    """The phone's avatar: the same rig, clips and textures on fewer triangles."""
    bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "NightWatch_Hero.blend"))
    arm, hero = (bpy.data.objects[n] for n in ("CH_NightWatch", "SM_Hero"))
    bpy.context.view_layer.objects.active = hero
    m = hero.modifiers.new("Lite", "DECIMATE")
    m.ratio = goal / len(tris(hero.data))
    hero.modifiers.move(len(hero.modifiers) - 1, 0)      # before the armature, on the rest pose
    bpy.ops.object.modifier_apply(modifier=m.name)
    export(arm, hero, os.path.join(PUB, "models", "hero-lite.glb"))


def main():
    if "--lite" in ARGS:
        return lite()
    if "--motion" not in ARGS and "--paint" not in ARGS:
        model()
    else:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(CACHE, "hero_model.blend"))
    J = {k: np.array(v) for k, v in json.loads(bpy.context.scene["joints"]).items()}
    B = bones(J)
    arm, hero, high = (bpy.data.objects[n] for n in ("CH_NightWatch", "SM_Hero", "High"))
    if "--motion" not in ARGS and "--notex" not in ARGS:
        textures(high, J)
    bpy.data.objects.remove(high)
    import hero_motion
    if "--paint" not in ARGS:
        meta = hero_motion.build(arm, B, J, log)
        export(arm, hero, os.path.join(PUB, "models", "hero.glb"))
        hero_motion.write_meta(meta, os.path.join(PUB, "data", "hero.json"))
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "NightWatch_Hero.blend"), compress=True)
    if "--sheet" in ARGS:
        hero_motion.sheet(arm, hero, ARGS[ARGS.index("--sheet") + 1], ARGS)
        log("sheet")
    if "--paint" not in ARGS:
        lite()


if __name__ == "__main__":
    main()
