"""weapon-forge: contact sheet of review angles on a neutral studio (Workbench, no bake, headless safe).

Headless (Blender 4.2.3 and 5.x):
  blender -b --factory-startup -t 10 --python-exit-code 1 -P review_shots.py -- --blend model.blend --out sheet.png
      [--objects A B] [--exclude REGEX] [--views front right back left top three_quarter]
      [--mode solid|silhouette|wire|random|material|texture] [--tile 640] [--cols 3] [--bg 0.42]
      [--color 0.72 0.72 0.74] [--pad 1.12] [--persp] [--lens 85] [--keep-tiles]

Live session (runpy keeps __main__ from running):
  ns = runpy.run_path(r"<skill>/scripts/blender/review_shots.py"); result = ns["ReviewShots"]().run(out=r"C:/path/sheet.png")

Views: front back left right top bottom three_quarter back_three_quarter. Default six: front right back left top
three_quarter. Long weapons get portrait tiles, guns landscape. Orthographic fit per view; top is the end-on
cross-section for a weapon that runs along Z. Modes: solid = studio light with cavity and outline, silhouette =
black on white (run it with --tile 160 to judge the 5 percent screen read), wire = black wireframe over solid.
Open the PNG with an image reader; numbers alone never pass. Restores every scene setting it touches.
Prints one line "@@REVIEW_SHOTS {json}" and exits 1 on failure.
"""

import argparse
import json
import math
import os
import re
import shutil
import sys
import tempfile

import bpy
import numpy as np
from mathutils import Vector

MARK = "@@REVIEW_SHOTS "


