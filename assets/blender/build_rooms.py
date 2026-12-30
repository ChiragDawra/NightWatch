"""Render the rooms, offices and shops that sit behind the city's windows.

    blender -b --python build_rooms.py -- [--only row,col/row,col] [--samples n]

Writes rooms.webp next to this file: 8 x 8 cells of 256 px, rows from the
bottom: 0-1 homes, 2 offices, 3 homes lit in colour, 4-5 homes in the dark,
6 shops, two cells wide, 7 a lobby behind glass doors in column 1. build_district.py packs it into the window atlas and
the runtime shader turns each cell into the back of a room seen in parallax.
With --only, the named cells are replaced and the rest of the sheet is kept.
"""
import json
import math
import os
import random
import struct
import sys

import bpy
import numpy as np
from mathutils import Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SAMPLES = int(ARGS[ARGS.index("--samples") + 1]) if "--samples" in ARGS else 72
ONLY = {tuple(int(v) for v in c.split(",")) for c in ARGS[ARGS.index("--only") + 1].split("/")} if "--only" in ARGS else None
C = 256
H, D = 2.8, 3.4                    # room height and depth in metres
MATS = {}


# ------------------------------------------------------------ building blocks
def mat(col, rough=0.6, glow=0.0, metal=0.0):
    key = (tuple(round(c, 3) for c in col), rough, glow, metal)
    if key not in MATS:
        m = bpy.data.materials.new("M")
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*col, 1)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        if glow:
            b.inputs["Emission Color"].default_value = (*col, 1)
            b.inputs["Emission Strength"].default_value = glow
        MATS[key] = m
    return MATS[key]


def tiles(a, b, wide, tall, gap=0.004, rough=0.35, offset=0.5):
    """Bricks or tiles in two tones with a dark joint."""
    m = bpy.data.materials.new("T")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    t, c, d = (nt.nodes.new(f"ShaderNode{k}") for k in ("TexBrick", "TexCoord", "Mapping"))
    d.inputs["Rotation"].default_value = (math.pi / 2, 0, 0)
    for k, v in (("Color1", (*a, 1)), ("Color2", (*b, 1)), ("Mortar", (*[q * 0.35 for q in a], 1)), ("Scale", 1.0), ("Mortar Size", gap), ("Brick Width", wide), ("Row Height", tall)):
        t.inputs[k].default_value = v
    t.offset = offset
    nt.links.new(c.outputs["Object"], d.inputs[0])
    nt.links.new(d.outputs[0], t.inputs["Vector"])
    nt.links.new(t.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = rough
    return m


def link(me, m):
    ob = bpy.data.objects.new(me.name, me)
    if m:
        me.materials.append(m)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def box(x0, x1, y0, y1, z0, z1, m, bevel=0.0):
    v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    me = bpy.data.meshes.new("Box")
    me.from_pydata(v, [], f)
    ob = link(me, m)
    if bevel:
        b = ob.modifiers.new("B", "BEVEL")
        b.width, b.segments = bevel, 3
        for p in me.polygons:
            p.use_smooth = True
        ob.modifiers.new("N", "WEIGHTED_NORMAL")
    return ob


def ball(x, y, z, r, m, squash=1.0):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=14, radius=r, location=(x, y, z))
    ob = bpy.context.object
    ob.scale.z = squash
    ob.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return ob


def rod(a, b, r, m, r2=None):
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=r, radius2=r if r2 is None else r2, depth=d.length, location=(a + b) / 2)
    ob = bpy.context.object
    ob.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    ob.data.materials.append(m)
    bpy.ops.object.shade_smooth_by_angle(angle=0.7)
    return ob


def lamp(x, y, z, power, col, size=0.12):
    d = bpy.data.lights.new("L", "POINT")
    d.energy, d.color, d.shadow_soft_size = power, col, size
    ob = bpy.data.objects.new("L", d)
    ob.location = (x, y, z)
    bpy.context.scene.collection.objects.link(ob)


def panel(x, y, z, w, d, power, col, aim=(0, 0, -1)):
    a = bpy.data.lights.new("A", "AREA")
    a.energy, a.color, a.shape, a.size, a.size_y = power, col, "RECTANGLE", w, d
    ob = bpy.data.objects.new("A", a)
    ob.location = (x, y, z)
    ob.rotation_euler = Vector(aim).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(ob)


# ------------------------------------------------------------ things in rooms
CLOTH = [(0.10, 0.13, 0.20), (0.32, 0.08, 0.07), (0.20, 0.22, 0.16), (0.45, 0.36, 0.26), (0.05, 0.05, 0.07), (0.16, 0.24, 0.28), (0.5, 0.45, 0.4)]
WOODS = [(0.22, 0.11, 0.05), (0.36, 0.21, 0.10), (0.09, 0.05, 0.03), (0.50, 0.35, 0.20)]
SPINES = [(0.45, 0.08, 0.06), (0.07, 0.14, 0.30), (0.62, 0.52, 0.34), (0.06, 0.20, 0.14), (0.55, 0.28, 0.06), (0.12, 0.12, 0.13), (0.65, 0.62, 0.56), (0.28, 0.10, 0.26)]


def sofa(r, x, y, w=1.6):
    m = mat(r.choice(CLOTH), 0.85)
    box(x - w / 2, x + w / 2, y - 0.4, y + 0.4, 0.12, 0.42, m, 0.05)
    box(x - w / 2, x + w / 2, y + 0.22, y + 0.45, 0.3, 0.85, m, 0.07)
    for s in (-1, 1):
        box(x + s * w / 2 - 0.09, x + s * w / 2 + 0.09, y - 0.42, y + 0.42, 0.12, 0.62, m, 0.06)
    for k in range(2):
        box(x - w / 2 + 0.1 + k * (w - 0.2) / 2, x - w / 2 + 0.08 + (k + 1) * (w - 0.2) / 2, y - 0.38, y + 0.22, 0.40, 0.55, m, 0.05)
        if r.random() < 0.8:
            px = x - w / 2 + 0.32 + k * (w - 0.64)
            c = box(-0.2, 0.2, -0.06, 0.06, -0.19, 0.19, mat(r.choice(SPINES), 0.9), 0.05)
            c.location, c.rotation_euler = (px, y + 0.12, 0.74), (-0.3, r.uniform(-0.3, 0.3), 0)


