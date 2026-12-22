# QA: checking smoothness by numbers and by eye

## 1. QA gate

1. `forge_sculpt.py` (or our own builder) gives `SCULPT_DONE ... "validate": {"fail": 0, "warn": 0}` = passes prop-forge's prop contract
2. `scripts/blender/validate_sculpt.py --blend <out>` on the whole folder (it finds `_high/<id>_high.blend` itself) gives `SCULPT_QA fail=0`, and every WARN can be explained
3. `scripts/blender/render_sculpt.py`, then open and visually check clay, zebra, turntable and colour for every piece
4. prop-forge `validate_prop.py` gives `RESULT fail=0 warn=0`, then `export_prop.py`. Map pieces use map-forge's `MAP_INSPECT_PASS fail=0` as the final gate (`references/map-pieces.md`)

Numbers pass but the image looks bad counts as fail. A good image with a FAIL must be fixed, or the reason recorded as a metric limitation (section 6)

## 2. `validate_sculpt.py`

```powershell
& $blender -b --factory-startup -P "$sf\validate_sculpt.py" -- --blend <file or folder> [--high <out>\_high\<id>_high.blend] [--high-object <name>] [--no-high] [--target auto|prop|map|library] [--budget N] [--json <qa.json>] [--prop-validator <path>]
```

| Option | Meaning |
| --- | --- |
| `--blend` | `.blend` file or folder (skips files ending in `_high.blend`); empty = the open scene |
| `--high` | high-poly file used to compare normals, surface, `folds` and `lumpiness`. By default it looks for `<stem>_high.blend` next to the file, then `_high/<stem>_high.blend` (the layout sculpt-forge writes), so a whole folder can be checked without passing it. Pass it when high is elsewhere (the value applies to every file in the folder) |
| `--high-object` | object name in high (default tries `<id>_high`) |
| `--no-high` | skip the high comparison: no `normal_error`/`deviation`, and `folds`/`lumpiness` use the no-high thresholds |
| `--target` | `auto` = `map` if there is `map_forge` meta or a material has `map_forge_shader`, else `prop`; `library` uses prop smoothness thresholds but checks no contract |
| `--budget` | tris budget for `validate_prop` (default read from meta) |
| `--json` | write results as JSON (used with `render_sculpt.py --qa`) |
| `--prop-validator` | path to `validate_prop.py` when not found automatically (exec via MCP) |

Drawable checked: the object named like the file; else meshes with `prop_forge`/`map_forge` meta; else all visible meshes. Collision boxes (`_col_` or `prop_forge_collision`) are excluded. The mesh is measured after modifiers with ARMATURE off

high must match low (box difference no more than max(2 cm, 25% of diagonal)), else `high_poly` warns they are different shapes and every check relying on high (`normal_error`, `deviation`, and the high parts of `folds` and `lumpiness`) is skipped

Output format: header line `== <file> :: <drawable> [<target>]`, then one line per check `LEVEL key: ข้อความ` (LEVEL = `OK`, `INFO`, `WARN`, `FAIL`), `RESULT <drawable> fail=N warn=M`, summary `SCULPT_QA_SUMMARY drawables=N files=M` and the last line `SCULPT_QA fail=N warn=M`. Headless returns exit code 1 on any FAIL. JSON has the shape `{"drawables": [{"file", "drawable", "target", "fail", "warn", "checks": [{"level", "key", "text"}], "metrics": {...}}], "fail", "warn"}`

Through MCP: `ns = runpy.run_path(r"<skill>\sculpt-forge\scripts\blender\validate_sculpt.py", run_name="mcp")` then `ns["SculptValidator"](ns["CommandLine"].parse([])).run()` checks the open scene. In the UI never pass another `--blend` file (it opens over the scene, or refuses if unsaved)

## 3. All checks, thresholds and fixes

Values in [map] brackets are the map target's thresholds where they differ from prop/library

