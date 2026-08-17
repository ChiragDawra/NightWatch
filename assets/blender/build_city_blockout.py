"""
TASK-002 — City Blockout (Blender)

Builds the modular kit and assembles both Phase 1 scenes (rooftop, main
street) per:
  05_Specifications/01_Environment_Rooftop.md
  05_Specifications/02_Environment_MainStreet.md
  02_Standards/Geometry_Standards.md
  02_Standards/Collections_Standards.md
  02_Standards/Naming_Conventions.md

Deterministic: fixed seed, same output every run.

Run headless:
  blender --background --python assets/blender/build_city_blockout.py
Or paste into Blender's Scripting tab and Run.
"""

import bpy
import bmesh
import random
import math
import os
from mathutils import Vector

SEED = 20260817
random.seed(SEED)

# ---------------------------------------------------------------- constants
FLOOR_H = 3.5           # metres, one window-strip band
HERO_FOOTPRINT = 18.0
MID_FOOTPRINT = 14.0
STREET_WIDTH = 34.0     # wide Manhattan-main-street sightline (spec 02)

BLEND_OUT = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "NightWatch.blend"
)


# ------------------------------------------------------------------ helpers
def reset_scene():
    """Wipe the default scene and all orphan data."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for coll in (bpy.data.meshes, bpy.data.materials,
                 bpy.data.objects, bpy.data.collections):
        for item in list(coll):
            coll.remove(item)


def make_collection(name, parent=None):
    coll = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(coll)
    return coll


def mesh_from_bmesh(bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def new_object(name, mesh, collection, location=(0, 0, 0)):
    """Create an object. Passing an existing mesh makes it a linked
    duplicate — shared mesh data is what the runtime instances."""
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    collection.objects.link(obj)
    return obj


def get_material(name, base_color):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Roughness"].default_value = 0.65
    return mat


def assign_material(obj, *mats):
    """Set the object's material slots in order. Slot 0 is the facade, slot
    1 (where present) is the window glow that `kit_window_strip` tagged."""
    me = obj.data
    me.materials.clear()
    for m in mats:
        me.materials.append(m)


def evaluated_tris(obj):
    """Triangle count *after* modifiers (Array etc.) are evaluated."""
    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(deps)
    try:
        me = eval_obj.to_mesh()
    except RuntimeError:
        return 0
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    eval_obj.to_mesh_clear()
    return n


# --------------------------------------------------------------- kit pieces
def kit_window_strip(name, w, d, h, columns, inset_thickness, inset_depth):
    """One floor band with inset window bays on the four vertical faces.

    Only the *horizontal* edges are subdivided, which cuts each facade into
    vertical bays one storey tall. Subdividing every edge instead (a plain
    grid) stacks several squat slits inside a single 3.5m floor, and the
    facade reads as venetian blinds rather than windows.

    Geometry_Standards: near-camera buildings get simple inset geometry
    plus a baked emissive texture (baking happens in TASK-003).
    """
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((w, d, h)), verts=bm.verts)

    horizontal = [
        e for e in bm.edges
        if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-5
    ]
    bmesh.ops.subdivide_edges(
        bm, edges=horizontal, cuts=max(columns - 1, 0), use_grid_fill=True
    )
    bm.faces.ensure_lookup_table()

    # Only the vertical faces become windows; roof/floor stay flat.
    # The uniform inset thickness leaves a mullion left/right and a
    # spandrel top/bottom, so each bay reads as a discrete window.
    side_faces = [f for f in bm.faces if abs(f.normal.z) < 0.5]
    bmesh.ops.inset_individual(
        bm, faces=side_faces,
        thickness=inset_thickness, depth=inset_depth,
    )
    # inset_individual returns the new rim faces; the faces still held in
    # `side_faces` are the recessed panes. Tag them for material slot 1
    # (MAT_WindowGlow) so TASK-003 can light them without re-deriving which
    # faces are windows.
    for f in side_faces:
        f.material_index = 1
    return mesh_from_bmesh(bm, name)


def kit_cornice(name, w, d, h):
    """Ledge cap with a chamfered top edge — reads as a roof lip."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((w, d, h)), verts=bm.verts)
    bm.edges.ensure_lookup_table()
    top_edges = [
        e for e in bm.edges
        if all(v.co.z > h * 0.4 for v in e.verts)
    ]
    bmesh.ops.bevel(
        bm, geom=top_edges, offset=0.18, segments=2, affect='EDGES'
    )
    return mesh_from_bmesh(bm, name)