def picture(r, x, z, w, h):
    y = D - 0.02
    box(x - w / 2 - 0.03, x + w / 2 + 0.03, y - 0.03, y, z - h / 2 - 0.03, z + h / 2 + 0.03, mat(r.choice([(0.03, 0.03, 0.03), (0.4, 0.28, 0.15), (0.7, 0.68, 0.62)]), 0.4))
    box(x - w / 2, x + w / 2, y - 0.035, y - 0.02, z - h / 2, z + h / 2, mat(r.choice([(0.75, 0.72, 0.64), (0.10, 0.12, 0.18), (0.6, 0.2, 0.12)]), 0.5))
    a, b = r.choice(SPINES), r.choice(SPINES)
    k = r.uniform(0.3, 0.65)
    box(x - w * 0.42, x + w * 0.42, y - 0.04, y - 0.02, z - h * 0.42, z - h * 0.42 + h * 0.84 * k, mat(a, 0.5))
    ob = ball(x + r.uniform(-0.2, 0.2) * w, y - 0.03, z + h * 0.12, min(w, h) * 0.2, mat(b, 0.5))
    ob.scale.y = 0.05


def shelves(r, x0, x1, z0, z1, step=0.36, y=D - 0.3, things=0.82):
    w = mat(r.choice(WOODS), 0.5)
    for x in (x0, x1):
        box(x - 0.02, x + 0.02, y, D, z0, z1, w)
    box(x0, x1, D - 0.02, D, z0, z1, w)
    z = z0
    while z < z1 + 0.01:
        box(x0, x1, y, D, z, z + 0.03, w)
        x = x0 + 0.04
        while x < x1 - 0.08 and z < z1 - 0.2:
            t = r.uniform(0.02, 0.05)
            if r.random() < things:
                h = r.uniform(0.18, step - 0.07)
                box(x, x + t, y + r.uniform(0.02, 0.08), D - 0.03, z + 0.03, z + 0.03 + h, mat(r.choice(SPINES), 0.6))
                x += t + 0.004
            elif r.random() < 0.5:
                q = r.uniform(0.05, 0.09)
                ball(x + q, y + 0.13, z + 0.03 + q, q, mat(r.choice(SPINES), 0.3))
                x += q * 2 + 0.05
            else:
                x += 0.12
        z += step


def plant(r, x, y, z=0.0, s=1.0):
    pot = mat(r.choice([(0.42, 0.17, 0.09), (0.55, 0.53, 0.5), (0.08, 0.08, 0.09)]), 0.6)
    rod((x, y, z), (x, y, z + 0.3 * s), 0.11 * s, pot, 0.15 * s)
    g = [mat(c, 0.55) for c in ((0.05, 0.16, 0.05), (0.09, 0.24, 0.08), (0.03, 0.10, 0.05))]
    v, f = [], []
    for k in range(int(38 * min(1.4, s + 0.3))):
        a, t = k * 2.4, r.uniform(0.35, 1.25)
        l = r.uniform(0.45, 0.95) * s
        dx, dy = math.cos(a), math.sin(a)
        n = len(v)
        for i in range(6):
            u = i / 5
            q = l * u
            px, pz = q * math.sin(t) * (0.6 + 0.4 * u), q * math.cos(t * u * 1.2) * 1.05
            wd = 0.055 * s * math.sin(math.pi * min(0.98, u * 0.9 + 0.08))
            for e in (-1, 1):
                v.append((x + dx * px - dy * wd * e, y + dy * px + dx * wd * e, z + 0.28 * s + pz))
            if i:
                f.append((n + 2 * i - 2, n + 2 * i - 1, n + 2 * i + 1, n + 2 * i))
    me = bpy.data.meshes.new("Leaves")
    me.from_pydata(v, [], f)
    link(me, r.choice(g))


# ------------------------------------------------------------ people
CAST = {}
SLOTS = 13                          # colour slots of build_people.py: skin, hair, top, shirt, bottom, shoes, accent, white, dark, lips, cloth, strip, glow
OUTFITS = {
    "suit": {2: (0.055, 0.06, 0.075), 4: (0.05, 0.055, 0.07), 6: (0.22, 0.05, 0.05)}, "coat": {2: (0.20, 0.13, 0.075)}, "hoodie": {2: (0.10, 0.115, 0.10)}, "bomber": {2: (0.06, 0.075, 0.055)},
    "student": {2: (0.09, 0.12, 0.19)}, "keeper": {2: (0.26, 0.23, 0.19), 3: (0.16, 0.15, 0.17), 6: (0.05, 0.075, 0.065)}, "vendor": {2: (0.06, 0.06, 0.065), 6: (0.40, 0.38, 0.35)}, "elder": {2: (0.09, 0.08, 0.07), 1: (0.35, 0.34, 0.32)},
    "dress": {2: (0.045, 0.045, 0.055), 3: (0.05, 0.14, 0.14)},
}


def cast():
    """The walkers of build_people.py, read back from the file the game loads."""
    if CAST:
        return CAST
    with open(os.path.join(HERE, "../../project/public/models/people.bin"), "rb") as f:
        raw = f.read()
    n = struct.unpack_from("<I", raw, 4)[0]
    head, base = json.loads(raw[8:8 + n]), 8 + n

    def read(at, count, kind):
        return np.frombuffer(raw, kind, count, base + at)
    CAST.update(head, looks={k["name"]: k for k in head["looks"]}, read=read)
    CAST["rows"] = read(head["frames"], sum(c["n"] for c in head["clips"].values()) * head["stride"], "<i2").reshape(-1, head["stride"]) / 16384
    return CAST