| key | Measures | WARN | FAIL | Fix |
| --- | --- | --- | --- | --- |
| `contract` (prop) | lines from `validate_prop.validate_scene`: name, single mesh, transform, lowest point z = 0, XY center, size, tris vs budget, NaN, degenerate, loose vertices, UV, materials 1-4, power-of-two textures, collision boxes, orphans | per validate_prop | per validate_prop | per the message; the engine already handles it, failures usually come from hand-editing after build |
| `color1` (prop) | `Color 1` must be BYTE_COLOR / CORNER | no `Color 1` (export writes pure white, no AO) | wrong type or domain (export deletes it) | use the engine's values; never recreate as FLOAT/POINT |
| `uv_layers` (prop) | UV layer count | several layers | no UV (without TEXTURE0 the prop is black) | keep one layer; export renames it to `UVMap 0` |
| `normal_maps` (prop) | NORMAL_MAP/BUMP nodes or `BumpSampler` | found | | prop export does not bind normal maps; model real bevels |
| `density` | tris / m² | > 3,000 at ≥ 8,000 tris, or < 60 at ≥ 500 tris [map = INFO] | | spend budget on curves and silhouette, not whole-body density |
| `triangles` | non-triangle faces | quads without custom normals | quads with custom normals (Sollumz triangulation shifts them 20°) | triangulate before transferring normals |
| `custom_normals` | has custom split normals | none | | transfer from high, or Weighted Normal as the last step |
| `shells` | shell count | > 8 [map = INFO] | | fuse parts with fillet instead of stacking |
| `interpenetration` | interpenetrating shells (BVH overlap) | present | | fillet or a collar covering the joint; polygon parts and deliberately separated map pieces always warn |
| `split_edges` | share of split-normal edges | > 2% [map 40%] | > 10% [no FAIL for map] | smooth everything, split only architectural corners ≥ 60-90° |
| `soft_splits` (map) | split edges at angle < 45° | > max(20, 10% of split edges) | | keep curves and bevels smooth |
| `topology` | open or non-manifold edges after 0.1 mm weld | INFO | | check when open edges are not intended |
| `dihedral` | inter-face angle on smooth edges, measured both per edge and weighted by edge length; the grade comes from per edge unless the length-weighted one grades better and the length-weighted median ≤ 12°, then length-weighted is used (section 3.1) | p90 > 30°, > 12% over 30°, > 6% over 45° | p90 > 45°, > 25% over 30° [map downgrades to WARN] | add budget, cut needless small detail, add fillet at small grooves |
| `folds` | smooth edges folded > 120° where high does not turn with them, and neighbor faces with reversed winding (section 3.1). Without high, every folded edge counts | present (or a sharp edge > 120°) | > 24 edges, or > 0.1% of the surface (counting only folds from reduction) | raise fillet at narrow joints to 1.2-1.6 × r of the small part (not budget) |
| `sagitta` | 500 × face width × tan(θ/4) over curved edges 2-60°, length-weighted | p99 > 3 mm [map 32] | p99 > 9 mm [map 120] | add budget or segments per the table in `references/smooth-craft.md` |
| `flat_panels` | tilt of corner normals on large flat panels | weighted normals: p95 > 1.5° / transferred: mean > 12° | | transferred ones are INFO, acceptable (pillow shading); for crisp panels use polygon parts + Weighted Normal |
| `lumpiness` | shading wobble (residual of the normal field on smooth surface < 12°) and surface roughness (quadric residual on surface < 40°), area-weighted, flat panels skipped. With high: measures only where low differs from high at the same point and scale (section 3.1) | with high: median > 0.65° / > 1.25°; without: > 1.0° / > 1.6° | with high: > 1.4° / > 2.8°; without: > 1.6° / > 3.0° | check zebra first; real lumps are fixed at the source. Lower voxel or reduce less; for rippled normals transfer from high as the last step |
| `split_ratio` | export vertices (position + normal + UV + color) per welded vertex | > 2.5 [map 2.8] | > 3.0 [map 3.5] (~3 = triangle soup) | weld and smooth, continuous UVs |
| `high_poly` | high's box vs low | differs more than max(5 mm, 2% of diagonal) | | over max(2 cm, 25%) counts as a different shape and the comparison is skipped; check `--high`/`--high-object` |
| `normal_error` | corner normals vs high's normal at the closest point | mean > 1° or max > 10° | mean > 2° or p99 > 10° | a single high max in a deep groove is normal; look at p99 |
| `deviation` | two-way area-weighted surface distance (p95) | p95 > 1 mm or any single point > 5 mm [map 5 / 40 mm] | p95 > 3 mm [map 15] | high max high → low is usually specks or cavities dropped by repair; check the image for missing visible parts |
| `modifiers` | unapplied modifiers | present | | apply before export |
| `drawable`, `mesh`, `exception` | mesh not found, empty mesh, error | | all cases | read the message |

