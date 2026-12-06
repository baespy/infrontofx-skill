"""weapon-forge: build, apply or remove a hard-surface modifier stack: Mirror, Booleans, Bevel, Weighted Normal.

Headless (Blender 4.2.3 and 5.x):
  blender -b --factory-startup -t 10 --python-exit-code 1 -P hardsurface_stack.py -- --blend model.blend --objects Body
      [--preset cnc|blade|toy|brick] [--width-mm 1.8] [--segments 3] [--angle 30] [--profile 0.55] [--limit angle|weight]
      [--mirror X|Y|Z] [--mirror-object NAME] [--cutters A B] [--cutters-collection Cutters] [--adders-collection Adders]
      [--solver EXACT|FLOAT|MANIFOLD|FAST] [--triangulate] [--apply] [--remove] [--force] [--save out.blend]

Live session (runpy keeps __main__ from running):
  ns = runpy.run_path(r"<skill>/scripts/blender/hardsurface_stack.py")
  result = ns["HardSurfaceStack"]().run(objects=["Body"], preset="cnc", cutters=["Cut_Hole"])

Presets follow the bevel radii of universal-sculpt-craft.md: cnc 1.8 mm x3 segments (cast, CNC, mecha, guns), blade
1.0 mm x2, toy 4.0 mm x4, brick 0.55 mm x1. Modifiers are named HS_*; re-running replaces them, --remove deletes them.
Cutters live in the Cutters collection (WIRE display, hidden in render), adders in Adders (union). Cutters named with
--cutters are moved into the collection; nothing is ever deleted. The Boolean solver falls back to what the running
Blender has (4.2: EXACT or FAST, 4.5+: MANIFOLD, 5.x: FLOAT). --apply bakes only HS_ modifiers in order, cleans the
result (merge 0.02 mm, dissolve degenerate, drop loose) and only then applies Weighted Normal and Triangulate so the
custom normals stay last; it refuses other modifiers or shape keys unless --force. A mirrored half must be open at
the mirror plane (delete the faces on it). Do not use on sculpt-forge SDF output: custom normals must stay last there
(a mesh that already has custom normals is refused unless --force). Scale must be applied: widths are object-space metres.
Prints one line "@@HS_STACK {json}" and exits 1 on failure.
"""

import argparse
import json
import math
import sys

import bmesh
import bpy

MARK = "@@HS_STACK "
PREFIX = "HS_"


