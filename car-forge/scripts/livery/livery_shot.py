"""Render one car .yft with its own Sollumz materials (textures from the same-name .ytd) as a 3/4 photo.
blender -b --factory-startup -P livery_shot.py -- <car.yft> <out.png> [<texture>=<png> ...] [view=fl,rr,top]
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bpy
from mathutils import Vector
import carkit

A = sys.argv[sys.argv.index("--") + 1:]
src, out = A[:2]
OVR = dict(a.split("=", 1) for a in A[2:] if "=" in a and not a.startswith("view="))
VIEWS = next((a[5:] for a in A[2:] if a.startswith("view=")), "fl").split(",")
carkit.enable()
carkit.clear_scene()
frag = carkit.import_car(os.path.abspath(src))

# keep only the highest LOD visible; hide collision/bounds
meshes = []
for o in frag.children_recursive:
    st = getattr(o, "sollum_type", "")
    if o.type == "MESH" and st == "sollumz_drawable_model":
        meshes.append(o)
    elif o.type == "MESH":
        o.hide_render = True
# a _hi.yft imports (base .yft must sit beside it) as the very-high LOD of the base; make sure that LOD is the one rendered
if os.path.splitext(src)[0].endswith("_hi"):
    sw, v0 = 0, sum(len(o.data.vertices) for o in meshes)
    for o in meshes:
        lods = getattr(o, "sz_lods", None)
        if lods is not None and lods.get_lod("sollumz_veryhigh").mesh is not None:
            lods.active_lod_level = "sollumz_veryhigh"; sw += 1
    print("veryhigh LOD", sw, "of", len(meshes), "models, verts", v0, "->", sum(len(o.data.vertices) for o in meshes))
    assert sw, "no very-high LOD found in " + src
# a .yft carries one wheel (wheel_lf); the game instances it on the other hubs, so do the same for the preview
from mathutils import Matrix
bpy.context.view_layer.update()
hubs = {o.name.split(".")[0]: o.matrix_world.translation.copy() for o in frag.children_recursive if o.name.startswith("wheel_") and o.name.endswith(".col")}
src_w = [o for o in meshes if o.name.startswith("wheel_lf")]
if src_w and "wheel_lf" in hubs:
    for hub in ("wheel_rf", "wheel_lr", "wheel_rr"):
        if hub not in hubs or any(o.name.startswith(hub) for o in meshes):
            continue
        for o in src_w:
            mw = o.matrix_world.copy()
            c = o.copy(); bpy.context.scene.collection.objects.link(c); c.parent = None; c.constraints.clear()
            rot = Matrix.Rotation(math.pi, 4, "Z") if hubs[hub].x * hubs["wheel_lf"].x < 0 else Matrix.Identity(4)
            c.matrix_world = Matrix.Translation(hubs[hub]) @ rot @ Matrix.Translation(-hubs["wheel_lf"]) @ mw
            meshes.append(c)
texdir = os.path.join(os.path.dirname(os.path.abspath(src)), "tex", os.path.splitext(os.path.basename(src))[0])
have = {f[:-4] for f in os.listdir(texdir)} if os.path.isdir(texdir) else set()
# the game parents car dictionaries to vanilla vehshare (dark trim, carbon, door shuts): tex/vehshare/*.dds, dumped from
# the GTA V rpf (vsrpf.ps1). Without it those parts render as the shader's pale default and mislead the grade.
shdir = os.path.join(os.path.dirname(texdir), "vehshare")
if not os.path.isdir(shdir):  # one dump for many car folders: VEHSHARE=<cars>/tex/vehshare
    shdir = os.environ.get("VEHSHARE", shdir)


def a8(path):
    """alpha-only DDS (pixel-format flags 0x2, e.g. vehshare 'black'): D3D samples rgb 0, Blender shows it white"""
    with open(path, "rb") as fh:
        h = fh.read(84)
    return len(h) == 84 and int.from_bytes(h[80:84], "little") == 2


A8_BLACK = bpy.data.images.new("pv_a8_black", 1, 1)
A8_BLACK.pixels = [0.0, 0.0, 0.0, 1.0]
shared = {f[:-4] for f in os.listdir(shdir)} if os.path.isdir(shdir) else set()
hit, miss = 0, []
for m in bpy.data.materials:
    if not m.use_nodes:
        continue
    for n in list(m.node_tree.nodes):
        if n.type != "TEX_IMAGE":
            continue
        key = (n.image.name if n.image else n.name).lower().rsplit(".", 1)[0] if n.image else ""
        key = key.replace(".dds", "")
        if key in OVR:
            n.image = bpy.data.images.load(os.path.abspath(OVR[key]), check_existing=True)
            hit += 1
        elif key in have:
            n.image = bpy.data.images.load(os.path.join(texdir, key + ".dds"), check_existing=True)
            hit += 1
        elif key in shared and bpy.data.images.load(os.path.join(shdir, key + ".dds"), check_existing=True).size[0] > 0:
            n.image = bpy.data.images.load(os.path.join(shdir, key + ".dds"), check_existing=True)
            if a8(os.path.join(shdir, key + ".dds")):
                n.image = A8_BLACK
            hit += 1
        elif not (n.image and n.image.size[0] > 0):
            miss.append(key)
            for l in list(n.outputs[0].links) + list(n.outputs[1].links):
                m.node_tree.links.remove(l)  # missing (vanilla shared) texture: fall back to the shader's plain colour, not pink
print("SHOT textures hit", hit, "missing", len(miss), sorted(set(miss))[:15])

# preview only: vanilla tyre/rim textures are not in the car .ytd, so give the wheels plain rubber/steel instead of white
def flat(name, rgb, rough):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs[0].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = rough
    if "Metallic" in b.inputs: b.inputs["Metallic"].default_value = 0.0 if rough > 0.5 else 0.8
    return m
rubber, steel = flat("pv_rubber", (0.025, 0.025, 0.027), 0.85), flat("pv_steel", (0.07, 0.075, 0.08), 0.35)
# preview only: game-like look. Sollumz glass imports opaque white and paint matte; tint the glass dark and give the
# paint a clear coat so the livery is judged on a car that reads like the in-game one.
glass = flat("pv_glass", (0.012, 0.014, 0.018), 0.04)
for m in list(bpy.data.materials):
    sh = getattr(getattr(m, "shader_properties", None), "name", "") or ""
    if not m.use_nodes or not sh:
        continue
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if "glass" in sh:
        for o in meshes:
            for i, s in enumerate(o.data.materials):
                if s == m:
                    o.data.materials[i] = glass
    elif "paint" in sh and b:
        for l in list(b.inputs["Roughness"].links):
            m.node_tree.links.remove(l)
        b.inputs["Roughness"].default_value = 0.28
        if "Coat Weight" in b.inputs:
            b.inputs["Coat Weight"].default_value = 0.7; b.inputs["Coat Roughness"].default_value = 0.04
for o in meshes:
    if o.name.startswith("wheel_"):
        o.data = o.data.copy()
        for i, m in enumerate(o.data.materials):
            nm = (m.name if m else "").lower()
            o.data.materials[i] = rubber if ("tyre" in nm or "tire" in nm) else steel
bpy.context.view_layer.update()
pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
ctr, size = (lo + hi) / 2, (hi - lo).length

sc = bpy.context.scene
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES"):
    try:
        sc.render.engine = eng
        break
    except TypeError:
        pass
sc.render.resolution_x, sc.render.resolution_y = 1280, 800
try:
    sc.view_settings.view_transform = "Standard"  # AgX greys out white paint; the game shows it white
except TypeError:
    pass
sc.render.film_transparent = False
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes.get("Background"); bg.inputs[0].default_value = (0.78, 0.80, 0.84, 1); bg.inputs[1].default_value = 1.0

bpy.ops.mesh.primitive_plane_add(size=size * 8, location=(ctr.x, ctr.y, lo.z))
floor = bpy.context.object
fm = bpy.data.materials.new("floor"); fm.use_nodes = True
fm.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (0.35, 0.36, 0.38, 1)
floor.data.materials.append(fm)

sun = bpy.data.lights.new("sun", "SUN"); sun.energy = 3.5; sun.angle = 0.3
so = bpy.data.objects.new("sun", sun); sc.collection.objects.link(so); so.rotation_euler = (math.radians(50), 0, math.radians(-35))

cam = bpy.data.cameras.new("cam"); cam.lens = 50
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
d = size * 1.45
# GTA cars face +Y: front-left 3/4 from front, slightly above
VV = {"fl": (-0.62, 0.78, 0.30), "rr": (0.62, -0.78, 0.30), "side": (-1.0, 0.0, 0.12), "top": (0.0, 0.05, 1.0), "fr": (0.62, 0.78, 0.30), "rl": (-0.62, -0.78, 0.30), "rside": (1.0, 0.0, 0.12), "front": (0.0, 1.0, 0.15), "rear": (0.0, -1.0, 0.15), "bottom": (0.0, 0.05, -1.0)}
for VIEW in VIEWS:
    co.location = ctr + Vector(VV[VIEW]) * d
    floor.hide_render = VIEW == "bottom"  # belly markings: look up through the floor
    co.rotation_euler = (ctr - co.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(out.replace(".png", f"_{VIEW}.png") if len(VIEWS) > 1 else out)
    bpy.ops.render.render(write_still=True)
    print("SHOT wrote", sc.render.filepath)