Extra checks for the map target: shell / mesh / file names match and are lowercase (file mismatch = WARN, bad format = FAIL), transform applied and no parent (FAIL), `walk_surface` (up-facing surface at z = 0 ≥ 5% of up-facing surface or ≥ 0.5 m², or lowest point within 2 cm; else WARN), `uv_layers` (no UV or constant UV = FAIL; > 8 m per UV unit, multiple layers or a name other than `UVMap 0`/`UVMap` = WARN), `color1` (mean R on non-emissive faces < 90, G > 45 outdoors, B < 90, A < 250 = WARN; wrong type = FAIL), `materials` (no material or texture missing from disk = FAIL; no `map_forge_shader`, shader outside the set, no `DiffuseSampler`, normal/glass shader without `BumpSampler` = WARN), `metadata` (`collision_material` outside the set = WARN), `colliders` (missing = WARN; open non-manifold or volume ≤ 0 = FAIL), tris > 40,000 = FAIL

lumpiness skips smooth areas smaller than 2% of the surface, and is skipped entirely if less than 5% can be measured. The deciding value is the area-weighted median, so lumps covering less than half the surface can pass: always judge with zebra too. Reference values without high (absolute): good meshes are ≤ 0.75° (fine) and ≤ 1.01° (coarse), e.g. high from SDF 0.38, metaball 0.27, voxel after corrective smooth 0.55; bad meshes are 1.15-1.74° (fine) or 2.33-3.99° (coarse). High-relative values: 38 engine outputs 0.00-0.33° (roughness) and 0.00-0.19° (wobble); the bad set 0.88-1.73° (wobble) and 1.33-2.99° (roughness)

### 3.1 High-poly-based and length-weighted checks (gate v2, 2026-11-24)

These three checks once measured the wrong thing (demo FAIL on 7 of 38 pieces came from the measurement, not the shapes), so they were re-measured to match their intent. The old values remain in the messages and metrics.

**folds** is meant to catch folds created by reduction. A smooth edge on low bent over 120° where high itself bends similarly nearby is a design feature (thin plate rim, bread score, cream groove), not a fold. Method: find the closest points on high to the centroids of both faces of the edge and take high's face normals there. The edge is a design crease when (1) the two high normals differ by at least low's angle − 45° (`fold_crease_slack_deg`) and (2) both low faces tilt no more than 60° from high's normal at their own position (`fold_agree_deg`). A reduction fold has one face flipped relative to high (tilted 90-175°), or high barely bends there, so it is still counted. Reversed-winding faces always count. The message reports the counted number and "N more ... follow a crease" with the old total (`all folds`). Metrics: old `fold_edges_smooth`, `fold_area_share` (all edges) and new `fold_edges_crease`, `fold_edges_counted`, `fold_area_share_counted` (the deciding value), `fold_reference`. Evidence: `org_pastry`: 28 of 29 edges have high bending 112-149° and faces ≤ 28° from high; the remaining edge has low folded 174° with high bending only 123° and a face tilted 66°, so it is counted. Counted edges of `cab_kiosk`, `round_drum`, `ctr_loot_chest`, `org_blob` have faces tilted over 60° from high (mostly 90-175°) or high bending over 45° less than low