def person(r, x, y, seated=False, face=0.0, z=0.0, dummy=False):
    """One of the city's own people, posed. A dummy is a shop's mannequin."""
    c = cast()
    name = r.choice(("suit", "dress", "coat") if dummy else tuple(OUTFITS))
    look = c["looks"][name]
    m = look["lods"][0]
    clip = c["clips"]["sit" if seated else "stand" if dummy else r.choice(("stand", "phone", "talk"))]
    row = c["rows"][clip["at"] + r.randrange(clip["n"])]
    R0, rot, pos = np.array(c["rest"][look["sex"]]), [], []
    for i, p in enumerate(c["parent"]):
        qx, qy, qz, qw = row[3 + 4 * i:7 + 4 * i]
        q = np.array(Quaternion((qw, qx, qy, qz)).to_matrix())
        rot.append(q if p < 0 else rot[p] @ q)
        pos.append(R0[i] + row[:3] if p < 0 else pos[p] + rot[p] @ (R0[i] - R0[p]))
    P = c["read"](m["pos"], m["v"] * 4, "<i2").reshape(-1, 4)[:, :3] / 32767 * 2
    J, W = c["read"](m["joint"], m["v"] * 4, "u1").reshape(-1, 4), c["read"](m["weight"], m["v"] * 4, "u1").reshape(-1, 4) / 255
    F = c["read"](m["index"], m["i"], "<u2").reshape(-1, 3)
    slot = c["read"](m["tone"], m["v"] * 2, "u1").reshape(-1, 2)[:, 0]
    held = (J[:, 0] >= len(R0))                   # umbrella and phone stay at home
    F = F[~held[F].any(axis=1)]
    A = np.zeros_like(P)
    for k in range(4):
        for b in np.unique(J[:, k]):
            if b < len(R0):
                q = J[:, k] == b
                A[q] += ((P[q] - R0[b]) @ rot[b].T + pos[b]) * W[q, k:k + 1]
    me = bpy.data.meshes.new("Someone")
    me.from_pydata(np.column_stack((A[:, 0], -A[:, 2], A[:, 1])).tolist(), [], F.tolist())
    skin = r.choice([(0.46, 0.27, 0.18), (0.20, 0.105, 0.065), (0.56, 0.36, 0.26), (0.33, 0.185, 0.115)])
    tones = {0: skin, 1: r.choice([(0.012, 0.010, 0.009), (0.05, 0.028, 0.015), (0.12, 0.07, 0.035)]), 2: (0.1, 0.1, 0.1), 3: (0.42, 0.42, 0.40), 4: (0.035, 0.042, 0.06), 5: (0.03, 0.025, 0.02),
             6: (0.10, 0.09, 0.08), 7: (0.6, 0.6, 0.58), 8: (0.02, 0.02, 0.022), 9: tuple(v * 0.75 for v in skin), 10: (0.06, 0.065, 0.08), 11: (0.5, 0.5, 0.46), 12: (0.05, 0.05, 0.05), **OUTFITS[name]}
    if dummy:
        tones.update({k: (0.55, 0.53, 0.50) for k in (0, 1, 7, 8, 9)})
    for k in range(SLOTS):
        me.materials.append(mat(tones[k], 0.45 if k in (0, 9) else 0.6 if k in (1, 5) else 0.88))
    me.polygons.foreach_set("material_index", slot[F[:, 0]].astype(np.int32))
    me.polygons.foreach_set("use_smooth", [True] * len(F))
    ob = link(me, None)
    ob.location, ob.rotation_euler = (x, y, z), (0, 0, face)


def chair(r, x, y, turn=0.0, m=None):
    m = m or mat(r.choice(WOODS), 0.5)
    parts = [box(-0.2, 0.2, -0.2, 0.2, 0.43, 0.47, m, 0.01), box(-0.2, 0.2, 0.17, 0.2, 0.62, 0.9, m, 0.01)]
    parts += [box(a - 0.018, a + 0.018, b - 0.018, b + 0.018, 0, 0.9 if b > 0 else 0.45, m) for a in (-0.18, 0.18) for b in (-0.18, 0.18)]
    for p in parts:
        p.location, p.rotation_euler = (x, y, 0), (0, 0, turn)


def globe(x, y, z, r, col, power):
    ball(x, y, z, r, mat(col, 0.5, 6.0))
    rod((x, y, z + r), (x, y, H), 0.008, mat((0.02, 0.02, 0.02)))
    lamp(x, y, z - r - 0.05, power, col, r)


def floor_lamp(x, y, col, power, h=1.55):
    k = mat((0.03, 0.03, 0.03), 0.4)
    rod((x, y, 0), (x, y, 0.03), 0.14, k)
    rod((x, y, 0), (x, y, h), 0.012, k)
    rod((x, y, h - 0.05), (x, y, h + 0.22), 0.19, mat(col, 0.9, 2.6), 0.13)
    lamp(x, y - 0.05, h + 0.36, power, col, 0.1)
    lamp(x, y - 0.24, h - 0.12, power * 0.4, col, 0.1)


def shell(wall, floor, w, half=None):
    """Back wall, floor, ceiling and the ends beyond the frame."""
    box(-w, w, D, D + 0.1, 0, H, mat(wall, 0.9) if isinstance(wall, tuple) else wall)
    box(-w, w, -1, D, -0.1, 0, mat(floor, 0.45))
    box(-w, w, -1, D, H, H + 0.1, mat((0.6, 0.58, 0.55), 0.9))
    box(-w, w, D - 0.02, D, 0, 0.09, mat((0.6, 0.58, 0.54), 0.6))
    if half:
        box(-w, w, D - 0.012, D, 0, half[0], mat(half[1], 0.6) if isinstance(half[1], tuple) else half[1])


# ------------------------------------------------------------ rooms
WALLS = [(0.48, 0.45, 0.40), (0.36, 0.38, 0.36), (0.52, 0.49, 0.45), (0.24, 0.23, 0.22), (0.24, 0.30, 0.34), (0.50, 0.47, 0.41), (0.30, 0.31, 0.34), (0.42, 0.37, 0.33)]


