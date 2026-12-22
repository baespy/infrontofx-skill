# Pipeline: the SculptBuilder engine

Main files are `scripts/blender/sculpt_forge.py` (pure library, run directly only with `--selftest`) and `scripts/blender/forge_sculpt.py` (CLI reading a JSON spec). Uses only bpy, bmesh, mathutils, numpy and the pyopenvdb shipped with Blender 4.2.3. No add-on needed while sculpting; Sollumz is used only at export.

## 1. Stage order

| # | stage | What it does | key in `timings` |
| --- | --- | --- | --- |
| 1 | prepare | band = max(3·voxel, 1.25·max fillet + 2·voxel, abs(iso) + 3·voxel), probe band = max(band, 1.1·`ao_distance`), build the 2D raster of `lathe`/`extrude2d` at voxel/2 and the level set of `text`/`mesh_part` | `prepare` |
| 2 | evaluate | dense float32 grid covering every union node + band + 2 voxel, evaluated with numpy in slabs along z (~4 M voxel per slab), then `copyFromArray` into a pyopenvdb `FloatGrid` level set | `evaluate` |
| 3 | mesh | `convertToPolygons(isovalue=iso, adaptivity=0)` gives tris + quads; face orientation checked on 512 faces against the field and flipped if inward | `mesh` |
| 4 | roles | per-face role = nearest node (argmin) at face center, majority filter 3 passes; if `smooth_roles`, smooth color boundary lines 4 passes (weight 0.5) then reproject onto the SDF surface | `roles` |
| 5 | high | object `<id>_high` (material `sf_role_<role>` per role), fully smooth | `high_object` |
| 6 | reduce | see next section | `reduce` |
| 6.5 | refine | `SurfaceRefiner` (`SculptBuilder.refine(low)`) rotates edges after reduction to lower fold angles, scoring each rotation by inter-face angle (squared), distance of the new point from the SDF surface, and face tilt against the SDF normal at corners; rotates only between faces of the same role and they must keep facing outward; then rebuilds the mesh (dropping duplicate faces) and repairs once more. `build()` calls it automatically; result in `metrics.folds.refine` | |
| 7 | normals | smooth all faces, remove `sharp_edge`/`sharp_face`, then `DATA_TRANSFER` (`CUSTOM_NORMAL`, `POLYINTERP_NEAREST`, REPLACE 1.0) from high and apply. This is the last geometry step | `normals` |
| 8 | poly parts | `bevel_box`/`poly_part`: smooth + `WEIGHTED_NORMAL` (FACE_AREA, 50, keep_sharp) + `TRIANGULATE` (BEAUTY, keep_custom_normals), apply, then join into low | |
| 9 | recentre | lowest point z = 0, box center XY = 0 (move high too; the offset is stored as `shift`) | |
| 10 | surface | single-layer palette UV named `UVMap` or atlas bake; one material per finish actually used, ordered satin, matte, gloss, emissive | `surface` |
| 11 | `Color 1` | SDF AO from 5-point probe out to `ao_distance` (weight halved each point, counts the floor at lowest z), written as BYTE_COLOR / CORNER grey R ≥ 194, G/B ≥ 192; emissive faces = 255; atlas mode moves AO into the texture | `surface` |
| 12 | rig | only target prop with `set_anim` and bones: `<id>_rig`, vertex groups, ARMATURE modifier, `<id>_action` | |
| 13 | colliders | only target prop: boxes `<id>_col_N` in collection `<id>_collision` (WIRE, `hide_render`, `prop_forge_collision` = `box`) | |
| 14 | measure | `QualityProbe.measure` (see section 8) | `measure` |
| 15 | save | write high (reduced to `high_tris` if larger) to `_high/<id>_high.blend`, delete high, purge orphans, save `<id>.blend` (CLI uses `save_as_mainfile`, GUI/MCP uses `bpy.data.libraries.write` with only root, rig and collision) | `save` |

### reduce step