**dihedral** per-edge counting lets the many short edges of small detail (letters, sprinkles) dominate p90 even when large surfaces are smooth, so it is also measured weighted by edge length (`p50_length`, `p90_length`, `over20/30/45_length` in `smooth_dihedral`). But deciding purely by length-weighting fails: 3 boxy set pieces (atm, gachapon, loot) dropped from FAIL to WARN because long flat-panel edges dilute the bevels, and a good 3-segment bevel box (30° edges running the length of the box) got a new WARN. So the rule is: per-edge grade, unless the length-weighted grade is better and the length-weighted median ≤ 12° (`dihedral_detail_p50_deg`: most surface edges turn no more than 12°, so the high angles sit on short detail edges). This rule can only lower, never raise, the grade. Length-weighted median of the boxy set 16.2-24.9°, sculpted demo pieces 3.4-12.8°. The message appends "the per-edge FAIL comes from short edges ..." when the length-weighted grade is used. `gate` in metrics is `length` or `edge`

**lumpiness** the old value mixed design curvature with lumps: an 18-point quadric and 12-point normal field cannot follow thin tubes, edge tubes, lamp ribs, letter patterns or pillow grooves, so smooth shapes read as lumps. With a matching high, each point uses the same neighbors, frame and model but fits the low − high field instead: roughness uses the vertex's distance from the closest point on high along the center point's normal; wobble uses the difference between low's shading normal and high's normal at the same point. Least squares is linear: old residual = high's residual (design curvature) + difference field residual. So the difference field is exactly what low added, with no need to guess feature size or thickness, and thin tubes that low follows drop out. Per point the smaller of the difference-field residual and the old value is used (a low smoother than a high with voxel ripple is not penalized). Thresholds = old thresholds minus the design curvature of good meshes (1.01° coarse, 0.75° fine) in quadrature: √(1.6² − 1.01²) = 1.24 → 1.25, √(3.0² − 1.01²) = 2.83 → 2.8, √(1.0² − 0.75²) = 0.66 → 0.65, √(1.6² − 0.75²) = 1.41 → 1.4. The message starts "vs high-poly" and appends "old absolute medians (design curvature included)". Metrics `lumpiness_deg` (old value), `lumpiness_vs_high_deg` (deciding value, has `difference_p50` before clamping by the old value), `lumpiness_gate` (`vs_high` or `absolute`) and `lumpiness_high_lookup`. Limit: lumps already in high (voxel or SDF raster ripple) are carried into low and not counted; check zebra or check high alone with `--blend <out>\_high\<id>_high.blend --no-high --target library` and read the `lumpiness` line (the high of `org_pastry` gives wobble 0.65° roughness 0.28°). Without high, everything uses the old values and thresholds (thin tubes can still read as lumps)

## 4. `render_sculpt.py`

```powershell
& $blender -b --factory-startup -P "$sf\render_sculpt.py" -- --blend <file or folder> --out <dir> [--views 4] [--res 900] [--qa <qa.json>] [--samples 32] [--engine auto|workbench|eevee|cycles] [--no-zebra] [--no-lineup]
```

| Output | Content |
| --- | --- |
| `<name>_clay.png` | grey clay with Workbench studio light, 3/4 front-left view, 24° elevation |
| `<name>_zebra.png` | 14-stripe zebra matcap (reflection lines) |
| `<name>_colour.png` | real material times `Color 1` (map uses channel R) in Eevee Next |
| `<name>_turntable.png` | clay from several angles (`--views` 4 = 2 × 2 grid) |
| `lineup_clay.png`, `lineup_colour.png`, `lineup_zebra.png` | all pieces in the folder combined (≥ 2 pieces); captions include `F<n> W<n>` when `--qa` is passed |
| `render_manifest.json`, `_tiles/` | file list, engine used, and temp files (matcap EXR, per-angle images) |

Engine order: clay uses Workbench → Eevee → Cycles CPU, colour uses Eevee → Cycles → Workbench, zebra uses Workbench only. Result lines `RENDER <name> clay=ok colour=ok zebra=ok turntable=ok engines={...} 0.8s` and `SCULPT_RENDER drawables=N rendered=N failed=N lineup=... out=...`; exit code 1 when a piece got no image at all. Takes ~0.5-0.9 s per piece; renders in a temporary scene that is then deleted. In the UI it temporarily changes the solid light and studio light preferences and then restores them