def home(r, kind, glow):
    """One of eight kinds of room, lit by its own lamps."""
    shell(r.choice(WALLS), r.choice(WOODS), 2.2)
    k = 1.0
    if kind == 0:
        sofa(r, r.uniform(-0.15, 0.15), 2.85, 1.7)
        picture(r, r.uniform(-0.3, 0.1), 1.65, 0.75, 0.55)
        floor_lamp(1.05, 2.9, glow, 60)
        box(-0.5, 0.45, 1.75, 2.15, 0.30, 0.35, mat(r.choice(WOODS), 0.3), 0.01)
        box(-1.3, 1.3, 1.4, 2.6, 0, 0.012, mat(r.choice(CLOTH), 1.0))
    elif kind == 1:
        w, top = mat(r.choice([(0.55, 0.55, 0.52), (0.10, 0.18, 0.17), (0.35, 0.18, 0.08), (0.10, 0.13, 0.22)]), 0.35), mat((0.32, 0.30, 0.28), 0.2)
        for i in range(6):
            x = -1.5 + i * 0.5
            box(x + 0.006, x + 0.494, D - 0.6, D, 0.1, 0.86, w, 0.008)
            if i not in (2,):
                box(x + 0.006, x + 0.494, D - 0.34, D, 1.5, 2.2, w, 0.008)
        box(-1.5, 1.5, D - 0.63, D, 0.86, 0.91, top)
        box(-0.42, -0.08, D - 0.45, D, 1.55, 2.8, mat((0.5, 0.5, 0.5), 0.25, 0, 1.0))
        panel(0, D - 0.2, 1.48, 2.6, 0.06, 26, glow)
        for i in range(9):
            x = r.uniform(-1.3, 1.3)
            h = r.uniform(0.08, 0.28)
            rod((x, D - r.uniform(0.12, 0.4), 0.91), (x, D - 0.2, 0.91 + h), r.uniform(0.03, 0.06), mat(r.choice(SPINES), 0.3))
        globe(0.55, 1.9, 1.95, 0.12, glow, 36)
    elif kind == 2:
        shelves(r, 0.35, 1.25, 0, 2.1)
        person(r, r.uniform(-0.45, -0.1), 1.6, face=r.uniform(-0.6, 0.6))
        picture(r, -0.85, 1.6, 0.42, 0.6)
        floor_lamp(-1.1, 2.9, glow, 62)
    elif kind == 3:
        box(-1.4, 0.9, 2.95, 3.35, 0.55, 0.60, mat(r.choice(WOODS), 0.4), 0.01)
        for i in range(4):
            plant(r, -1.15 + i * 0.55, 3.1, 0.60, r.uniform(0.55, 0.85))
        plant(r, 1.1, 2.6, 0, 1.5)
        picture(r, -0.35, 1.95, 0.9, 0.5)
        globe(-0.4, 2.2, 2.2, 0.16, glow, 72)
    elif kind == 4:
        shelves(r, -1.4, 0.35, 0, 2.5)
        m = mat(r.choice(CLOTH), 0.9)
        box(0.55, 1.2, 2.2, 2.9, 0.15, 0.45, m, 0.07)
        box(0.55, 1.2, 2.75, 2.98, 0.3, 1.0, m, 0.08)
        floor_lamp(1.25, 3.05, glow, 66)
    elif kind == 5:
        w = mat(r.choice(WOODS), 0.45)
        box(-0.95, 0.75, D - 0.1, D, 0.2, 1.15, w, 0.03)
        box(-0.95, 0.75, 1.6, D - 0.1, 0.2, 0.38, w)
        box(-0.92, 0.72, 1.6, D - 0.12, 0.36, 0.58, mat((0.62, 0.58, 0.52), 0.95), 0.08)
        box(-0.94, 0.74, 1.55, 2.6, 0.40, 0.63, mat(r.choice(CLOTH), 0.95), 0.08)
        for x in (-0.5, 0.3):
            box(x - 0.32, x + 0.32, D - 0.5, D - 0.16, 0.55, 0.78, mat((0.7, 0.68, 0.64), 0.95), 0.09)
        for x in (-1.2, 1.02):
            box(x - 0.2, x + 0.2, D - 0.4, D, 0, 0.5, w, 0.01)
            rod((x, D - 0.2, 0.5), (x, D - 0.2, 0.75), 0.03, mat((0.5, 0.4, 0.3), 0.4))
            rod((x, D - 0.2, 0.74), (x, D - 0.2, 0.95), 0.13, mat(glow, 0.9, 3.0), 0.09)
            lamp(x, D - 0.32, 1.02, 26, glow, 0.08)
        picture(r, -0.1, 1.75, 0.95, 0.55)
        k = 1.2
    elif kind == 6:
        t = mat(r.choice(WOODS), 0.35)
        box(-0.75, 0.75, 1.9, 2.6, 0.70, 0.74, t, 0.01)
        for a in (-0.68, 0.68):
            for b in (1.96, 2.54):
                box(a - 0.03, a + 0.03, b - 0.03, b + 0.03, 0, 0.7, t)
        for a, b, q in ((-0.4, 1.7, math.pi), (0.4, 1.7, math.pi), (-0.4, 2.85, 0), (0.4, 2.85, 0)):
            chair(r, a, b, q)
        for i in range(4):
            rod((-0.5 + i * 0.32, 2.2, 0.74), (-0.5 + i * 0.32, 2.2, 0.74 + r.uniform(0.08, 0.3)), 0.035, mat(r.choice(SPINES), 0.2))
        globe(0, 2.25, 1.75, 0.2, glow, 78)
        picture(r, -0.75, 1.6, 0.5, 0.7)
        picture(r, 0.8, 1.55, 0.6, 0.45)
    else:
        box(-1.05, 1.05, D - 0.45, D, 0.2, 0.55, mat(r.choice(WOODS), 0.4), 0.01)
        box(-0.72, 0.72, D - 0.10, D - 0.05, 0.75, 1.58, mat((0.01, 0.01, 0.012), 0.2))
        a, b = r.choice([((0.2, 0.45, 1.0), (1.0, 0.5, 0.25)), ((0.9, 0.25, 0.4), (0.3, 0.2, 0.9)), ((0.25, 0.8, 0.6), (0.9, 0.8, 0.4))])
        box(-0.69, 0.69, D - 0.11, D - 0.09, 0.78, 1.55, mat(a, 0.5, 2.2))
        box(-0.69, 0.69, D - 0.115, D - 0.09, 0.78, 1.02, mat(b, 0.5, 1.6))
        panel(0, D - 0.2, 1.16, 1.3, 0.7, 30, a, (0, -1, 0))
        person(r, r.choice((-0.45, 0.5)), 1.5, seated=True, face=math.pi + r.uniform(-0.3, 0.3))
        box(-0.95, 0.95, 1.3, 1.6, 0.1, 0.80, mat(r.choice(CLOTH), 0.9), 0.08)
        plant(r, 1.3, 2.9, 0, 1.2)
        floor_lamp(-1.3, 3.0, glow, 44)
    if kind not in (3,) and r.random() < 0.5:
        plant(r, r.choice((-1.25, 1.28)), 2.3, 0, r.uniform(0.8, 1.2))
    lamp(r.uniform(-0.5, 0.5), 1.0, 2.5, 16 * k, glow, 0.4)


