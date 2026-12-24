"""build a whole new GTA V car (.yft + _hi.yft) in headless Blender with Sollumz.

blender -b --factory-startup -P car_build.py -- <spec.json>

spec keys: name, donor (game car .yft/.yft.xml whose skeleton conventions, joints, physics properties and
collision materials are reused: bone names, tags, flags, rotation limits, group properties), out, paint
[r,g,b] (preview only), txd (texture dictionary name, default = name), detail_set (1 = lamps on cage faces; 2 =
recessed lamps, grille, diffuser, wheel wells with steering room, arch lips, dished wheel; overrides in "detail").

Everything drawn is new: the body (carshape cage + subdivision surface, wheel arches cut by boolean), panels
split on cage loops (doors, bonnet, boot, bumpers) with real shut-line gaps and thickness, glass with inner
faces, lights with game light IDs in Color 1 alpha, interior (seats, dash, console, steering wheel, dials),
mirrors, handles, exhaust, plate, wheel (tyre + 5-spoke rim) and all collision bounds (convex hulls per part,
disc wheels, dummy box). Donor meshes and bounds are deleted; bones are moved to the new geometry.
LODs: very_high (_hi.yft) = cage subsurf 2 + thickness, high = subsurf 1 + thickness, medium = cage + thickness,
low = cage, very_low = decimated cage. Writes <out>/build_manifest.json and <out>/{native,cwxml}/.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import cardetail  # noqa: E402
import carkit  # noqa: E402
import carshape  # noqa: E402

SPEC = json.load(open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8"))
NAME = SPEC["name"]
OUT = os.path.abspath(SPEC["out"])
os.makedirs(OUT, exist_ok=True)
DET2 = int(SPEC.get("detail_set", 1)) == 2
DCFG = cardetail.settings(SPEC)
LEVELS = {  # level: (subsurf, thickness, details, decimate)
    "very_high": (2, True, "full", 1.0),
    "high": (1, True, "full", 1.0),
    "medium": (0, True, "simple", 1.0),
    "low": (0, False, "none", 1.0),
    "very_low": (0, False, "none", 0.4),
}
LIGHT_ID = {"headlight_l": 1, "headlight_r": 2, "taillight_l": 3, "taillight_r": 4, "indicator_lf": 5,
            "indicator_rf": 6, "indicator_lr": 7, "indicator_rr": 8, "brakelight_l": 9, "brakelight_r": 10,
            "reversinglight_l": 12, "reversinglight_r": 13}  # measured on comet2 (Color 1 alpha * 255)
LIGHT_UV = {"headlight": (0.25, 0.75), "reversinglight": (0.75, 0.25), "taillight": (0.75, 0.75),
            "brakelight": (0.75, 0.75), "indicator": (0.25, 0.25)}  # quadrant centres in mycar_lights.dds
KEEP_BONES = {"chassis", "bodyshell", "bonnet", "boot", "bumper_f", "bumper_r", "door_dside_f", "door_pside_f",
              "window_lf", "window_rf", "windscreen", "windscreen_r", "wheel_lf", "wheel_rf", "wheel_lr", "wheel_rr",
              "hub_lf", "hub_rf", "hub_lr", "hub_rr", "suspension_lf", "suspension_rf", "suspension_lr",
              "suspension_rr", "headlight_l", "headlight_r", "taillight_l", "taillight_r", "brakelight_l",
              "brakelight_r", "indicator_lf", "indicator_rf", "indicator_lr", "indicator_rr", "reversinglight_l",
              "reversinglight_r", "platelight", "interiorlight", "dashglow", "dials", "steeringwheel",
              "seat_dside_f", "seat_pside_f", "exhaust", "exhaust_2", "engine", "overheat", "overheat_2",
              "chassis_dummy", "chassis_lowlod", "wheelmesh_lf", "wheelmesh_lf_l1", "wheelmesh_lf_l2",
              "wheelmesh_lf_ng", "slipstream_l", "slipstream_r", "neon_l", "neon_r", "neon_f", "neon_b",
              "handle_dside_f", "handle_pside_f", "misc_b"}
man = {"name": NAME, "donor": os.path.basename(SPEC["donor"]), "lods": {}, "parts": {}, "bounds": {}, "bones": {}}

carkit.enable()
carkit.clear_scene()
frag = carkit.import_car(SPEC["donor"])
frag.name = NAME
drawable = next(o for o in frag.children if o.sollum_type == "sollumz_drawable")
composite = next(o for o in frag.children if o.sollum_type == "sollumz_bound_composite")
drawable.name, composite.name = NAME + ".mesh", NAME + ".col"

# ---------------------------------------------------------------- materials (generic game textures only)
LIB = {}
for m in list(bpy.data.materials):
    sp = getattr(m, "shader_properties", None)
    if not sp or not sp.name:
        continue
    key = sp.name + ("/PRIMARY" if "[PRIMARY]" in m.name else "/WHEEL" if "[WHEEL]" in m.name else "")
    LIB.setdefault(key, m)


def mat(key):
    if key in LIB:
        return LIB[key]
    raise KeyError("donor has no material %s (have %s)" % (key, sorted(LIB)))


def own_texture_material(base_key, tex_param_old, new_tex):
    """Copy a donor material and point its diffuse texture at a texture of our own txd (name only)."""
    src = mat(base_key)
    m = src.copy()
    m.name = new_tex
    for n in m.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image is not None and n.image.name.startswith(tex_param_old):
            img = bpy.data.images.new(new_tex, 8, 8)
            img.filepath_raw = new_tex + ".dds"
            n.image = img
    return m


M = {
    "paint": mat("vehicle_paint1/PRIMARY"),
    "trim": mat("vehicle_mesh"),
    "shuts": mat("vehicle_shuts/PRIMARY") if "vehicle_shuts/PRIMARY" in LIB else mat("vehicle_shuts"),
    "glass": mat("vehicle_vehglass"),
    "glass_in": mat("vehicle_vehglass_inner"),
    "tire": mat("vehicle_tire"),
    "plate": mat("vehicle_licenseplate"),
    "dash": mat("vehicle_dash_emissive"),
}
M["interior"] = own_texture_material("vehicle_interior2", LIB["vehicle_interior2"].node_tree.nodes and "co", NAME + "_interior")
M["lights"] = own_texture_material("vehicle_lightsemissive", "comet", NAME + "_lights")
M["rim"] = LIB.get("vehicle_paint1/WHEEL") or LIB.get("vehicle_mesh/WHEEL") or M["trim"]
# the donor wheel rim material is what the wheel colour mod paints
for o in drawable.children:
    if o.name.startswith("wheel_lf"):
        for mm in o.data.materials:
            if mm and mm.shader_properties.name != "vehicle_tire":
                M["rim"] = mm
if DET2:   # wheel colour layer of the paint shader: what the game's wheel colour repaints
    M["rim"] = M["paint"].copy()
    M["rim"].name = NAME + "_rim [WHEEL]"
    M["rim"].sz_paint_layer = "WHEEL"
COLOR = {"paint": (1, 1, 0, 1), "trim": (1, 1, 0, 1), "shuts": (1, 1, 0, 1), "interior": (1, 0, 1, 1),
         "glass": (0.96, 0, 0, 1), "glass_in": (0.96, 0, 0, 1), "tire": (1, 0, 0, 1), "rim": (1, 0, 0, 1),
         "plate": (0.88, 1, 0, 1), "dash": (1, 0, 1, 1), "lights": (1, 1, 0, 0)}  # measured on comet2

# ---------------------------------------------------------------- skeleton: drop unused bones, keep conventions
donor_objs = {o.name: o for o in drawable.children}
donor_bounds = {o.name[:-4]: o for o in composite.children if o.name.endswith(".col")}
for o in list(drawable.children):
    if not o.name.startswith("wheel_lf"):
        pass  # reused below by name; leftovers removed at the end
bpy.context.view_layer.objects.active = frag
bpy.ops.object.mode_set(mode="EDIT")
eb = frag.data.edit_bones
for b in list(eb):
    if b.name not in KEEP_BONES:
        for c in b.children:
            c.parent = eb["chassis"]
        eb.remove(b)
bpy.ops.object.mode_set(mode="OBJECT")
for n, o in list(donor_bounds.items()):
    if n not in frag.data.bones:
        bpy.data.objects.remove(o)
        donor_bounds.pop(n)

# ---------------------------------------------------------------- body cage -> per-LOD part meshes
PROF = SPEC.get("profile") or carshape.DEFAULT_PROFILE
WHEELS = {n: Vector(frag.data.bones[n].head_local) for n in ("wheel_lf", "wheel_rf", "wheel_lr", "wheel_rr")}
R_TIRE = float(SPEC.get("tire_radius", 0.34))
TIRE_W = {"f": float(SPEC.get("tire_width_f", 0.245)), "r": float(SPEC.get("tire_width_r", 0.30))}


def cage_mesh():
    bm = bmesh.new()
    info = carshape.build_cage(bm, PROF, layout=2 if DET2 else 1)
    me = bpy.data.meshes.new("cage")
    bm.to_mesh(me)
    bm.free()
    return me, info


ARCH_R = {"f": R_TIRE + (0.050 if DET2 else 0.055), "r": R_TIRE + (0.050 if DET2 else 0.06)}


def cutter_object():
    bm = bmesh.new()
    for n, c in WHEELS.items():
        r = ARCH_R[n[-1]]
        res = bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=r, radius2=r, depth=0.82)
        rot = Matrix.Rotation(math.pi / 2, 4, "Y")
        side = 1 if c.x > 0 else -1
        bmesh.ops.transform(bm, matrix=Matrix.Translation((side * (1.22 if DET2 else 0.99), c.y, c.z + 0.02)) @ rot, verts=res["verts"])  # inner end x=0.58, clear of the bonnet; depth 0.95 dented it
    me = bpy.data.meshes.new("cutter")
    bm.to_mesh(me)
    bm.free()
    for an in ("part", "trim"):
        a = me.attributes.new(an, "INT", "FACE")
        for i in range(len(me.polygons)):
            a.data[i].value = 1 if an == "trim" else carshape.PID["bodyshell"]
    o = bpy.data.objects.new("cutter", me)
    bpy.context.scene.collection.objects.link(o)
    o.hide_render = True
    return o


CUTTER = cutter_object()
WELL = cardetail.well_cutter(DCFG, WHEELS, ARCH_R, carshape.PID["bodyshell"]) if DET2 else None
SURF = {}     # level -> uncut body surface (detail set 2)


def guard_arch_clearance():
    """The arch cutter must stay under the fender crease and the bonnet: a section point from the crease up (S4..S9)
    inside the cutter's x range must sit 1.5 cm above the cutter circle at that y, else the cut punches holes
    through the bonnet. Refuse such a profile instead of exporting it."""
    bad = []
    if DET2:    # the well reaches further in than the opening: check the body line between the section points too
        for n, c in WHEELS.items():
            for k in range(-9, 10):
                dy = 0.4 * k / 10.0
                pts = carshape.section(c.y + dy, PROF)[0][4:]
                for (xa, za), (xb, zb) in zip(pts, pts[1:]):
                    for t in (0.0, 0.5):
                        x, z = xa + (xb - xa) * t, za + (zb - za) * t
                        hw = cardetail.well_height(DCFG, c, n.endswith("f"), x, dy)
                        if hw is not None and z < hw + 0.012:
                            bad.append((n, round(c.y + dy, 2), "well", round(x, 2), round(z, 3), round(hw, 3)))
    for n, c in WHEELS.items():
        r = ARCH_R[n[-1]]
        for k in range(-7, 8):
            dy = r * k / 8.0
            ztop_cut = c.z + 0.02 + math.sqrt(r * r - dy * dy)
            pts = carshape.section(c.y + dy, PROF)[0]
            for idx, (x, z) in enumerate(pts[4:], start=4):
                if x >= (0.80 if DET2 else 0.58) and z < ztop_cut + 0.015:
                    bad.append((n, round(c.y + dy, 2), "S%d" % idx, round(x, 2), round(z, 3), round(ztop_cut, 3)))
    if bad:
        raise SystemExit("PROFILE REFUSED: surface inside the arch cutter (wheel, y, point, x, z, cutter z): %s" % bad[:6])


guard_arch_clearance()


def body_level(level, sub, decimate):
    me, info = cage_mesh()
    o = bpy.data.objects.new("body_tmp", me)
    bpy.context.scene.collection.objects.link(o)
    if sub:
        m = o.modifiers.new("ss", "SUBSURF")
        m.levels = m.render_levels = sub
        m.use_creases = True
    cutters = [WELL if DET2 else CUTTER]
    if DET2:
        dg = bpy.context.evaluated_depsgraph_get()
        raw = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
        SURF[level] = cardetail.Surface(raw)
        bpy.data.meshes.remove(raw)
        if LEVELS[level][2] != "none":
            cutters.append(cardetail.recess_cutter(DCFG, SURF[level], carshape.PID, {"very_high": 20, "high": 12}.get(level, 6)))
    for i, cu in enumerate(cutters):
        bo = o.modifiers.new("arch%d" % i, "BOOLEAN")
        bo.operation, bo.solver, bo.object = "DIFFERENCE", "EXACT", cu
    if decimate < 1.0:
        d = o.modifiers.new("dec", "DECIMATE")
        d.ratio = decimate
    dg = bpy.context.evaluated_depsgraph_get()
    ev = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(me)
    for cu in cutters[1:]:
        bpy.data.objects.remove(cu)
    return ev, info


def split_parts(ev):
    """part name -> bmesh holding that part's faces, with a 'trim' face layer."""
    out = {}
    pa = ev.attributes["part"].data
    tr = ev.attributes["trim"].data
    for pid, pname in enumerate(carshape.PARTS):
        idx = [p.index for p in ev.polygons if pa[p.index].value == pid]
        if not idx:
            continue
        bm = bmesh.new()
        bm.from_mesh(ev)
        keep = set(idx)
        lt = bm.faces.layers.int.get("trim")
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep], context="FACES")
        out[pname] = bm
    return out