Through MCP: `ns = runpy.run_path(r"<skill>\sculpt-forge\scripts\blender\render_sculpt.py", run_name="mcp")` then `ns["SculptRenderer"](ns["RenderOptions"].parse(["--out", r"<dir>"])).run()`

## 5. Reading the images

You must open and view every image (read the PNG files) before saying it passes

| Image | Good | Bad and cause |
| --- | --- | --- |
| clay | round silhouette without steps, joints flow as fillets, continuous highlights, sharp letters | faceted steps on round things (too little budget or segments), hard cut lines at joints (no fillet), banded highlights (coarse bevel), diagonal crosses on flat panels (large triangle panels + transferred normals), letters crumpled into lumps (letters smaller than voxel allows or too little budget), small parts missing (dropped as specks) |
| zebra | continuous smooth curved bands, density following curvature | bands breaking at angles along edges (crease or facet), bands shattered into saw teeth or grains on smooth surfaces (lumps or uneven normals = `lumpiness`), bands radiating from flat panel corners (transferred normals tilted at corners = `flat_panels`). Bands circling regularly along cream scallops, beads or letters are design, not defects |
| colour | sharp color boundaries, soft dark AO in crevices (`Color 1` minimum ~194), emissive parts glow, letter outlines clearly visible | smeared sawtooth colors (voxel coarse vs color line), missing outline (outline layer puff too small), whole body too dark or too bright |
| turntable | back and sides as smooth as the front | folds or drips hidden at the back, floating base |
| lineup | the whole set uses one shape language (radii, puff values, palette) with realistic relative sizes | one piece looks harder or coarser than the others |

## 6. Measured baselines

### Gate v2: calibration (2026-11-24)

The same files checked with the old gate and gate v2, without rebuilding (`validate_sculpt.py --blend <โฟลเดอร์>` folder by folder):

| Set | Old gate | Gate v2 |
| --- | --- | --- |
| synthetic test set, 16 pieces (table at the end of this section) | fail=16 warn=32 | fail=16 warn=32; every piece got FAIL/WARN on the same checks: lumpy blob `lumpiness` FAIL (old roughness 3.99° → vs high 2.99° > 2.8), playdough `lumpiness` FAIL (wobble 1.74° → 1.73° > 1.4), 8-sided cylinder `dihedral` FAIL (38% of length over 30°), folded `folds` FAIL (12 flipped faces), triangle soup and quads with custom normals FAIL, kitbash with Weighted Normal after triangulate WARN 1.17°, and voxel mascot WARN 2.33° (no high so old values used) |
| boxy set, 14 pieces | fail=28 warn=95 | fail=28 warn=95; `dihedral` FAIL 14/14 (length-weighted median 16.2-24.9° > 12, so no exception) |
| adversarial set with high (next table) | fail=8 warn=20 | fail=7 warn=20; every bad case gave the same result; what dropped are design creases |

Adversarial set (every piece has `<id>_high.blend` next to the file):

| case | How built | Old gate | Gate v2 |
| --- | --- | --- | --- |
| pleat | ellipsoid reduced to 2,000 tris, 14 vertices moved tangentially 1.6 × edge (winding not reversed), then normals transferred | FAIL `folds` 54 edges | FAIL `folds` 54 edges (no edge meets the design-crease condition) |
| lumpy tube | torus tube r 3 cm 60 × 12 with ±2.5 mm bumps, 6 cm wave, then normals transferred | WARN `lumpiness` 2.32° | WARN 1.33° (> 1.25) |
| lumpy tube, no normal transfer | as above with ordinary normals | WARN `lumpiness` + FAIL `normal_error` | unchanged |
| voxel steps | overlapping UV spheres 12 × 6, voxel 0.01, reduced to 2,400 tris (high = UV 64 × 32 voxel 0.004 + smooth) | WARN 2.33° | WARN 1.86° |
| WN ripple | UV ellipsoid 28 × 14 triangulated then Weighted Normal | WARN wobble 1.01° | WARN 0.88° (> 0.65) |
| crease lathe (good piece) | lathe with 3 V grooves (surface bends 136°), 36 sides, normals transferred | FAIL `folds` 108 edges | `folds` OK: 108 edges are design creases (`dihedral` still FAIL because sharp grooves are shaded smooth) |
| good tube 60 × 12 and tube reduced to 1,400 tris | normals transferred | `lumpiness` OK (roughness 1.36° / 0.96°) | `lumpiness` OK (0.00° / 0.19°), other checks unchanged |