def office(r, kind):
    cool = kind % 2 == 0
    col = (0.82, 0.90, 1.0) if cool else (1.0, 0.88, 0.72)
    shell((0.50, 0.52, 0.55), (0.10, 0.11, 0.13), 2.4)
    for i in range(3):
        for j in range(2):
            x, y = -1.35 + i * 1.35, 1.0 + j * 1.5
            box(x - 0.5, x + 0.5, y - 0.12, y + 0.12, H - 0.03, H - 0.005, mat(col, 0.5, 7.0))
            panel(x, y, H - 0.06, 1.0, 0.24, 26, col)
    dark, steel = mat((0.03, 0.035, 0.04), 0.4), mat((0.45, 0.46, 0.48), 0.35, 0, 0.8)

    def desk(x, y, screens=2, someone=False):
        box(x - 0.7, x + 0.7, y - 0.35, y + 0.35, 0.70, 0.74, mat((0.50, 0.46, 0.40), 0.4), 0.008)
        for a in (-0.66, 0.66):
            box(x + a - 0.02, x + a + 0.02, y - 0.3, y + 0.3, 0, 0.7, steel)
        for k in range(screens):
            a = x + (k - (screens - 1) / 2) * 0.58
            box(a - 0.27, a + 0.27, y + 0.10, y + 0.13, 0.92, 1.24, dark, 0.006)
            box(a - 0.03, a + 0.03, y + 0.13, y + 0.16, 0.74, 1.0, dark)
            c = r.choice([(0.25, 0.5, 1.0), (0.8, 0.85, 0.9), (0.2, 0.8, 0.6), (0.9, 0.55, 0.25)])
            box(a - 0.25, a + 0.25, y + 0.09, y + 0.11, 0.94, 1.22, mat(c, 0.5, 1.1))
            for q in range(4):
                box(a - 0.22, a - 0.22 + r.uniform(0.1, 0.42), y + 0.085, y + 0.1, 1.17 - q * 0.055, 1.19 - q * 0.055, mat((0.03, 0.05, 0.08), 0.6))
        box(x - 0.24, x + 0.24, y - 0.75, y - 0.68, 0.55, 1.10, dark, 0.03)
        box(x - 0.24, x + 0.24, y - 0.72, y - 0.3, 0.44, 0.52, dark, 0.03)
        rod((x, y - 0.5, 0.06), (x, y - 0.5, 0.44), 0.03, steel)
        if someone:
            person(r, x, y - 0.48, seated=True, face=math.pi, z=-0.05)
    if kind in (0, 3, 6):
        desk(-0.75, 2.6, 2, kind == 3)
        desk(0.80, 2.6, 1, kind == 6)
        shelves(r, -0.4, 1.3, 1.45, 2.2, y=D - 0.25, things=0.5)
    elif kind in (1, 5):
        box(-1.1, 1.1, 1.9, 2.75, 0.70, 0.75, mat((0.30, 0.17, 0.08), 0.25), 0.02)
        for i in range(4):
            chair(r, -0.85 + i * 0.56, 1.7, math.pi, dark)
        for i in range(3):
            person(r, -0.7 + i * 0.7, 2.95, seated=True, face=0) if i != kind % 3 else chair(r, -0.7 + i * 0.7, 2.95, 0, dark)
        box(-0.8, 0.8, D - 0.05, D - 0.01, 1.15, 2.1, dark)
        box(-0.77, 0.77, D - 0.06, D - 0.04, 1.18, 2.07, mat((0.75, 0.82, 0.95), 0.5, 1.2))
        for i in range(5):
            box(-0.6 + i * 0.25, -0.44 + i * 0.25, D - 0.07, D - 0.05, 1.28, 1.36 + 0.12 * r.randrange(5), mat(r.choice(SPINES), 0.5, 0.4))
    elif kind in (2, 7):
        for i in range(5):                       # racks
            x = -1.5 + i * 0.62
            box(x, x + 0.58, D - 0.9, D, 0, 2.15, dark, 0.01)
            for q in range(16):
                z = 0.12 + q * 0.125
                box(x + 0.04, x + 0.54, D - 0.915, D - 0.89, z, z + 0.10, mat((0.10, 0.11, 0.13), 0.35, 0, 0.6))
                for s in range(r.randrange(2, 6)):
                    c = r.choice([(0.2, 1.0, 0.5), (0.2, 0.6, 1.0), (1.0, 0.6, 0.1)])
                    a = x + 0.08 + s * 0.045
                    box(a, a + 0.018, D - 0.925, D - 0.9, z + 0.04, z + 0.06, mat(c, 0.5, 9.0))
        person(r, 0.5, 1.7, face=2.4)
    else:
        desk(0.1, 2.5, 3, True)
        plant(r, -1.25, 2.9, 0, 1.4)
        box(0.75, 1.5, D - 0.03, D, 1.2, 2.1, mat((0.72, 0.73, 0.74), 0.3), 0.004)
        for i in range(7):
            x, z = r.uniform(0.82, 1.35), r.uniform(1.3, 1.95)
            box(x, x + 0.08, D - 0.036, D - 0.03, z, z + 0.08, mat(r.choice([(0.9, 0.7, 0.1), (0.9, 0.3, 0.4), (0.3, 0.7, 0.9)]), 0.8))


