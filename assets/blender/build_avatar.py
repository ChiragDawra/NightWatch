"""
TASK-004 — NightWatch avatar: stand-in model, rig and Phase 1 clips.

Builds CH_NightWatchAvatar procedurally so the import pipeline (TASK-005)
and choreography tasks have a real rigged character to drive. It is an
original, IP-safe stand-in per 01_Knowledge/Art_Direction.md, not the
final hero model: Quaternius/Mixamo assets could not be fetched from this
build environment, so the Day-3 fallback was replaced by this procedural
body (see 04_World/Known_Issues.md ISS-006). Swap the mesh later and keep
the bone names, and every clip and runtime binding keeps working.

Design (Art_Direction.md §Character):
  - Head: faceted, elongated helmet with a single narrow horizontal cyan
    visor slit and two swept back fins. No large white eye lenses.
  - Body: dark charcoal suit with cyan circuit/panel strips (chest chevron,
    spine line, forearm and shin bands). No web pattern anywhere.
  - Palette: NightWatch charcoal + navy + cyan. No red.

Rig: one armature, 16 deform bones, one skinned mesh with rigid per-part
weights (one draw call). Clips (02_Standards/Naming_Conventions.md):
  ANIM_NightWatchAvatar_IdleSit   loop  — sitting on the ledge
  ANIM_NightWatchAvatar_StandUp   once  — sit to stand
  ANIM_NightWatchAvatar_Backflip  once  — crouch, jump, back somersault
  ANIM_NightWatchAvatar_Dive      loop  — head-first fall, arms forward
  ANIM_NightWatchAvatar_Swing     loop  — one-arm line hold, legs pendulum
  ANIM_NightWatchAvatar_Land      once  — impact crouch to stand

Run headless (Blender 4.2+/5.x, or the `bpy` module):
  blender --background --python assets/blender/build_avatar.py
  python assets/blender/build_avatar.py            # with pip `bpy`
Optional: --render <dir> writes a contact sheet frame per clip.

Writes assets/blender/NightWatch_Avatar.blend and
       project/public/models/nightwatch-avatar.glb
Then run: node project/scripts/make_unlit.mjs project/public/models/nightwatch-avatar.glb
"""

import math
import os
import sys

import bpy  # must precede bmesh when run through the pip `bpy` module
import bmesh  # noqa: E402
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
BLEND_OUT = os.path.join(HERE, "NightWatch_Avatar.blend")
GLB_OUT = os.path.join(REPO, "project", "public", "models", "nightwatch-avatar.glb")
FPS = 30

CHARCOAL = (0.055, 0.065, 0.085)
NAVY = (0.08, 0.13, 0.26)
CYAN = (0.10, 0.85, 1.00)
VISOR = (0.55, 0.98, 1.00)

def log(msg):
    print(f"[TASK-004] {msg}")
    sys.stdout.flush()


# ----------------------------------------------------------------- skeleton
# name: (head, tail, parent). Z-up, character faces -Y (glTF +Z after export).
BONES = {
    "Hips":       ((0, 0, 0.98), (0, 0, 1.12), None),
    "Spine":      ((0, 0, 1.12), (0, 0, 1.30), "Hips"),
    "Chest":      ((0, 0, 1.30), (0, 0, 1.50), "Spine"),
    "Neck":       ((0, 0, 1.50), (0, 0, 1.60), "Chest"),
    "Head":       ((0, 0, 1.60), (0, 0, 1.86), "Neck"),
}
for side, s in (("L", 1), ("R", -1)):
    BONES.update({
        f"UpperArm.{side}": ((0.20 * s, 0, 1.46), (0.25 * s, 0, 1.18), "Chest"),
        f"Forearm.{side}":  ((0.25 * s, 0, 1.18), (0.28 * s, 0, 0.93), f"UpperArm.{side}"),
        f"Hand.{side}":     ((0.28 * s, 0, 0.93), (0.29 * s, 0, 0.80), f"Forearm.{side}"),
        f"Thigh.{side}":    ((0.10 * s, 0, 0.96), (0.11 * s, 0, 0.52), "Hips"),
        f"Shin.{side}":     ((0.11 * s, 0, 0.52), (0.12 * s, 0, 0.09), f"Thigh.{side}"),
        f"Foot.{side}":     ((0.12 * s, 0, 0.09), (0.12 * s, -0.16, 0.03), f"Shin.{side}"),
    })