# ---------------------------------------------------------------- mesh helpers
SLOTS = ["paint", "trim", "inner", "inner2"]


def gap_inset(bm, width):
    """Shut line: pull every border vertex `width` into the panel along the surface (no new faces).
    bmesh inset_region with use_even_offset threw 5 m spikes at the acute corners of the subdivided caps
   ; this move is bounded by `width` by construction."""
    move = {}
    for e in bm.edges:
        if not e.is_boundary or not e.link_faces:
            continue
        f = e.link_faces[0]
        a, b = e.verts
        d = (b.co - a.co)
        if d.length < 1e-9:
            continue
        inward = f.normal.cross(d).normalized()
        if inward.dot(f.calc_center_median() - (a.co + b.co) * 0.5) < 0:
            inward = -inward
        for v in (a, b):
            move.setdefault(v, Vector()).__iadd__(inward)
    for v, m in move.items():
        if m.length > 1e-9:
            v.co += m.normalized() * width


def to_mesh(bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    return me


def solidify(me, thick, inner_key):
    for k in ("paint", "trim", inner_key, inner_key):     # the modifier clamps material_offset to the slots that exist
        me.materials.append(M[k])
    o = bpy.data.objects.new("sol_tmp", me)
    bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new("sol", "SOLIDIFY")
    m.thickness, m.offset, m.use_even_offset = thick, -1.0, False  # even offset threw 5 m spikes at the subdivided cap poles
    m.material_offset, m.material_offset_rim = 2, 2
    m.use_rim = True
    dg = bpy.context.evaluated_depsgraph_get()
    ev = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    bpy.data.objects.remove(o)
    return ev


def finish(me, slot_keys, part_bone, light_id=None, glass=False):
    """Materials, Color 1, UVMap 0/1, deform weights (vertex group 0 = the part's bone), smooth shading."""
    idx = [p.material_index for p in me.polygons]
    me.materials.clear()          # also zeroes every face's material index: restored below, else all trim and inner faces come out as paint
    for k in slot_keys:
        me.materials.append(M[k])
    for p, i in zip(me.polygons, idx):
        p.material_index = min(i, len(slot_keys) - 1)
    bm = bmesh.new()
    bm.from_mesh(me)
    for n in [l.name for l in bm.loops.layers.uv]:
        pass
    for un in ("UVMap 0", "UVMap 1", "UVMap 2"):   # vehglass reads TexCoord2 (measured layout)
        if bm.loops.layers.uv.get(un) is None:
            bm.loops.layers.uv.new(un)
    col = bm.loops.layers.color.get("Color 1") or bm.loops.layers.color.new("Color 1")
    dl = bm.verts.layers.deform.verify()
    # fetch every handle again after adding layers (stale-handle trap)
    uv0 = bm.loops.layers.uv.get("UVMap 0")
    uv1 = bm.loops.layers.uv.get("UVMap 1")
    uv2 = bm.loops.layers.uv.get("UVMap 2")
    col = bm.loops.layers.color.get("Color 1")
    boundary = {v for e in bm.edges if e.is_boundary for v in e.verts} if glass else set()
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        key = slot_keys[min(f.material_index, len(slot_keys) - 1)]
        c = list(COLOR[key])
        if light_id is not None and key == "lights":
            c[3] = light_id / 255.0
        for lp in f.loops:
            co = lp.vert.co
            u, v = (co.y, co.z) if ax == 0 else (co.x, co.z) if ax == 1 else (co.x, co.y)
            lp[uv0].uv = (u * 0.5 + 0.5, v * 0.5 + 0.5)
            if key == "lights":   # mycar_lights.dds: lens colour zones, one quadrant per light kind
                cu, cv = LIGHT_UV[part_bone.split("_")[0]]
                lp[uv0].uv = (cu + ((u * 2.0) % 1.0 - 0.5) * 0.4, cv + ((v * 2.0) % 1.0 - 0.5) * 0.4)
            lp[uv1].uv = (u * 0.5 + 0.5, v * 0.5 + 0.5)
            lp[uv2].uv = (u * 0.5 + 0.5, v * 0.5 + 0.5)
            cc = list(c)
            if glass:
                cc[2] = 1.0 if lp.vert in boundary else 0.0
            lp[col] = cc
        f.smooth = True
    # sharp edges by angle (what auto smooth did): rims, shut lines and arch cuts keep hard corners; Sollumz
    # exports corner normals, so the game sees them too. Without it the paint showed white streaks at every edge.
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.link_faces[0].normal.angle(e.link_faces[1].normal, 0.0) > math.radians(48):
            e.smooth = False
    for v in bm.verts:
        v[dl].clear()
        v[dl][0] = 1.0
    bm.to_mesh(me)
    bm.free()
    for a in list(me.attributes):
        if a.name in ("part", "trim", "crease_edge", "sharp_face") and not a.is_internal:
            try:
                me.attributes.remove(a)
            except RuntimeError:
                pass
    return me


def tris(me):
    return sum(len(p.vertices) - 2 for p in me.polygons) if me else 0


def merge(meshes, name):
    """Join meshes keeping each face's material: one combined material list, indices remapped per source."""
    mats, bm = [], bmesh.new()
    for me in meshes:
        remap = []
        for m in me.materials:
            if m not in mats:
                mats.append(m)
            remap.append(mats.index(m))
        n0 = len(bm.faces)
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        for f in bm.faces[n0:]:
            if remap:
                f.material_index = remap[min(f.material_index, len(remap) - 1)]
    out = bpy.data.meshes.new(name)
    bm.to_mesh(out)
    bm.free()
    for m in mats:
        out.materials.append(m)
    return out


def prim_box(bm, size, loc, bevel=0.0, mat_index=0, rot=None):
    res = bmesh.ops.create_cube(bm, size=1.0)
    vs = res["verts"]
    bmesh.ops.scale(bm, vec=size, verts=vs)
    if rot is not None:
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=rot, verts=vs)
    bmesh.ops.translate(bm, vec=loc, verts=vs)
    faces = list({f for v in vs for f in v.link_faces})
    if bevel > 0:
        geom = list({e for f in faces for e in f.edges})
        r = bmesh.ops.bevel(bm, geom=geom, offset=bevel, segments=2, affect="EDGES", profile=0.5)
        faces = list(set(faces) | set(r["faces"]))
    for f in faces:
        if f.is_valid:
            f.material_index = mat_index
    return [f for f in faces if f.is_valid]