def shop(r, kind):
    """Four shops, 5.6 m wide."""
    if kind == 0:                                # bar and cafe
        c = (1.0, 0.76, 0.50)
        shell(tiles((0.050, 0.085, 0.080), (0.075, 0.115, 0.105), 0.15, 0.075), (0.09, 0.075, 0.06), 3.6, (1.1, (0.045, 0.030, 0.022)))
        w = mat((0.20, 0.10, 0.05), 0.35)
        for z in (1.25, 1.62, 1.99):
            box(-2.3, 2.3, D - 0.28, D, z, z + 0.03, w)
            panel(0, D - 0.12, z + 0.34, 4.4, 0.05, 20, c)
            x = -2.2
            while x < 2.2:
                h, q = r.uniform(0.18, 0.29), r.uniform(0.028, 0.045)
                m = mat(r.choice([(0.20, 0.09, 0.025), (0.02, 0.07, 0.035), (0.35, 0.33, 0.28), (0.10, 0.02, 0.02), (0.04, 0.06, 0.09), (0.26, 0.17, 0.06)]), 0.08)
                rod((x, D - 0.14, z + 0.03), (x, D - 0.14, z + 0.03 + h * 0.68), q, m)
                rod((x, D - 0.14, z + 0.03 + h * 0.66), (x, D - 0.14, z + 0.03 + h), q, m, 0.012)
                x += r.uniform(0.10, 0.15)
        box(-2.4, 2.0, 1.8, 2.35, 0, 1.02, mat((0.12, 0.055, 0.03), 0.3), 0.01)
        box(-2.5, 2.1, 1.72, 2.42, 1.02, 1.08, mat((0.34, 0.19, 0.09), 0.15), 0.01)
        for i in range(5):
            x = -2.0 + i * 0.92
            rod((x, 1.35, 0.02), (x, 1.35, 0.70), 0.025, mat((0.5, 0.4, 0.25), 0.3, 0, 1))
            rod((x, 1.35, 0.70), (x, 1.35, 0.78), 0.19, mat((0.05, 0.035, 0.03), 0.5))
            globe(x + 0.3, 2.0, 2.05, 0.075, c, 30)
        steel = mat((0.55, 0.55, 0.56), 0.25, 0, 1.0)
        box(1.05, 1.75, 1.95, 2.30, 1.08, 1.50, steel, 0.02)                  # espresso machine
        box(1.08, 1.72, 1.90, 1.96, 1.20, 1.27, mat((0.02, 0.02, 0.02), 0.3))
        for i in range(9):
            rod((1.12 + i * 0.07, 2.1, 1.50), (1.12 + i * 0.07, 2.1, 1.57), 0.026, mat((0.6, 0.6, 0.58), 0.3))
        box(-1.75, -1.05, 1.85, 2.30, 1.08, 1.11, steel)                     # pastry case
        for i in range(8):
            ball(-1.66 + i * 0.075, 2.0 + 0.1 * (i % 2), 1.145, 0.036, mat((0.42, 0.24, 0.09), 0.7), 0.7)
        box(-0.75, 0.55, D - 0.05, D - 0.02, 2.38, 2.70, mat((0.02, 0.022, 0.022), 0.9))
        for q in range(4):
            box(-0.66 + 0.33 * q, -0.42 + 0.33 * q + r.uniform(0, 0.05), D - 0.06, D - 0.04, 2.60, 2.62, mat((0.6, 0.6, 0.56), 0.9))
            for z in (2.54, 2.49, 2.44):
                box(-0.66 + 0.33 * q, -0.5 + 0.33 * q + r.uniform(0, 0.1), D - 0.06, D - 0.04, z, z + 0.012, mat((0.45, 0.45, 0.42), 0.9))
        person(r, -0.5, 2.75, face=0.2)
        person(r, 0.76, 1.33, seated=True, face=math.pi - 0.3, z=0.25)
        person(r, -2.0, 1.33, seated=True, face=math.pi + 0.4, z=0.25)
    elif kind == 1:                              # noodle counter
        c = (1.0, 0.70, 0.46)
        shell((0.13, 0.115, 0.10), (0.10, 0.09, 0.085), 3.6, (1.15, tiles((0.30, 0.31, 0.29), (0.38, 0.38, 0.35), 0.20, 0.10, 0.006, 0.2)))
        for i in range(9):                       # hanging menu strips
            x = -2.2 + i * 0.55
            box(x, x + 0.20, D - 0.04, D - 0.02, 1.35, 2.05, mat((0.50, 0.44, 0.33), 0.8))
            for q in range(4):
                box(x + 0.05, x + 0.15, D - 0.05, D - 0.03, 1.46 + q * 0.14, 1.53 + q * 0.14, mat((0.30, 0.03, 0.02), 0.8))
        box(-2.6, 2.6, 2.0, 2.5, 0, 0.98, mat((0.24, 0.12, 0.06), 0.4), 0.01)
        box(-2.7, 2.7, 1.8, 2.5, 0.98, 1.03, mat((0.46, 0.28, 0.14), 0.2), 0.01)
        for i in range(6):
            x = -2.1 + i * 0.84
            ob = ball(x, 1.95, 2.05, 0.15, mat((1.0, 0.20, 0.09), 0.8, 1.1), 1.25)
            ob.scale.z = 1.3
            lamp(x, 1.9, 1.7, 26, c, 0.15)
            rod((x, 1.4, 0), (x, 1.4, 0.62), 0.03, mat((0.05, 0.05, 0.05), 0.4))
            rod((x, 1.4, 0.62), (x, 1.4, 0.68), 0.17, mat((0.05, 0.05, 0.05), 0.5))
            if r.random() < 0.7:
                rod((x, 2.02, 1.03), (x, 2.02, 1.12), 0.06, mat((0.7, 0.66, 0.6), 0.2), 0.11)
        for x in (-1.26, 0.42, 1.26):
            person(r, x, 1.38, seated=True, face=math.pi + r.uniform(-0.2, 0.2), z=0.14)
        person(r, -0.3, 2.85, face=0.1)
        panel(0, 2.9, 2.6, 4.5, 0.3, 120, (1.0, 0.82, 0.62))
    elif kind == 2:                              # all-night grocery
        c = (1.0, 0.92, 0.80)
        shell((0.60, 0.60, 0.58), (0.45, 0.45, 0.43), 3.6)
        for i in range(5):
            x = -2.65 + i * 1.06
            box(x, x + 1.02, D - 0.62, D, 0, 2.2, mat((0.55, 0.56, 0.58), 0.3), 0.01)
            box(x + 0.05, x + 0.97, D - 0.63, D - 0.1, 0.2, 2.05, mat((0.55, 0.60, 0.65), 0.5, 0.25))
            for z in (0.24, 0.62, 1.0, 1.38, 1.74):
                box(x + 0.05, x + 0.97, D - 0.68, D - 0.3, z - 0.02, z, mat((0.5, 0.5, 0.5), 0.3))
                q = x + 0.10
                while q < x + 0.92:
                    h, e = r.uniform(0.17, 0.27), r.choice([(0.42, 0.06, 0.05), (0.06, 0.22, 0.09), (0.50, 0.27, 0.05), (0.07, 0.13, 0.32), (0.50, 0.48, 0.42), (0.20, 0.10, 0.06), (0.09, 0.10, 0.11)])
                    for s in range(r.randrange(2, 5)):
                        if q > x + 0.92:
                            break
                        rod((q, D - 0.66, z), (q, D - 0.66, z + h), 0.032, mat(e, 0.2))
                        q += 0.072
        for i in range(2):
            a = -1.7 + i * 2.2
            box(a, a + 1.4, 1.5, 1.9, 0, 0.95, mat((0.40, 0.40, 0.42), 0.5), 0.01)
            for z in (0.3, 0.62, 0.95):
                q = a + 0.04
                while q < a + 1.32:
                    t = r.uniform(0.08, 0.16)
                    box(q, q + t, 1.48, 1.7, z, z + r.uniform(0.14, 0.24), mat(r.choice([(0.42, 0.10, 0.06), (0.48, 0.33, 0.08), (0.07, 0.17, 0.30), (0.10, 0.24, 0.10), (0.45, 0.42, 0.38), (0.24, 0.15, 0.08)]), 0.4), 0.006)
                    q += t + 0.01
        for x in (-1.6, 0, 1.6):
            box(x - 0.6, x + 0.6, 1.9, 2.1, H - 0.04, H - 0.01, mat(c, 0.5, 9.0))
            panel(x, 2.0, H - 0.08, 1.2, 0.3, 90, c)
        person(r, -0.05, 1.9, face=2.8)
    else:                                        # clothes and records
        shell(tiles((0.17, 0.165, 0.16), (0.21, 0.205, 0.20), 1.2, 0.6, 0.006, 0.8, 0.0), (0.16, 0.14, 0.12), 3.6)
        for s in (-1, 1):                        # tubes on the wall
            for k in range(3):
                x = s * (1.0 + k * 0.34)
                rod((x, D - 0.08, 1.2), (x + s * 0.5, D - 0.08, 2.4), 0.022, mat((1.0, 0.45, 0.70) if k % 2 else (0.70, 0.62, 1.0), 0.5, 5.0))
        ob = ball(0, D - 0.05, 1.75, 0.42, mat((1.0, 0.74, 0.55), 0.5, 1.6))
        ob.scale.y = 0.06
        box(-2.5, -0.9, D - 0.7, D - 0.65, 1.42, 1.46, mat((0.6, 0.6, 0.6), 0.2, 0, 1))
        for i in range(15):
            x = -2.45 + i * 0.105
            box(x, x + 0.06, D - 0.86, D - 0.48, 0.55 + r.uniform(0, 0.25), 1.40, mat(r.choice(SPINES + CLOTH), 0.9), 0.02)
        for i in range(4):                       # crates of records
            x = 0.85 + (i % 2) * 0.82
            z = 0.1 + (i // 2) * 0.5
            box(x, x + 0.76, 2.35, 2.75, z, z + 0.30, mat((0.38, 0.24, 0.12), 0.5), 0.01)
            for q in range(22):
                box(x + 0.03 + q * 0.032, x + 0.055 + q * 0.032, 2.38, 2.70, z + 0.05, z + 0.42, mat(r.choice(SPINES), 0.4))
        for i, x in enumerate((-0.55, 0.45)):    # window mannequins on plinths
            box(x - 0.3, x + 0.3, 0.95, 1.5, 0, 0.28, mat((0.55, 0.52, 0.6), 0.3), 0.01)
            person(r, x, 1.22, face=0.3 - 0.6 * i, z=0.28, dummy=True)
        person(r, 2.0, 2.0, face=2.6)
        for x in (-1.7, 0, 1.7):
            panel(x, 1.2, H - 0.1, 0.5, 0.5, 90, (1.0, 0.90, 0.80), (0, 0.35, -1))
        lamp(0, 2.6, 2.2, 22, (1.0, 0.45, 0.70), 0.3)


def lobby(r):
    """Entrance hall behind a pair of glass doors."""
    c = (1.0, 0.70, 0.42)
    shell((0.42, 0.30, 0.20), (0.2, 0.2, 0.2), 2.2, (1.15, (0.16, 0.08, 0.05)))
    for i in range(12):                          # chequered floor
        for j in range(12):
            if (i + j) % 2:
                box(-2.1 + i * 0.35, -1.75 + i * 0.35, -0.8 + j * 0.35, -0.45 + j * 0.35, 0, 0.004, mat((0.62, 0.58, 0.50), 0.15))
            else:
                box(-2.1 + i * 0.35, -1.75 + i * 0.35, -0.8 + j * 0.35, -0.45 + j * 0.35, 0, 0.004, mat((0.03, 0.03, 0.035), 0.15))
    brass, steel = mat((0.65, 0.42, 0.16), 0.25, 0, 1.0), mat((0.55, 0.56, 0.58), 0.28, 0, 1.0)
    box(-0.95, 0.15, D - 0.06, D, 0, 2.15, brass, 0.01)              # lift
    for x in (-0.86, -0.385):
        box(x, x + 0.46, D - 0.08, D, 0, 2.05, steel, 0.004)
    box(-0.52, -0.28, D - 0.05, D, 2.25, 2.37, mat((1.0, 0.35, 0.10), 0.5, 3.0))
    for i in range(4):                           # letter boxes
        for j in range(5):
            box(0.42 + i * 0.22, 0.62 + i * 0.22, D - 0.10, D, 0.95 + j * 0.19, 1.12 + j * 0.19, brass, 0.006)
    plant(r, 1.15, 2.7, 0, 1.3)
    for x in (-1.2, 0.30):
        rod((x, D - 0.12, 1.75), (x, D - 0.12, 2.02), 0.05, mat(c, 0.6, 7.0), 0.08)
        lamp(x, D - 0.25, 2.1, 30, c, 0.08)
    globe(0, 1.7, 2.42, 0.17, c, 80)
    k, q = mat((0.012, 0.012, 0.015), 0.4), 2.4 / 6.2     # the doors, drawn at the camera's scale
    for x0, x1, z0, z1 in ((-1.4, -1.24, 0, H), (1.24, 1.4, 0, H), (-0.06, 0.06, 0, 2.2), (-1.4, 1.4, 0, 0.16), (-1.4, 1.4, 2.12, 2.26), (-1.4, 1.4, 2.70, H)):
        box(x0 * q, x1 * q, -0.42, -0.40, 1.4 + (z0 - 1.4) * q, 1.4 + (z1 - 1.4) * q, k)
    for s in (-1, 1):
        rod((s * 0.055, -0.44, 1.18), (s * 0.055, -0.44, 1.42), 0.006, brass)


# ------------------------------------------------------------ rendering
def clear():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for block in (bpy.data.meshes, bpy.data.lights, bpy.data.cameras):
        for d in list(block):
            block.remove(d)


def shoot(width, dark=False):
    """Straight at the back wall; furniture in front keeps its perspective."""
    sc = bpy.context.scene
    cam = bpy.data.cameras.new("Cam")
    ob = bpy.data.objects.new("Cam", cam)
    sc.collection.objects.link(ob)
    back = 6.2
    ob.location, ob.rotation_euler = (0, D - back, H / 2), (math.pi / 2, 0, 0)
    cam.angle = 2 * math.atan(width / 2 / back)
    sc.camera = ob
    sc.render.resolution_x, sc.render.resolution_y = (2 * C if width > H * 1.5 else C), C
    if dark:
        for o in bpy.data.objects:
            if o.type == "LIGHT":
                o.data.energy = 0
        for m in bpy.data.materials:
            if m.node_tree:
                m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0
        panel(0.5, -0.9, 1.9, 2.0, 1.4, 60, (0.42, 0.55, 1.0), (-0.1, 1, -0.25))
    path = os.path.join(bpy.app.tempdir, "cell.png")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path)
    w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    bpy.data.images.remove(im)
    return px.reshape(h, w, 4)[..., :3]


