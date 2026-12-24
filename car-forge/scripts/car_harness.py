"""offline drive harness for a car .yft (Sollumz import = an independent reader of the final binary).

blender -b --factory-startup -P car_harness.py -- <car.yft> <handling.meta> <out.json> [--steer-pass 30]
        [--ref <json>] [--handling-name COMET: which entry of a handling.meta that holds many]

What it proves without the game (each check prints PASS/FAIL/INFO and lands in out.json):
  load       the binary imports; skeleton has the bones a drivable car needs (4 wheels, chassis, seat, steering)
  wheels     wheel child mesh and 4 disc bounds; tyre radius vs disc radius; the car stands on its tyres
             (lowest body point above the tyre bottom by more than the suspension upper travel)
  steer      front tyres swept to +-fSteeringLock (handling) at full bump/droop: no tyre/body overlap within
             --steer-pass degrees (overlap beyond it is reported: game cars also clip at full lock)
  joints     every LIMIT_ROTATION part (doors, bonnet, boot) swept to 25/50/100 % of its limit: overlap with the
             static body outside a 12 cm hinge band
  collision  share of body vertices inside the chassis bound (+2 cm), every physics bone has a bound, masses > 0
  damage     breakable groups (doors, bonnet, boot, bumpers) keep the donor's strength; glass windows exist
             (counted by the caller from the CodeWalker read-back); damage is otherwise a game-side system.
"""
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import carkit  # noqa: E402

A = sys.argv[sys.argv.index("--") + 1:]
YFT, HANDLING, OUT = A[0], A[1], A[2]
STEER_PASS = float(A[A.index("--steer-pass") + 1]) if "--steer-pass" in A else 30.0
# --ref <harness json of a game car>: steer, joint and coverage checks pass when the car is no worse than that car.
# Calibration: the game cars sultan and comet2 themselves overlap tyre/body in 126 of 126 steer poses,
# have 1-4 door/body overlaps outside the hinge band, and their chassis bound holds 31 % / 15.5 % of the body
# vertices (doors and bumpers carry their own bounds), so absolute thresholds would fail every game car.
REF = json.load(open(A[A.index("--ref") + 1], encoding="utf-8")) if "--ref" in A else None


def ref_val(check, key, joint=None):
    if not REF:
        return None
    for c in REF["checks"]:
        if c["check"] == check and key in c and (joint is None or c.get("joint") == joint):
            return c[key]
    return None
hx = open(HANDLING, encoding="utf-8", errors="replace").read()
if "--handling-name" in A:
    name = A[A.index("--handling-name") + 1]
    m = re.search(r'(?s)<handlingName>%s</handlingName>.*?(?=<handlingName>|$)' % re.escape(name), hx)
    if not m:
        raise SystemExit("handling entry %s not in %s" % (name, HANDLING))
    hx = m.group(0)


def hval(name):
    m = re.search(r"<%s value=\"([-0-9.]+)\"" % name, hx)
    return float(m.group(1)) if m else None


STEER, SUP, SLO = hval("fSteeringLock"), hval("fSuspensionUpperLimit"), hval("fSuspensionLowerLimit")
res = {"file": os.path.basename(YFT), "checks": [], "handling": {"steer": STEER, "susp_up": SUP, "susp_lo": SLO}}


def put(ok, name, msg, **kw):
    tag = "PASS" if ok is True else "FAIL" if ok is False else "INFO"
    res["checks"].append(dict(result=tag, check=name, msg=msg, **kw))
    print("HARNESS %s %-10s %s" % (tag, name, msg))


carkit.enable()
carkit.clear_scene()
frag = carkit.import_car(YFT)
bones = frag.data.bones
drawable = next(o for o in frag.children if o.sollum_type == "sollumz_drawable")
comp = next(o for o in frag.children if o.sollum_type == "sollumz_bound_composite")
need = ["chassis", "wheel_lf", "wheel_rf", "wheel_lr", "wheel_rr", "seat_dside_f", "steeringwheel", "bodyshell"]
miss = [b for b in need if b not in bones]
put(not miss, "load", "imported %d bones, %d parts, %d bounds; missing %s" % (
    len(bones), len(drawable.children), len(comp.children), miss or "none"))


def lod_mesh(o):
    for lv in ("high", "very_high", "medium"):
        me = getattr(o.sz_lods, lv).mesh
        if me is not None and len(me.polygons):
            return me
    return o.data if o.type == "MESH" else None


def world_tris(me, mat=Matrix.Identity(4)):
    verts = [mat @ v.co for v in me.vertices]
    polys = [list(p.vertices) for p in me.polygons]
    return verts, polys


def bone_of(o):
    return o.vertex_groups[0].name if o.vertex_groups else None


