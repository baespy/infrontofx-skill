"""edit an existing game car with Sollumz headless and export it.

blender -b --factory-startup -P car_edit.py -- <car.yft(.xml)> <outdir> [--name newname]

Edits (each is one technique; the manifest says what changed so the gate can check it):
  1. geometry: a bevelled hood scoop added to the bonnet (very_high and high LOD), skinned to the bonnet bone,
     with UVMap 0/1 and Color 1 filled, so it opens with the bonnet;
  2. material: two-tone roof, the roof faces of the body move from the PRIMARY paint material to the SECONDARY one;
  3. LOD: the bonnet's medium and low LOD are rebuilt from the edited high LOD by decimation, so the scoop exists
     at distance too (the original medium/low meshes are replaced).
Writes <outdir>/edit_manifest.json and <outdir>/{native,cwxml}/.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import carkit  # noqa: E402

A = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = os.path.abspath(A[0]), os.path.abspath(A[1])
os.makedirs(OUT, exist_ok=True)
carkit.enable()
carkit.clear_scene()
frag = carkit.import_car(SRC)
drawable = next(o for o in frag.children if o.sollum_type == "sollumz_drawable")
parts = {o.name: o for o in drawable.children if o.type == "MESH"}
man = {"source": os.path.basename(SRC), "edits": []}


def tris(me):
    return sum(len(p.vertices) - 2 for p in me.polygons) if me else 0


def lod(o, lv):
    return getattr(o.sz_lods, lv).mesh


# ---------- 1. hood scoop ----------
bon = parts["bonnet"]
gidx = bon.vertex_groups["bonnet"].index


def paint_slot(me, tag):
    for i, m in enumerate(me.materials):
        if m and m.shader_properties.name.startswith("vehicle_paint") and tag in m.name:
            return i
    return None


def trim_slot(me):
    for i, m in enumerate(me.materials):
        if m and m.shader_properties.name in ("vehicle_mesh", "vehicle_shuts"):
            return i
    return 0


def add_scoop(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    top = max(bm.verts, key=lambda v: v.co.z)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    cx = (min(xs) + max(xs)) / 2
    cy = min(ys) + (max(ys) - min(ys)) * 0.55
    # the scoop follows the bonnet surface: ray down onto the bonnet's own top faces (BVH of the LOD mesh)
    tree = BVHTree.FromBMesh(bm)

    def surface_z(x, y):
        hit = tree.ray_cast(Vector((x, y, top.co.z + 1.0)), Vector((0, 0, -1)))
        return hit[0].z if hit[0] is not None else top.co.z

    zb = surface_z(cx, cy)
    w, l, h = 0.40, 0.46, 0.055
    dl = bm.verts.layers.deform.verify()
    uv0 = bm.loops.layers.uv.get("UVMap 0")
    uv1 = bm.loops.layers.uv.get("UVMap 1")
    col = bm.loops.layers.color.get("Color 1") or bm.loops.layers.float_color.get("Color 1")
    before = set(bm.faces)
    res = bmesh.ops.create_cube(bm, size=1.0)
    new_verts = res["verts"]
    for v in new_verts:
        x, y, z = v.co
        # tapered: lower and narrower at the rear (y<0), open mouth at the front
        k = 0.25 + 0.75 * (y + 0.5)  # rises from almost flush at the rear to full height at the mouth
        px, py = cx + x * w * (0.8 + 0.2 * k), cy + y * l
        v.co = Vector((px, py, surface_z(px, py) - 0.012 + (z + 0.5) * h * k))
    bmesh.ops.bevel(bm, geom=[e for e in bm.edges if all(v in new_verts for v in e.verts)], offset=0.018,
                    segments=3, affect="EDGES", profile=0.5)
    # handles go stale after ops that add layers; fetch again
    dl = bm.verts.layers.deform.verify()
    uv0 = bm.loops.layers.uv.get("UVMap 0")
    uv1 = bm.loops.layers.uv.get("UVMap 1")
    col = bm.loops.layers.color.get("Color 1") or bm.loops.layers.float_color.get("Color 1")
    new_faces = [f for f in bm.faces if f not in before]
    p1, tr = paint_slot(me, "[PRIMARY]"), trim_slot(me)
    if p1 is None:
        p1 = paint_slot(me, "") or 0
    for f in new_faces:
        front = f.normal.y > 0.8
        f.material_index = tr if front else p1
        for loop in f.loops:
            v = loop.vert
            v[dl][gidx] = 1.0
            if uv0:
                loop[uv0].uv = ((v.co.x - cx) / w + 0.5, (v.co.y - cy) / l + 0.5)
            if uv1:
                loop[uv1].uv = (0.5, 0.5)
            if col:
                loop[col] = (1.0, 1.0, 1.0, 1.0)
    n = sum(len(f.verts) - 2 for f in new_faces)
    bm.to_mesh(me)
    bm.free()
    me.update()
    return n


scoop = {}
for lv in ("very_high", "high"):
    me = lod(bon, lv)
    if me is not None:
        b0 = tris(me)
        scoop[lv] = {"before": b0, "added": add_scoop(me), "after": tris(me)}
man["edits"].append({"kind": "geometry", "part": "bonnet", "what": "hood scoop", "lods": scoop})

# ---------- 2. two-tone roof ----------
body = parts.get("bodyshell") or parts.get("chassis")
roof = {}
shared_m2 = {}  # one SECONDARY material for every LOD: one shader entry in the file, not one per LOD
for lv in ("very_high", "high", "medium", "low"):
    me = lod(body, lv) if body else None
    if me is None:
        continue
    p1 = paint_slot(me, "[PRIMARY]")
    p2 = paint_slot(me, "[SECONDARY]")
    if p1 is None:
        continue
    if p2 is None:
        src = me.materials[p1]
        m2 = shared_m2.get(src.name)
        if m2 is None:
            m2 = src.copy()
            m2.name = src.name.replace("[PRIMARY]", "[SECONDARY]")
            try:
                m2.sz_paint_layer = "SECONDARY"  # writes matDiffuseColor (2,2,2); PRIMARY is (2,1,1)
            except (AttributeError, TypeError):
                pass
            shared_m2[src.name] = m2
        me.materials.append(m2)
        p2 = len(me.materials) - 1
    zmax = max(v.co.z for v in me.vertices)
    moved = 0
    for p in me.polygons:
        if p.material_index == p1 and p.center.z > zmax - 0.16 and p.normal.z > 0.6:
            p.material_index = p2
            moved += 1
    roof[lv] = moved
man["edits"].append({"kind": "material", "part": body.name if body else None, "what": "roof faces PRIMARY->SECONDARY",
                     "faces_moved": roof})

# ---------- 3. bonnet LOD rebuild ----------
lodr = {}
hi = lod(bon, "high")
for lv in ("medium", "low"):
    old = lod(bon, lv)
    if old is None or hi is None:
        continue
    ratio = max(0.05, min(1.0, tris(old) / max(1, tris(hi) - scoop.get("high", {}).get("added", 0))))
    tmp = bpy.data.objects.new("tmp_dec", hi.copy())
    bpy.context.scene.collection.objects.link(tmp)
    mod = tmp.modifiers.new("dec", "DECIMATE")
    mod.ratio = ratio
    mod.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get()
    newme = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    newme.name = "bonnet_%s_edit" % lv
    bpy.data.objects.remove(tmp)
    getattr(bon.sz_lods, lv).mesh = newme
    lodr[lv] = {"old": tris(old), "new": tris(newme), "ratio": round(ratio, 3)}
man["edits"].append({"kind": "lod", "part": "bonnet", "what": "medium/low rebuilt from edited high", "lods": lodr})
bon.sz_lods.active_lod_level = "sollumz_high" if hasattr(bon.sz_lods, "active_lod_level") else None

man["parts_after"] = {n: {lv: tris(lod(o, lv)) for lv in ("very_high", "high", "medium", "low", "very_low")}
                      for n, o in parts.items()}
man["export"] = carkit.export_car(frag, OUT)
json.dump(man, open(os.path.join(OUT, "edit_manifest.json"), "w"), indent=1)
print("EDIT", json.dumps(man["edits"]))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "edited.blend"))