def level(a, target):
    """Bring a cell to a known average brightness, highlights rolled off."""
    lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    for _ in range(6):
        k = target / max(1e-4, (lin * (0.3, 0.59, 0.11)).sum(axis=2).mean())
        lin = lin * k
        p = lin.max(axis=2, keepdims=True)
        lin = np.where(p > 0.6, lin * (0.6 + 0.4 * (1 - np.exp(-(p - 0.6) / 0.4))) / np.maximum(p, 1e-4), lin)
    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(np.maximum(lin, 1e-6), 1 / 2.4) - 0.055)


def main():
    clear()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    try:
        p = bpy.context.preferences.addons["cycles"].preferences
        p.compute_device_type = "METAL"
        p.get_devices()
        for d in p.devices:
            d.use = d.type == "METAL"
        sc.cycles.device = "GPU"
    except Exception as e:  # noqa: BLE001 - any failure just means CPU
        print("[rooms] GPU unavailable:", e)
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 5
    sc.view_settings.view_transform = "Standard"
    sc.render.image_settings.file_format = "PNG"
    w = bpy.data.worlds.new("Void")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground")
    bg.inputs[1].default_value = 0.0

    sheet = os.path.join(HERE, "rooms.webp")
    out = np.zeros((C * 8, C * 8, 3), dtype=np.float32)
    if ONLY:
        old = bpy.data.images.load(sheet)
        w, h = old.size
        px = np.empty(w * h * 4, dtype=np.float32)
        old.pixels.foreach_get(px)
        out[:h] = px.reshape(h, w, 4)[..., :3]
        bpy.data.images.remove(old)
    warm = [(1.0, 0.72, 0.46), (1.0, 0.80, 0.58), (1.0, 0.66, 0.38), (1.0, 0.88, 0.74)]
    tint = [(0.62, 0.72, 1.0), (1.0, 0.56, 0.40), (0.72, 0.64, 1.0), (1.0, 0.68, 0.36), (0.55, 0.74, 1.0), (1.0, 0.62, 0.36), (1.0, 0.62, 0.72), (0.92, 0.96, 0.82)]
    jobs = []
    for i in range(16):
        jobs.append((i // 8, i % 8, H, lambda r, i=i: home(r, i % 8, warm[(i + i // 8) % 4]), 0.15, False))
        jobs.append((4 + i // 8, i % 8, H, lambda r, i=i: home(r, (i + 3) % 8, warm[i % 4]), 0.0048 + 0.003 * (i % 3), True))
    for i in range(8):
        jobs.append((2, i, H, lambda r, i=i: office(r, i), 0.19, False))
        jobs.append((3, i, H, lambda r, i=i: home(r, (i * 3 + 1) % 8, tint[i]), 0.15, False))
    for i in range(4):
        jobs.append((6, i * 2, H * 2, lambda r, i=i: shop(r, i), 0.15, False))
    jobs.append((7, 1, H, lobby, 0.14, False))
    for row, col, width, make, target, dark in jobs:
        if ONLY and (row, col) not in ONLY:
            continue
        clear()
        MATS.clear()
        for m in list(bpy.data.materials):
            bpy.data.materials.remove(m)
        make(random.Random(row * 31 + col * 7 + 5))
        a = level(shoot(width, dark), target)
        out[row * C:(row + 1) * C, col * C:col * C + a.shape[1]] = a
        print("[rooms]", row, col, flush=True)

    im = bpy.data.images.new("rooms", C * 8, C * 8)
    px = np.ones((C * 8, C * 8, 4), dtype=np.float32)
    px[..., :3] = np.clip(out, 0, 1)
    im.pixels.foreach_set(px.ravel())
    sc.render.image_settings.file_format = "WEBP"
    im.file_format = "WEBP"
    im.filepath_raw = sheet
    im.save(quality=94)
    print("[rooms] saved", im.filepath_raw)


main()
