"""
TASK-003 — City Bake & Export

Bakes lighting into both Phase 1 scenes and exports web-ready compressed
GLBs, per:
  02_Standards/Export_Pipeline.md
  02_Standards/Materials_Standards.md
  02_Standards/Performance_Budgets.md
  04_World/Architecture_Decisions.md  (ADR-001, comic-book render)

Reads  assets/blender/NightWatch.blend  (built by build_city_blockout.py)
Writes assets/blender/NightWatch_Baked.blend
       project/public/models/rooftop-city-block.glb
       project/public/models/main-street.glb

AO goes to vertex colours rather than a texture atlas — Materials_Standards
permits either, and vertex colours need no UV unwrap, add no texture
payload, and survive Draco cleanly. With ADR-001's flat comic shading the
per-pixel subtlety of an AO atlas would be thrown away anyway.

Run headless:
  blender --background --python assets/blender/bake_and_export.py
"""

import bpy
import bmesh
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
BLEND_IN = os.path.join(HERE, "NightWatch.blend")
BLEND_OUT = os.path.join(HERE, "NightWatch_Baked.blend")
MODELS_DIR = os.path.join(REPO, "project", "public", "models")

# Design_Language.md palette: cool night base, warm amber window accent.
# These are the *rendered* facade values, not a tint over a lit surface —
# export is unlit, so what is written into vertex colours is what ships.
COOL_AMBIENT = (0.20, 0.27, 0.44)     # upper storeys catching sky light
GROUND_SHADOW = (0.045, 0.065, 0.115)  # street level, deep in the canyon
AMBER_GLOW = (1.0, 0.66, 0.28)

EXPORTS = [
    ("COL_RoofTop", "rooftop-city-block.glb"),
    ("COL_MainStreet", "main-street.glb"),
]


# ------------------------------------------------------------------ helpers
def log(msg):
    print(f"[TASK-003] {msg}")
    sys.stdout.flush()


# ------------------------------------------------------------------- baking
def bake_ao_to_vertex_colors(objs, samples=64):
    """Cycles AO bake into a CORNER float colour attribute.

    Baked per unique mesh datablock on a temporary modifier-free copy:
    instanced meshes must keep sharing one datablock, and an Array modifier
    would otherwise force the bake to resolve to unique geometry per tower.
    """
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.render.bake.target = 'VERTEX_COLORS'
    scene.render.bake.use_pass_direct = False
    scene.render.bake.use_pass_indirect = False
    scene.render.bake.margin = 0

    unique = {}
    for o in objs:
        if o.type == 'MESH':
            unique.setdefault(o.data.name, o.data)

    baked, failed = [], []
    for name, me in unique.items():
        if "AO" not in me.color_attributes:
            me.color_attributes.new(name="AO", type='FLOAT_COLOR',
                                    domain='CORNER')
        me.color_attributes.active_color = me.color_attributes["AO"]

        tmp = bpy.data.objects.new(f"__bake_{name}", me)
        bpy.context.scene.collection.objects.link(tmp)
        bpy.ops.object.select_all(action='DESELECT')
        tmp.select_set(True)
        bpy.context.view_layer.objects.active = tmp
        try:
            bpy.ops.object.bake(type='AO')
            baked.append(name)
        except Exception as exc:                      # noqa: BLE001
            failed.append((name, str(exc).split("\n")[0]))
        finally:
            bpy.data.objects.remove(tmp, do_unlink=True)

    return baked, failed


