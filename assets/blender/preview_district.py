"""Render look-check stills of the baked district, close to the runtime look.

    blender -b assets/blender/NightWatch_District.blend \
        --python assets/blender/preview_district.py -- <outdir> [view ...]
"""

import math
import os
import sys

import bpy
from mathutils import Vector

A = sys.argv[sys.argv.index("--") + 1:]
OUT, WANT = A[0], A[1:]
TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "project", "public", "textures")

VIEWS = {  # name: (camera, target, lens)
    "rooftop": ((-31, -19, 67.5), (6, 40, 52), 24),
    "avenue": ((-3, -52, 16), (4, 40, 18), 24),
    "street": ((-7, -16, 1.9), (10, 40, 12), 22),
    "tower": ((-10, 8, 3), (30, 29, 34), 18),
    "crossing": ((3, 34, 2.2), (-8, 90, 14), 20),
    "poster": ((-6, 61, 2.4), (-17, 74, 2.4), 24),
    "alley": ((-108, -87, 2.0), (-80, -87, 4.5), 20),
    "square": ((-90, 62, 5), (-94, 100, 4), 20),
    "depot": ((68, -58, 7), (100, -92, 5), 22),
    "rail": ((-127, -14, 3), (-117, 60, 9), 20),
    "wall": ((-4, 150, 5), (6, 200, 9), 20),
    "outside": ((14, 199, 3), (44, 206, 5), 20),
    "arcade": ((120, -87, 5), (142, -87, 6), 24),
    "phone": ((68, 166, 4), (84, 154, 4), 26),
    "news": ((-135, 170, 4), (-135, 156, 3), 24),
    "aerial": ((-260, -270, 210), (0, 0, 0), 24),
    "plan": ((0, -1, 470), (0, 0, 0), 32),
    "roofs": ((40, -20, 60), (95, 60, 20), 24),
    # the named buildings of Midtown, from the pavement and from above
    "sentinel": ((-2, -118, 7), (36, -94, 30), 17), "sentinel-door": ((14.5, -99, 1.9), (32, -92.5, 3.2), 22), "sentinel-top": ((5, -125, 100), (39, -94, 80), 32),
    "exchange": ((70, 55, 6), (92, 76, 22), 17), "exchange-door": ((86, 62, 1.9), (92, 74, 3), 22), "exchange-top": ((60, 40, 70), (94, 82, 45), 30),
    "act": ((62, 2, 6), (88, -34, 28), 17), "act-door": ((82, -12, 1.9), (88, -30, 3.2), 22), "act-top": ((125, 0, 62), (90, -36, 38), 30),
    "home": ((-60, 5, 3), (-78, 30, 9), 18), "home-door": ((-69, 26, 1.9), (-78, 38, 3), 20), "home-top": ((-60, 5, 42), (-88, 30, 22), 26),
    "institute": ((-104, 2, 6), (-88, -34, 14), 18), "institute-door": ((-92, -12, 1.9), (-86, -30, 3.4), 22), "institute-top": ((-70, 5, 55), (-92, -34, 28), 28),
    "legacy": ((-9, 10, 3), (30, 29, 52), 14), "legacy-door": ((8, 22, 1.9), (22, 30, 3.6), 20), "legacy-top": ((-40, -30, 120), (34, 29, 108), 30), "legacy-clock": ((-12, 29, 90), (30, 29, 95), 30),
    "cloud": ((118, 6, 4), (140, 30, 12), 18), "cloud-door": ((124, 22, 1.9), (136, 30, 3), 22), "cloud-top": ((115, -5, 55), (149, 29, 26), 28),
    "plaza": ((-6, 8, 5), (-34, 28, 2), 18), "plaza-top": ((-10, -5, 34), (-34, 30, 0), 22),
    "skyline": ((-60, -190, 120), (20, 20, 55), 26), "midtown": ((0, -150, 24), (6, 30, 40), 22),
    "scaffold": ((4, -52, 3), (16, -30, 9), 18),
    # inside
    "in-watch": ((21, 38, 2.0), (40, 25, 2.6), 15), "in-sentinel": ((28.2, -87, 2.2), (45, -98, 2.4), 15), "in-exchange": ((81, 71.5, 2.2), (99, 88, 1.8), 15),
    "in-act": ((93.5, -26, 2.2), (80, -43, 2.4), 15), "in-cafe": ((-76, 20.6, 1.9), (-87, 13.5, 1.5), 15), "in-wash": ((-76, 24, 1.9), (-87, 28.6, 1.5), 15),
    "in-home": ((-76.2, 44.5, 2.0), (-86, 33, 1.3), 15), "in-institute": ((-78, -30.5, 2.2), (-93, -44, 2.0), 15), "in-cloud": ((134.5, 37, 2.2), (150, 22, 2.0), 15),
    "in-station": ((-31.5, 18.6, -3.4), (-46, 26, -4.0), 15), "in-platform": ((-50, 24.5, -3.4), (-20, 28.5, -4.4), 15), "in-stairs": ((-19.5, 19, 1.9), (-29, 19.2, -3.0), 18),
}

sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = 12
sc.cycles.max_bounces = 8
sc.cycles.transparent_max_bounces = 16
sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y = 960, 540
sc.view_settings.view_transform = "Standard"
sc.render.image_settings.file_format = "PNG"
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.012, 0.022, 0.065, 1)
sc.world.node_tree.nodes["Background"].inputs[1].default_value = 1
for c in bpy.data.collections:
    if c.name == "COL_BakeLights":
        c.hide_render = True
    if c.name == "COL_Backdrop":
        c.hide_render = False
bpy.data.objects["SM_Far"].hide_render = True


def emit(mat, build):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs[0], out.inputs[0])
    build(nt, em)


def sq(nt, layer):
    a = nt.nodes.new("ShaderNodeVertexColor")
    a.layer_name = layer
    m = nt.nodes.new("ShaderNodeVectorMath")
    m.operation = "MULTIPLY"
    nt.links.new(a.outputs[0], m.inputs[0])
    nt.links.new(a.outputs[0], m.inputs[1])
    return m


def mul(nt, a, b):
    m = nt.nodes.new("ShaderNodeVectorMath")
    m.operation = "MULTIPLY"
    nt.links.new(a, m.inputs[0])
    nt.links.new(b, m.inputs[1])
    return m.outputs[0]


def city(nt, em):
    nt.links.new(sq(nt, "Bake").outputs[0], em.inputs[0])


def glow(nt, em):
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images["T_WindowAtlas"]
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    g = nt.nodes.new("ShaderNodeUVMap")
    g.uv_map = "Glow"
    s = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(uv.outputs[0], t.inputs[0])
    nt.links.new(g.outputs[0], s.inputs[0])
    nt.links.new(mul(nt, sq(nt, "Albedo").outputs[0], t.outputs[0]), em.inputs[0])
    nt.links.new(s.outputs[0], em.inputs[1])


def ground(nt, em):
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.abspath(os.path.join(TEX, "ground-light.webp")))
    t.image.colorspace_settings.name = "Non-Color"
    v = mul(nt, t.outputs[0], t.outputs[0])
    nt.links.new(mul(nt, v, sq(nt, "Albedo").outputs[0]), em.inputs[0])
    em.inputs[1].default_value = 4.0


emit(bpy.data.materials["MAT_City"], city)
emit(bpy.data.materials["MAT_Glow"], glow)
emit(bpy.data.materials["MAT_Ground"], ground)
def glass(nt, em):
    """Panes glow a little and let the room behind them through."""
    g = nt.nodes.new("ShaderNodeUVMap")
    g.uv_map = "Glow"
    mix, clear = nt.nodes.new("ShaderNodeAddShader"), nt.nodes.new("ShaderNodeBsdfTransparent")
    clear.inputs[0].default_value = (0.8, 0.85, 0.9, 1)
    nt.links.new(sq(nt, "Albedo").outputs[0], em.inputs[0])
    em.inputs[1].default_value = 0.03
    nt.links.new(em.outputs[0], mix.inputs[0])
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(mix.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])


emit(bpy.data.materials["MAT_Glass"], glass)
emit(bpy.data.materials["MAT_Backdrop"], lambda nt, em: nt.links.new(sq(nt, "Albedo").outputs[0], em.inputs[0]))

cam = bpy.data.objects.new("PreviewCam", bpy.data.cameras.new("PreviewCam"))
sc.collection.objects.link(cam)
cam.data.clip_end = 1500
sc.camera = cam
os.makedirs(OUT, exist_ok=True)
for n, (p, t, lens) in VIEWS.items():
    if WANT and n not in WANT:
        continue
    cam.location = p
    cam.rotation_euler = (Vector(t) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    sc.render.filepath = os.path.join(OUT, n + ".png")
    bpy.ops.render.render(write_still=True)
print("PREVIEWS", math.floor(len(WANT) or len(VIEWS)))
