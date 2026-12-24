"""read a car .yft back with Sollumz (headless), write its structure as seen by Sollumz, and render views.

blender -b --factory-startup -P carrender.py -- <car.yft> <outdir> [--lod high|very_high|medium|low|very_low]
        [--paint 0.55,0.05,0.05] [--views all|quick] [--res 960x600]

Writes <outdir>/readback.json (bones, per-LOD triangles summed over parts, joints, bounds, masses) and
<outdir>/<view>.png. Views: fl (front-left 3/4), rr (rear-right 3/4), side, front, rear, top, open (doors,
bonnet and boot rotated to their joint limits, wheels steered), lod_<level> strips when --views all.
Materials are preview materials chosen from the Sollumz shader name (paint = given colour), not game textures:
the render shows shape, parts, joints and LODs, not the final in-game look.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Euler, Matrix, Vector  # noqa: E402

import carkit  # noqa: E402

A = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = os.path.abspath(A[0]), os.path.abspath(A[1])


def opt(name, default):
    return A[A.index(name) + 1] if name in A else default


LOD = opt("--lod", "high")
PAINT = tuple(float(x) for x in opt("--paint", "0.55,0.04,0.04").split(","))
VIEWS = opt("--views", "all")
RES = tuple(int(x) for x in opt("--res", "960x600").split("x"))
LEVELS = ("very_high", "high", "medium", "low", "very_low")
os.makedirs(OUT, exist_ok=True)

carkit.enable()
carkit.clear_scene()
frag = carkit.import_car(SRC)
drawable = next(o for o in frag.children if o.sollum_type == "sollumz_drawable")
composite = next((o for o in frag.children if o.sollum_type == "sollumz_bound_composite"), None)
models = [o for o in drawable.children_recursive if o.type == "MESH" and o.sollum_type == "sollumz_drawable_model"]
bounds = [o for o in (composite.children_recursive if composite else []) if o.type == "MESH"]


def lod_mesh(o, level):
    lp = getattr(o.sz_lods, level, None)
    return lp.mesh if lp is not None else None


def tris(me):
    return sum(len(p.vertices) - 2 for p in me.polygons) if me else 0


# ---------- read-back facts (Sollumz side) ----------
rb = {"file": os.path.basename(SRC), "bones": [], "lods": {}, "parts": {}, "joints": [], "bounds": [], "mass": 0.0}
for b in frag.data.bones:
    rb["bones"].append({"name": b.name, "tag": int(b.bone_properties.tag), "physics": bool(b.sollumz_use_physics),
                        "head": [round(x, 4) for x in b.head_local]})
for pb in frag.pose.bones:
    for c in pb.constraints:
        if c.type == "LIMIT_ROTATION":
            rb["joints"].append({"bone": pb.name, "min": [round(c.min_x, 4), round(c.min_y, 4), round(c.min_z, 4)],
                                 "max": [round(c.max_x, 4), round(c.max_y, 4), round(c.max_z, 4)]})
for lv in LEVELS:
    rb["lods"][lv] = sum(tris(lod_mesh(o, lv)) for o in models)
for o in models:
    rb["parts"][o.name] = {lv: tris(lod_mesh(o, lv)) for lv in LEVELS}
for o in bounds:
    m = o.child_properties.mass if hasattr(o, "child_properties") else 0.0
    rb["bounds"].append({"name": o.name, "type": o.sollum_type, "mass": round(m, 3), "tris": tris(o.data)})
    rb["mass"] += m
rb["mass"] = round(rb["mass"], 2)
json.dump(rb, open(os.path.join(OUT, "readback.json"), "w"), indent=1)
print("READBACK bones", len(rb["bones"]), "lods", rb["lods"], "bounds", len(rb["bounds"]), "mass", rb["mass"])

# ---------- preview materials ----------


def pmat(name, color, metal=0.0, rough=0.5, emit=None, alpha=1.0, coat=0.0, glow=6.0):
    m = bpy.data.materials.get("pv_" + name)
    if m:
        return m
    m = bpy.data.materials.new("pv_" + name)
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    for k in ("Coat Weight", "Clearcoat"):
        if k in bsdf.inputs:
            bsdf.inputs[k].default_value = coat
    if emit:
        for k in ("Emission Color", "Emission"):
            if k in bsdf.inputs:
                bsdf.inputs[k].default_value = (*emit, 1)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = glow
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = "BLENDED"
        except (AttributeError, TypeError):
            pass
    return m


def preview_for(mat, obj_name):
    sp = getattr(mat, "shader_properties", None)
    sh = sp.name if sp else ""
    label = mat.name
    n = obj_name.lower()
    if sh.startswith("vehicle_paint"):
        if "[WHEEL]" in label:
            return pmat("wheel", (0.55, 0.56, 0.58), 0.9, 0.3)
        if "[SECONDARY]" in label:
            return pmat("paint2", tuple(c * 0.35 for c in PAINT), 0.6, 0.3, coat=1.0)
        return pmat("paint1", PAINT, 0.6, 0.25, coat=1.0)
    if "vehglass" in sh or "glass" in sh:
        return pmat("glass", (0.05, 0.07, 0.08), 0.0, 0.05, alpha=0.45)
    if sh.startswith("vehicle_tire"):
        return pmat("tire", (0.02, 0.02, 0.02), 0.0, 0.85)
    if "light" in sh or ("emissive" in sh and "dash" not in sh):     # the dials are a screen, not a lamp (white bar in the windscreen)
        if "indicator" in n:     # amber; earlier indicator_rf (front right) was drawn red and strength 6 burnt the colours out
            return pmat("indicator", (0.5, 0.18, 0.0), emit=(1.0, 0.32, 0.01), glow=0.8)
        if any(k in n for k in ("tail", "brake")):
            return pmat("tail", (0.4, 0.0, 0.0), emit=(1.0, 0.01, 0.005), glow=0.8)
        if "reversing" in n:
            return pmat("rev", (0.8, 0.8, 0.8), emit=(1.0, 1.0, 1.0), glow=0.7)
        return pmat("head", (0.9, 0.9, 0.85), emit=(1.0, 0.95, 0.8), glow=1.0)
    if sh.startswith("vehicle_licenseplate") or sh.startswith("vehicle_badges"):
        return pmat("plate", (0.85, 0.85, 0.85), 0.2, 0.4)
    if sh.startswith("vehicle_interior") or sh.startswith("vehicle_dash"):
        return pmat("interior", (0.06, 0.06, 0.065), 0.0, 0.7)
    if "chrome" in label.lower() or "alloy" in label.lower():
        return pmat("chrome", (0.8, 0.8, 0.8), 1.0, 0.1)
    if sh.startswith("vehicle_shuts"):
        return pmat("shuts", tuple(c * 0.6 for c in PAINT), 0.4, 0.4)
    return pmat("trim", (0.05, 0.05, 0.055), 0.2, 0.45)


def set_level(level):
    for o in models:
        me = lod_mesh(o, level)
        if me is None:
            o.hide_render = True
            continue
        o.hide_render = False
        o.data = me
        for i, mat in enumerate(me.materials):
            if mat is not None and not mat.name.startswith("pv_"):
                me.materials[i] = preview_for(mat, o.name)
    for o in bounds:
        o.hide_render = True


# wheels: the game draws every wheel from the wheel_lf child mesh (mirrored on the right side)
wheel_src = next((o for o in models if o.name.lower().startswith("wheel_lf")), None)
extra = []


def place_wheels():
    if wheel_src is None:
        return
    for wb in ("wheel_rf", "wheel_lr", "wheel_rr", "wheel_lm1", "wheel_rm1"):
        if wb not in frag.data.bones or any(o.name.lower().startswith(wb) for o in models):
            continue
        cp = wheel_src.copy()
        cp.data = wheel_src.data
        cp.constraints.clear()
        bpy.context.scene.collection.objects.link(cp)
        cp.parent = None
        right = wb.startswith("wheel_r")
        pb = frag.pose.bones[wb]
        m = frag.matrix_world @ pb.matrix
        cp.matrix_world = m @ (Matrix.Scale(-1, 4, Vector((1, 0, 0))) if right else Matrix.Identity(4))
        cp["pv_wheel_of"] = wb
        extra.append(cp)


def pose_open(on):
    for pb in frag.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0, 0, 0)
        if not on:
            continue
        for c in pb.constraints:
            if c.type == "LIMIT_ROTATION":
                pick = lambda lo, hi: hi if abs(hi) > abs(lo) else lo  # noqa: E731
                pb.rotation_euler = (pick(c.min_x, c.max_x) * 0.9, pick(c.min_y, c.max_y) * 0.9, pick(c.min_z, c.max_z) * 0.9)
    bpy.context.view_layer.update()


# ---------- scene ----------
scn = bpy.context.scene
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try:
        scn.render.engine = eng
        break
    except TypeError:
        continue
scn.render.resolution_x, scn.render.resolution_y = RES
scn.render.film_transparent = False
world = bpy.data.worlds.new("pv_world")
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value = (0.62, 0.66, 0.72, 1)
bg.inputs[1].default_value = 0.9
scn.world = world
sun = bpy.data.objects.new("pv_sun", bpy.data.lights.new("pv_sun", "SUN"))
sun.data.energy = 3.5
sun.rotation_euler = Euler((math.radians(50), math.radians(10), math.radians(-35)))
scn.collection.objects.link(sun)
bpy.ops.mesh.primitive_plane_add(size=40)
ground = bpy.context.active_object
ground.name = "pv_ground"
ground.data.materials.append(pmat("ground", (0.32, 0.32, 0.33), 0.0, 0.8))


def car_box():
    pts = []
    for o in models + extra:
        if o.hide_render:
            continue
        pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


cam = bpy.data.objects.new("pv_cam", bpy.data.cameras.new("pv_cam"))
scn.collection.objects.link(cam)
scn.camera = cam


def shoot(name, direction, ortho=False, lens=50):
    lo, hi = car_box()
    ground.location.z = lo.z
    c = (lo + hi) / 2
    size = (hi - lo).length
    d = Vector(direction).normalized()
    if ortho:
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = max(hi.x - lo.x, hi.y - lo.y, hi.z - lo.z) * 1.15
        cam.location = c + d * size * 3
    else:
        cam.data.type = "PERSP"
        cam.data.lens = lens
        cam.location = c + d * size * 1.25
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    scn.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)
    return scn.render.filepath


shots = []
set_level(LOD)
place_wheels()
pose_open(False)
shots.append(shoot("fl", (-1.0, 1.15, 0.55)))
shots.append(shoot("rr", (1.0, -1.15, 0.5)))
if VIEWS == "all":
    shots.append(shoot("side", (-1, 0, 0.02), ortho=True))
    shots.append(shoot("front", (0, 1, 0.05), ortho=True))
    shots.append(shoot("rear", (0, -1, 0.05), ortho=True))
    shots.append(shoot("top", (0, 0, 1), ortho=True))
    pose_open(True)
    shots.append(shoot("open", (-1.0, 0.9, 0.7)))
    pose_open(False)
    for lv in LEVELS[1:]:
        if rb["lods"][lv] == 0:
            continue
        set_level(lv)
        shots.append(shoot("lod_" + lv, (-1.0, 1.15, 0.55)))
    set_level(LOD)
print("SHOTS", [os.path.basename(s) for s in shots])
