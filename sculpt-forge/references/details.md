# Details (full text)

The smoothness metric table, original intro, step list and command options, moved here from `SKILL.md` on 2026-11-24. `SKILL.md` keeps the short Quick path; `references/qa.md` explains every check and fix.

## Smoothness metrics

Smoothness comes from truly curved geometry + smooth normals over the whole body + flat swatch color, not normal maps. The criteria below are from `scripts/blender/validate_sculpt.py` (target prop/library), derived from studio hero props measured with PyMateria

| Metric | Target | FAIL when | key |
| --- | --- | --- | --- |
| facet sagitta on curves | p99 ≤ 3 mm (hero 2-3 mm) | p99 > 9 mm | `sagitta` |
| face angle across smooth edges | p90 ≤ 30°, ≤ 12% over 30°, ≤ 6% over 45° | p90 > 45° or > 25% over 30° | `dihedral` |
| split-normal edges | ≤ 2% | > 10% | `split_edges` |
| fold (bent > 120° or flipped face) | 0 | > 24 edges or > 0.1% of surface | `folds` |
| normal vs high-poly | mean ≤ 1°, max ≤ 10° | mean > 2° or p99 > 10° | `normal_error` |
| surface vs high-poly | p95 ≤ 1 mm, single point ≤ 5 mm | p95 > 3 mm | `deviation` |
| lumpiness | median ≤ 1.0° (shading), ≤ 1.6° (surface) | > 1.6° / > 3.0° | `lumpiness` |
| export vertices per welded vertex | ≤ 2.5 | > 3.0 (triangle soup) | `split_ratio` |
| density | 2-4 m hero about 200-320 tris/m², small pieces may be denser | no FAIL (WARN > 3,000 when ≥ 8,000 tris, or < 60) | `density` |
| mesh state | all triangles, custom normals, `Color 1` BYTE_COLOR/CORNER, single UV layer | quads with custom normals, `Color 1` of wrong type | `triangles`, `color1` |

## Original intro

Model designer-toy smooth objects: puffy shapes, continuously rounded edges, parts flowing into each other with fillets, no poke-throughs, no banded edges, yet light enough for FiveM. The engine computes shape as an SDF on a fine grid, builds the mesh with Blender's bundled OpenVDB, reduces by collapse to budget, then transfers normals from high-poly to low-poly as the last geometry step. The resulting file passes prop-forge's prop contract (`validate_prop.py` fail=0 warn=0) and exports with `export_prop.py` immediately

Map pieces larger than ~3 m use `SweepBuilder` (sweeping a rounded profile along a path) instead of SDF, then export via map-forge

## Original step list

1. **Take the brief:** id `1nfx_<set>_<name>` (matching `^[a-z0-9_]{3,60}$`), real size in meters, Z up, front -Y, floor z = 0, list of color roles (house palette in `references/smooth-craft.md`), budget (`size_class` hero 12,000 / medium 6,000 / small 3,000 tris)
2. **Draft the shape in numbers before writing code:** open `references/smooth-craft.md` and the matching family recipe; set edge radii, puff values, tubes, letter layers and the fillet of every joint
3. **Write the spec:** copy `templates/sculpt-spec.example.json` to `<project>/work/<set>/source/sculpt.json` (node `type` = method name, other keys = kwargs), or write a Python builder per `references/pipeline.md`
4. **build:** run `forge_sculpt.py`; the `SCULPT_DONE` line must give `"validate": {"fail": 0, "warn": 0}` and tris within budget
5. **Numeric QA:** run `validate_sculpt.py` per file with `--high <out>/_high/<id>_high.blend` until `SCULPT_QA fail=0` and every WARN is explainable. The sample spec itself does not yet pass on every piece; see baseline and fixes in `references/qa.md`
6. **Look at the images:** run `render_sculpt.py` then open and read every `<id>_clay.png`, `<id>_zebra.png`, `<id>_turntable.png`, `<id>_colour.png`; never pass on numbers alone
7. **Fix and repeat steps 4-6** until both numbers and eyes pass
8. **export:** for props run prop-forge `validate_prop.py` (fail=0 warn=0) then `export_prop.py --format native` without `--factory-startup`; for map pieces run `SweepBuilder.finish()` then `export_map.py` + `inspect_map.py` until `MAP_INSPECT_PASS fail=0`
9. **Deliver:** wire into the server per `prop-forge/references/integration.md`; report what was verified (Blender, QA, export) separately from what has not been tried in game

## Commands and options

`<skill>` is the `infrontofx` set folder (e.g. `<project>\.claude\skills\infrontofx`) and `<blender-4.2.3>` is the Blender 4.2.3 LTS folder

```powershell
$blender = '<blender-4.2.3>\blender.exe'
$skill   = '<skill>'
$sf      = "$skill\sculpt-forge\scripts\blender"
$work    = '<project>\work\puff'

& $blender -b --factory-startup -P "$sf\forge_sculpt.py" -- --spec "$skill\sculpt-forge\templates\sculpt-spec.example.json" --out $work
& $blender -b --factory-startup -P "$sf\validate_sculpt.py" -- --blend $work --json "$work\qa.json"
& $blender -b --factory-startup -P "$sf\validate_sculpt.py" -- --blend "$work\1nfx_puff_trophy.blend" --high "$work\_high\1nfx_puff_trophy_high.blend"
& $blender -b --factory-startup -P "$sf\render_sculpt.py" -- --blend $work --out "$work\renders" --qa "$work\qa.json"
& $blender -b --factory-startup -P "$skill\prop-forge\scripts\blender\validate_prop.py" -- --blend $work
& $blender -b -P "$skill\prop-forge\scripts\blender\export_prop.py" -- --blend $work --out "$work\stream" --format native --max-res 512 --shared-ytd 1nfx_puff_tex
& $blender -b --factory-startup -P "$sf\sculpt_sweep.py" -- --demo --out '<project>\work\sweep' --export
```

