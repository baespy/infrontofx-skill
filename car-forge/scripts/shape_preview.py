"""Cage preview: blender -b --factory-startup -P shape_preview.py -- <subsurf level> <out dir> [spec.json with profile]"""
import sys, os, colorsys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
import carshape
from mathutils import Vector
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
bm = bmesh.new()
A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PROF = json.load(open(A[2])).get("profile") if len(A) > 2 else None
carshape.build_cage(bm, PROF)
me = bpy.data.meshes.new("cage")
bm.to_mesh(me)
bm.free()
o = bpy.data.objects.new("cage", me)
bpy.context.scene.collection.objects.link(o)
lv = int(A[0]) if A else 2
m = o.modifiers.new("ss", "SUBSURF"); m.levels = lv; m.render_levels = lv
dg = bpy.context.evaluated_depsgraph_get()
ev = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
print("TRIS", sum(len(p.vertices) - 2 for p in ev.polygons), "parts attr", "part" in ev.attributes)
o.modifiers.clear(); o.data = ev
mats = []
for i, n in enumerate(carshape.PARTS):
    mt = bpy.data.materials.new(n); mt.use_nodes = True
    b = next(x for x in mt.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    r, g, bl = colorsys.hsv_to_rgb((i * 0.137) % 1, 0.6, 0.9)
    if n == "bodyshell": r, g, bl = 0.6, 0.6, 0.62
    b.inputs["Base Color"].default_value = (r, g, bl, 1)
    ev.materials.append(mt)
pa = ev.attributes["part"].data
for p in ev.polygons:
    p.material_index = pa[p.index].value
scn = bpy.context.scene
scn.render.engine = "BLENDER_EEVEE"
scn.render.resolution_x, scn.render.resolution_y = 900, 560
w = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.7, 0.72, 0.75, 1); scn.world = w
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sun.data.energy = 3; sun.rotation_euler = (0.8, 0.2, -0.6); scn.collection.objects.link(sun)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(cam); scn.camera = cam
out = A[1] if len(A) > 1 else os.path.join(os.getcwd(), "shape")
os.makedirs(out, exist_ok=True)
for name, d in (("fl", (-1, 1.1, 0.55)), ("rr", (1, -1.1, 0.5)), ("side", (-1, 0, 0.05))):
    dv = Vector(d).normalized()
    cam.location = Vector((0, 0, 0.15)) + dv * 7.5
    cam.rotation_euler = (Vector((0, 0, 0.15)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scn.render.filepath = os.path.join(out, "%s_l%d.png" % (name, lv))
    bpy.ops.render.render(write_still=True)