def tint_vertex_colors(objs):
    """Multiply the baked AO by a vertical sky-gradient tint.

    Baked AO alone is greyscale; the palette in Design_Language.md wants
    cool blue ambient falling off toward the street. Doing it here keeps
    the whole lighting model baked, with zero real-time lights — which is
    what Performance_Budgets.md caps at 0-1.
    """
    import mathutils

    world_z = []
    for o in objs:
        if o.type != 'MESH':
            continue
        for c in o.bound_box:
            world_z.append((o.matrix_world @ mathutils.Vector(c)).z)
    if not world_z:
        return 0
    z_lo, z_hi = min(world_z), max(world_z)
    z_span = max(z_hi - z_lo, 1e-6)

    # One representative object per mesh datablock: the tint is written into
    # shared mesh data, so touching every instance would just redo the work.
    seen, reps = set(), []
    for o in objs:
        if o.type == 'MESH' and o.data.name not in seen:
            seen.add(o.data.name)
            reps.append(o)

    touched = 0
    for o in reps:
        me = o.data
        if "AO" not in me.color_attributes:
            continue
        attr = me.color_attributes["AO"]
        for poly in me.polygons:
            emissive = (len(me.materials) > 1
                        and poly.material_index == 1)
            for li in poly.loop_indices:
                vi = me.loops[li].vertex_index
                z = (o.matrix_world @ me.vertices[vi].co).z
                t = min(max((z - z_lo) / z_span, 0.0), 1.0)
                ao = attr.data[li].color[0]
                if emissive:
                    # Window panes keep the amber accent at full strength;
                    # AO only slightly dims them so recessed bays still read.
                    k = 0.55 + 0.45 * ao
                    col = [AMBER_GLOW[i] * k for i in range(3)]
                else:
                    base = [GROUND_SHADOW[i] + (COOL_AMBIENT[i] -
                                                GROUND_SHADOW[i]) * t
                            for i in range(3)]
                    col = [base[i] * (0.25 + 0.75 * ao) for i in range(3)]
                attr.data[li].color = (col[0], col[1], col[2], 1.0)
        touched += 1
    return touched


# ------------------------------------------------------- skyline window map
def make_skyline_window_texture(size=512, cols=16, rows=26):
    """Procedural emissive window grid for the background skyline.

    Geometry_Standards: background buildings are 'texture only, flat plane'
    — they carry no window geometry, so without this they read as blank
    slabs. Deterministic hash instead of random so reruns are identical.
    """
    img = bpy.data.images.new("T_SkylineWindows", width=size, height=size)
    px = [0.0] * (size * size * 4)

    cw, rh = size / cols, size / rows
    for y in range(size):
        # Vertical gradient: street level sits deep in shadow, upper storeys
        # catch sky light. Same cool ramp the vertex-colour bake uses, so
        # background blocks sit in the same palette as the hero geometry
        # instead of reading as black cutouts.
        t = y / (size - 1)
        wall = [GROUND_SHADOW[i] + (COOL_AMBIENT[i] - GROUND_SHADOW[i]) * t
                for i in range(3)]
        for x in range(size):
            cx, cy = int(x / cw), int(y / rh)
            in_x = (x - cx * cw) / cw
            in_y = (y - cy * rh) / rh
            # 18% lit — Environment spec 01 wants a *subset* of windows
            # glowing, both for variety and because it is cheaper to read.
            lit = ((cx * 73856093) ^ (cy * 19349663)) % 100 < 18
            on = lit and 0.18 < in_x < 0.82 and 0.28 < in_y < 0.78
            i = (y * size + x) * 4
            if on:
                px[i:i + 4] = [AMBER_GLOW[0] * 0.85, AMBER_GLOW[1] * 0.85,
                               AMBER_GLOW[2] * 0.85, 1.0]
            else:
                px[i:i + 4] = [wall[0], wall[1], wall[2], 1.0]
    img.pixels = px
    img.pack()
    return img


def apply_skyline_material(objs, img):
    """Cube-project the skyline blocks and wire the window map to emission."""
    targets = {o.data.name: o for o in objs
               if o.type == 'MESH' and "Skyline" in o.data.name}
    if not targets:
        return 0

    mat = bpy.data.materials.get("MAT_Skyline")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = 'Closest'
    tex.location = (-420, 120)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0

    for me_name, obj in targets.items():
        me = obj.data
        bm = bmesh.new()
        bm.from_mesh(me)
        uv = bm.loops.layers.uv.verify()
        # Planar-project each face by its dominant axis, scaled so window
        # cells stay roughly square regardless of block proportions.
        for f in bm.faces:
            n = f.normal
            for loop in f.loops:
                co = loop.vert.co
                if abs(n.z) > 0.7:
                    u, v = co.x, co.y
                elif abs(n.x) > abs(n.y):
                    u, v = co.y, co.z
                else:
                    u, v = co.x, co.z
                loop[uv].uv = (u * 0.06, v * 0.06)
        bm.to_mesh(me)
        bm.free()
    return len(targets)