class ReviewShots:
    DIRS = {
        "front": (0.0, -1.0, 0.0),
        "back": (0.0, 1.0, 0.0),
        "left": (-1.0, 0.0, 0.0),
        "right": (1.0, 0.0, 0.0),
        "top": (0.0, -0.001, 1.0),
        "bottom": (0.0, -0.001, -1.0),
        "three_quarter": (1.0, -1.0, 0.6),
        "back_three_quarter": (-1.0, 1.0, 0.5),
    }
    DEFAULT_VIEWS = ("front", "right", "back", "left", "top", "three_quarter")
    MODES = ("solid", "silhouette", "wire", "random", "material", "texture")
    EXCLUDE = r"(^bound|\.col(\.|$)|_high(\.|$)|^cut|_cut(ter)?s?(\.|$)|^HS_|^QA_|^LD_)"

    def pick(self, names, exclude):
        if names:
            missing = [n for n in names if n not in bpy.data.objects]
            if missing:
                raise KeyError(f"objects not found: {missing}")
            return [bpy.data.objects[n] for n in names]
        rx = re.compile(exclude or self.EXCLUDE, re.I)
        out = []
        for ob in bpy.context.scene.objects:
            if ob.type != "MESH" or rx.search(ob.name) or ob.display_type in ("WIRE", "BOUNDS") or not ob.visible_get():
                continue
            if any(c.name.lower() in ("cutters", "_dev") for c in ob.users_collection):
                continue
            out.append(ob)
        return out

    @staticmethod
    def bounds(obs):
        dg = bpy.context.evaluated_depsgraph_get()
        pts = []
        for ob in obs:
            eo = ob.evaluated_get(dg)
            me = eo.to_mesh()
            try:
                mw = ob.matrix_world
                pts.extend(mw @ v.co for v in me.vertices)
            finally:
                eo.to_mesh_clear()
        if not pts:
            raise ValueError("selected objects have no vertices")
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        return lo, hi, pts

    @staticmethod
    def tile_size(dim, tile):
        horizontal = max(dim.x, dim.y)
        if dim.z >= horizontal * 1.2:
            return int(tile * 2 / 3), tile
        if horizontal >= dim.z * 1.2:
            return tile, int(tile * 2 / 3)
        return tile, tile

    @staticmethod
    def ortho_fit(pts, center, direction, tw, th, pad):
        view = direction.normalized()
        quat = (-view).to_track_quat("-Z", "Y")
        right = quat @ Vector((1.0, 0.0, 0.0))
        up = quat @ Vector((0.0, 1.0, 0.0))
        xs = [(p - center).dot(right) for p in pts]
        ys = [(p - center).dot(up) for p in pts]
        w = max(xs) - min(xs)
        h = max(ys) - min(ys)
        if tw >= th:
            return max(w * pad, h * pad * tw / th, 1e-4)
        return max(h * pad, w * pad * th / tw, 1e-4)

    def style(self, sh, mode, color, notes):
        pairs = {
            "solid": ("STUDIO", "SINGLE", True, True),
            "silhouette": ("FLAT", "SINGLE", False, False),
            "wire": ("STUDIO", "OBJECT", True, True),
            "random": ("STUDIO", "RANDOM", True, True),
            "material": ("STUDIO", "MATERIAL", True, True),
            "texture": ("STUDIO", "TEXTURE", False, True),
        }
        light, ctype, cavity, outline = pairs[mode]
        sh.type = "SOLID"
        for attr, val in (("light", light), ("color_type", ctype), ("show_cavity", cavity), ("show_object_outline", outline),
                          ("show_shadows", False), ("show_xray", False)):
            try:
                setattr(sh, attr, val)
            except (TypeError, AttributeError) as e:
                notes.append(f"{attr}: {e}")
        if mode == "silhouette":
            sh.single_color = (0.0, 0.0, 0.0)
        elif mode in ("solid", "wire"):
            sh.single_color = tuple(color)

    def run(self, blend=None, out="", objects=None, exclude=None, views=None, mode="solid", tile=640, cols=0, bg=None,
            color=(0.72, 0.72, 0.74), pad=1.12, persp=False, lens=85.0, keep_tiles=False, **_):
        if blend:
            bpy.ops.wm.open_mainfile(filepath=blend)
        if mode not in self.MODES:
            raise ValueError(f"mode must be one of {self.MODES}")
        views = list(views or self.DEFAULT_VIEWS)
        for v in views:
            if v not in self.DIRS:
                raise ValueError(f"unknown view {v!r}, use {sorted(self.DIRS)}")
        bpy.context.view_layer.update()
        obs = self.pick(objects, exclude)
        if not obs:
            raise ValueError("nothing to render")
        sc = bpy.context.scene
        out = bpy.path.abspath(out) if out else os.path.join(os.path.dirname(bpy.data.filepath) or os.environ.get("INFRONTOFX_CACHE") or tempfile.gettempdir(), "review_sheet.png")
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        lo, hi, pts = self.bounds(obs)
        center = (lo + hi) * 0.5
        diag = max((hi - lo).length, 1e-4)
        tw, th = self.tile_size(hi - lo, int(tile))
        bgv = bg if bg is not None else (1.0 if mode == "silhouette" else 0.42)
        bgv = bgv / 12.92 if bgv <= 0.04045 else ((bgv + 0.055) / 1.055) ** 2.4

        r = sc.render
        sh = sc.display.shading
        vs = sc.view_settings
        saved = {
            "engine": r.engine, "rx": r.resolution_x, "ry": r.resolution_y, "pct": r.resolution_percentage,
            "path": r.filepath, "film": r.film_transparent, "fmt": r.image_settings.file_format, "cm": r.image_settings.color_mode,
            "camera": sc.camera, "world": sc.world, "aa": sc.display.render_aa,
            "vt": vs.view_transform, "look": vs.look, "exp": vs.exposure, "gam": vs.gamma,
            "sh": {k: getattr(sh, k) for k in ("type", "light", "color_type", "show_cavity", "show_object_outline", "show_shadows", "show_xray", "single_color")},
        }
        saved["sh"]["single_color"] = tuple(saved["sh"]["single_color"])
        hidden = {o: o.hide_render for o in sc.objects}
        temp_objs = []
        cam_data = None
        world = None
        if os.environ.get("INFRONTOFX_CACHE"):
            os.makedirs(os.environ["INFRONTOFX_CACHE"], exist_ok=True)
        tmpdir = tempfile.mkdtemp(prefix="review_", dir=os.environ.get("INFRONTOFX_CACHE") or None)
        notes = []
        paths = []
        try:
            for o in sc.objects:
                o.hide_render = o not in obs
            r.engine = "BLENDER_WORKBENCH"
            r.resolution_x, r.resolution_y, r.resolution_percentage = tw, th, 100
            r.film_transparent = False
            r.image_settings.file_format = "PNG"
            r.image_settings.color_mode = "RGB"
            if hasattr(r.image_settings, "media_type"):
                r.image_settings.media_type = "IMAGE"
                r.image_settings.file_format = "PNG"
            try:
                sc.display.render_aa = "8"
                vs.view_transform = "Standard"
                vs.look = "None"
                vs.exposure = 0.0
                vs.gamma = 1.0
            except (TypeError, AttributeError) as e:
                notes.append(f"view settings: {e}")
            world = bpy.data.worlds.new("QA_World")
            world.color = (bgv, bgv, bgv)
            sc.world = world
            self.style(sh, mode, color, notes)
            if mode == "wire":
                thick = diag * 0.0035
                for ob in obs:
                    w = ob.copy()
                    w.data = ob.data
                    w.modifiers.new("QA_Wire", "WIREFRAME").thickness = thick
                    w.color = (0.0, 0.0, 0.0, 1.0)
                    w.hide_render = False
                    sc.collection.objects.link(w)
                    temp_objs.append(w)

            cam_data = bpy.data.cameras.new("QA_Cam")
            cam = bpy.data.objects.new("QA_Cam", cam_data)
            sc.collection.objects.link(cam)
            temp_objs.append(cam)
            sc.camera = cam
            cam_data.type = "PERSP" if persp else "ORTHO"
            cam_data.lens = lens
            for v in views:
                d = Vector(self.DIRS[v]).normalized()
                if persp:
                    fov = 2.0 * math.atan(cam_data.sensor_width / (2.0 * lens))
                    narrow = 2.0 * math.atan(math.tan(fov / 2.0) * min(tw, th) / max(tw, th))
                    dist = diag * 0.5 / math.sin(narrow / 2.0) * pad
                else:
                    cam_data.ortho_scale = self.ortho_fit(pts, center, d, tw, th, pad)
                    dist = diag * 2.0
                cam_data.clip_start = max(0.001, dist - diag * 1.2)
                cam_data.clip_end = dist + diag * 1.2
                cam.location = center + d * dist
                cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
                p = os.path.join(tmpdir, f"{v}.png")
                r.filepath = p
                bpy.ops.render.render(write_still=True)
                paths.append(p)

            tiles = []
            for p in paths:
                im = bpy.data.images.load(p, check_existing=False)
                buf = np.empty(im.size[0] * im.size[1] * 4, dtype=np.float32)
                im.pixels.foreach_get(buf)
                tiles.append(buf.reshape(im.size[1], im.size[0], 4))
                bpy.data.images.remove(im)
            n = len(tiles)
            ncols = cols if cols > 0 else (n if n <= 3 else 3)
            nrows = math.ceil(n / ncols)
            gap = 4
            sw = ncols * tw + (ncols + 1) * gap
            shh = nrows * th + (nrows + 1) * gap
            sheet = np.empty((shh, sw, 4), dtype=np.float32)
            sheet[:] = (0.12, 0.12, 0.12, 1.0)
            for i, t in enumerate(tiles):
                rr, cc = i // ncols, i % ncols
                y0 = shh - gap - (rr + 1) * th - rr * gap
                x0 = gap + cc * (tw + gap)
                sheet[y0:y0 + th, x0:x0 + tw] = t
            im = bpy.data.images.new("QA_Sheet", sw, shh, alpha=True)
            im.pixels.foreach_set(sheet.ravel())
            im.filepath_raw = out
            im.file_format = "PNG"
            im.save()
            bpy.data.images.remove(im)
            kept = []
            if keep_tiles:
                stem = os.path.splitext(out)[0]
                for v, p in zip(views, paths):
                    dst = f"{stem}_{v}.png"
                    shutil.copyfile(p, dst)
                    kept.append(dst)
        finally:
            for o in temp_objs:
                data = o.data if o.type == "CAMERA" else None
                bpy.data.objects.remove(o)
                if data is not None:
                    bpy.data.cameras.remove(data)
            for o, h in hidden.items():
                o.hide_render = h
            r.engine, r.resolution_x, r.resolution_y = saved["engine"], saved["rx"], saved["ry"]
            r.resolution_percentage, r.filepath, r.film_transparent = saved["pct"], saved["path"], saved["film"]
            r.image_settings.file_format, r.image_settings.color_mode = saved["fmt"], saved["cm"]
            sc.camera = saved["camera"]
            sc.world = saved["world"]
            if world is not None:
                bpy.data.worlds.remove(world)
            try:
                sc.display.render_aa = saved["aa"]
                vs.view_transform, vs.look, vs.exposure, vs.gamma = saved["vt"], saved["look"], saved["exp"], saved["gam"]
            except (TypeError, AttributeError):
                pass
            for k, val in saved["sh"].items():
                try:
                    setattr(sh, k, val)
                except (TypeError, AttributeError):
                    pass
            shutil.rmtree(tmpdir, ignore_errors=True)
        return {
            "ok": True,
            "sheet": out,
            "size": [sw, shh],
            "layout": f"{ncols}x{nrows}",
            "tile": [tw, th],
            "views": views,
            "mode": mode,
            "objects": [o.name for o in obs],
            "dims": [round(v, 4) for v in (hi - lo)],
            "kept": kept,
            "notes": notes,
        }


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="weapon-forge review contact sheet")
    p.add_argument("--blend", default=None)
    p.add_argument("--out", default="")
    p.add_argument("--objects", nargs="*", default=None)
    p.add_argument("--exclude", default=None)
    p.add_argument("--views", nargs="*", default=None, choices=sorted(ReviewShots.DIRS))
    p.add_argument("--mode", default="solid", choices=ReviewShots.MODES)
    p.add_argument("--tile", type=int, default=640)
    p.add_argument("--cols", type=int, default=0)
    p.add_argument("--bg", type=float, default=None)
    p.add_argument("--color", type=float, nargs=3, default=(0.72, 0.72, 0.74))
    p.add_argument("--pad", type=float, default=1.12)
    p.add_argument("--persp", action="store_true")
    p.add_argument("--lens", type=float, default=85.0)
    p.add_argument("--keep-tiles", action="store_true")
    args = p.parse_args(argv)
    try:
        data = ReviewShots().run(**vars(args))
        code = 0
    except Exception as e:
        data = {"ok": False, "error": f"{type(e).__name__}: {e}"}
        code = 1
    print(MARK + json.dumps(data, separators=(",", ":"), default=str), flush=True)
    if code:
        sys.exit(code)


if __name__ == "__main__":
    main()