Other checks of every case give the same results (e.g. `deviation` FAIL on voxel steps and WN ripple)

demo after the engine and recipe fix round (38 pieces, not rebuilt): `SCULPT_QA` fail 7 → 0, warn 140 → 109

| Set | fail | warn | Changes |
| --- | --- | --- | --- |
| signs (6) | 1 → 0 | 30 → 25 | `sign_script` `lumpiness` FAIL (roughness 3.30°) → OK vs high 0.26°, `dihedral` WARN → OK (length-weighted p90 29.6° median 10.3°) |
| cabinets (5) | 1 → 0 | 18 → 10 | `cab_case` `lumpiness` FAIL 3.43° → OK 0.33° |
| organics (6) | 1 → 0 | 28 → 21 | `org_pastry` `folds` FAIL 29 edges 0.194% → WARN 1 edge 0.004% (28 edges are design creases) |
| rounds (6) | 1 → 0 | 26 → 19 | `round_lantern` `lumpiness` FAIL 3.82° → OK 0.22° |
| containers (6) | 3 → 0 | 20 → 16 | `ctr_corner_crate` `lumpiness` FAIL (wobble 2.21°, roughness 4.03°) → OK (0.00° / 0.24°), `ctr_padded_cube` wobble 1.92° → OK 0.02°, `ctr_striped_box` `dihedral` FAIL (per edge p90 50.7°) → WARN (length-weighted p90 34.7° median 7.8°) |
| mapkit (9, target map) | 0 → 0 | 18 → 18 | unchanged |

No piece got a new FAIL or WARN. What disappeared are WARN `lumpiness` (tubes, rounded edges, letters), `dihedral` (high angles on short edges) and `folds` (design creases). Problems still visible by eye (WARN level): puffy sign front panels have triangular shading breaking radially around letters (every sign, `flat_panels`), hanging rings and roof/base edges of `round_lantern` are faceted (`dihedral` p90 39-40° both ways), side panels of `ctr_striped_box` have long triangular shading from the sign corners

The rest of this section was measured with the pre-v2 gate

### Example spec (`templates/sculpt-spec.example.json`, Blender 4.2.3, 2026-11-24)

| Piece | tris / budget | validate_prop | validate_sculpt folder | with `--high` |
| --- | --- | --- | --- | --- |
| `1nfx_puff_kiosk` | 11,760 / 12,000 | 0 / 0 | FAIL `folds` (39 edges, worst fold 178°, 0.013% of surface), WARN `dihedral` (p90 35.4°, 14.4% over 30°), WARN `lumpiness` (wobble 1.48°) | fail=1 warn=4: `normal_error` mean 0.73° p99 5.66° max 64.6°, `deviation` p95 0.73 mm (high → low max 41 mm) |
| `1nfx_puff_sign` | 8,820 / 9,000 | 0 / 0 | FAIL `lumpiness` (roughness 4.08°, wobble 1.31°), WARN `folds` (15) | fail=1 warn=3: `normal_error` mean 0.30° p99 2.35°, `deviation` p95 1.14 mm |
| `1nfx_puff_trophy` | 6,860 / 7,000 | 0 / 0 | fail=0 warn=0 | fail=0 warn=2: `normal_error` mean 0.18° p99 0.93° (max 118.8° single point), `deviation` p95 0.55 mm (high → low max 90 mm) |

The whole folder gets `SCULPT_QA fail=2 warn=3`, with every piece passing: sagitta p99 0.71-1.29 mm, split edges 0%, split ratio 1.04-1.16, 1 shell, no interpenetration, `flat_panels` as INFO (kiosk mean 6.67° p95 13.09°)

