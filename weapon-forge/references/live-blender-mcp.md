# Working in the owner's live Blender

Protocol for the open Blender 5.3 window through `mcp__blender__*`. Start command, tool list and file rule: `blender-mcp.md`. Real building and export belong to the 4.2.3 CLI (`modeling-pipeline.md`).

## 1. Before touching the scene

1. One agent per live Blender. If the owner or another job is using it, ask first.
2. Read before writing: `get_objects_summary`, then one `execute_blender_code` that returns version, `bpy.data.filepath`, `unit_settings.system/scale_length`, mode, active object, collections and the number of meshes, materials and images. Never assume a value you did not read.
3. Units are metres at scale 1.0. If not, tell the owner; do not change it (all bevels and dimensions depend on it).
4. Name the job once and keep it: collection `WF_<id>`, objects `WF_<id>_<part>`, custom property `ob["wf_owner"] = "<id>"`. Delete or overwrite only what carries that mark.

## 2. One call

| Rule | How and why |
| --- | --- |
| New namespace each call | nothing survives between calls: import again, find objects with `bpy.data.objects[name]` |
| Small steps | one call = one step (build, measure, look); boolean + bevel + bake together times out and hides the fault |
| Data in `result` | `result = {"ok": True, "tris": n, "dims": [...]}`, short and numeric; no `print`, no dump of the scene |
| Data API before operators | `bpy.data`, `bmesh`, `foreach_get/set`; for an operator use `with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob], selected_editable_objects=[ob]):` and check `{'FINISHED'}` |
| Mode, active, selection | set them yourself, end in OBJECT mode; bmesh needs `to_mesh` + `free` + `me.update()`; in Edit Mode `from_edit_mesh` + `update_edit_mesh` |
| Update before reading | `bpy.context.view_layer.update()` before `matrix_world`, `dimensions` or an evaluated mesh; `bound_box` is stale after a mesh edit |
| References die after apply or remove | keep names (`[m.name for m in ob.modifiers]`) and look them up again |
| Do not guess the API | `search_api_docs`, `get_python_api_docs`; enums from `T.bl_rna.properties[p].enum_items`; find nodes by `n.type`, not `n.name` |
| No brush strokes from scripts | Sculpt Mode operators are fragile (they crash `-b`); use the SDF engine of `sculpt-forge` or voxel remesh |

## 3. What belongs to the owner

| Never | Instead |
| --- | --- |
| `read_factory_settings`, `open_mainfile` | the owner loses the scene; open other files with the CLI |
| `orphans_purge` on the whole file | it deletes the owner's unused datablocks; remove only `WF_<id>` items without users |
| delete, rename or move the owner's objects | work on a `WF_` copy (`ob.copy()`, `ob.data = ob.data.copy()` when `ob.data.users > 1`) |
| change render, world, view transform, shading or workspace and leave it | keep the old values in a dict and restore them in `finally` (`review_shots.py` does) |
| `save_as_mainfile` over the owner's file | only with `copy=True`, section 4 |

Before a risky step: `bpy.ops.ed.undo_push(message="WF: <step>")`, so that Ctrl+Z works.

## 4. Backups and the script

- Before the start and after each milestone: `bpy.ops.wm.save_as_mainfile(filepath=<weapon_id>/source/_bak/<id>_<HHMMSS>_5x.blend, copy=True)`. It does not change the open file's path. `_5x` files open only in Blender 5.x. If `bpy.data.filepath == ""`, tell the owner; do not save for them.
- Append every successful call that changed the model to `weapon_<id>/source/build_<id>.py`, using API that 4.2.3 has (section 6). That script is the real source; the live scene is a sketch.

## 5. Check with numbers and eyes

| Need | Tool |
| --- | --- |
| modifiers, materials, parent after an edit | `get_object_detail_summary` |
| number gate | `qa_weapon.py` through runpy (below), must be `"pass": true` |
| several angles | `review_shots.py` through runpy: one PNG sheet, open it with Read; second round `mode="silhouette", tile=160` |
| what the owner sees now | `jump_to_view3d_object_by_name`, then `get_screenshot_of_area_as_image` (`VIEW_3D`) |
| render with the current settings | `render_viewport_to_path`, `render_thumbnail_to_path`; lower the samples first and restore them |
| lost textures | `get_blendfile_summary_missing_files` |

```python
import runpy
S = r"<project>\.claude\skills\infrontofx\weapon-forge\scripts\blender"
qa = runpy.run_path(S + r"\qa_weapon.py")["QaWeapon"]().run(slot="knife")
shots = runpy.run_path(S + r"\review_shots.py")["ReviewShots"]().run(out=r"<work>\renders\review.png")
result = {"pass": qa["pass"], "errors": qa["errors"], "warnings": qa["warnings"], "tris": qa["tris"], "sheet": shots["sheet"]}
```

`hardsurface_stack.py` is called the same way (`HardSurfaceStack().run(objects=[...], cutters=[...])`). Cycles bakes, `export_ydr.py` and EXACT booleans on heavy models run only in the 4.2.3 CLI.

## 6. Handing over to the 4.2.3 CLI

A 5.3 file is `BLENDER17` and does not open in 4.2.3, which `export_ydr.py` and `validate_model.py` need.

| Route | When | Steps |
| --- | --- | --- |
| A replay the script (main) | the model came from code | run `build_<id>.py` in 4.2.3 with `-b -t 10 --factory-startup`, then QA, bake, export per `modeling-pipeline.md` |
| B send geometry | shaped by hand in the live scene | on a copy, apply modifiers, `bpy.ops.export_scene.gltf(filepath=..., export_format='GLB', use_selection=True, export_apply=True)`, then CLI 4.2.3 `import_ai_model.py --src x.glb --slot <slot> --id <id> --out <DIR> --strip-islands 0 --bake-mode color`; not yet tried on a hand-shaped model, run QA again after import |
| C file from 4.2.3 | viewing or touching up in 5.3 | opens a `BLENDER-v402` file; Save As `*_5x.blend`, never over the source, then move the change into the script (route A) |

API that must run in both versions:

| Topic | 4.2.3 | 5.x | Safe code |
| --- | --- | --- | --- |
| EEVEE | `BLENDER_EEVEE_NEXT` | `BLENDER_EEVEE` | `BLENDER_WORKBENCH` to look, `CYCLES` to bake |
| Boolean solver | `FAST`, `EXACT` | `FLOAT`, `EXACT`, `MANIFOLD` | try in order with `try/except TypeError` |
| `image_settings.media_type` | none | set before `file_format` | `if hasattr(...)` |
| `material.use_nodes` | switch on | deprecated | use `mat.node_tree`, find nodes by `type` |
| smooth shading | attribute `sharp_face` | same | remove the `sharp_face` attribute; `use_auto_smooth` is gone since 4.1 |
| compositor | `scene.node_tree` | `compositing_node_group` | pack scripts do not use the compositor |

## 7. No connection

1. Error, timeout or refused: try `get_objects_summary` once more, then stop.
2. Check that Blender 5.3 is open (`Get-Process blender`), the port answers (`Test-NetConnection localhost -Port 9876`) and `bl_ext.lab_blender_org.mcp` is on.
3. Never open the Blender window or run `bpy.ops.blmcp.server_start()` yourself while the owner is working; send them the command from `blender-mcp.md`.
4. Meanwhile go on without a window: 4.2.3 CLI scripts, and `execute_blender_code_for_cli`, `get_blendfile_summary_*_for_cli`.
5. After reconnecting, read the whole state again before writing.
6. Report which checks ran live, which in the CLI, and what is still open.