def prim_cyl(bm, r, depth, loc, axis="X", segs=16, mat_index=0):
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=depth)
    rot = {"X": Matrix.Rotation(math.pi / 2, 3, "Y"), "Y": Matrix.Rotation(math.pi / 2, 3, "X"), "Z": Matrix.Identity(3)}[axis]
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=rot, verts=res["verts"])
    bmesh.ops.translate(bm, vec=loc, verts=res["verts"])
    for f in {f for v in res["verts"] for f in v.link_faces}:
        f.material_index = mat_index


def mesh_from_bm(bm, name, sub=0):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if sub:
        o = bpy.data.objects.new("tmp_sub", me)
        bpy.context.scene.collection.objects.link(o)
        m = o.modifiers.new("ss", "SUBSURF")
        m.levels = m.render_levels = sub
        dg = bpy.context.evaluated_depsgraph_get()
        me2 = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(me)
        me = me2
    return me


# ---------------------------------------------------------------- details (interior, mirrors, plate, exhaust)
SEAT = {s: Vector(frag.data.bones["seat_%s_f" % s].head_local) for s in ("dside", "pside")}
STEER = Vector(frag.data.bones["steeringwheel"].head_local)
FRONT_SEC = carshape.section(0.62, PROF)[1]
REAR = carshape.STATIONS[-1]


