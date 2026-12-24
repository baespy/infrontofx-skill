r"""
Declutter before/after render of one block from a loypier base blend (base.py placed every entity of
scene_ents.tsv; removed ones carry ymap '<name>|R').

    blender -b decl_base.blend -t 4 --python decl_render.py -- <out dir> <target x,y,z> <camera x,y,z> [samples] [width]

Cycles CPU, fixed threads. Writes <out>/before.png and <out>/after.png from the same camera.
"""
import bpy, sys, os
from mathutils import Vector

A = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(A[0])
target = Vector([float(v) for v in A[1].split(",")])
campos = Vector([float(v) for v in A[2].split(",")])
SPP = int(A[3]) if len(A) > 3 else 48
W = int(A[4]) if len(A) > 4 else 1600
os.makedirs(OUT, exist_ok=True)

scn = bpy.context.scene
scn.render.engine = "CYCLES"
scn.cycles.device = "CPU"
scn.cycles.samples = SPP
scn.cycles.use_denoising = True
scn.render.threads_mode = "FIXED"
scn.render.threads = 4
scn.render.resolution_x, scn.render.resolution_y, scn.render.resolution_percentage = W, W * 9 // 16, 100
scn.render.image_settings.file_format = "PNG"
scn.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in scn.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"

world = bpy.data.worlds.new("decl_sky")
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.55, 0.68, 0.85, 1.0)
bg.inputs["Strength"].default_value = 0.9
scn.world = world

sun = bpy.data.objects.new("decl_sun", bpy.data.lights.new("decl_sun", "SUN"))
sun.data.energy = 4.0
sun.data.angle = 0.02
sun.rotation_euler = (0.85, 0.15, 2.3)
scn.collection.objects.link(sun)

cam = bpy.data.objects.new("decl_cam", bpy.data.cameras.new("decl_cam"))
cam.data.lens = 24
cam.data.clip_end = 3000
cam.location = campos
cam.rotation_euler = (target - campos).to_track_quat("-Z", "Y").to_euler()
scn.collection.objects.link(cam)
scn.camera = cam

removed = [o for o in scn.objects if str(o.get("ymap", "")).endswith("|R")]
print("[decl] objects %d, removed %d" % (len(scn.objects), len(removed)), flush=True)

scn.render.filepath = os.path.join(OUT, "before.png")
bpy.ops.render.render(write_still=True)
for o in removed:
    o.hide_render = True
scn.render.filepath = os.path.join(OUT, "after.png")
bpy.ops.render.render(write_still=True)
print("[decl] done", flush=True)