def build_armature():
    arm_data = bpy.data.armatures.new("CH_NightWatchAvatar_Rig")
    arm = bpy.data.objects.new("CH_NightWatchAvatar", arm_data)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    root = arm_data.edit_bones.new("Root")
    root.head, root.tail = (0, 0, 0), (0, 0.25, 0)
    for name, (head, tail, parent) in BONES.items():
        b = arm_data.edit_bones.new(name)
        b.head, b.tail = head, tail
        b.roll = 0.0
        b.parent = arm_data.edit_bones[parent] if parent else root
        b.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


# --------------------------------------------------------------------- mesh
class Builder:
    """Accumulates parts into one bmesh; each part is rigidly bound to a bone."""

    def __init__(self):
        self.bm = bmesh.new()
        self.color = self.bm.loops.layers.color.new("Col")
        self.deform = self.bm.verts.layers.deform.verify()
        self.groups = list(BONES.keys())

    def _finish(self, geom_verts, bone, color, matrix):
        bmesh.ops.transform(self.bm, matrix=matrix, verts=geom_verts)
        gi = self.groups.index(bone)
        vset = set(geom_verts)
        for v in geom_verts:
            v[self.deform][gi] = 1.0
        for f in {f for v in geom_verts for f in v.link_faces}:
            if not all(v in vset for v in f.verts):
                continue
            # Baked flat "comic" shading: key light from above-front-left,
            # cool rim from behind (ADR-001 + Materials_Standards: unlit export).
            f.normal_update()
            n = f.normal
            key = max(0.0, n.dot(Vector((-0.35, -0.55, 0.75)).normalized()))
            rim = max(0.0, n.dot(Vector((0.4, 0.8, 0.2)).normalized())) ** 2
            shade = 0.42 + 0.58 * key
            c = [min(1.0, color[i] * shade + 0.10 * rim * (0.3, 0.6, 1.0)[i]) for i in range(3)]
            for loop in f.loops:
                loop[self.color] = (*c, 1.0)

    def capsule(self, bone, a, b, radius, color, segments=24, rings=13, squash=(1.0, 1.0)):
        a, b = Vector(a), Vector(b)
        length = (b - a).length
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=segments, v_segments=rings, radius=1.0)
        verts = res["verts"]
        half = length / 2
        for v in verts:
            # Stretch the sphere's two hemispheres apart into a capsule along Z.
            # Odd ring count keeps every ring off the equator, so each vertex
            # belongs clearly to the top or bottom cap.
            z = v.co.z
            v.co.x *= radius * squash[0]
            v.co.y *= radius * squash[1]
            if half > radius:
                v.co.z = (half - radius) * (1 if z >= 0 else -1) + z * radius
            else:
                v.co.z = z * radius
        direction = (b - a).normalized() if length > 1e-6 else Vector((0, 0, 1))
        rot = Vector((0, 0, 1)).rotation_difference(direction).to_matrix().to_4x4()
        mid = (a + b) / 2
        self._finish(verts, bone, color, Matrix.Translation(mid) @ rot)

    def box(self, bone, center, size, color, rot_euler=(0, 0, 0)):
        res = bmesh.ops.create_cube(self.bm, size=1.0)
        verts = res["verts"]
        for v in verts:
            v.co.x *= size[0]
            v.co.y *= size[1]
            v.co.z *= size[2]
        from mathutils import Euler
        m = Matrix.Translation(Vector(center)) @ Euler(rot_euler).to_matrix().to_4x4()
        self._finish(verts, bone, color, m)

    def helmet(self):
        # Faceted, elongated octagonal helmet — tall and narrow, a clearly
        # different head silhouette from a round full-face mask.
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=8,
                                    radius1=0.105, radius2=0.075, depth=0.24)
        verts = res["verts"]
        for v in verts:
            if v.co.y < 0:  # push the face forward into a prow
                v.co.y *= 1.25
        self._finish(verts, "Head", NAVY, Matrix.Translation((0, 0, 1.73)))
        # Chin/jaw plate
        self.box("Head", (0, -0.035, 1.625), (0.15, 0.13, 0.05), CHARCOAL)
        # Single narrow horizontal visor slit (not two large lenses)
        self.box("Head", (0, -0.128, 1.745), (0.15, 0.018, 0.022), VISOR, rot_euler=(0, 0, 0))
        # Swept back fins
        for s in (1, -1):
            self.box("Head", (0.085 * s, 0.05, 1.82), (0.012, 0.13, 0.035), CYAN,
                     rot_euler=(math.radians(-28), 0, math.radians(8 * s)))

    def body(self):
        # Torso: tapered chest + abdomen + pelvis
        self.capsule("Chest", (0, 0, 1.30), (0, 0, 1.50), 0.165, CHARCOAL, segments=32, squash=(1.15, 0.75))
        self.capsule("Spine", (0, 0, 1.13), (0, 0, 1.31), 0.135, CHARCOAL, segments=32, squash=(1.05, 0.72))
        self.capsule("Hips", (0, 0, 0.93), (0, 0, 1.12), 0.145, NAVY, segments=32, squash=(1.1, 0.75))
        self.capsule("Neck", (0, 0, 1.50), (0, 0, 1.62), 0.055, CHARCOAL, segments=18)
        # Chest chevron + circuit lines (panel/circuit pattern, no web)
        for s in (1, -1):
            self.box("Chest", (0.075 * s, -0.122, 1.43), (0.14, 0.012, 0.022), CYAN,
                     rot_euler=(0, math.radians(-32 * s), 0))
            self.box("Chest", (0.14 * s, -0.10, 1.35), (0.012, 0.012, 0.16), CYAN)
        self.box("Spine", (0, -0.10, 1.22), (0.012, 0.012, 0.16), CYAN)
        self.box("Chest", (0, 0.115, 1.38), (0.02, 0.012, 0.22), CYAN)  # back spine line
        self.box("Hips", (0, -0.11, 1.04), (0.24, 0.02, 0.035), NAVY)    # belt
        for side, s in (("L", 1), ("R", -1)):
            self.capsule(f"UpperArm.{side}", (0.20 * s, 0, 1.47), (0.25 * s, 0, 1.18), 0.058, CHARCOAL)
            self.capsule(f"Chest", (0.19 * s, 0, 1.47), (0.19 * s, 0, 1.47 + 0.001), 0.085, NAVY)  # shoulder pad
            self.capsule(f"Forearm.{side}", (0.25 * s, 0, 1.18), (0.28 * s, 0, 0.93), 0.05, CHARCOAL)
            self.box(f"Forearm.{side}", (0.268 * s, -0.035, 1.03), (0.03, 0.02, 0.11), CYAN)  # gauntlet band
            self.capsule(f"Hand.{side}", (0.28 * s, 0, 0.93), (0.29 * s, -0.01, 0.82), 0.042, NAVY, segments=18)
            self.capsule(f"Thigh.{side}", (0.10 * s, 0, 0.96), (0.11 * s, 0, 0.52), 0.078, CHARCOAL)
            self.capsule(f"Shin.{side}", (0.11 * s, 0, 0.52), (0.12 * s, 0, 0.10), 0.062, CHARCOAL)
            self.box(f"Shin.{side}", (0.115 * s, -0.058, 0.33), (0.035, 0.012, 0.22), CYAN)  # shin stripe
            self.capsule(f"Shin.{side}", (0.11 * s, 0, 0.53), (0.11 * s, 0, 0.531), 0.07, NAVY, segments=18)  # knee pad
            self.capsule(f"Foot.{side}", (0.12 * s, 0.02, 0.05), (0.12 * s, -0.16, 0.035), 0.045, NAVY,
                         segments=18, squash=(1.0, 0.7))

    def to_object(self, arm):
        mesh = bpy.data.meshes.new("CH_NightWatchAvatar_Body")
        self.bm.normal_update()
        self.bm.to_mesh(mesh)
        self.bm.free()
        obj = bpy.data.objects.new("CH_NightWatchAvatar_Body", mesh)
        bpy.context.collection.objects.link(obj)
        for name in self.groups:
            obj.vertex_groups.new(name=name)
        obj.parent = arm
        mod = obj.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
        mat = bpy.data.materials.new("M_NightWatchAvatar")
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        attr = nt.nodes.new("ShaderNodeVertexColor")
        attr.layer_name = "Col"
        nt.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
        # Render-only emission so Cycles verification frames show the baked
        # colours without lights; glTF export marks the material unlit.
        if "Emission Color" in bsdf.inputs:
            nt.links.new(attr.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 2.5
        mesh.materials.append(mat)
        return obj


# --------------------------------------------------------------- animation
def deg(v):
    return tuple(math.radians(a) for a in v)


def make_action(arm, name, frames, keys, loop=False):
    """keys: {frame: {bone: {"r": (x,y,z) degrees, "l": (x,y,z) metres}}}"""
    action = bpy.data.actions.new(f"ANIM_NightWatchAvatar_{name}")
    action.use_fake_user = True
    arm.animation_data_create()
    arm.animation_data.action = action
    pose = arm.pose.bones
    for pb in pose:
        pb.rotation_mode = "XYZ"
    all_bones = {b for k in keys.values() for b in k}
    for frame in sorted(keys):
        for bone in all_bones:
            pb = pose[bone]
            spec = keys[frame].get(bone)
            # Carry forward the last value when a bone isn't keyed this frame,
            # so every bone has a key at every key frame (clean blending).
            if spec is None:
                prev = [f for f in sorted(keys) if f < frame and bone in keys[f]]
                spec = keys[prev[-1]][bone] if prev else {}
            pb.rotation_euler = deg(spec.get("r", (0, 0, 0)))
            pb.location = spec.get("l", (0, 0, 0))
            pb.keyframe_insert("rotation_euler", frame=frame)
            pb.keyframe_insert("location", frame=frame)
    if loop:
        first = min(keys)
        for bone in all_bones:
            pb = pose[bone]
            spec = keys[first].get(bone, {})
            pb.rotation_euler = deg(spec.get("r", (0, 0, 0)))
            pb.location = spec.get("l", (0, 0, 0))
            pb.keyframe_insert("rotation_euler", frame=frames)
            pb.keyframe_insert("location", frame=frames)
    action.frame_range = (min(keys), frames)
    # Push to an NLA track so the glTF exporter keeps every action.
    track = arm.animation_data.nla_tracks.new()
    track.name = action.name
    strip = track.strips.new(action.name, int(min(keys)), action)
    strip.mute = False
    arm.animation_data.action = None
    for pb in pose:
        pb.rotation_euler = (0, 0, 0)
        pb.location = (0, 0, 0)
    return action


# Pose vocabulary. Bones point along their length; with zero roll, local X
# is world X. -X swings a downward limb (thigh, arm) forwards; +X tips an
# upward bone (spine, head, root) forwards. A backflip is therefore a
# negative Root rotation. Checked against the render sheet.
SIT = {
    "Root": {"l": (0, 0, 0)},
    "Hips": {"l": (0, 0, -0.42)},
    "Thigh.L": {"r": (-88, 0, 0)}, "Thigh.R": {"r": (-88, 0, 0)},
    "Shin.L": {"r": (80, 0, 0)}, "Shin.R": {"r": (95, 0, 0)},
    "Spine": {"r": (-6, 0, 0)}, "Chest": {"r": (-4, 0, 0)}, "Head": {"r": (8, 0, 0)},
    "UpperArm.L": {"r": (-20, 0, 8)}, "UpperArm.R": {"r": (-20, 0, -8)},
    "Forearm.L": {"r": (-35, 0, 0)}, "Forearm.R": {"r": (-35, 0, 0)},
}
STAND = {b: {"r": (0, 0, 0), "l": (0, 0, 0)} for b in
         ["Root", "Hips", "Spine", "Chest", "Neck", "Head", "UpperArm.L", "UpperArm.R", "Forearm.L",
          "Forearm.R", "Hand.L", "Hand.R", "Thigh.L", "Thigh.R", "Shin.L", "Shin.R", "Foot.L", "Foot.R"]}
STAND["UpperArm.L"] = {"r": (0, 0, 6)}
STAND["UpperArm.R"] = {"r": (0, 0, -6)}
CROUCH = {
    "Hips": {"l": (0, 0, -0.30)},
    "Thigh.L": {"r": (-70, 0, 0)}, "Thigh.R": {"r": (-70, 0, 0)},
    "Shin.L": {"r": (105, 0, 0)}, "Shin.R": {"r": (105, 0, 0)},
    "Foot.L": {"r": (-30, 0, 0)}, "Foot.R": {"r": (-30, 0, 0)},
    "Spine": {"r": (25, 0, 0)}, "Chest": {"r": (10, 0, 0)},
    "UpperArm.L": {"r": (40, 0, 10)}, "UpperArm.R": {"r": (40, 0, -10)},
}
TUCK = {
    "Thigh.L": {"r": (-120, 0, 0)}, "Thigh.R": {"r": (-120, 0, 0)},
    "Shin.L": {"r": (130, 0, 0)}, "Shin.R": {"r": (130, 0, 0)},
    "Spine": {"r": (30, 0, 0)}, "Chest": {"r": (20, 0, 0)}, "Head": {"r": (20, 0, 0)},
    "UpperArm.L": {"r": (-60, 0, 20)}, "UpperArm.R": {"r": (-60, 0, -20)},
    "Forearm.L": {"r": (-60, 0, 0)}, "Forearm.R": {"r": (-60, 0, 0)},
}
DIVE = {
    "Root": {"r": (100, 0, 0), "l": (0, 0, 0)},  # face down, head first
    "Hips": {"l": (0, 0, 0)},
    "UpperArm.L": {"r": (-165, 0, 12)}, "UpperArm.R": {"r": (-165, 0, -12)},
    "Forearm.L": {"r": (0, 0, 0)}, "Forearm.R": {"r": (0, 0, 0)},
    "Thigh.L": {"r": (8, 0, 4)}, "Thigh.R": {"r": (14, 0, -4)},
    "Shin.L": {"r": (10, 0, 0)}, "Shin.R": {"r": (25, 0, 0)},
    "Spine": {"r": (6, 0, 0)}, "Chest": {"r": (6, 0, 0)}, "Head": {"r": (-25, 0, 0)},
}


def merge(*poses):
    out = {}
    for p in poses:
        for b, v in p.items():
            out[b] = dict(out.get(b, {}), **v)
    return out


def build_clips(arm):
    clips = {}
    clips["IdleSit"] = make_action(arm, "IdleSit", 60, {
        1: merge(STAND, SIT),
        30: merge(STAND, SIT, {"Chest": {"r": (-1, 0, 0)}, "Head": {"r": (4, 0, -6)},
                               "Shin.R": {"r": (75, 0, 0)}, "Shin.L": {"r": (92, 0, 0)}}),
    }, loop=True)
    clips["StandUp"] = make_action(arm, "StandUp", 30, {
        1: merge(STAND, SIT),
        12: merge(STAND, CROUCH, {"Hips": {"l": (0, -0.05, -0.32)}}),
        30: merge(STAND),
    })
    clips["Backflip"] = make_action(arm, "Backflip", 36, {
        1: merge(STAND),
        7: merge(STAND, CROUCH),
        12: merge(STAND, {"Root": {"l": (0, 0, 0.35), "r": (-25, 0, 0)},
                          "UpperArm.L": {"r": (-170, 0, 10)}, "UpperArm.R": {"r": (-170, 0, -10)}}),
        18: merge(STAND, TUCK, {"Root": {"l": (0, 0.25, 1.05), "r": (-150, 0, 0)}}),
        24: merge(STAND, TUCK, {"Root": {"l": (0, 0.45, 1.0), "r": (-270, 0, 0)}}),
        30: merge(STAND, {"Root": {"l": (0, 0.6, 0.55), "r": (-330, 0, 0)},
                          "UpperArm.L": {"r": (-150, 0, 15)}, "UpperArm.R": {"r": (-150, 0, -15)}}),
        36: merge(STAND, DIVE, {"Root": {"l": (0, 0.7, 0.1), "r": (-260, 0, 0)}}),
    })
    clips["Dive"] = make_action(arm, "Dive", 30, {
        1: merge(STAND, DIVE),
        15: merge(STAND, DIVE, {"Thigh.L": {"r": (16, 0, 4)}, "Thigh.R": {"r": (6, 0, -4)},
                                "Shin.L": {"r": (28, 0, 0)}, "Shin.R": {"r": (8, 0, 0)},
                                "UpperArm.L": {"r": (-160, 0, 16)}, "UpperArm.R": {"r": (-168, 0, -9)}}),
    }, loop=True)
    swing_base = {
        "UpperArm.R": {"r": (-175, 0, -5)}, "Forearm.R": {"r": (-10, 0, 0)},
        "UpperArm.L": {"r": (20, 0, 35)}, "Forearm.L": {"r": (-50, 0, 0)},
        "Head": {"r": (-10, 0, 0)},
    }
    clips["Swing"] = make_action(arm, "Swing", 48, {
        1: merge(STAND, swing_base, {"Root": {"r": (-25, 0, 0)}, "Thigh.L": {"r": (-50, 0, 0)},
                                     "Thigh.R": {"r": (-20, 0, 0)}, "Shin.L": {"r": (70, 0, 0)},
                                     "Shin.R": {"r": (30, 0, 0)}, "Spine": {"r": (-10, 0, 0)}}),
        24: merge(STAND, swing_base, {"Root": {"r": (25, 0, 0)}, "Thigh.L": {"r": (15, 0, 0)},
                                      "Thigh.R": {"r": (30, 0, 0)}, "Shin.L": {"r": (40, 0, 0)},
                                      "Shin.R": {"r": (60, 0, 0)}, "Spine": {"r": (12, 0, 0)}}),
    }, loop=True)
    clips["Land"] = make_action(arm, "Land", 24, {
        1: merge(STAND, {"Root": {"l": (0, 0, 0.25)}, "Thigh.L": {"r": (-30, 0, 0)},
                         "Thigh.R": {"r": (-10, 0, 0)}, "Shin.L": {"r": (40, 0, 0)},
                         "Shin.R": {"r": (20, 0, 0)}, "UpperArm.L": {"r": (-30, 0, 40)},
                         "UpperArm.R": {"r": (-30, 0, -40)}}),
        5: merge(STAND, CROUCH, {"Hips": {"l": (0, 0, -0.45)}, "Thigh.L": {"r": (-95, 0, 0)},
                                 "Thigh.R": {"r": (-60, 0, 0)}, "Shin.L": {"r": (120, 0, 0)},
                                 "Shin.R": {"r": (130, 0, 0)}, "UpperArm.R": {"r": (-40, 0, -25)},
                                 "Forearm.R": {"r": (-20, 0, 0)}, "Spine": {"r": (35, 0, 0)}}),
        12: merge(STAND, CROUCH),
        24: merge(STAND),
    })
    return clips


# ------------------------------------------------------------------ verify
def triangle_count(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def render_sheet(arm, clips, out_dir):
    """Cycles CPU renders (no GPU needed) of each clip at its key moment."""
    os.makedirs(out_dir, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 8
    scene.render.resolution_x = 360
    scene.render.resolution_y = 480
    scene.world = scene.world or bpy.data.worlds.new("World")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.02, 0.025, 0.04, 1)
    cam_data = bpy.data.cameras.new("VerifyCam")
    cam = bpy.data.objects.new("VerifyCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    moments = {"IdleSit": 1, "StandUp": 12, "Backflip": 21, "Dive": 1, "Swing": 12, "Land": 5}
    views = {"front": ((0, -6.5, 1.0), (math.radians(90), 0, 0)),
             "side": ((6.5, 0.3, 1.0), (math.radians(90), 0, math.radians(90)))}
    written = []
    for name, action in clips.items():
        arm.animation_data.action = action
        for t in arm.animation_data.nla_tracks:
            t.mute = True
        scene.frame_set(moments[name])
        for view, (loc, rot) in views.items():
            cam.location = loc
            cam.rotation_euler = rot
            cam_data.lens = 70
            path = os.path.join(out_dir, f"TASK-004-{name}-{view}.png")
            scene.render.filepath = path
            bpy.ops.render.render(write_still=True)
            written.append(path)
    arm.animation_data.action = None
    for t in arm.animation_data.nla_tracks:
        t.mute = False
    bpy.data.objects.remove(cam, do_unlink=True)
    return written


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    coll = bpy.data.collections.new("COL_Character")
    scene.collection.children.link(coll)
    layer_coll = bpy.context.view_layer.layer_collection.children["COL_Character"]
    bpy.context.view_layer.active_layer_collection = layer_coll

    arm = build_armature()
    builder = Builder()
    builder.helmet()
    builder.body()
    body = builder.to_object(arm)
    tris = triangle_count(body)
    log(f"body triangles: {tris}")
    clips = build_clips(arm)
    log(f"clips: {', '.join(a.name for a in clips.values())}")

    if "--render" in sys.argv:
        out = sys.argv[sys.argv.index("--render") + 1]
        for p in render_sheet(arm, clips, out):
            log(f"rendered {p}")

    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    os.makedirs(os.path.dirname(GLB_OUT), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    body.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=GLB_OUT,
        export_format="GLB",
        use_selection=True,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_vertex_color="MATERIAL",
        export_attributes=True,
        export_skins=True,
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_force_sampling=True,
        export_frame_range=False,
        export_cameras=False,
        export_lights=False,
        export_yup=True,
    )
    log(f"exported {GLB_OUT} ({os.path.getsize(GLB_OUT) / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