def interior_mesh(detail):
    bm = bmesh.new()
    sub = 1 if detail == "full" else 0
    bev = 0.03 if detail == "full" else 0.0
    for s, p in SEAT.items():
        base_z = p.z - 0.02
        prim_box(bm, (0.48, 0.52, 0.11), (p.x, p.y + 0.02, base_z), bev)
        prim_box(bm, (0.46, 0.11, 0.62), (p.x, p.y - 0.27, base_z + 0.33), bev, rot=Matrix.Rotation(-0.26, 3, "X"))
        prim_box(bm, (0.26, 0.09, 0.15), (p.x, p.y - 0.37, base_z + 0.72), bev)
    zb = carshape.catmull(PROF["zbelt"], 0.55)
    prim_box(bm, (min(1.62, 2 * FRONT_SEC["w"] - 0.16) if DET2 else 1.62, 0.34, 0.16), (0, 0.58, zb - 0.06), bev)          # dashboard
    prim_box(bm, (0.22, 0.95, 0.16), (0, 0.10, -0.25), bev)              # centre console
    prim_box(bm, (1.70, 0.06, 0.55), (0, -0.78, 0.0), 0.0)               # rear bulkhead
    if DET2:
        prim_box(bm, (1.24, 0.70, 0.04), (0, -1.14, 0.25), 0.0)          # parcel shelf: hides the painted inside of the boot
    me = mesh_from_bm(bm, "interior", sub)
    for p in me.polygons:
        p.material_index = 0
    return me


def steering_mesh(detail):
    bm = bmesh.new()
    segs = 32 if detail == "full" else 12
    res = bmesh.ops.create_circle(bm, cap_ends=False, segments=segs, radius=0.185)
    # tube: sweep a small ring along the circle (torus)
    bm.free()
    bm = bmesh.new()
    R, r = 0.185, 0.018
    rings = []
    for i in range(segs):
        a = 2 * math.pi * i / segs
        ring = []
        for j in range(8):
            b = 2 * math.pi * j / 8
            x = (R + r * math.cos(b)) * math.cos(a)
            z = (R + r * math.cos(b)) * math.sin(a)
            yv = r * math.sin(b)
            ring.append(bm.verts.new((x, yv, z)))
        rings.append(ring)
    for i in range(segs):
        for j in range(8):
            bm.faces.new([rings[i][j], rings[(i + 1) % segs][j], rings[(i + 1) % segs][(j + 1) % 8], rings[i][(j + 1) % 8]])
    prim_cyl(bm, 0.055, 0.06, (0, 0.0, 0), axis="Y", segs=16)
    for a in (math.pi / 2 * 3, math.pi / 6, math.pi - math.pi / 6):
        prim_box(bm, (0.15, 0.025, 0.03), (math.cos(a) * 0.11, 0, math.sin(a) * 0.11), 0.0,
                 rot=Matrix.Rotation(-a, 3, "Y"))
    bmesh.ops.translate(bm, vec=STEER, verts=bm.verts[:])
    return mesh_from_bm(bm, "steer")


def dials_mesh():
    bm = bmesh.new()
    zb = carshape.catmull(PROF["zbelt"], 0.55)
    prim_box(bm, (0.30, 0.01, 0.09), (STEER.x, 0.47, zb + 0.01), 0.0)
    return mesh_from_bm(bm, "dials")