# ------------------------------------------------------------------- export
def collection_objects(coll_name):
    coll = bpy.data.collections.get(coll_name)
    return [o for o in coll.objects] if coll else []


def export_collection(coll_name, filename):
    os.makedirs(MODELS_DIR, exist_ok=True)
    path = os.path.join(MODELS_DIR, filename)

    bpy.ops.object.select_all(action='DESELECT')
    for o in collection_objects(coll_name):
        o.select_set(True)

    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format='GLB',
        use_selection=True,
        export_apply=True,               # bake Array modifiers to real geo
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_vertex_color='MATERIAL',
        export_attributes=True,
        export_cameras=False,
        export_lights=False,
        export_yup=True,
    )
    return path, os.path.getsize(path)


def main():
    bpy.ops.wm.open_mainfile(filepath=BLEND_IN)
    log(f"opened {BLEND_IN}")

    # No real-time lights anywhere in export scope (Performance_Budgets.md
    # caps at 0-1; baked is the default per CLAUDE.md §4).
    for o in list(bpy.data.objects):
        if o.type == 'LIGHT':
            bpy.data.objects.remove(o, do_unlink=True)

    # A dim world is the only ambient source the AO bake samples.
    world = bpy.data.worlds.new("W_Bake")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (
        0.55, 0.62, 0.85, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    bpy.context.scene.world = world

    all_objs = []
    for coll_name, _ in EXPORTS:
        all_objs += collection_objects(coll_name)

    log(f"baking AO across {len(all_objs)} objects "
        f"({len({o.data.name for o in all_objs if o.type=='MESH'})} "
        f"unique meshes)")
    baked, failed = bake_ao_to_vertex_colors(all_objs)
    log(f"AO baked: {len(baked)} meshes")
    for name, err in failed:
        log(f"  BAKE FAILED {name}: {err}")

    tinted = tint_vertex_colors(all_objs)
    log(f"palette tint written into {tinted} mesh datablocks")

    img = make_skyline_window_texture()
    n_sky = apply_skyline_material(all_objs, img)
    log(f"skyline window map applied to {n_sky} mesh datablock(s)")

    # Facade + glow read the baked vertex colour as base colour. glTF has no
    # vertex-colour emission channel, so the baked light cannot ride on
    # emissive — it rides on baseColor * COLOR_0, and the material is marked
    # unlit afterwards (see make_unlit.mjs) so it renders without any light.
    # baseColorFactor stays white; tinting it here would double-darken
    # against the vertex colours.
    for name in ("MAT_BuildingFacade", "MAT_WindowGlow"):
        mat = bpy.data.materials.get(name)
        if not mat:
            continue
        nt = mat.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        attr = nt.nodes.new("ShaderNodeVertexColor")
        attr.layer_name = "AO"
        attr.location = (-420, 0)
        nt.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 1.0
        bsdf.inputs["Metallic"].default_value = 0.0

    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    log(f"saved {BLEND_OUT}")

    print("\n=== EXPORT ===")
    results = []
    for coll_name, filename in EXPORTS:
        path, size = export_collection(coll_name, filename)
        results.append((filename, size))
        print(f"  {filename:<28} {size/1024:>9,.0f} KB   ({coll_name})")

    print("\n=== BUDGET (Performance_Budgets.md) ===")
    total = sum(s for _, s in results)
    for filename, size in results:
        flag = "OVER 3MB" if size > 3 * 1024 * 1024 else "ok"
        print(f"  {filename:<28} {size/1024/1024:>6.2f} MB   {flag}")
    print(f"  {'TOTAL':<28} {total/1024/1024:>6.2f} MB   "
          f"(Phase 1 payload flag at 15MB)")


if __name__ == "__main__":
    main()