def kit_base_floor(name, w, d, h):
    """Ground floor: wider plinth with a recessed entrance on +Y."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((w, d, h)), verts=bm.verts)
    bm.faces.ensure_lookup_table()
    front = [f for f in bm.faces if f.normal.y > 0.5]
    bmesh.ops.inset_individual(bm, faces=front, thickness=w * 0.22,
                               depth=-0.45)
    return mesh_from_bmesh(bm, name)


def kit_rooftop_unit(name, w, d, h):
    """Mechanical / stair housing box for rooftop silhouette interest."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((w, d, h)), verts=bm.verts)
    bmesh.ops.bevel(bm, geom=bm.edges[:] + bm.verts[:],
                    offset=0.06, segments=1, affect='EDGES')
    return mesh_from_bmesh(bm, name)


def kit_skyline_block(name, w, d, h):
    """Background skyline: flat box, texture-only per Geometry_Standards
    ('Background buildings: texture only, flat plane'). Stays far under
    the sub-1k-tris-per-instance budget."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((w, d, h)), verts=bm.verts)
    return mesh_from_bmesh(bm, name)


# ----------------------------------------------------------- building maker
def build_tower(name, coll, strip_mesh, base_mesh, cornice_mesh,
                floors, location, mat, rotation_z=0.0, glow_mat=None):
    """A tower = plinth + array-stacked window strips + cornice.

    The Array modifier keeps the whole shaft as ONE object (one draw call)
    while multiplying geometry; Export_Pipeline.md step 2 applies modifiers
    at export time so Draco can compress the result.
    """
    x, y, z = location
    base_h = 4.5

    base = new_object(f"{name}_Base", base_mesh, coll,
                      (x, y, z + base_h * 0.5))
    base.rotation_euler.z = rotation_z
    assign_material(base, mat)

    shaft_z = z + base_h + FLOOR_H * 0.5
    shaft = new_object(f"{name}_Shaft", strip_mesh, coll, (x, y, shaft_z))
    shaft.rotation_euler.z = rotation_z
    arr = shaft.modifiers.new("ARR_Floors", 'ARRAY')
    arr.count = floors
    arr.use_relative_offset = False
    arr.use_constant_offset = True
    arr.constant_offset_displace = (0.0, 0.0, FLOOR_H)
    assign_material(shaft, mat, glow_mat or mat)

    top_z = z + base_h + FLOOR_H * floors
    cornice = new_object(f"{name}_Cornice", cornice_mesh, coll,
                         (x, y, top_z + 0.4))
    cornice.rotation_euler.z = rotation_z
    assign_material(cornice, mat)

    return {"objects": [base, shaft, cornice], "top_z": top_z}


# ------------------------------------------------------------------- scenes
def build_rooftop(coll_rooftop, kit, mats):
    """Spec 01: one or two hero buildings with visible detail, a ledge the
    character sits on, instanced skyline behind, camera path from the
    character's left swinging to over-the-shoulder, and a clear drop down
    the facade for the backflip."""
    report = []

    hero_a = build_tower(
        "SM_Building_Hero_A", coll_rooftop,
        kit["strip_hero"], kit["base_hero"], kit["cornice_hero"],
        floors=12, location=(0, 0, 0), mat=mats["facade"],
        glow_mat=mats["glow"],
    )
    hero_b = build_tower(
        "SM_Building_Hero_B", coll_rooftop,
        kit["strip_hero"], kit["base_hero"], kit["cornice_hero"],
        floors=9, location=(26.0, 8.0, 0), mat=mats["facade"],
        glow_mat=mats["glow"],
        rotation_z=math.radians(90),
    )
    report += hero_a["objects"] + hero_b["objects"]

    # Rooftop props: the ledge the character sits on sits on hero A's roof,
    # on the -Y edge so the camera can orbit left-to-shoulder and then
    # follow the dive straight down an unobstructed facade.
    roof_z = hero_a["top_z"] + 0.8
    ledge_mesh = kit_skyline_block("SM_RooftopProps_Ledge_MESH",
                                   HERO_FOOTPRINT, 1.2, 1.1)
    ledge = new_object("SM_RooftopProps_Ledge", ledge_mesh, coll_rooftop,
                       (0, -HERO_FOOTPRINT * 0.5 + 0.6, roof_z + 0.55))
    assign_material(ledge, mats["facade"])
    report.append(ledge)

    # Mechanical units clustered on the +Y half so they never block the
    # dive line or the orbit path.
    for i, (ux, uy) in enumerate([(-5.5, 4.5), (0.5, 6.2), (5.0, 3.4)]):
        unit = new_object(
            f"SM_RooftopProps_Unit_{i + 1:02d}",
            kit["rooftop_unit"], coll_rooftop,
            (ux, uy, roof_z + 0.9),
        )
        unit.rotation_euler.z = random.uniform(-0.25, 0.25)
        assign_material(unit, mats["facade"])
        report.append(unit)

    report += scatter_skyline(
        coll_rooftop, kit["skyline"], mats["skyline"],
        prefix="SM_Skyline_Instanced_RT",
        ring_inner=62.0, ring_outer=145.0, count=34,
    )
    return report


def build_mainstreet(coll_street, kit, mats):
    """Spec 02: wider street scale, big skyscraper sightlines, one building
    distinctly readable as clickable, low-detail street props."""
    report = []
    half = STREET_WIDTH * 0.5

    # Two flanking rows form the street canyon down the Y axis.
    row_specs = [
        (-half - MID_FOOTPRINT * 0.5, [7, 10, 8, 11]),
        (half + MID_FOOTPRINT * 0.5, [9, 7, 12, 8]),
    ]
    for side_i, (x, floor_list) in enumerate(row_specs):
        for j, floors in enumerate(floor_list):
            y = -30.0 + j * 22.0
            tower = build_tower(
                f"SM_Building_Mid_{side_i + 1}{j + 1:02d}", coll_street,
                kit["strip_mid"], kit["base_mid"], kit["cornice_mid"],
                floors=floors, location=(x, y, 0), mat=mats["facade"],
                glow_mat=mats["glow"],
            )
            report += tower["objects"]

    # The clickable target — spec 02 requires it be distinctly readable.
    # Blockout marks it by name + a custom property the runtime reads to
    # attach the emissive outline / proximity marker in TASK-008.
    target = build_tower(
        "SM_Building_Mid_Clickable_Target", coll_street,
        kit["strip_mid"], kit["base_mid"], kit["cornice_mid"],
        floors=6, location=(-half - MID_FOOTPRINT * 0.5, 38.0, 0),
        mat=mats["facade"], glow_mat=mats["glow"],
    )
    for o in target["objects"]:
        o["nw_clickable"] = True
        o["nw_poi_id"] = "poi_001"
    report += target["objects"]

    # Landing point marker (empty, never exported as geometry) so TASK-008
    # has an authored anchor rather than a guessed coordinate.
    landing = bpy.data.objects.new("EMPTY_LandingPoint", None)
    landing.empty_display_type = 'PLAIN_AXES'
    landing.empty_display_size = 2.0
    landing.location = (0.0, 30.0, 0.0)
    coll_street.objects.link(landing)

    # Minimal street furniture — low detail on purpose (spec 02: the eye is
    # on the skyline and the character, not the sidewalk).
    post_mesh = kit_skyline_block("SM_StreetProp_Post_MESH", 0.35, 0.35, 6.5)
    for k in range(8):
        sx = -half + 1.5 if k % 2 == 0 else half - 1.5
        sy = -28.0 + (k // 2) * 21.0
        post = new_object(f"SM_StreetProp_Post_{k + 1:02d}", post_mesh,
                          coll_street, (sx, sy, 3.25))
        assign_material(post, mats["facade"])
        report.append(post)

    report += scatter_skyline(
        coll_street, kit["skyline"], mats["skyline"],
        prefix="SM_Skyline_Instanced_MS",
        ring_inner=78.0, ring_outer=165.0, count=30,
    )
    return report


def scatter_skyline(coll, skyline_mesh, mat, prefix,
                    ring_inner, ring_outer, count):
    """Background density ring. Every block is a linked duplicate sharing
    one mesh datablock, so the runtime can instance the whole ring."""
    objs = []
    for i in range(count):
        ang = (i / count) * math.tau + random.uniform(-0.05, 0.05)
        rad = random.uniform(ring_inner, ring_outer)
        h = random.uniform(34.0, 108.0)
        obj = new_object(
            f"{prefix}_{i + 1:02d}", skyline_mesh, coll,
            (math.cos(ang) * rad, math.sin(ang) * rad, h * 0.5),
        )
        # Non-uniform scale on shared mesh data keeps variety at zero
        # extra triangle cost.
        obj.scale = (random.uniform(0.7, 1.5),
                     random.uniform(0.7, 1.5),
                     h / 40.0)
        obj.rotation_euler.z = random.uniform(0, math.tau)
        assign_material(obj, mat)
        objs.append(obj)
    return objs


# --------------------------------------------------------------------- main
def main():
    reset_scene()

    coll_kit = make_collection("COL_Kit")
    coll_rooftop = make_collection("COL_RoofTop")
    coll_street = make_collection("COL_MainStreet")
    make_collection("COL_Character")     # populated by TASK-004
    make_collection("COL_Reference")     # moodboard planes, never exported

    mats = {
        # One shared material per surface type (Materials_Standards).
        "facade": get_material("MAT_BuildingFacade", (0.10, 0.13, 0.20, 1)),
        "skyline": get_material("MAT_Skyline", (0.06, 0.09, 0.16, 1)),
        # Warm amber window glow against the cool night base — the contrast
        # accent named in Design_Language.md. Emission strength is set in
        # the TASK-003 bake pass.
        "glow": get_material("MAT_WindowGlow", (1.00, 0.72, 0.36, 1)),
    }

    # --- kit pieces (source only — never exported directly) ---
    kit = {
        # 14 bays across an 18m hero facade is ~1.3m per window and lands
        # the shaft around 16k tris over 12 floors — inside the 15k-30k
        # hero budget.
        "strip_hero": kit_window_strip(
            "SM_Kit_WindowStrip", HERO_FOOTPRINT, HERO_FOOTPRINT, FLOOR_H,
            columns=14, inset_thickness=0.30, inset_depth=-0.28),
        "strip_mid": kit_window_strip(
            "SM_Kit_WindowStrip_Mid", MID_FOOTPRINT, MID_FOOTPRINT, FLOOR_H,
            columns=8, inset_thickness=0.34, inset_depth=-0.22),
        "cornice_hero": kit_cornice(
            "SM_Kit_Cornice", HERO_FOOTPRINT + 1.1, HERO_FOOTPRINT + 1.1, 0.8),
        "cornice_mid": kit_cornice(
            "SM_Kit_Cornice_Mid", MID_FOOTPRINT + 0.9, MID_FOOTPRINT + 0.9, 0.7),
        "base_hero": kit_base_floor(
            "SM_Kit_BaseFloor", HERO_FOOTPRINT + 0.8, HERO_FOOTPRINT + 0.8, 4.5),
        "base_mid": kit_base_floor(
            "SM_Kit_BaseFloor_Mid", MID_FOOTPRINT + 0.6, MID_FOOTPRINT + 0.6, 4.5),
        "rooftop_unit": kit_rooftop_unit(
            "SM_Kit_RooftopUnit", 3.2, 2.4, 1.8),
        "skyline": kit_skyline_block(
            "SM_Kit_SkylineBlock", 16.0, 16.0, 40.0),
    }

    # Park one visible copy of each canonical kit piece in COL_Kit so the
    # outliner matches Collections_Standards. These are source references,
    # excluded from export scope by the collection rule.
    for label, key in [("SM_Kit_WindowStrip", "strip_hero"),
                       ("SM_Kit_Cornice", "cornice_hero"),
                       ("SM_Kit_RooftopUnit", "rooftop_unit"),
                       ("SM_Kit_BaseFloor", "base_hero"),
                       ("SM_Kit_SkylineBlock", "skyline")]:
        src = new_object(label, kit[key], coll_kit, (0, 0, -400.0))
        assign_material(src, mats["facade"])

    rooftop_objs = build_rooftop(coll_rooftop, kit, mats)
    street_objs = build_mainstreet(coll_street, kit, mats)

    bpy.context.view_layer.update()
    report(rooftop_objs, street_objs)

    if "--no-preview" not in bpy.context.window_manager.get("argv", []):
        print("\n=== PREVIEW RENDERS ===")
        render_previews()

    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print(f"\nSaved: {BLEND_OUT}")


def render_previews():
    """Blockout preview renders — evidence for the task's Verification
    section. Workbench engine on purpose: this is a geometry/silhouette
    check, and lighting is baked later in TASK-003, so a shaded-solid pass
    is the honest representation of what exists right now.
    """
    out_dir = os.path.join(os.path.dirname(BLEND_OUT), "previews")
    os.makedirs(out_dir, exist_ok=True)

    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.film_transparent = False
    shading = scene.display.shading
    shading.light = 'STUDIO'
    shading.color_type = 'SINGLE'
    shading.single_color = (0.32, 0.38, 0.52)
    shading.show_shadows = True
    scene.world = bpy.data.worlds.new("W_Preview")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (
        0.02, 0.03, 0.06, 1.0)

    cam_data = bpy.data.cameras.new("CAM_Preview")
    cam_data.lens = 32.0
    # The skyline ring reaches ~145m out and ~108m tall; Blender's default
    # 100m clip_end would cut the whole backdrop away.
    cam_data.clip_start = 0.1
    cam_data.clip_end = 800.0
    cam = bpy.data.objects.new("CAM_Preview", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # Camera positions stay inside the skyline ring's inner radius so no
    # background block ends up between the lens and the subject.
    shots = [
        # (name, location, look-at target) — the rooftop shot approximates
        # the opening establishing angle described in spec 01.
        ("rooftop_establishing", (-34.0, -40.0, 58.0), (6.0, 0.0, 40.0)),
        ("rooftop_ledge_closeup", (-14.0, -26.0, 50.0), (0.0, -8.0, 47.5)),
        ("mainstreet_canyon", (0.0, -68.0, 14.0), (0.0, 20.0, 26.0)),
        ("mainstreet_landing", (16.0, 14.0, 10.0), (-24.0, 38.0, 12.0)),
    ]

    written = []
    for name, loc, target in shots:
        cam.location = loc
        direction = Vector(target) - Vector(loc)
        cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        path = os.path.join(out_dir, f"TASK-002_{name}.png")
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        written.append(path)
        print(f"  preview: {path}")

    # Leave the .blend camera-free of preview cruft.
    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.data.cameras.remove(cam_data)
    return written


def report(rooftop_objs, street_objs):
    """Triangle audit against Geometry_Standards budgets."""
    def audit(title, objs, ceiling_note):
        print(f"\n=== {title} ===")
        print(f"{'object':<42}{'tris':>9}")
        print("-" * 51)
        total = 0
        rows = []
        for o in objs:
            if o.type != 'MESH':
                continue
            t = evaluated_tris(o)
            total += t
            rows.append((o.name, t))
        for name, t in rows:
            print(f"{name:<42}{t:>9,}")
        print("-" * 51)
        print(f"{'TOTAL':<42}{total:>9,}   {ceiling_note}")
        return total

    rt = audit("COL_RoofTop", rooftop_objs, "(scene ceiling 500,000)")
    ms = audit("COL_MainStreet", street_objs, "(scene ceiling 500,000)")

    print("\n=== BUDGET CHECK (Geometry_Standards.md) ===")
    print(f"Rooftop scene total     : {rt:>9,} / 500,000")
    print(f"Main street scene total : {ms:>9,} / 500,000")
    print(f"Rooftop draw-call est.  : {len([o for o in rooftop_objs if o.type=='MESH']):>4} objects")
    print(f"Street  draw-call est.  : {len([o for o in street_objs if o.type=='MESH']):>4} objects")

    for label, objs in (("RoofTop", rooftop_objs), ("MainStreet", street_objs)):
        for o in objs:
            if o.type != 'MESH':
                continue
            t = evaluated_tris(o)
            if "Hero" in o.name and "Shaft" in o.name and not (15000 <= t <= 30000):
                print(f"  NOTE {label}/{o.name}: {t:,} tris "
                      f"(hero shaft band, budget 15k-30k for the whole building)")
            if "Skyline" in o.name and t >= 1000:
                print(f"  OVER {label}/{o.name}: {t:,} tris (skyline budget <1k)")


if __name__ == "__main__":
    main()