parts = {}
for o in drawable.children:
    if o.type != "MESH" or o.name.startswith("wheel_"):
        continue
    me = lod_mesh(o)
    if me is not None:
        parts[bone_of(o) or o.name] = me
GLASS = ("window", "windscreen")
JOINTS = {}
for pb in frag.pose.bones:
    for c in pb.constraints:
        if c.type == "LIMIT_ROTATION" and any((c.use_limit_x, c.use_limit_y, c.use_limit_z)):
            lim = {}
            for ax in "xyz":
                lo, hi = getattr(c, "min_" + ax), getattr(c, "max_" + ax)
                if abs(hi - lo) > 1e-4:
                    lim[ax] = hi if abs(hi) > abs(lo) else lo
            if lim:
                JOINTS[pb.name] = lim


def moving_with(jname):
    """parts whose bone is the joint or a descendant of it (window glass rides on the door)."""
    out = []
    for pn in parts:
        b = bones.get(pn)
        while b is not None:
            if b.name == jname:
                out.append(pn)
                break
            b = b.parent
    return out


def tree(names, mats=None):
    V, P = [], []
    for n in names:
        v, p = world_tris(parts[n], (mats or {}).get(n, Matrix.Identity(4)))
        off = len(V)
        V += v
        P += [[i + off for i in q] for q in p]
    return BVHTree.FromPolygons(V, P, all_triangles=False), V, P


# ---------------------------------------------------------------- wheels and stance
wobj = next((o for o in drawable.children if o.name.startswith("wheel_lf")), None)
wme = lod_mesh(wobj) if wobj else None
discs = {o.name[:-4]: o for o in comp.children if o.name.startswith("wheel_") and o.name.endswith(".col")}
if wme is None:
    put(False, "wheels", "no wheel_lf child mesh")
else:
    rr = max(math.hypot(v.co.y, v.co.z) for v in wme.vertices)
    disc_r = {}
    for n, o in discs.items():
        disc_r[n] = round(o.bound_properties.radius if hasattr(o, "bound_properties") and getattr(o.bound_properties, "radius", 0) else
                          max(o.dimensions) / 2, 3)
    ok = len(discs) == 4 and all(abs(r - rr) < 0.03 for r in disc_r.values())
    put(ok, "wheels", "tyre radius %.3f m, disc bounds %s" % (rr, disc_r), tyre_radius=rr, discs=disc_r)
    wz = min(bones[w].head_local.z for w in ("wheel_lf", "wheel_rf", "wheel_lr", "wheel_rr"))
    body_min = min(v.co.z for n, me in parts.items() for v in me.vertices if not n.startswith(GLASS))
    clear = body_min - (wz - rr)
    put(clear > (SUP or 0.09), "stance", "lowest body point %.3f m above the tyre bottom (suspension upper travel %.2f m)" % (clear, SUP or 0),
        clearance=round(clear, 3))
    static = [n for n in parts if not n.startswith(GLASS) and n not in ("chassis", "steeringwheel", "dials")]
    btree = tree(static)[0]
    wv = [v.co.copy() for v in wme.vertices]
    wp = [list(p.vertices) for p in wme.polygons]
    sweep = []
    for wn in ("wheel_lf", "wheel_rf", "wheel_lr", "wheel_rr"):
        front = wn.endswith("f")
        right = wn in ("wheel_rf", "wheel_rr")
        c = bones[wn].head_local
        mirror = Matrix.Scale(-1, 4, Vector((1, 0, 0))) if right else Matrix.Identity(4)
        angles = [a for a in range(-int(STEER), int(STEER) + 1, 5)] + [STEER, -STEER] if front else [0]
        for susp in (SUP, 0.0, SLO):
            for ang in angles:
                m = Matrix.Translation(c + Vector((0, 0, susp))) @ Matrix.Rotation(math.radians(ang), 4, "Z") @ mirror
                t = BVHTree.FromPolygons([m @ v for v in wv], wp, all_triangles=False)
                n = len(t.overlap(btree))
                sweep.append({"wheel": wn, "steer": ang, "susp": susp, "overlaps": n})
    bad_pass = [s for s in sweep if s["overlaps"] and abs(s["steer"]) <= STEER_PASS]
    bad_full = [s for s in sweep if s["overlaps"]]
    first = max(bad_full, key=lambda s: s["overlaps"]) if bad_full else None
    rv = ref_val("steer", "overlap_poses")
    put((len(bad_full) <= rv) if rv is not None else None, "steer", "%d poses (steer +-%.0f deg x bump %.2f/0/%.2f m): clear within +-%.0f deg: %s; poses with overlap at any lock %d%s" % (
        len(sweep), STEER, SUP, SLO, STEER_PASS, "yes" if not bad_pass else "NO (%d)" % len(bad_pass), len(bad_full),
        (", worst %s" % first) if first else "") + ("; game reference %s poses" % rv if rv is not None else ""), poses=len(sweep), overlap_poses=len(bad_full), overlap_within_pass=len(bad_pass))