class HardSurfaceStack:
    PRESETS = {
        "cnc": {"mm": 1.8, "segments": 3, "profile": 0.55, "angle": 30.0},
        "blade": {"mm": 1.0, "segments": 2, "profile": 0.5, "angle": 30.0},
        "toy": {"mm": 4.0, "segments": 4, "profile": 0.5, "angle": 40.0},
        "brick": {"mm": 0.55, "segments": 1, "profile": 0.5, "angle": 38.0},
    }
    SOLVERS = {"EXACT": ("EXACT",), "FLOAT": ("FLOAT", "FAST"), "FAST": ("FAST", "FLOAT"), "MANIFOLD": ("MANIFOLD", "EXACT")}

    @staticmethod
    def ctx(ob):
        return bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob], selected_editable_objects=[ob])

    @staticmethod
    def tris(ob, evaluated=True):
        if evaluated:
            eo = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
            me = eo.to_mesh()
            try:
                me.calc_loop_triangles()
                return len(me.loop_triangles), len(me.vertices)
            finally:
                eo.to_mesh_clear()
        me = ob.data
        me.calc_loop_triangles()
        return len(me.loop_triangles), len(me.vertices)

    def ensure_collection(self, name, create):
        col = bpy.data.collections.get(name)
        if col is None:
            if not create:
                return None
            col = bpy.data.collections.new(name)
        scene_root = bpy.context.scene.collection
        if col not in list(scene_root.children_recursive):
            scene_root.children.link(col)
        return col

    @staticmethod
    def flag_operand(ob):
        ob.display_type = "WIRE"
        ob.hide_render = True
        ob.visible_shadow = False

    def operands(self, names, col_name, create):
        col = self.ensure_collection(col_name, create and bool(names))
        if col is None:
            return None, []
        for n in names or []:
            if n not in bpy.data.objects:
                raise KeyError(f"object not found: {n}")
            ob = bpy.data.objects[n]
            if ob not in list(col.objects):
                for old in list(ob.users_collection):
                    old.objects.unlink(ob)
                col.objects.link(ob)
        objs = [o for o in col.objects if o.type == "MESH"]
        for o in objs:
            self.flag_operand(o)
        return col, objs

    def set_solver(self, mod, solver, notes):
        for cand in self.SOLVERS[solver]:
            try:
                mod.solver = cand
                msg = f"solver {solver} unavailable here, using {cand}"
                if cand != solver and msg not in notes:
                    notes.append(msg)
                return cand
            except TypeError:
                continue
        raise ValueError(f"no boolean solver among {self.SOLVERS[solver]}")

    def add_boolean(self, ob, name, col, operation, solver, notes):
        mod = ob.modifiers.new(name, "BOOLEAN")
        mod.operand_type = "COLLECTION"
        mod.collection = col
        mod.operation = operation
        used = self.set_solver(mod, solver, notes)
        return mod, used

    def strip(self, ob):
        removed = [m.name for m in ob.modifiers if m.name.startswith(PREFIX)]
        for name in removed:
            ob.modifiers.remove(ob.modifiers[name])
        return removed

    def build(self, ob, cfg, cut_col, cutters, add_col, adders, notes):
        rec = {}
        self.strip(ob)
        me = ob.data
        if me.has_custom_normals and not cfg["force"]:
            raise ValueError(f"{ob.name} has custom normals (sculpt-forge output?), Weighted Normal would overwrite them, use --force to continue")
        sharp = me.attributes.get("sharp_face")
        if sharp is not None:
            me.attributes.remove(sharp)
        me.update()
        scale = max(abs(v) for v in ob.scale)
        if abs(scale - 1.0) > 1e-4 or min(ob.scale) < 0:
            notes.append(f"{ob.name}: scale {tuple(round(v, 3) for v in ob.scale)} is not applied, apply it before the stack")
        width = cfg["mm"] / 1000.0 / max(scale, 1e-6)
        rec["tris_base"] = self.tris(ob, evaluated=False)[0]
        if cfg["mirror"]:
            mir = ob.modifiers.new(PREFIX + "Mirror", "MIRROR")
            mir.use_axis = ("X" in cfg["mirror"], "Y" in cfg["mirror"], "Z" in cfg["mirror"])
            mir.use_clip = True
            mir.use_mirror_merge = True
            mir.merge_threshold = 1e-4
            if cfg["mirror_object"]:
                mir.mirror_object = bpy.data.objects[cfg["mirror_object"]]
        if adders:
            _, used = self.add_boolean(ob, PREFIX + "Add", add_col, "UNION", cfg["solver"], notes)
            rec["adders"] = [o.name for o in adders if o is not ob]
        if cutters:
            _, used = self.add_boolean(ob, PREFIX + "Cut", cut_col, "DIFFERENCE", cfg["solver"], notes)
            rec["cutters"] = [o.name for o in cutters if o is not ob]
            rec["solver"] = used
        bev = ob.modifiers.new(PREFIX + "Bevel", "BEVEL")
        bev.affect = "EDGES"
        bev.width = width
        bev.segments = cfg["segments"]
        bev.profile = cfg["profile"]
        bev.limit_method = "WEIGHT" if cfg["limit"] == "weight" else "ANGLE"
        bev.angle_limit = math.radians(cfg["angle"])
        bev.use_clamp_overlap = True
        bev.harden_normals = True
        bev.miter_outer = "MITER_ARC"
        wn = ob.modifiers.new(PREFIX + "WeightedNormal", "WEIGHTED_NORMAL")
        wn.mode = "FACE_AREA"
        wn.weight = 50
        wn.keep_sharp = True
        if cfg["triangulate"]:
            tri = ob.modifiers.new(PREFIX + "Triangulate", "TRIANGULATE")
            tri.keep_custom_normals = True
            tri.quad_method = "BEAUTY"
            tri.ngon_method = "BEAUTY"
        bpy.context.view_layer.update()
        rec["bevel_mm"] = round(cfg["mm"], 3)
        rec["segments"] = cfg["segments"]
        rec["tris_final"], rec["verts_final"] = self.tris(ob)
        if rec["tris_final"] == 0:
            raise ValueError(f"{ob.name}: the stack evaluates to an empty mesh, check the cutters")
        rec["stack"] = [m.name for m in ob.modifiers]
        return rec

    def apply(self, ob, force):
        others = [m.name for m in ob.modifiers if not m.name.startswith(PREFIX)]
        if others and not force:
            raise ValueError(f"{ob.name} has other modifiers {others}, apply or remove them first or use --force")
        if ob.data.shape_keys and not force:
            raise ValueError(f"{ob.name} has shape keys, topology changes would destroy them")
        if ob.data.users > 1:
            ob.data = ob.data.copy()
        names = [m.name for m in ob.modifiers if m.name.startswith(PREFIX)]
        tail_names = (PREFIX + "WeightedNormal", PREFIX + "Triangulate")
        applied = []
        cleaned = {}
        for name in [n for n in names if n not in tail_names]:
            applied.append(self.apply_one(ob, name))
        cleaned = self.cleanup(ob)
        for name in [n for n in names if n in tail_names]:
            applied.append(self.apply_one(ob, name))
        return applied, cleaned

    def apply_one(self, ob, name):
        with self.ctx(ob):
            res = bpy.ops.object.modifier_apply(modifier=name)
        return name if res == {"FINISHED"} else f"FAILED:{name}"

    @staticmethod
    def cleanup(ob):
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        v0, f0 = len(bm.verts), len(bm.faces)
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=2e-5)
        bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges[:])
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
        out = {"verts": v0 - len(bm.verts), "faces": f0 - len(bm.faces)}
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.update()
        return out

    def run(self, blend=None, objects=None, preset="cnc", width_mm=None, segments=None, angle=None, profile=None, limit="angle",
            mirror="", mirror_object=None, cutters=None, cutters_collection="Cutters", adders_collection="Adders",
            solver="EXACT", triangulate=False, apply=False, remove=False, force=False, **_):
        if blend:
            bpy.ops.wm.open_mainfile(filepath=blend)
        if preset not in self.PRESETS:
            raise ValueError(f"preset must be one of {sorted(self.PRESETS)}")
        base = self.PRESETS[preset]
        cfg = {
            "mm": width_mm if width_mm else base["mm"],
            "segments": segments if segments else base["segments"],
            "profile": profile if profile is not None else base["profile"],
            "angle": angle if angle is not None else base["angle"],
            "limit": limit,
            "mirror": (mirror or "").upper(),
            "mirror_object": mirror_object,
            "solver": solver,
            "triangulate": triangulate,
            "force": force,
        }
        if bpy.context.object and bpy.context.object.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        notes = []
        cut_col, cut_objs = self.operands(cutters, cutters_collection, True)
        add_col, add_objs = self.operands(None, adders_collection, False)
        operand_set = {o.name for o in cut_objs} | {o.name for o in add_objs}
        if objects:
            missing = [n for n in objects if n not in bpy.data.objects]
            if missing:
                raise KeyError(f"objects not found: {missing}")
            targets = [bpy.data.objects[n] for n in objects]
        else:
            targets = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.select_get() and o.name not in operand_set]
        targets = [o for o in targets if o.name not in operand_set]
        if not targets:
            raise ValueError("no target objects, pass --objects")
        report = {}
        for ob in targets:
            if ob.type != "MESH":
                raise ValueError(f"{ob.name} is not a mesh")
            if remove:
                report[ob.name] = {"removed": self.strip(ob)}
                continue
            rec = self.build(ob, cfg, cut_col, cut_objs, add_col, add_objs, notes)
            if apply:
                rec["applied"], rec["cleaned"] = self.apply(ob, force)
                rec["tris_applied"] = self.tris(ob, evaluated=False)[0]
                rec["custom_normals"] = ob.data.has_custom_normals
            report[ob.name] = rec
        return {"ok": True, "preset": preset, "blender": bpy.app.version_string, "objects": report, "notes": notes}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="weapon-forge hard-surface modifier stack")
    p.add_argument("--blend", default=None)
    p.add_argument("--objects", nargs="*", default=None)
    p.add_argument("--preset", default="cnc", choices=sorted(HardSurfaceStack.PRESETS))
    p.add_argument("--width-mm", type=float, default=None)
    p.add_argument("--segments", type=int, default=None)
    p.add_argument("--angle", type=float, default=None)
    p.add_argument("--profile", type=float, default=None)
    p.add_argument("--limit", default="angle", choices=["angle", "weight"])
    p.add_argument("--mirror", default="")
    p.add_argument("--mirror-object", default=None)
    p.add_argument("--cutters", nargs="*", default=None)
    p.add_argument("--cutters-collection", default="Cutters")
    p.add_argument("--adders-collection", default="Adders")
    p.add_argument("--solver", default="EXACT", choices=sorted(HardSurfaceStack.SOLVERS))
    p.add_argument("--triangulate", action="store_true")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--remove", action="store_true")
    p.add_argument("--force", action="store_true")
    p.add_argument("--save", default=None)
    args = p.parse_args(argv)
    try:
        data = HardSurfaceStack().run(**vars(args))
        if args.save:
            bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath(args.save))
            data["saved"] = args.save
        code = 0
    except Exception as e:
        data = {"ok": False, "error": f"{type(e).__name__}: {e}"}
        code = 1
    print(MARK + json.dumps(data, separators=(",", ":"), default=str), flush=True)
    if code:
        sys.exit(code)


if __name__ == "__main__":
    main()
