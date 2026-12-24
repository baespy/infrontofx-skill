"""facts a new car must copy from a game car. blender -b -P probe_donor.py -- <car.yft.xml> <out.json>"""
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402

import carkit  # noqa: E402

A = sys.argv[sys.argv.index("--") + 1:]
carkit.enable()
carkit.clear_scene()
frag = carkit.import_car(A[0])
out = {"tags": {}, "colors": {}, "bones": {}, "wheel": {}, "bounds": {}, "mats": {}}
from Sollumz.ydr.properties import BoneProperties  # noqa: E402

for b in frag.data.bones:
    calc = 0 if b.parent is None else BoneProperties.calc_tag_hash(b.name)
    out["tags"][b.name] = [int(b.bone_properties.tag), int(calc)]
    pb = frag.pose.bones[b.name]
    out["bones"][b.name] = {"head": list(b.head_local), "tail": list(b.tail_local),
                           "matrix": [list(r) for r in b.matrix_local], "parent": b.parent.name if b.parent else None,
                           "physics": bool(b.sollumz_use_physics), "flags": sorted(b.bone_properties.flags_enum)}
drawable = next(o for o in frag.children if o.sollum_type == "sollumz_drawable")
for o in drawable.children:
    if o.type != "MESH":
        continue
    me = o.sz_lods.high.mesh or o.data
    ca = me.color_attributes.get("Color 1")
    if ca is None:
        continue
    per = collections.defaultdict(collections.Counter)
    for p in me.polygons:
        mat = me.materials[p.material_index]
        sh = mat.shader_properties.name if mat else "?"
        for li in p.loop_indices:
            c = tuple(round(x, 2) for x in ca.data[li].color)
            per[sh][c] += 1
    out["colors"][o.name] = {sh: cnt.most_common(4) for sh, cnt in per.items()}
    out["mats"][o.name] = [(m.name, m.shader_properties.name) for m in me.materials if m]
w = next((o for o in drawable.children if o.name.startswith("wheel_lf")), None)
if w:
    me = w.data
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    out["wheel"] = {"x": [min(xs), max(xs)], "y": [min(ys), max(ys)], "z": [min(zs), max(zs)],
                    "constraints": [(c.type, getattr(c, "subtarget", "")) for c in w.constraints],
                    "is_phys_child": bool(getattr(w, "sollumz_is_physics_child_mesh", False)),
                    "matrix_world": [list(r) for r in w.matrix_world]}
comp = next(o for o in frag.children if o.sollum_type == "sollumz_bound_composite")
for o in comp.children:
    out["bounds"][o.name] = {"type": o.sollum_type, "dims": list(o.dimensions),
                             "constraints": [(c.type, getattr(c, "subtarget", "")) for c in o.constraints],
                             "mats": [(m.name, m.collision_properties.collision_index) for m in o.data.materials] if o.type == "MESH" else [],
                             "mass": o.child_properties.mass,
                             "flags1": sorted(k for k in o.composite_flags1.bl_rna.properties.keys() if k != "rna_type" and getattr(o.composite_flags1, k) is True),
                             "flags2": sorted(k for k in o.composite_flags2.bl_rna.properties.keys() if k != "rna_type" and getattr(o.composite_flags2, k) is True)}
json.dump(out, open(A[1], "w"), indent=1, default=str)
bad = {k: v for k, v in out["tags"].items() if v[0] != v[1]}
print("TAGS", len(out["tags"]), "mismatch", bad)