def mirror_mesh(side, detail):
    bm = bmesh.new()
    sec = FRONT_SEC
    x = side * (sec["w"] - (0.07 if DET2 else 0.02))     # set 2: the foot reaches into the door
    z = sec["zbelt"] + 0.07
    bev = 0.025 if detail == "full" else 0.0
    if DET2:     # a foot from the door's shoulder into the housing (the subsurf shrinks small boxes: round 1's mirrors floated)
        prim_box(bm, (0.20, 0.075, 0.075), (x + side * 0.05, 0.60, z - 0.035), 0.012, mat_index=1)
    else:
        prim_box(bm, (0.07, 0.05, 0.035), (x + side * 0.03, 0.60, z - 0.035), 0.0, mat_index=1)   # stalk (trim)
    prim_box(bm, (0.17, 0.10, 0.10), (x + side * 0.12, 0.60, z + 0.02), bev, mat_index=0)    # housing (paint)
    return mesh_from_bm(bm, "mirror", 1 if detail == "full" else 0)


def handle_mesh(side):
    bm = bmesh.new()
    sec = carshape.section(-0.30, PROF)[1]
    prim_box(bm, (0.03, 0.16, 0.025), (side * (sec["w"] - 0.005), -0.30, sec["zbelt"] - 0.07), 0.006, mat_index=1)
    return mesh_from_bm(bm, "handle")


def plate_mesh():
    bm = bmesh.new()
    zb = carshape.catmull(PROF["zb"], REAR)
    py = REAR - (0.030 if DET2 else 0.012)      # set 2: in front of the cap's 2 cm bulge, which hid the plate
    v = [bm.verts.new(p) for p in ((0.26, REAR - 0.012, zb + 0.13), (-0.26, REAR - 0.012, zb + 0.13),
                                   (-0.26, REAR - 0.012, zb + 0.24), (0.26, REAR - 0.012, zb + 0.24))]
    for q in v:
        q.co.y = py
    f = bm.faces.new(v)
    me = mesh_from_bm(bm, "plate")
    return me


def exhaust_mesh(segs):
    bm = bmesh.new()
    zb = carshape.catmull(PROF["zb"], -2.0)
    for x in (-0.42, 0.42):
        prim_cyl(bm, 0.045, 0.24, (x, REAR + 0.10, zb + 0.07), axis="Y", segs=segs)  # tip 2 cm past the tail
    return mesh_from_bm(bm, "exhaust")


def engine_mesh(detail):
    """Engine bay seen with the bonnet open (an empty bay reads as fake): block, cam covers, intake,
    radiator and firewall, all in trim material on the chassis bone."""
    bm = bmesh.new()
    bev = 0.02 if detail == "full" else 0.0
    ey, el = (1.20, 0.56) if DET2 else (1.35, 0.62)                   # set 2: a falling nose needs a block further back
    zt = carshape.catmull(PROF["ztop"], ey + el / 2 if DET2 else 1.35)
    top = zt - 0.06                                                   # stays under the closed bonnet
    prim_box(bm, (0.60, el, max(0.12, top + 0.14)), (0, ey, (top - 0.14) / 2 + 0.0), bev)          # block
    for x in (-0.17, 0.17):
        prim_box(bm, (0.12, el - 0.04, 0.05), (x, ey, top - 0.025), bev)                                    # cam covers
    prim_cyl(bm, 0.07, 0.30, (0, 1.12, top - 0.05), axis="X", segs=16 if detail == "full" else 8)       # intake
    prim_box(bm, (1.10, 0.05, 0.30), (0, 1.92, carshape.catmull(PROF["zb"], 1.92) + 0.22), 0.0)      # radiator
    prim_box(bm, (0.74 if DET2 else 1.30, 0.04, 0.34), (0, 0.80, carshape.catmull(PROF["zbelt"], 0.80) - 0.20), 0.0)   # firewall
    return mesh_from_bm(bm, "engine")