Measured fix experiments:

| Change | Result |
| --- | --- |
| kiosk `fillet` of scallops and drips 0.02/0.015 → 0.035 | folds 39 → 0, `SCULPT_QA fail=0 warn=2`, looks almost identical, faster build (19 s) |
| kiosk `--budget 16000` | folds 48 (still FAIL), dihedral p90 32.6° |
| kiosk `stage_ratio` 6 | folds 45 (still FAIL) |
| kiosk `--voxel 0.004` | folds 36 (still FAIL), normal max 14.2°, build 42 s |
| kiosk `--budget 8000` | folds 63, dihedral p90 43.4°, lumpiness FAIL |
| sign `--budget 14000` | lumpiness still FAIL (roughness 2.60°) + density WARN 4,075 tris/m² |
| sign: scalloped edge changed to rounded rect | roughness 4.08° → 1.93° (WARN); most of the FAIL value came from the designed scallops |
| sign: panel puff removed / letters removed | still FAIL (4.83° / 2.39°) |

### Other examples run

| Set | Result |
| --- | --- |
| CAFE sign in `references/pipeline.md` (5,880 tris) | fail=0 warn=2 (single fold 122°, normal max 20.7°) |
| sign with 0.12 m letters at 3,000 tris (letters hit the edge) | fail=1 (lumpiness wobble 2.02°); letters crumpled in clay. Fixed with `max_width`, bigger letters and budget 6,000 |
| probe kiosk from SDF, 3,000 tris | fail=0 warn=1 (fold 6 edges 164°) dihedral p90 18.0°, sagitta p99 0.59 mm, lumpiness 0.12 / 1.01°, normal mean 0.11° max 1.9°, deviation p95 0.46 mm |
| SDF reduced to 6,000 / 3,000 / 1,500 tris | 0/0, 0/1 (fold), 0/0; sharp union (k = 0) FAIL normal p99 31° deviation 6 mm |
| demo map shell of `sculpt_sweep.py` | `SCULPT_QA fail=1 warn=7` (details in `references/map-pieces.md`) even though `MAP_INSPECT_PASS fail=0 warn=0` |

### Old-style boxy low-poly set (14 props from the kawaii path before sculpt-forge)

`SCULPT_QA fail=28 warn=95`, with the prop contract passing on every piece: `dihedral` FAIL 14/14 (p90 44.9-52.6°, 31.6-45.7% of edges over 30°), `split_edges` FAIL 13 + WARN 1 (9.1-39.5%), `sagitta` WARN 12 + FAIL 1 (p99 2.7-10.3 mm), every piece WARN for no custom normals, untriangulated quads, 56-234 shells and interpenetrating shells, smeared flat-panel shading on 13 pieces, sharp edges > 120° on 11, coarse lumps on 2 (~2.2°). split ratio passed everywhere (1.20-2.03). This is what work that looks like stacked boxes looks like

### Synthetic test set

| case | Result |
| --- | --- |
| lumpy blob | fail=3: roughness 3.99°, normal mean 6.12°, deviation p95 7.65 mm |
| 8-sided cylinder | fail=4: split 38%, dihedral p90 45°, sagitta 19 mm, deviation 19 mm |
| playdough | fail=3: wobble 1.74°, normal mean 3.84°, deviation 4.19 mm |
| triangle soup | fail=2: split 100%, split ratio 5.93 |
| folded | fail=1: 12 flipped faces, 4.5% of surface |
| custom normals on quads | fail=1 |
| `Color 1` as FLOAT_COLOR/POINT | fail=1 |
| SDF with plain normals, no transfer | fail=1: normal max 78.6° |
| voxel mascot | warn=4: roughness 2.33°, smeared panel 14° |
| kitbash | warn=2: 5 interpenetrating shells, Weighted Normal after triangulate ripple 1.17° |
| plain smooth box | warn=2: panel tilt 10.43°, no custom normals |
| rounded box with Weighted Normal, good cylinder | 0 / 0 |
