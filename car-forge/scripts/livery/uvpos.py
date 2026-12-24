"""dump, per polygon that uses texture <tex>, its object, UVs and world positions + normal (car space:
x right, y forward, z up). Used to colour panels on the UV template and to know which UV direction is car-forward/up.
blender -b --factory-startup -P uvpos.py -- <car.yft> <tex> <out.json>"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bpy
import carkit
src, tex, out = sys.argv[sys.argv.index("--") + 1:][:3]
carkit.enable(); carkit.clear_scene(); frag = carkit.import_car(os.path.abspath(src))


def uses(mat):
    if not mat or not mat.use_nodes:
        return None
    for n in mat.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image and n.image.name.lower().replace(".dds", "").rsplit(".", 1)[0] == tex.lower():
            lk = n.inputs["Vector"].links
            return (lk[0].from_node.uv_map if lk and lk[0].from_node.type == "UVMAP" else "") or ""
    return None


res = []
for o in frag.children_recursive:
    if o.type != "MESH" or getattr(o, "sollum_type", "") != "sollumz_drawable_model":
        continue
    # highest LOD only: Sollumz names LOD models with the lod in the parent chain; keep the first model per drawable
    me = o.data
    mw = o.matrix_world
    for mi, mat in enumerate(me.materials):
        uvn = uses(mat)
        if uvn is None:
            continue
        uvl = (me.uv_layers.get(uvn) if uvn else None) or me.uv_layers[0]
        for p in me.polygons:
            if p.material_index != mi:
                continue
            uv = [tuple(round(c, 5) for c in uvl.data[li].uv) for li in p.loop_indices]
            xyz = [tuple(round(c, 4) for c in (mw @ me.vertices[me.loops[li].vertex_index].co)) for li in p.loop_indices]
            n = tuple(round(c, 3) for c in (mw.to_3x3() @ p.normal).normalized())
            res.append([o.parent.name if o.parent else "", o.name, uv, xyz, n])
print("UVPOS", len(res))
json.dump(res, open(out, "w"))