def wheel_mesh(segs, front=True):
    """Tyre + 5-spoke rim around the X axis, outer face at -X (left wheel; the game mirrors it on the right)."""
    bm = bmesh.new()
    W = TIRE_W["f"]
    hw = W / 2
    prof = [(hw * 0.92, 0.245), (hw, 0.29), (hw * 0.88, R_TIRE - 0.004), (hw * 0.6, R_TIRE),
            (-hw * 0.6, R_TIRE), (-hw * 0.88, R_TIRE - 0.004), (-hw, 0.29), (-hw * 0.92, 0.245)]
    rings = []
    for i in range(segs):
        a = 2 * math.pi * i / segs
        rings.append([bm.verts.new((x, r * math.cos(a), r * math.sin(a))) for x, r in prof])
    for i in range(segs):
        for j in range(len(prof) - 1):
            f = bm.faces.new([rings[i][j], rings[i][j + 1], rings[(i + 1) % segs][j + 1], rings[(i + 1) % segs][j]])
            f.material_index = 0
    # rim barrel (inside the bead), face plate and 5 spokes
    prim_cyl(bm, 0.243, W * 0.86, (0, 0, 0), axis="X", segs=segs, mat_index=1)
    prim_cyl(bm, 0.06, 0.05, (-hw * 0.62, 0, 0), axis="X", segs=max(8, segs // 3), mat_index=1)
    for k in range(5):
        a = 2 * math.pi * k / 5
        prim_box(bm, (0.035, 0.05, 0.185), (-hw * 0.6, math.cos(a + math.pi / 2) * 0.13, math.sin(a + math.pi / 2) * 0.13),
                 0.0, mat_index=1, rot=Matrix.Rotation(a, 3, "X"))
    me = mesh_from_bm(bm, "wheel")
    me.materials.clear()
    me.materials.append(M["tire"])
    me.materials.append(M["rim"])
    return me


# ---------------------------------------------------------------- assemble per LOD
PANEL_GAP = {"bonnet": 0.004, "boot": 0.004, "door_dside_f": 0.004, "door_pside_f": 0.004, "bumper_f": 0.003,
             "bumper_r": 0.003}
INNER = {"bodyshell": "interior", "door_dside_f": "interior", "door_pside_f": "interior"}
parts_lod = {}   # part -> level -> mesh
sections = None
for level, (sub, thick, detail, dec) in LEVELS.items():
    ev, info = body_level(level, sub, dec)
    sections = info
    split = split_parts(ev)
    for pname, bm in split.items():
        is_glass = pname.startswith("window") or pname.startswith("windscreen")
        is_light = pname in LIGHT_ID
        if pname in PANEL_GAP and level != "very_low":
            gap_inset(bm, PANEL_GAP[pname])
        if is_glass or is_light:
            for f in bm.faces:
                f.material_index = 0
            if is_glass:
                # pane sits 8 mm inside the body surface, plus an inner pane facing in
                bmesh.ops.translate(bm, vec=(0, 0, 0), verts=[])
                for v in bm.verts:
                    v.co -= v.normal * 0.008
                dup = bmesh.ops.duplicate(bm, geom=bm.faces[:])
                newf = [g for g in dup["geom"] if isinstance(g, bmesh.types.BMFace)]
                bmesh.ops.reverse_faces(bm, faces=newf)
                for v in {v for f in newf for v in f.verts}:
                    v.co -= v.normal * 0.004
                for f in newf:
                    f.material_index = 1
            me = to_mesh(bm, "%s_%s" % (pname, level))
            bm.free()
            keys = ["glass", "glass_in"] if is_glass else ["lights"]
            me = finish(me, keys, pname, LIGHT_ID.get(pname), glass=is_glass)
        else:
            lt = bm.faces.layers.int.get("trim")
            for f in bm.faces:
                f.material_index = 1 if (lt and f[lt]) else 0
            me = to_mesh(bm, "%s_%s" % (pname, level))
            bm.free()
            if thick:
                me = solidify(me, 0.025 if pname != "bodyshell" else 0.02, INNER.get(pname, "shuts"))
            keys = ["paint", "trim", INNER.get(pname, "shuts"), INNER.get(pname, "shuts")]
            me = finish(me, keys, pname)
        parts_lod.setdefault(pname, {})[level] = me
    bpy.data.meshes.remove(ev)
    # details
    if detail != "none":
        me = finish(interior_mesh(detail), ["interior"], "chassis")
        exm = cardetail.exhaust_tips(DCFG, SURF[level], 20 if detail == "full" else 10) if DET2 else exhaust_mesh(16 if detail == "full" else 8)
        ex = merge([finish(exm, ["trim"], "chassis"),
                    finish(engine_mesh(detail), ["trim"], "chassis")], "exhaust_engine")
        parts_lod.setdefault("chassis", {})[level] = merge([me, ex], "chassis_" + level)
        parts_lod.setdefault("steeringwheel", {})[level] = finish(steering_mesh(detail), ["interior"], "steeringwheel")
        if detail == "full":
            parts_lod.setdefault("dials", {})[level] = finish(dials_mesh(), ["dash"], "dials")
        for side, door in ((-1, "door_dside_f"), (1, "door_pside_f")):
            mm = finish(mirror_mesh(side, detail), ["paint", "trim"], door)
            hm = finish(handle_mesh(side), ["paint", "trim"], door)
            parts_lod[door][level] = merge([parts_lod[door][level], mm, hm], "%s_%s" % (door, level))
    else:
        ex = finish(exhaust_mesh(6), ["trim"], "chassis")
        parts_lod.setdefault("chassis", {})[level] = ex
    if DET2:
        for pname, s, end, u0, u1 in cardetail.lens_list(DCFG):
            parts_lod.setdefault(pname, {})[level] = finish(cardetail.lens_mesh(DCFG, SURF[level], s, end, u0, u1, level),
                                                            ["lights"], pname, LIGHT_ID[pname])
        if detail != "none":
            for pname, tm in (("bumper_f", cardetail.front_trim(DCFG, SURF[level], level)), ("bumper_r", cardetail.rear_trim(DCFG, SURF[level]))):
                parts_lod[pname][level] = merge([parts_lod[pname][level], finish(tm, ["trim"], pname)], "%s_%s" % (pname, level))
            jamb = finish(cardetail.jamb_mesh(SURF[level], (0.74, -0.45)), ["trim"], "bodyshell")
            lips = cardetail.lip_mesh(DCFG, SURF[level], WHEELS, ARCH_R, {"very_high": 48, "high": 28}.get(level, 12))
            parts_lod["bodyshell"][level] = merge([parts_lod["bodyshell"][level], finish(lips, ["paint"], "bodyshell"), jamb], "bodyshell_" + level)
    pm = finish(plate_mesh(), ["plate"], "bumper_r")
    parts_lod["bumper_r"][level] = merge([parts_lod["bumper_r"][level], pm], "bumper_r_%s" % level)

# ---------------------------------------------------------------- bones to the new geometry
def centroid(me):
    if not me or not me.vertices:
        return None
    s = Vector()
    for v in me.vertices:
        s += v.co
    return s / len(me.vertices)


def sec(y):
    return carshape.section(y, PROF)[1]


new_pos = {}
for p in ("headlight_l", "headlight_r", "taillight_l", "taillight_r", "brakelight_l", "brakelight_r",
          "indicator_lf", "indicator_rf", "indicator_lr", "indicator_rr", "reversinglight_l", "reversinglight_r"):
    c = centroid(parts_lod.get(p, {}).get("high"))
    if c is not None:
        new_pos[p] = c
s_doorf = sec(0.74)
for side, door, win, handle in ((-1, "door_dside_f", "window_lf", "handle_dside_f"),
                                (1, "door_pside_f", "window_rf", "handle_pside_f")):
    new_pos[door] = Vector((side * (s_doorf["w"] - 0.03), 0.72, s_doorf["zbelt"] - 0.12))
    new_pos[win] = Vector((side * (sec(0.15)["w"] - 0.12), 0.15, sec(0.15)["zbelt"] + 0.12))
    new_pos[handle] = Vector((side * (sec(-0.30)["w"] + 0.01), -0.30, sec(-0.30)["zbelt"] - 0.07))
new_pos["bonnet"] = Vector((0, 0.86, sec(0.86)["ztop"]))
new_pos["boot"] = Vector((0, -1.50, sec(-1.50)["ztop"]))
new_pos["windscreen"] = Vector((0, 0.45, sec(0.45)["ztop"] - 0.05))
new_pos["windscreen_r"] = Vector((0, -1.25, sec(-1.25)["ztop"] - 0.05))
new_pos["bumper_f"] = Vector((0, 2.0, sec(2.0)["zb"] + 0.2))
new_pos["bumper_r"] = Vector((0, -2.05, sec(-2.05)["zb"] + 0.2))
zb_r = carshape.catmull(PROF["zb"], -2.0)
new_pos["exhaust"] = Vector((-0.42, REAR - 0.07, zb_r + 0.07))
new_pos["exhaust_2"] = Vector((0.42, REAR - 0.07, zb_r + 0.07))
if DET2:
    tip_y = cardetail.diffuser_y(DCFG, SURF["high"])
    for n, s in (("exhaust", -1), ("exhaust_2", 1)):
        new_pos[n] = Vector((s * cardetail.TIP_X, tip_y - 0.02, cardetail.TIP_Z))
new_pos["engine"] = Vector((0, 1.35, 0.0))
new_pos["overheat"] = Vector((-0.3, 1.3, sec(1.3)["ztop"] - 0.02))
new_pos["overheat_2"] = Vector((0.3, 1.3, sec(1.3)["ztop"] - 0.02))
new_pos["platelight"] = Vector((0, REAR - 0.01, carshape.catmull(PROF["zb"], REAR) + 0.27))
new_pos["interiorlight"] = Vector((0, -0.1, sec(-0.1)["ztop"] - 0.06))
new_pos["neon_f"] = Vector((0, 1.95, sec(1.95)["zb"] - 0.02))
new_pos["neon_b"] = Vector((0, -2.10, sec(-2.10)["zb"] - 0.02))
for s, n in ((-1, "neon_l"), (1, "neon_r")):
    new_pos[n] = Vector((s * (sec(0.0)["w"] - 0.15), 0.0, sec(0.0)["zb"] - 0.02))
for s, n in ((-1, "slipstream_l"), (1, "slipstream_r")):
    new_pos[n] = Vector((s * sec(-1.17)["w"], -1.17, sec(-1.17)["zbelt"]))
new_pos["dashglow"] = Vector((STEER.x, 0.45, sec(0.55)["zbelt"]))
bpy.context.view_layer.objects.active = frag
bpy.ops.object.mode_set(mode="EDIT")
for n, p in new_pos.items():
    b = frag.data.edit_bones.get(n)
    if b is None:
        continue
    d = b.tail - b.head
    b.head = p
    b.tail = p + d
    man["bones"][n] = [round(x, 3) for x in p]
bpy.ops.object.mode_set(mode="OBJECT")

# ---------------------------------------------------------------- put meshes on the part objects
template = donor_objs.get("bonnet")


def part_object(pname):
    o = donor_objs.get(pname)
    if o is None:
        o = template.copy()
        o.data = template.data.copy()
        o.name = pname
        drawable.users_collection[0].objects.link(o)
        o.parent = drawable
        o.vertex_groups.clear()
        o.vertex_groups.new(name=pname)
        donor_objs[pname] = o
    if [g.name for g in o.vertex_groups] != [pname]:
        o.vertex_groups.clear()
        o.vertex_groups.new(name=pname)
    return o


for pname, lods in parts_lod.items():
    if pname not in frag.data.bones:
        print("WARN no bone for part", pname)
        continue
    o = part_object(pname)
    for lv in LEVELS:
        getattr(o.sz_lods, lv).mesh = lods.get(lv)

    # never assign o.data: it is the ACTIVE LOD level mesh in Sollumz (the add-on's lods.py), so it would overwrite very_high
    man["parts"][pname] = {lv: tris(lods.get(lv)) for lv in LEVELS}

# wheel child mesh (bone-local, the game copies it to every wheel)
wobj = next(o for o in drawable.children if o.name.startswith("wheel_lf"))
for lv, segs in (("very_high", 64), ("high", 40), ("medium", 20), ("low", 12), ("very_low", 8)):
    if DET2:
        wm = cardetail.wheel(R_TIRE, -float(SPEC.get("tire_out", 0.165)), float(SPEC.get("tire_in", 0.12)), segs, lv in ("very_high", "high", "medium"))
        me = mesh_from_bm(wm, "wheel")
        for mk in ("tire", "rim", "tire"):
            me.materials.append(M[mk])
    else:
        me = wheel_mesh(segs)
    bm = bmesh.new()
    bm.from_mesh(me)
    uv0 = bm.loops.layers.uv.get("UVMap 0") or bm.loops.layers.uv.new("UVMap 0")
    uv1 = bm.loops.layers.uv.get("UVMap 1") or bm.loops.layers.uv.new("UVMap 1")
    col = bm.loops.layers.color.get("Color 1") or bm.loops.layers.color.new("Color 1")
    uv0, uv1, col = bm.loops.layers.uv.get("UVMap 0"), bm.loops.layers.uv.get("UVMap 1"), bm.loops.layers.color.get("Color 1")
    for f in bm.faces:
        f.smooth = True
        for lp in f.loops:
            co = lp.vert.co
            ang = math.atan2(co.z, co.y)
            lp[uv0].uv = (ang / (2 * math.pi) + 0.5, co.x * 2 + 0.5)
            lp[uv1].uv = lp[uv0].uv
            lp[col] = COLOR["paint" if DET2 and f.material_index == 1 else "tire"]
    if DET2:
        for e in bm.edges:
            if len(e.link_faces) == 2 and e.link_faces[0].normal.angle(e.link_faces[1].normal, 0.0) > math.radians(40):
                e.smooth = False
    bm.to_mesh(me)
    bm.free()
    getattr(wobj.sz_lods, lv).mesh = me

man["parts"]["wheel_lf.child"] = {lv: tris(getattr(wobj.sz_lods, lv).mesh) for lv in LEVELS}

# Vertex group NAMES live on the Mesh since Blender 3.0 (Object.vertex_groups reads mesh.vertex_group_names), so
# every new LOD mesh needs the bone name itself, else the part is skinned to nothing. bmesh deform index 0 already holds weight 1.0.
_vg = bpy.data.objects.new("vg_tmp", None)
for pname, lods in parts_lod.items():
    for me in {id(m): m for m in lods.values() if m}.values():
        tmpo = bpy.data.objects.new("vg_tmp_m", me)
        tmpo.vertex_groups.clear()   # clear() also drops the weights: add them back for every vertex
        tmpo.vertex_groups.new(name=pname).add(range(len(me.vertices)), 1.0, "REPLACE")
        bpy.data.objects.remove(tmpo)
bpy.data.objects.remove(_vg)

# remove donor meshes that have no new geometry
for n, o in list(donor_objs.items()):
    if n not in parts_lod and not n.startswith("wheel_lf"):
        bpy.data.objects.remove(o)
        donor_objs.pop(n)

# ---------------------------------------------------------------- collision bounds
def bone_inv(name):
    return frag.data.bones[name].matrix_local.inverted()


def hull_mesh(src_meshes, bone, max_faces=120, name="hull"):
    bm = bmesh.new()
    inv = bone_inv(bone)
    for me in src_meshes:
        for v in me.vertices:
            bm.verts.new(inv @ v.co)
    res = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if len(me.polygons) > max_faces:
        o = bpy.data.objects.new("dec_tmp", me)
        bpy.context.scene.collection.objects.link(o)
        d = o.modifiers.new("d", "DECIMATE")
        d.ratio = max_faces / len(me.polygons)
        dg = bpy.context.evaluated_depsgraph_get()
        me2 = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
        bpy.data.objects.remove(o)
        me = me2
    return me


def set_bound_mesh(bname, me):
    o = donor_bounds.get(bname)
    if o is None:
        print("WARN no donor bound for", bname)
        return
    old = o.data
    mats = list(old.materials)
    o.data = me
    me.materials.clear()
    for m in mats[:1]:
        me.materials.append(m)
    for p in me.polygons:
        p.material_index = 0
    man["bounds"][bname] = {"type": o.sollum_type, "faces": len(me.polygons), "mass": round(o.child_properties.mass, 2)}


def window_bound(pname, npts=6, gap=0.009):
    """Game window bounds are two thin parallel polygons following the glass outline (comet2: window_lf 10 verts,
    6 tris; windscreen 12 verts, 8 tris), not a hull. The vehicle-window generator (PyMateria) found no window
    on hull bounds (0 of 4) - it needs this shape."""
    me = parts_lod[pname]["medium"]
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index != 0], context="FACES")
    edges = [e for e in bm.edges if e.is_boundary]
    # walk the longest boundary loop
    adj = {}
    for e in edges:
        a, b = e.verts
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    start = max(adj, key=lambda v: v.co.y)
    loop, prev, cur = [start], None, start
    while True:
        nxt = [v for v in adj[cur] if v is not prev]
        if not nxt or nxt[0] is start or len(loop) > len(adj):
            break
        prev, cur = cur, nxt[0]
        loop.append(cur)
    nrm = Vector()
    for f in bm.faces:
        nrm += f.normal * f.calc_area()
    nrm.normalize()
    pts = [loop[int(i * len(loop) / npts)].co.copy() for i in range(npts)]
    bm.free()
    inv = bone_inv(pname)
    bm = bmesh.new()
    outer = [bm.verts.new(inv @ (p + nrm * gap * 0.5)) for p in pts]
    inner = [bm.verts.new(inv @ (p - nrm * gap * 0.5)) for p in pts]
    for i in range(1, npts - 1):
        bm.faces.new([outer[0], outer[i], outer[i + 1]])
        bm.faces.new([inner[0], inner[i + 1], inner[i]])
    out = bpy.data.meshes.new(pname + ".col")
    bm.to_mesh(out)
    bm.free()
    return out