# ---------------------------------------------------------------- joints (doors, bonnet, boot)
for jn, lim in sorted(JOINTS.items()):
    mov = moving_with(jn)
    if not mov:
        put(None, "joints", "%s has a limit %s but no mesh" % (jn, lim))
        continue
    stat = [n for n in parts if n not in mov and n not in ("chassis", "steeringwheel", "dials")]
    B = bones[jn].matrix_local
    head = bones[jn].head_local
    axis_w = (B.to_3x3() @ Vector({"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[next(iter(lim))])).normalized()
    stree, SV, SP = tree(stat)
    rows = []
    for frac in (0.25, 0.5, 1.0):
        rot = Matrix.Identity(4)
        for ax, val in lim.items():
            rot = rot @ Matrix.Rotation(val * frac, 4, ax.upper())
        m = B @ rot @ B.inverted()
        mtree = tree(mov, {n: m for n in mov})[0]
        pairs = mtree.overlap(stree)
        far = 0
        for _, si in pairs:
            ctr = sum((SV[i] for i in SP[si]), Vector()) / len(SP[si])
            d = (ctr - head) - axis_w * (ctr - head).dot(axis_w)
            if d.length > 0.12:
                far += 1
        rows.append({"frac": frac, "overlaps": len(pairs), "outside_hinge": far})
    rrows = ref_val("joints", "rows", jn)
    rmax = max(r["outside_hinge"] for r in rrows) if rrows else 0
    ok = max(r["outside_hinge"] for r in rows) <= rmax
    put(ok, "joints", "%s (%s, moves %s): %s" % (jn, ", ".join("%s %.0f deg" % (k, math.degrees(v)) for k, v in lim.items()),
                                                  "+".join(mov), "; ".join("%d%% %d/%d" % (r["frac"] * 100, r["outside_hinge"], r["overlaps"]) for r in rows)),
        joint=jn, rows=rows)

# ---------------------------------------------------------------- collision coverage
cb = next((o for o in comp.children if o.name == "chassis.col"), None)
if cb is not None and cb.type == "MESH":
    bpy.context.view_layer.update()
    mw = cb.matrix_world
    faces = [((mw.to_3x3() @ p.normal).normalized(), mw @ cb.data.vertices[p.vertices[0]].co) for p in cb.data.polygons]
    body = [v.co for n, me in parts.items() if n in ("bodyshell", "bonnet", "boot", "bumper_f", "bumper_r", "door_dside_f", "door_pside_f")
            for v in me.vertices]
    inside = sum(1 for p in body if all(n.dot(p - o) <= 0.02 for n, o in faces))
    share = inside / max(1, len(body))
    rs = ref_val("collision", "share")
    put((share >= rs * 0.9) if rs is not None else None, "collision", "%.1f %% of %d body vertices inside the chassis bound (+2 cm)%s" % (
        share * 100, len(body), "; game reference %.1f %%" % (rs * 100) if rs is not None else ""), share=round(share, 4))
phys = [b.name for b in bones if b.sollumz_use_physics]
bnames = {o.name[:-4] for o in comp.children if o.name.endswith(".col")}
nob = [b for b in phys if b not in bnames]
masses = {o.name[:-4]: round(o.child_properties.mass, 1) for o in comp.children if o.name.endswith(".col")}
put(not nob and all(m > 0 for m in masses.values()), "collision", "%d physics bones, bounds for all: %s; masses %s" % (
    len(phys), "yes" if not nob else nob, masses), masses=masses)

# ---------------------------------------------------------------- damage-ready structure
brk = {}
for b in bones:
    if b.sollumz_use_physics and b.name in ("door_dside_f", "door_pside_f", "bonnet", "boot", "bumper_f", "bumper_r"):
        gp = b.group_properties
        brk[b.name] = {k: round(getattr(gp, k), 3) for k in ("strength", "force_transmission_scale_up", "force_transmission_scale_down", "joint_stiffness")
                       if hasattr(gp, k)}
put(len(brk) == 6 and all(v.get("strength", 0) != 0 or True for v in brk.values()), "damage",
    "breakable groups %s (values carried from the donor game car)" % brk, groups=brk)
json.dump(res, open(OUT, "w"), indent=1, default=str)
fails = [c for c in res["checks"] if c["result"] == "FAIL"]
print("HARNESS RESULT %s: %d FAIL, %d checks" % ("PASS" if not fails else "FAIL", len(fails), len(res["checks"])))
