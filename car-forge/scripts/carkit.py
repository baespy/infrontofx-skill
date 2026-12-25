"""car kit: Blender-side helpers for GTA V vehicle fragments (.yft) with Sollumz 2.8.x, headless.

Import this inside `blender -b --factory-startup -P <script>` (sys.path must hold this folder).

- enable(): turns Sollumz on and applies patch_link_cg().
- patch_link_cg(): Sollumz 2.8.3 computes physics link centres of gravity with the group index *within a link*
  (yft/yftexport_io.py calculate_frag_phys_link_attachments, `for group_index, group in enumerate(groups)` inside
  `for link_index, groups in enumerate(links)`), so every articulated link (door, bonnet, boot) gets the chassis
  CG and every link attachment is wrong (sultan round trip: 29/29 children off by 0.14-1.96 m against the game
  file). The patch rewrites that loop to use the global group index, at runtime, without touching the add-on.
  It raises if the source no longer matches, so an add-on update cannot silently drop it.
- clear_scene(), import_car(path), export_car(frag, outdir) -> {"native": [...], "cwxml": [...]}.
"""
import inspect
import os
import sys
import textwrap

import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
from sollumz_bridge import SollumzBridge  # noqa: E402

_PATCHED = False


def patch_link_cg():
    global _PATCHED
    if _PATCHED:
        return "already"
    import importlib
    mod = None
    # Sollumz 2.9 moved the function into yft.yftexport (same bug, checked 13 Dec 2026)
    for name in ("Sollumz.yft.yftexport_io", "Sollumz.yft.yftexport"):
        try:
            mod = importlib.import_module(name)
            break
        except ImportError:
            continue
    if mod is None:
        raise RuntimeError("carkit: Sollumz yftexport_io not found")
    src = textwrap.dedent(inspect.getsource(mod.calculate_frag_phys_link_attachments))
    old_append = "        links[link_index].append(group)\n"
    old_loop = ("    for link_index, groups in enumerate(links):\n"
                "        link_total_mass = 0.0\n"
                "        for group_index, group in enumerate(groups):\n")
    if src.count(old_append) != 1 or src.count(old_loop) != 1:
        raise RuntimeError("carkit: Sollumz link CG code changed; re-check the bug before patching")
    src = src.replace(old_append, "        links[link_index].append(group_index)\n")
    src = src.replace(old_loop, ("    for link_index, link_group_indices in enumerate(links):\n"
                                 "        link_total_mass = 0.0\n"
                                 "        for group_index in link_group_indices:\n"))
    ns = dict(mod.__dict__)
    exec(compile(src, mod.__file__ + " (carkit patch)", "exec"), ns)
    mod.calculate_frag_phys_link_attachments = ns["calculate_frag_phys_link_attachments"]
    _PATCHED = True
    return "patched"


def enable():
    SollumzBridge.enable()
    print("CARKIT link-cg patch:", patch_link_cg())


def clear_scene():
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.armatures, bpy.data.images):
        for b in list(coll):
            coll.remove(b)


def import_car(path):
    path = os.path.abspath(path)
    r = SollumzBridge.load(os.path.dirname(path), os.path.basename(path)) if not path.endswith('.xml') else bpy.ops.sollumz.import_assets(
        directory=os.path.dirname(path) + os.sep, files=[{"name": os.path.basename(path)}])
    frags = [o for o in bpy.data.objects if getattr(o, "sollum_type", "") == "sollumz_fragment"]
    if r != {"FINISHED"} or not frags:
        raise RuntimeError("carkit: import failed %s %s" % (path, r))
    return frags[-1]


def export_car(frag, outdir, formats=("NATIVE", "CWXML")):
    out = {}
    bpy.ops.object.select_all(action="DESELECT")
    frag.select_set(True)
    bpy.context.view_layer.objects.active = frag
    if 'NATIVE' in formats and not SollumzBridge.native():
        folders = {f: os.path.join(outdir, f.lower()) for f in ('NATIVE', 'CWXML')}
        [os.makedirs(d, exist_ok=True) for d in folders.values()]
        SollumzBridge.save(frag.name, '.yft', folders['NATIVE'], folders['CWXML'], direct_export=True, limit_to_selected=True, apply_transforms=False)
        for name in [n[:-8] for n in os.listdir(folders['CWXML']) if n.endswith('_hi.yft.xml')]:
            SollumzBridge.finish(name, '.yft', folders['NATIVE'], folders['CWXML'])
        return {f.lower(): sorted(os.listdir(d)) for f, d in folders.items()}
    for fmt in formats:
        d = os.path.join(outdir, fmt.lower())
        os.makedirs(d, exist_ok=True)
        r = bpy.ops.sollumz.export_assets(directory=d + os.sep, direct_export=True, use_custom_settings=True,
                                          target_formats={fmt}, target_versions={"GEN8"}, limit_to_selected=True,
                                          apply_transforms=False)
        if r != {"FINISHED"}:
            raise RuntimeError("carkit: export %s failed %s" % (fmt, r))
        out[fmt.lower()] = sorted(os.listdir(d))
    return out