for p in ("bonnet", "boot", "bumper_f", "bumper_r", "door_dside_f", "door_pside_f"):
    if p in parts_lod and p in donor_bounds:
        set_bound_mesh(p, hull_mesh([parts_lod[p]["medium"]], p, 60, p + ".col"))
for p in ("window_lf", "window_rf", "windscreen", "windscreen_r"):
    if p in parts_lod and p in donor_bounds:
        set_bound_mesh(p, window_bound(p, 5 if p.startswith("window_") else 6))
body_low = [parts_lod[p]["low"] for p in ("bodyshell", "bonnet", "boot", "bumper_f", "bumper_r", "door_dside_f",
                                         "door_pside_f") if p in parts_lod]
set_bound_mesh("chassis", hull_mesh(body_low, "chassis", 120, "chassis.col"))
set_bound_mesh("chassis_lowlod", hull_mesh(body_low, "chassis_lowlod", 60, "chassis_lowlod.col"))
# dummy box: bounding box of the body
pts = [v.co for me in body_low for v in me.vertices]
lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
bm = bmesh.new()
r = bmesh.ops.create_cube(bm, size=1.0)
inv = bone_inv("chassis_dummy")
for v in r["verts"]:
    v.co = inv @ Vector((lo.x if v.co.x < 0 else hi.x, lo.y if v.co.y < 0 else hi.y, lo.z if v.co.z < 0 else hi.z))