1. Reserve the poly part tris first: limit = max(500, (budget - poly part tris) × 0.985)
2. Intermediate COLLAPSE reduction to limit × `stage_ratio` (1 pass), then repair
3. If `detail=True` nodes cover no more than `detail_share` of the surface, their density is protected; above that, warn and do not protect
4. Final reduction to limit, up to 3 rounds; later rounds protect areas broken in the previous one (radius 2.5·√(2·area / target)); keep the round with the fewest flipped + folds
5. Each repair round (up to 4 passes): first drop specks (size < max(4·voxel, 15 mm), or shells with negative volume such as internal cavities), tidy (dissolve degenerate, triangulate, delete loose vertices), find flipped faces (normal disagrees with SDF) and edges folded > 120°, collapse small bad clusters (≤ max(4·voxel, 12 mm)) then relax onto the surface, rotate folded edges (revert if worse)
6. If `crisp_roles`: snap low vertices on color boundary lines to the same boundary line of high (within 0.6 of that vertex's shortest edge; revert if a face normal turns more than ~53°), then re-vote the color of faces straddling the line (4 points per face). Adds no tris

Results are in `metrics.folds`: `flipped`, `folds`, `merged_verts`, `relaxed_verts`, `speck_faces`, `attempts`, `role_line_snapped`, `role_faces_relabelled`, `stage` (result of the intermediate step)

## 2. Output files

```text
<out>/
  <id>.blend               mesh <id> + boxes <id>_col_N in <id>_collision (+ <id>_rig if animated)
  _high/<id>_high.blend    object <id>_high, aligned with low, used with validate_sculpt --high
  <set>_pal.png            the set's palette (if a same-named file with different colors exists, writes <set>_pal_<sha8>.png instead)
  <id>_atlas.png           atlas mode only
  <id>_card.json           target library only
  <id>_sheet.png           forge_sculpt: 6 panels (color 3 angles + clay 3 angles)
  <id>_preview.png         forge_sculpt: prop-forge studio 3/4 image
  report.json              forge_sculpt: results for every piece
```

high is deliberately in the `_high` subfolder so folder-wide `validate_prop.py` and `export_prop.py` do not pick it up. After export, `<set>_pal.dds` is added next to the palette.

## 3. `SculptBuilder(...)`

```python
SculptBuilder(prop_id, budget=None, size_class="hero", lod_dist=None, colliders="auto", set_name="sculpt_set", style="sculpt_forge_v1", target="prop", archetype="sculpt", voxel=0.005, palette=None, default_role=None, reset_scene=None, iso=0.0, ao_distance=0.18, ao_strength=1.0, atlas=0, keep_high=True, high_tris=400000, smooth_roles=True, font=None, stage_ratio=3.0, detail_share=0.35, uv_spread=0.2, crisp_roles=True)
```

| Parameter | Default | Meaning |
| --- | --- | --- |
| `prop_id` | required | mesh and file name; target prop must match `^[a-z0-9_]{3,60}$` |
| `budget` | per `size_class` | max tris including poly parts |
| `size_class` | `"hero"` | `hero` 12,000 / 150 m, `medium` 6,000 / 120 m, `small` 3,000 / 80 m (budget / lod_dist) |
| `lod_dist` | per `size_class` | LOD distance in meta; export uses it as the ytyp `lodDist` and `hdTextureDist` |
| `colliders` | `"auto"` | `"auto"` = boxes around nodes with `collide=True` (minimum 0.12 m per axis) or a whole-body bbox; a list of `{"center": [...], "size": [...]}` or `(center, size)`; `0` or `[]` = no box |
| `set_name` | `"sculpt_set"` | set name, used for `<set>_pal.png` and meta `set` |
| `style` | `"sculpt_forge_v1"` | meta `style` |
| `target` | `"prop"` | `"prop"` or `"library"` |
| `archetype` | `"sculpt"` | meta `archetype` (`mascot_marker` does not require collision boxes in `validate_prop`) |
| `voxel` | 0.005 | grid size in meters; use 0.003-0.008 for props up to ~2.5 m, 0.008-0.01 for larger pieces |
| `palette` | None | `SetPalette`, `{role: "#hex"}`, `{role: {"color": "#hex", "finish": "satin"}}` or `{"roles": {...}, "cell_px": 32}` |
| `default_role` | first palette role (`"body"` if none) | role of nodes without `role` |
| `reset_scene` | None = `bpy.app.background` | CLI clears the scene with `read_factory_settings` when creating the builder; GUI/MCP does not clear |
| `iso` | 0.0 | mesher isovalue; positive values inflate the whole piece evenly |
| `ao_distance` | 0.18 | AO probe distance (m) |
| `ao_strength` | 1.0 | multiplies AO strength in `Color 1` |
| `atlas` | 0 | 0 = palette; 512 or 1024 = smart UV + Cycles CPU bake of role color × AO with flood-fill |
| `keep_high` | True | write `_high/<id>_high.blend` |
| `high_tris` | 400000 | a larger high is reduced before writing the high file |
| `smooth_roles` | True | smooth the high's color boundary lines on the SDF surface |
| `font` | None | default TTF of `text()` |
| `stage_ratio` | 3.0 | intermediate reduction target = budget × ratio |
| `detail_share` | 0.35 | max surface share of `detail=True` nodes whose density is still protected |
| `uv_spread` | 0.2 | UV span inside a palette color cell (0.01-0.8), avoiding constant UVs that `verify_native_ydr` rejects |
| `crisp_roles` | True | snap low color lines to high color lines and re-vote faces straddling them |

## 4. kwargs shared by all nodes

```python
role=None, fillet=0.0, op="union", mirror_x=False, bone=None, detail=False, collide=False
```

| kwarg | Meaning |
| --- | --- |
| `role` | color role name; None = `default_role`; a role not in the palette is added with an auto color and a warning |
| `fillet` | smooth-min k (meters) blending this node with everything added earlier in the same group; with `subtract`/`intersect` it is the rounding radius of the cut |
| `op` | `"union"`, `"subtract"` or `"intersect"` |
| `mirror_x` | add an X-mirrored twin (the pair unions sharply), then merge the pair in with the node's op and fillet |
| `bone` | bone name from `define_bone`; faces belonging to this node get weight 1.0 on that bone |
| `detail` | protect density during reduction (`text` is True by default) |
| `collide` | have `colliders="auto"` build a box around this node |

Rules:

- Coordinates in meters, Z up, front -Y, floor z = 0 (the engine recentres again at the end). `rot` is Euler XYZ degrees. Every method returns the node
- union uses smin(accumulated, node, k), so order matters: a node added later blends with everything before it
- In `with b.group(name, fillet, op):`, inner nodes blend with their own fillets, then the group result blends into the parent with the group's fillet and op. Use it for different k per joint
- A surface point's color = nearest node. `subtract`/`intersect` nodes without `role` paint no color; with `role` the cut surface takes that color (the mint grooves of the example kiosk)
- `intersect` (incl. `cut`) removes everything accumulated in the same group outside its bounds; place `cut` only at the end of the group to be cut

## 5. All nodes

| method | Signature | Meaning |
| --- | --- | --- |
| `sphere` | `sphere(radius, loc=(0,0,0), **common)` | sphere |
| `ellipsoid` | `ellipsoid(radii, loc, rot, **common)` | ellipsoid with x, y, z radii |
| `capsule` | `capsule(a, b, radius, **common)` | capsule from world point a to b (no loc/rot) |
| `round_cone` | `round_cone(a, b, radius_a, radius_b, **common)` | rounded cone, world points a, b |
| `round_box` | `round_box(size, radius=0.0, loc, rot, **common)` | rounded box, `size` = full size, `radius` clamped to at most half the shortest side |
| `pillow_box` | `pillow_box(size, radius=None, puff=0.03, loc, rot, **common)` | puffed box, `radius` default 0.1 × shortest side; `puff` scalar or (px, py, pz) bulges face centers as (1 - t²)² |
| `round_cyl` | `round_cyl(radius, height, edge=None, loc, rot, **common)` | cylinder on local z, `edge` default min(0.3·r, 0.25·h), `edge` = 0.5·h gives a fully curved puck |
| `torus` | `torus(major, minor, loc, rot, **common)` | ring in the local XY plane |
| `lathe` | `lathe(profile, loc, rot, smooth=2, **common)` | revolve around local z; `profile` = closed (r, z) polygon, solid if first and last points have r = 0; `smooth` = Chaikin rounds |
| `extrude2d` | `extrude2d(outline, depth, edge=0.0, puff=0.0, puff_width=None, holes=None, plane="XZ", back_puff=True, loc, rot, **common)` | extrude a 2D outline (list or `Shapes` dict) with `holes`; `edge` = edge rounding (≤ depth/2), `puff` = domed face (smoothstep width `puff_width`, default max(3·edge, 0.25 × outline's shortest side)), `back_puff=False` domes the front only |
| `tube` | `tube(path, radius, closed=None, step=None, ends=0.0, **common)` | round tube along a Catmull-Rom through `path` points (open list, or `Shapes` dict, closed by default); `radius` scalar, per-control-point list or function of t 0..1; `step` default 0.6 × smallest r (4-15 mm); `ends` = end ball × r |
| `beads` | `beads(path, radius, spacing=None, count=None, closed=None, jitter=0.0, seed=0, blend=0.0, **common)` | beads every `spacing` (default 2r), `blend` = smooth-min between beads |
| `drips` | `drips(path, count, length=(0.06, 0.16), radius=(0.025, 0.035), closed=None, seed=0, jitter=0.35, sink=0.01, **common)` | drips hanging -Z from random positions on the path (neck 0.62r, end ball 0.95r); `length`/`radius` are (min, max) ranges; `sink` raises the drip top (negative sinks it) |
| `scallops` | `scallops(path, drop=0.08, thickness=0.03, per_m=8.0, count=None, overlap=1.12, outward=0.0, up=None, blend=None, closed=None, **common)` | half-ellipsoid scallops hanging -Z along the path; `per_m` scallops per meter (or `count`); width = pitch × `overlap`; `up` = scallop top height (default thickness/2); `blend` default 0.35 × thickness; use a counterclockwise horizontal path so `outward` points outward |
| `text` | `text(body, font=None, height=0.25, size=None, max_width=None, depth=0.04, puff=0.01, plane="XZ", spacing=1.0, resolution=5, loc, rot, role, fillet, op, mirror_x, bone, detail=True, collide)` | TTF → letter mesh → level set, then inflated by `puff`; centered at `loc`; `height` scales the bounding-box height of the whole word (uppercase = cap height) unless `size` (font size in meters) is given; `max_width` caps width; `depth` thickness before inflation |
| `mesh_part` | `mesh_part(source, puff=0.0, **common)` | any mesh as a filletable SDF part; `source` = Object (uses evaluated values and world matrix) or `{"blend": path, "object": name}` |
| `cut` | `cut(point=(0,0,0), normal=(0,0,-1), fillet=0.0, role=None, mirror_x=False)` | intersect with a half-space, removing the side the normal points to; default cuts everything below `point.z` for a flat base |
| `group` | `with b.group(name="group", fillet=0.0, op="union"):` | see section 4 |
| `bevel_box` | `bevel_box(size, radius=0.02, segments=4, loc, rot, role=None, bone=None, collide=False)` | real beveled polygon box (outside the SDF) |
| `poly_part` | `poly_part(source, role=None, bone=None, collide=False, weighted=True)` | Mesh or Object (uses world matrix) as a polygon part |
| `collider` | `collider(center, size)` | add a collision box manually, same coordinates as nodes, moves with recentre |
| `define_bone` | `define_bone(name, pivot, parent="root")` | register a bone before nodes reference it |
| `set_anim` | `set_anim(frames=121, fps=30, tracks=None, auto_start=True)` | looping bone animation |
| `build` | `build(out_dir)` | run the whole pipeline, returns a dict (section 8) |

`plane` of `extrude2d` and `text`: `"XZ"` (u → X, v → Z, front -Y; default, suits signs and relief), `"XY"` (u → X, v → Y, front +Z), `"YZ"` (u → -Y, v → Z, front -X), then `rot` rotates further

## 6. `Shapes` (outlines and paths)

Used as `outline`/`holes` of `extrude2d` and `path` of `tube`, `beads`, `drips`, `scallops`. In JSON write a dict:

```json
{"shape": "rounded_rect", "w": 1.2, "h": 0.54, "r": 0.11, "plane": "XZ", "at": [0.0, -0.064, 1.32], "smooth": 0, "offset": 0.0, "closed": true}
```

| shape | Arguments |
| --- | --- |
| `rounded_rect` | `w, h, r, corner_segments=None` |
| `scalloped_rect` | `w, h, r, lobes_per_m=8.0, amp=0.03, lobes=None, samples=12` |
| `circle` | `r, segments=None` (default from 2 mm sagitta) |
| `lobed_circle` | `r, lobes=8, amp=0.03, samples=12` |
| `star` | `r_out, r_in, points=5, smooth=3, rotation=90.0` |
| `heart` | `size, smooth=1, samples=96` |
| `squircle` | `w, h, exponent=4.0, top_lobes=0, amp=0.0, samples=128` (`amp` is a fraction, bulges the top only) |
| `points` | `"points": [[u, v], ...]` |

- Common keys: `smooth` = extra Chaikin after generation, `offset` = expand in meters (negative shrinks), `plane`/`at` = place a path in the world, `closed`
- `smooth` in a dict is extra rounds on top of the generator's own `smooth` (`star` 3, `heart` 1), which cannot be set from JSON; e.g. `{"shape": "star", "smooth": 3}` gets 6 Chaikin rounds total
- A path from a dict is closed by default; a list path is open unless `closed=True`; 2D points in a list are placed on XY
- A path in plane `"YZ"` maps u → +Y, mirrored relative to `extrude2d` plane `"YZ"` (u → -Y): left-right asymmetric shapes come out flipped
- `Shapes.segments_for_radius(radius, sagitta=0.002, minimum=8)` returns a side count that is a multiple of 4, by the sagitta rule

## 7. Polygon parts, collision boxes, bones, animation

- `bevel_box` / `poly_part` are not in the SDF: they do not fillet into other parts, do not occlude in SDF AO and are not counted in field metrics. Their tris are reserved from the budget before reduction. They are separate shells (`validate_sculpt` may warn `shells`/`interpenetration`). Use for flat crisp panels needing Weighted Normal. Atlas mode bakes their role color too
- Collision boxes: set `colliders` on the builder or call `collider(center, size)`. Cabinets or signs that players bump into need a box around the main body. target library has no boxes
- Bones: `define_bone(name, pivot, parent)` first, then give `bone=name` to nodes. Bones are 0.05 m along +Y; rigid per-vertex weights (a vertex shared by faces of several bones goes to the higher-index bone), so keep moving nodes separate from static ones, not filleted together
- `set_anim(tracks={bone: {...}})` track keys: `kind`, `cycles`, `amp_z`, `spin_deg`, `tilt_x`, `rock_y`, `twist_z`

| `kind` | Defaults |
| --- | --- |
| `bob_rock` (default) | 2 cycles, bob `amp_z` 0.03 m, rock `rock_y` 4° |
| `spin_z` | 1 cycle, 360° spin, no bob, no rock |
| `marker_spin` | 1 cycle, 360° spin, bob 0.03 m |
| `sign_sway`, `crown_hover` | 1 cycle, bob 0.03 m, rock 4° |

meta `prop_forge["anim"]` has `rig_name`, `action_name`, `fps`, `frames`, `duration`, `bones`, `auto_start`, which `validate_prop.py` and `export_prop.py` read next (exported as `.ycd`)

## 8. `build()` result and metadata

`build()` returns the meta keys (`id`, `archetype`, `set`, `style`, `low_poly`, `size_m`, `tris`, `budget`, `parts`, `materials`, `shaders`, `texture`, `colliders`, `lod_dist`, `warnings`, `anim`) plus `blend`, `high_blend`, `metrics`, `timings`, `target`, `card` (library only), then prints `SCULPT_PROP {...}`

| metric | Meaning |
| --- | --- |
| `tris`, `verts`, `all_triangles`, `has_custom_normals` | mesh status |
| `surface_m2`, `tris_per_m2` | surface area and density |
| `shells`, `degenerate_tris`, `flipped_faces`, `inverted_faces` | topology |
| `dihedral_deg` | `p50`, `p90`, `max`, `over30`, `over45`, `folds_over120` over all edges |
| `normal_error_deg` | compared against the SDF gradient (finite difference), so it inflates in deep grooves; judge by `validate_sculpt.py`'s `normal_error` instead |
| `surface_dev_mm` | vertex distance to the SDF surface |
| `high_tris`, `boundary_vertices_smoothed`, `folds`, `color1` | high size, number of color-line vertices smoothed, repair results, `Color 1` values (`min`, `mean` of the R channel) |

Object metadata:

- `root["prop_forge"]` (only target prop) = the prop contract: `id`, `archetype`, `set`, `style` = `sculpt_forge_v1`, `low_poly` False, `size_m`, `tris`, `budget`, `parts`, `materials`, `shaders`, `texture`, `colliders`, `lod_dist`, `warnings`, `anim`
- `root["sculpt_forge"]` (every target) = `version`, `target`, `size_class`, `voxel`, `band`, `iso`, `atlas`, `ao_distance`, `palette`, `finishes`, `nodes` (role, bone, detail, collide, kind), `shift`, `metrics`, `timings`, `log`, `uv_spread`, `blender`, `high_blend` (`_high/<id>_high.blend`), `high_object`, `normals` = `transfer`, `weighted_parts`

## 9. JSON spec (`forge_sculpt.py`)

| Top-level key | Meaning |
| --- | --- |
| `set` | set name (palette name and meta `set`) |
| `about` | description text (not read) |
| `voxel` | default voxel for every piece, used when nothing else sets it |
| `defaults` | builder kwargs applied to every piece |
| `palette` | `{"cell_px": 32, "roles": {"frost": {"color": "#FFF2E4", "finish": "satin"}, ...}}` |
| `props` | list of pieces |

Keys of each piece: `id` (required), builder kwargs (`budget`, `size_class`, `lod_dist`, `colliders`, `style`, `target`, `archetype`, `voxel`, `default_role`, `iso`, `ao_distance`, `ao_strength`, `atlas`, `keep_high`, `high_tris`, `smooth_roles`, `font`, `stage_ratio`, `detail_share`, `uv_spread`, `crisp_roles`), `bones` (`[{"name", "pivot", "parent"}]`), `anim` (kwargs of `set_anim`), `nodes`

A node is `{"type": "<ชื่อ method>", ...kwargs}`. Usable types: `sphere`, `ellipsoid`, `capsule`, `round_cone`, `round_box`, `pillow_box`, `round_cyl`, `torus`, `lathe`, `extrude2d`, `tube`, `beads`, `drips`, `scallops`, `text`, `mesh_part`, `cut`, `bevel_box` and group `{"type": "group", "name": "roof", "fillet": 0.03, "op": "union", "nodes": [...]}`. Node keys `name` and `note` are ignored (usable for notes). Tuples are written as lists. `poly_part`, radius functions and Object work only in Python

Precedence: `defaults` < piece value < CLI option (None values ignored). The set palette is built once before build, collecting every role the nodes use, so all pieces share one PNG

| CLI option | Meaning |
| --- | --- |
| `--spec <json>` `--out <dir>` | required |
| `--only id1,id2` | build only these pieces |
| `--voxel`, `--budget`, `--atlas`, `--target` | override every piece |
| `--no-render` | skip `<id>_sheet.png` and `<id>_preview.png` |
| `--no-validate` | do not run prop-forge's built-in `validate_scene` |
| `--tile 640`, `--samples 24` | sheet panel size and samples |

Result lines: `SCULPT_PROP {...}` per piece from `build()`, `SCULPT_DONE {"id", "tris", "budget", "seconds", "error", "validate": {"fail", "warn"}}`, `SCULPT_FAIL <id> <error>` when a piece crashes, and `RESULT props=N fail=N report=<path>` at the end. Exit code 1 when a piece crashes or validate fails. `validate` in this line is only `validate_prop.py`'s prop contract; the smoothness gate is `validate_sculpt.py`, run separately. `report.json` holds `spec`, `out`, `set`, `blender`, `palette` and `props` (the full `build()` result + `validate.lines`, `sheet`, `preview`, `seconds` or `error`/`trace`)

`forge_sculpt.py` finds `sculpt_forge.py` and prop-forge from `__file__`, so CLI only. Through MCP call `SpecRunner.run(spec, out_dir, only=None, overrides=None)` instead (no built-in validate or render)

## 10. Writing a builder in Python (CLI)

This example has been run: 5,880 / 6,000 tris, build 3.6 s, `SCULPT_QA fail=0 warn=2`

```python
import importlib
import os
import sys


class CafeSign:
    def __init__(self, skill, out_dir):
        self.skill = skill
        self.out_dir = out_dir

    def library(self):
        folder = os.path.join(self.skill, "sculpt-forge", "scripts", "blender")
        if folder not in sys.path:
            sys.path.insert(0, folder)
        return importlib.import_module("sculpt_forge")

    def build(self):
        sf = self.library()
        palette = {"caramel": "#C48E62", "cream": "#FFFBF4", "ink": {"color": "#3B281E", "finish": "matte"}, "honey": {"color": "#E8B04B", "finish": "gloss"}}
        b = sf.SculptBuilder("1nfx_cafe_sign", size_class="medium", set_name="1nfx_cafe", palette=palette)
        with b.group("plate", fillet=0.02):
            b.pillow_box((1.0, 0.14, 0.56), radius=0.05, puff=(0.0, 0.015, 0.0), loc=(0.0, 0.0, 0.28), role="caramel", collide=True)
            b.tube({"shape": "rounded_rect", "w": 0.86, "h": 0.42, "r": 0.1, "plane": "XZ", "at": (0.0, -0.063, 0.28)}, radius=0.02, role="honey", fillet=0.012)
        b.text("CAFE", height=0.22, max_width=0.66, depth=0.016, puff=0.018, plane="XZ", loc=(0.0, -0.075, 0.28), role="ink", fillet=0.006)
        b.text("CAFE", height=0.22, max_width=0.66, depth=0.03, puff=0.008, plane="XZ", loc=(0.0, -0.098, 0.28), role="cream", fillet=0.005)
        b.cut(point=(0.0, 0.0, 0.02))
        return b.build(self.out_dir)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    result = CafeSign(argv[0], argv[1]).build()
    print("CAFE_SIGN tris={} blend={}".format(result["tris"], result["blend"]), flush=True)


if __name__ == "__main__":
    main()
```

```powershell
& $blender -b --factory-startup -P '<project>\work\cafe\cafe_sign.py' -- '<skill>' '<project>\work\cafe\build'
```

The example's numbers follow the rules in `references/smooth-craft.md`: plate edge 0.05 on 0.14 thickness (36%), piping r 0.02 sunk 7 mm (0.35r), outline protruding 1.6 cm from the plate and lettering 2 cm from the outline, 1 cm outline border (≈ 5% of the 0.22 m letter height)

## 11. Through Blender MCP

```python
import runpy

ns = {"__name__": "__main__"}
with open(r"<skill>\sculpt-forge\scripts\blender\sculpt_forge.py", encoding="utf-8") as handle:
    exec(compile(handle.read(), "sculpt_forge", "exec"), ns)
b = ns["SculptBuilder"]("1nfx_cafe_badge", size_class="small", font=r"<skill>\prop-forge\assets\fonts\TitanOne-Regular.ttf", palette={"caramel": "#C48E62", "honey": {"color": "#E8B04B", "finish": "gloss"}})
b.pillow_box((0.5, 0.12, 0.32), radius=0.04, puff=(0.0, 0.012, 0.0), loc=(0.0, 0.0, 0.2), role="caramel", collide=True)
result = b.build(r"<project>\work\cafe\mcp")
qa = runpy.run_path(r"<skill>\sculpt-forge\scripts\blender\validate_sculpt.py", run_name="mcp")
qa["SculptValidator"](qa["CommandLine"].parse([])).run()
rs = runpy.run_path(r"<skill>\sculpt-forge\scripts\blender\render_sculpt.py", run_name="mcp")
rs["SculptRenderer"](rs["RenderOptions"].parse(["--out", r"<project>\work\cafe\mcp\renders"])).run()
```

- exec of `__name__ == "__main__"` is safe: `main()` runs only when `--selftest` is present
- In the UI `reset_scene` is False, the scene is not cleared and the owner's objects remain; `<id>.blend` is written with `libraries.write`, containing only root, rig and collision boxes
- `parse([])` checks and renders the open scene (finds meshes with `prop_forge` meta). A scene with the owner's other meshes gets WARN `extra meshes` and has no high to compare. For real results run the CLI headless on the saved file with `--high result["high_blend"]`
- In the UI never pass another `--blend` file: the tool will open it over the current scene, or refuse if the scene is unsaved
- There is no `__file__`, so pass `font=` (or env `SCULPT_FORGE_FONT`) to `text()`. If calling the validator via `exec` instead of `runpy.run_path`, pass `--prop-validator <skill>\prop-forge\scripts\blender\validate_prop.py`
- Blender 5.x works (core tested on 5.3.0) but the files do not open in 4.2.3; the engine adds warning `saved by Blender ...` in meta. Rebuild with CLI 4.2.3 before export
- This path is tested headless (exec + `reset_scene=False` + runpy validate/render of the live scene): 2,934 tris, live scene fail=0 warn=4 (including the WARN `extra meshes: Cube` of the default scene), and the saved file checked headless gives fail=0

## 12. target library (smooth parts in KawaiiBuilder)

```powershell
& $blender -b --factory-startup -P "$sf\forge_sculpt.py" -- --spec $spec --out $lib --only 1nfx_puff_trophy --target library --budget 4000 --voxel 0.006 --no-render
```

Produces `<id>.blend` with custom normals, `UVMap`, `Color 1` but no `prop_forge` meta and no collision boxes (this example: 3,914 tris, 4 s), with `<id>_card.json`:

```json
{"kind": "sculpt_mesh", "blend_path": "<abs>\\<id>.blend", "mesh_name": "<id>", "image": "<abs>\\<set>_pal.png", "uv_rect": [0.0, 0.0, 1.0, 1.0], "scale": 1.0, "est_tris": 3914, "emissive": false, "transparent": false}
```

Use in `KawaiiBuilder`: load the JSON, set `card["matrix"]` to `mathutils.Matrix` (uniform scale on all axes only), set `card["bone"] = kb.current_bone` if animated, then `kb.pending_cards.append(card)`. KawaiiBuilder joins cards after its cleanup step, so custom normals survive (measured 0.033°). UVs are mapped into the card image rect (palette, `uv_rect` [0, 0, 1, 1]) and cards get the kawaii material, not the sculpt-forge finish

## 13. Export through prop-forge

1. `validate_prop.py --blend <out>` must give `RESULT fail=0 warn=0` on every file (`TOTAL files=N fail=0`)
2. Run `export_prop.py --blend <ไฟล์หรือโฟลเดอร์> --out <stream> --format native --max-res 512 [--shared-ytd <set>_tex]` without `--factory-startup` (Sollumz 2.9.1 + PyMateria must load); a folder is exported one file at a time in separate subprocesses
3. Measured: single-file kiosk gives `EXPORT {"ok": true, ..., "ydr_check": {"geometries": 1, "embedded_textures": 1}}` (`.ydr` 246 KB + `.ytyp`); whole set shared gives `RESULT ok=3 fail=0` + `1nfx_puff_tex.ytd` (palette 128 × 128 DXT1 7 mip, VRAM 10 KB). PyMateria round trip: NORMAL in `.ydr` matches Blender custom normals, average 0.0072°, max 0.034°
4. Integrate into the server per `prop-forge/references/integration.md` (stream, `DLC_ITYP_REQUEST`, spawn code). PyMateria is under a license agreement with Take-Two: never install it on the owner's behalf

## 14. Speed

| Task | Measured (Blender 4.2.3, Ryzen 9 9950X3D) |
| --- | --- |
| SDF evaluation, 5-piece test box | 8 mm: 1.69 M voxel 0.25 s, 93k tris; 5 mm: 6.82 M voxel 1.15 s, 239k; 4 mm: 13.3 M voxel 2.77 s, 373k; 3 m object at 1 cm: 27 M voxel 4.38 s |
| mesher OpenVDB | 0.01-0.05 s |
| COLLAPSE 239k → 3k | ~1 s, average surface deviation 0.28 mm |
| normal transfer | 0.03-0.13 s |
| example kiosk 1.55 × 1.07 × 2.40 m at 5 mm | evaluate 3.5 s, high 1.15 M faces, reduce 13.1 s, total 24.7 s (at 4 mm total 42 s) |
| sign 1.42 × 0.24 × 1.73 m at 5 mm | evaluate 0.45 s, high 333k, reduce 11.7 s, total 15.5 s |
| trophy 0.90 × 0.56 × 0.87 m at 4 mm | evaluate 0.48 s, high 361k, reduce 2.7 s, total 5.5 s |
| atlas 512 | adds ~0.9 s |
| 3-piece example set with sheet + preview | 46 s |
| `validate_sculpt.py` / `render_sculpt.py` | a few seconds per file (render 0.5-0.9 s per piece) |

The dense grid works up to about 3 m at voxel 1 cm. For larger pieces use `SweepBuilder` (`references/map-pieces.md`). Never fix slowness with mesher adaptivity (folds up to 180°, surface deviation 1-2.7 mm)

## 15. Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `this Blender build has no OpenVDB python module` | Blender has no pyopenvdb | use official Blender 4.2.3 LTS (has pyopenvdb 11) |
| `has no SDF nodes` / `has no bounded union nodes` | no union node at all | add at least one union |
| `meshed to an empty surface` | subtract/cut ate everything, or a node is misplaced | check `loc`, `size`, the `normal` direction of `cut` |
| `text ... produced no geometry` or wrong font | TTF not found (MCP has no `__file__`) | pass `font=` or set env `SCULPT_FORGE_FONT` |
| `bone X is not defined` | bone referenced before `define_bone` | define it before adding nodes |
| `unknown outline shape` / `unknown node type` | wrong name | use names from sections 5-6 |
| warning `role X was not in the palette` | role not in palette | add the role and color to the spec's `palette` |
| warning `detail nodes cover N% ...` | `detail` nodes cover more than `detail_share` | put `detail` only on small parts or raise `detail_share` |
| warning `tris N over budget` | poly parts eat the budget | lower `bevel_box` segments or raise `budget` |
| `folds` FAIL at narrow joints (drip neck, scallop groove) | collapse leaves folded edges in deep grooves | raise `fillet` at that joint to 1.2-1.6 × r (kiosk 0.015 → 0.035: 39 → 0 folds). Raising budget or `stage_ratio` does not help (16,000 tris: 48 folds, `stage_ratio` 6: 45); voxel 4 mm helps only slightly (36) |
| `lumpiness` FAIL on domed plates or wavy edges | a low wide domed plate is left with large triangles, or the metric reads designed scallops as lumps | open zebra: bands running regularly along the scallops are design; broken scattered bands on smooth plates are real lumps. More budget does not help (sign at 14,000 tris still FAIL) |
| diagonal cross marks on flat panels (clay/zebra) | big panels are left with few triangles and transferred normals tilt at corners | `flat_panels` is INFO, acceptable. For crisp panels use `bevel_box`/`poly_part`, or puff the panel slightly so the shading looks intentional |
| sawtooth color boundary | voxel coarse relative to the color line | keep `smooth_roles`, `crisp_roles`, enlarge the part or lower `voxel` |
| small letters break into lumps | letter strokes < 6-8 voxel or too little budget | letters ≥ ~0.15 m at 5 mm, or `voxel` 0.003-0.004, set `max_width`, give letters budget (a sign with 0.12 m letters at 3,000 tris FAILs; 0.22 m letters at 6,000 passes) |
| small parts or cavities disappear | shells smaller than max(4·voxel, 15 mm) and internal cavities are dropped in repair | enlarge the part or connect it to the main body, lower `voxel` |
| tiny inverted triangles in concave grooves | left after repair (kiosk 8, sign 3, a few mm² per face) | game backface culling may show pinholes up close; increase fillet at that groove |
| `validate_sculpt` skips `normal_error`/`deviation` | `_high/<id>_high.blend` not found (moved or deleted, or built with `keep_high=False`) | run the whole folder (it finds `_high/` itself) or pass `--high <ไฟล์>` when high is elsewhere; rebuild with `keep_high=True` |
| `Warning: Library file, loading empty scene` | files written with `libraries.write` (MCP path, `_high`, map shell) have no UI data | harmless, objects load completely |
| slow build or RAM full | large grid | `voxel` 0.008-0.01 for pieces > 2.5 m; pieces > 3 m use `SweepBuilder` |
| `export_prop.py` cannot open the file | saved from 5.x | rebuild with CLI 4.2.3 |
| `Sollumz extension is not enabled in this Blender (run without --factory-startup)` | export run with `--factory-startup` | remove `--factory-startup` from the export command |
| `native export needs Sollumz's optional PyMateria dependency` or `szio is missing` | Sollumz dependency not installed | have the owner install it in Sollumz > Preferences (PyMateria has an agreement with Take-Two: never install it for them) |

Known limits: props have a single LOD (`lod_dist` in meta), no LOD chain; polygon parts do not fillet and are not in SDF AO; bone weights are rigid per vertex; no map target in `SculptBuilder` (map pieces use `SweepBuilder`)