Options of `forge_sculpt.py`: `--only id1,id2`, `--voxel 0.004`, `--budget N`, `--atlas 512|1024`, `--target prop|library` (override every prop), `--no-render`, `--no-validate`, `--tile 640`, `--samples 24`. The 3-piece sample set takes ~46 s (kiosk 25 s, sign 16 s, trophy 6 s) including sheet and preview

Via Blender MCP: exec `sculpt_forge.py` into a namespace where `__name__ == "__main__"` then call `ns["SculptBuilder"](...)`; always pass `font=` as a full path, and rebuild with CLI 4.2.3 before export if the scene is 5.x. Full method in `references/pipeline.md`

## Family builders

Ready-made family builders (signs, cabinets, vessels, organics, round things, map sets) are in `scripts/blender/recipes/`, paired with recipe docs in the reading table

## Original tool choice

| Need | Use |
| --- | --- |
| smooth 0.2-3 m prop: puffy body, puffy sign, puffy letters, cream/drips, lathe cup, organic blobs | `SculptBuilder` in `scripts/blender/sculpt_forge.py` via JSON spec (`scripts/blender/forge_sculpt.py`) or a Python script |
| smooth piece to be assembled into prop-forge's `KawaiiBuilder` | `--target library` gives a `sculpt_mesh` card |
| curved 3-40 m map piece: rounded plaza, curved stairs, rail, arch, planter, light strip | `SweepBuilder` in `scripts/blender/sculpt_sweep.py` then export with map-forge |
| crisp flat panels or hard parts (screen, metal trim) inside a smooth-sculpted body | `bevel_box` / `poly_part` of `SculptBuilder` (Weighted Normal, not filleted into the SDF) |
| ready archetype sets with crisp low-poly 2,400-4,800 tris (ATM, sign post, safe, craft table) | prop-forge `forge_prop.py` / `kawaii_studio.py` |
| map layout ymap/ybn/ytyp, genuine GTA props, lights | map-forge |

## Original reading table

| Task | Read |
| --- | --- |
| shape numbers: edge radius by type, puff values, tubes, stacked letters, cream/drips, relief, fillet, sagitta/segment, tris/m², normals, color and texture, emissive, night, things never to do | `references/smooth-craft.md` |
| engine: stage order, every `SculptBuilder` parameter, every node type, JSON spec schema, Python/MCP, target library, export, speed, troubleshooting | `references/pipeline.md` |
| QA: every `validate_sculpt.py` check with thresholds and fixes, `render_sculpt.py`, how to read clay/zebra/colour, measured baseline | `references/qa.md` |
| map pieces: `SweepBuilder`, path/profile, budgets, hard-edge guard, RAGE vertex colour, UV world tiling, `export_map`/`inspect_map` | `references/map-pieces.md` |
| sign and puffy letter recipes | `references/recipes-signs.md` |
| cabinet and machine recipes (ATM, safe, kiosk, vending) | `references/recipes-cabinets.md` |
| box, chest and vessel recipes | `references/recipes-containers.md` |
| organic recipes (clouds, slime, blob mascots, trees) | `references/recipes-organics.md` |
| round things recipes (cup, base, puck, lamp, lathe pieces) | `references/recipes-rounds.md` |
| map piece set recipes | `references/recipes-mapkit.md` |

## Original hard rules

**Custom normals are the last geometry step.** The order is reduce, triangulate, then transfer normals. After transfer only UV, color, material, move/rotate/uniform scale and join are allowed. Never run kawaii's `_clean_mesh_bmesh` (mark sharp > 32° skews normals 79.5°), smooth, subsurf, decimate, remesh, Weighted Normal, `set_sharp_from_angle` or non-uniform scale (10.4° skew). Always triangulate before transfer, because Sollumz re-triangulating quads can shift normals by up to 20.5°

**Save with 4.2.3.** `export_prop.py` and `export_map.py` in 4.2.3 cannot open files saved from 5.x. Work modeled via MCP on 5.x must be rebuilt with CLI 4.2.3 before export (the engine warns `saved by Blender ...; rebuild with the 4.2.3 CLI`)

**One CLI process per set.** Under `-b` every `SculptBuilder()` calls `read_factory_settings` to clear the scene; never hold objects across builders; use `forge_sculpt.py` or `SpecRunner`, which create one piece at a time for you

**Budgets.** per prop by `size_class` (hero 12,000, medium 6,000, small 3,000 tris, `budget` can override), 1-4 materials (one per finish), power-of-two textures no larger than 2048 and one shared palette for the whole set, map shell no more than 40,000 tris. Do not use normal maps for smoothness, mesher adaptivity, octree remesh, Laplacian smooth or Decimate symmetry

**Copyright.** Reference clips and files are other creators' work; use only their shape language and numbers. Never copy names, logos, characters, mascots, 1:1 layouts or textures, and never write their brand names into files, specs, roles or documents. Every set uses our own brand name (`1nfx_`)

**Coordinate contract.** A single mesh named like the file, transforms applied, lowest point z = 0 centered in X/Y (the engine handles it), collision boxes `<id>_col_N`. Never change name or origin after wiring into the server; fix orientation with heading in spawn code

**Report truthfully.** `SCULPT_QA fail=0` and render images are Blender results, not in game. Until the owner sees it in game, say it is not tested in game

**Python code.** New builder scripts are class + method, no comments/docstrings, no lambda or nested functions, only `main()` under `if __name__ == "__main__"`, using only bpy, bmesh, mathutils, numpy, pyopenvdb and stdlib, taking explicit paths so they can be exec'd via MCP (not relying on `__file__` alone)