me = bpy.data.meshes.new("chassis_dummy.col")
bm.to_mesh(me)
bm.free()
set_bound_mesh("chassis_dummy", me)
for wn in ("wheel_lf", "wheel_rf", "wheel_lr", "wheel_rr"):
    bm = bmesh.new()
    wdt = TIRE_W["f" if wn.endswith("f") else "r"]
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=R_TIRE, radius2=R_TIRE, depth=wdt)
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, "Y"), verts=res["verts"])
    me = bpy.data.meshes.new(wn + ".col")
    bm.to_mesh(me)
    bm.free()
    set_bound_mesh(wn, me)
# faces that really carry the dark trim material (0 = the material slot bug is back: everything painted)
man["trim_faces"] = {p: sum(1 for f in parts_lod[p]["high"].polygons if parts_lod[p]["high"].materials[f.material_index] == M["trim"])
                     for p in ("bumper_f", "bumper_r", "bodyshell")}
man["mass_total"] = round(sum(o.child_properties.mass for o in donor_bounds.values()), 2)

# ---------------------------------------------------------------- lod distances, export
dp = drawable.drawable_properties
dp.lod_dist_high, dp.lod_dist_med, dp.lod_dist_low, dp.lod_dist_vlow = 9998.0, 9998.0, 9998.0, 9998.0  # game value; real distances in vehicles.meta
for lv in LEVELS:
    man["lods"][lv] = sum(v.get(lv, 0) for k, v in man["parts"].items() if k != "wheel_lf.child")
bpy.data.objects.remove(CUTTER)
if WELL:
    bpy.data.objects.remove(WELL)
man["export"] = carkit.export_car(frag, OUT)
json.dump(man, open(os.path.join(OUT, "build_manifest.json"), "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, NAME + ".blend"))
print("BUILD lods", man["lods"], "parts", len(man["parts"]), "bounds", len(man["bounds"]), "mass", man["mass_total"])
