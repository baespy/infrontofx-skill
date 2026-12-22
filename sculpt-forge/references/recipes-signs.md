# Recipes: signs and puffy lettering

`scripts/blender/recipes/signs.py` is a set of 6 ready puffy-sign builders on `SculptBuilder`. Each ends as a single prop that passes the prop-forge contract: truly rounded sign plate, a main word puffed in three layers (plaque → outline → letters), piping following the outline, posts and bases filleted together, collision boxes preset. General shape numbers are in `references/smooth-craft.md`; this file only gives the values the recipes use and the measured results.

## 1. When to use

| Need | builder |
| --- | --- |
| cloud-top shop sign on twin posts, one main word | `lobed_plaque_sign` |
| stop sign, curved head on a single post, round disc mid-post | `stop_sign` |
| wayfinding post, arrow head, small screen on the post | `arrow_pillar` |
| info totem, large recessed screen, sticker plate on top | `totem` |
| squircle shop sign with scalloped top, icon under the word | `squircle_sign` |
| tabletop sign, single-stroke (monoline) script | `script_plaque` |

Do not use this family when:

- the sign is over ~3 m or part of the map: use `SweepBuilder` per `references/map-pieces.md`
- multi-line secondary text: make it a texture on a raised module; 3D letters are only for one main word (`references/smooth-craft.md` section 5)
- crisp low-poly signs that need no smoothness: use prop-forge archetypes

Recipes are callable only from Python (CLI or MCP); the `forge_sculpt.py` JSON spec cannot call a recipe

## 2. Shared family structure

| Part | How it works |
| --- | --- |
| `SignsBuilder.create(engine, prop_id, panel_tilt=9.0, hold=None, **kwargs)` | creates a `SculptBuilder` subclass that runs `PanelNormals.flatten` after normal transfer: finds flat panels (adjacent faces tilted ≤ 0.75°, area ≥ 0.003 m² or 0.2% of surface) and pulls corner normals tilted from the panel by ≤ `panel_tilt` to match it, so sign faces are flatter and crisper. `panel_tilt=0` and `hold=None` give a plain `SculptBuilder`; `hold` (dict) also mixes in `PlanarHold`; all other kwargs go to `SculptBuilder` |
| `PlanarHold` (`hold={...}`) | same as cabinets' `PlanarHoldMixin`: after the first (stage) reduction, merge faces tilted ≤ `hold_angle` 2° into n-gons; panels ≥ `hold_area` 0.01 m² get their border vertices pinned (randomly capped at `hold_share` 15% of budget), and when `hold_reach` > 0 (default 0.02) the panel border is moved in to where the surface is truly flat (`hold_tilt` 1°), then the final reduction. So plate faces keep no long triangles fanning from letter bases. `hold_flat` (m) pins only n-gons flat within this value. Accepted keys: `hold_angle`, `hold_area`, `hold_share`, `hold_reach`, `hold_tilt`, `hold_flat`. If the engine lacks a needed method (`reduce`, `protection`, `clean_collapse`, `snap_role_lines`, `relabel_faces`, `discard`) it is skipped |
| `Field2D(blend, offset)` | 2D SDF outline of several shapes unioned with smooth-min `blend` (cloud lobes fuse roundly into the plate); `grown(d)` expands the whole field (for the word's outline plate); `contour(-inset)` finds lines equidistant from the edge (used as piping path) |
| `slab(b, field, depth, edge, puff, ...)` | extrudes `Field2D` into an SDF plate via the engine's `primitive("extrude", ...)`; `edge` = plate edge radius, `puff` = domed face |
| `layered_word(...)` | three-layer puffy word: outline plate = letters expanded `outline` × cap height, protruding `plate_proud`; letters protrude a further `letter_proud`; both layers sink `embed` into the layer below |
| `Frame(origin, rot)` | places the whole sign with `base` and turns sides (`turned(180)` used for the back) |
| `roles` | dict overriding roles per part, keys per `SignsRecipes.families`, e.g. lobed: `plaque`, `outline`, `letters`, `piping`, `post`, `foot` |
| `face_puff` | default 0.0, flat face; a positive value domes the face. The demo no longer uses it because `hold` makes faces smooth without bulging |
| `ground=True` | `cut` below z = 0, fillet 0.012, flat base that sits on the floor |
| `collide=True` | collision boxes set from sign body and posts (does not rely on `colliders="auto"`) |
| `PartStats.tris(b, prop_id, parts)` | counts tris per part after build, to see which part eats the budget (demo prints it as `SIGNS_PARTS`) |

Fonts: this family's letters come from `GlyphOutlines` (TTF → 2D outline → `Field2D`), not the engine's `text()`. `SignsRecipes(font)` takes a TTF path; `None` gives Blender's default font, so use `EngineLoader.font()`, which looks at the argument, env `SCULPT_FORGE_FONT`, then TitanOne in `prop-forge/assets/fonts/`. Under MCP pass the full path

## 3. Builders and their values

Numbers in parentheses are defaults in meters

| method | What it does | Main parameters | Why these values |
| --- | --- | --- | --- |
| `lobed_plaque_sign(b, text="CAFE", base, ...)` | 3-lobe cloud-top plate on twin posts + bottom-open piping + puffy word | `width` 1.9, `height` 0.88, `thickness` 0.15, `lobes` 3, `lobe_amp` 0.13, `corner` 0.2, `lift` 1.12, `letter_height` 0.36, `piping_radius` 0.042, `piping_inset` 0.096, `piping_gap` 0.5, `post_spacing` 0.54, `post_radius` 0.058, `foot_radius` 0.16 | plate edge 0.45 × thickness = 6.8 cm (slab rule 35-50%), piping r 4.2 cm = 2.2% of width (rule 1.5-3%), 2.3r from the edge, tube ends end in 1.35r balls, post foot Ø 32 cm ≈ 2.8 × post Ø (rule 2.5-3×) |
| `stop_sign(b, text="BUS", base, ...)` | two-tier round base, capsule post, round disc with rim ring, curved-head arch with edge tube on both faces, heart or star finial | `height` 2.75, `arch_width` 0.68, `arch_height` 0.86, `arch_depth` 0.12, `disc_radius` 0.32, `disc_z` 1.62, `post_radius` 0.05, `letter_height` 0.2, `finial` "heart"/"star"/None, `icon` "star"/"heart", `double_sided` True, `text_back` True | post Ø 10 cm (rule 8-10 cm), arch edge 0.4 × thickness = 4.8 cm, edge tube r 2.7 cm (color rim 2-3.5 cm) 5.6 cm from the edge, rounded base 44-46% of base height |
| `arrow_pillar(b, text="PARK", base, ...)` | two-tier base, rounded square post, screen recessed in frame, puffy arrow head, band, word on both faces, star on top | `pillar_height` 1.86, `pillar_size` (0.34, 0.3), `head_length` 1.34, `head_height` 0.46, `head_depth` 0.27, `head_offset` 0.26, `direction` 1.0 (negative = points left), `letter_height` 0.2, `back_text` True, `screen` True, `finial` "star" | post rounded 22% of short side (toy block 15-20%+), head edge 0.34 × thickness = 9.2 cm, screen 0.17 × 0.13 sunk behind a rounded frame (only the screen emissive), head-to-post fillet 0.035 |
| `totem(b, text="INFO", base, ...)` | `pillow_box` cabinet, large screen in a recess, gold tube around the screen, word below, cloud sticker on top | `width` 0.86, `depth` 0.36, `height` 1.62, `screen` (0.6, 0.66), `letter_height` 0.16, `sticker` True, `puff` (0, 0, 0) | body rounded r 9 cm = 25% of depth, gold tube r 2.4 cm following the pillow surface 6.8 cm from the screen, sticker border 3 cm thickness 5 cm (die-cut rule border 1.5-2.5 cm or 3-5% of width) |
| `squircle_sign(b, text="MART", base, ...)` | squircle plate with 5-lobe top, edge tube, divider, word above, icon below | `width` 1.0, `height` 1.3, `lobes` 5, `lobe_amp` 0.07, `exponent` 5.0, `thickness` 0.18, `letter_height` 0.19, `rim_inset` 0.094, `rim_radius` 0.04, `icon` "bag"/"star"/None | lobes 7 cm = 5.4% of height (rule 4-6%), plate edge 0.44 × thickness = 7.9 cm, edge tube r 4 cm 2.35r from the edge, divider r 3.2 cm above plate center at 17% of height, separating word and icon zones |
| `script_plaque(b, word="hello", base, ...)` | pillow base, plate leaning back 8°, thick edge tube, single-stroke script made of tube, heart icon | `width` 1.3, `height` 0.66, `thickness` 0.08, `corner` 0.16, `rim_radius` 0.05, `x_height` 0.19, `tube_radius` 0.021, `tilt` 8.0, `icon` "heart"/None | plate edge 0.42 × thickness = 3.4 cm, script is Ø 4.2 cm tube sunk into the face 45% of r (rule 30-50%), i/j dots are 1.3r balls, the stroke font has only a-z 0-9 `-` `!` `.` and space |

Every builder takes `face_puff`, `roles`, `ground`, `collide` and returns a dict of each part's node

Components you can call yourself:

| method | What it does | Values used |
| --- | --- | --- |
| `layered_word(b, text, frame, face, height=0.3, max_width=None, centre=(0, 0), outline=0.075, plate_proud=0.016, letter_proud=0.026, embed=0.011, puff=0.0, roles=None, fillets=(0.015, 0.01))` | three-layer puffy word on face `face` (the y value of the face surface in the frame) | outline 7.5% of cap height (rule 5-8%), plate protrudes 1.6 cm (1-2 cm), letters protrude 2.6 cm (2-3 cm), letter edge min(0.46 × layer thickness, 7.5% of cap); always set `max_width` so the word does not hit the edge tube |
| `piping(b, frame, path2d, depth_y, radius, closed=False, terminals=1.35, role=None, fillet=None)` | tube along a 2D line on the frame's XZ plane | default fillet 0.42r, open ends end in 1.35r balls |
| `disc_sign(b, frame, centre, radius=0.32, depth=0.12, rim=0.07, icon="star", icon_scale=0.5, double_sided=True)` | round disc, rim ring, raised icon on both faces | disc edge 0.3 × thickness, icon 4.6 cm thick protruding 2.6 cm |
| `sticker_plate(b, frame, art, centre, border=0.022, thickness=0.04, art_lift=0.0045, double_sided=True)` | die-cut plate expanded from `art` (Field2D) by `border` + 4.5 mm raised art slot | returns `slot` (centre, size, plane, role) for placing art later; for now the slot is plain role `art` color |
| `post(b, frame, x, top, radius=0.058, foot_radius=0.16, foot_height=0.12, fillet=0.032)` | capsule post on a round base rounded 45% | post-to-plate fillet 0.55r |
| `script_word(b, word, frame, face, x_height=0.19, tube_radius=0.021, embed=0.45, fillet=0.007)` | single-stroke script from `tube` in one group | stroke ends 1.0r balls |
| `bag_icon`, `cloud_art(width=0.5, star=True)`, `cloud_top_field`, `lobed_squircle_field` | bag icon, cloud shape for stickers, cloud-top outline, scalloped squircle outline | |

## 4. Fillet per joint used by the recipes

| Joint | k |
| --- | --- |
| word outline plate into sign plate | 0.014-0.016 |
| letters into outline plate | 0.009-0.011 |
| piping into plate face | 0.3-0.42r (cloud sign 0.018 on r 0.042) |
| post into plate and base | 0.032-0.034 |
| arch into post / round disc into post | 0.028 / 0.024 |
| arrow head into post | 0.035 |
| totem and squircle body into base | 0.035 |
| screen recess (subtract) | 0.010-0.014 |
| raised icon | 0.010 |
| single-stroke script (group / tube / dot) | 0.007 / 0.005 / 0.004 |
| floor cut | 0.012 |

## 5. Calling from Python

This example has been run (Blender 4.2.3): 3,920 tris, `SCULPT_QA fail=0 warn=5`, `validate_prop` fail=0 warn=0. Lowering the budget to 3,000 (2,940 tris) the word SHOP gets `deviation` p95 4.83 mm (FAIL) and `flat_panels` tilt mean 38.5° vs 14.7° at budget 4,000

```python
import importlib
import os
import sys


class ShopSign:
    def __init__(self, skill, out_dir):
        self.skill = skill
        self.out_dir = out_dir

    def module(self, name):
        folder = os.path.join(self.skill, "sculpt-forge", "scripts", "blender", "recipes")
        if folder not in sys.path:
            sys.path.insert(0, folder)
        return importlib.import_module(name)

    def build(self):
        signs = self.module("signs")
        loader = signs.EngineLoader()
        engine = loader.module()
        recipes = signs.SignsRecipes(loader.font())
        b = signs.SignsBuilder.create(engine, "1nfx_cafe_shop", budget=4000, lod_dist=120.0, set_name="1nfx_cafe", archetype="sign", palette=dict(signs.DemoSet.palette), default_role="cream", voxel=0.005)
        recipes.squircle_sign(b, text="SHOP")
        return b.build(self.out_dir)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    result = ShopSign(argv[0], argv[1]).build()
    print("SHOP_SIGN tris={} blend={}".format(result["tris"], result["blend"]), flush=True)


if __name__ == "__main__":
    main()
```

```powershell
& $blender -b --factory-startup -t 6 -P '<project>\work\cafe\shop_sign.py' -- '<skill>' '<project>\work\cafe\build'
```

- `SculptBuilder` has no `finish()`; finish with `b.build(out_dir)`, which returns a result dict (`tris`, `blend`, `high_blend`, `metrics`, ...) per `references/pipeline.md` section 8
- `EngineLoader(engine_dir=None)` finds `sculpt_forge.py` from the argument, env `SCULPT_FORGE_DIR` or the recipe's parent folder, in that order
- Through MCP: load with `runpy.run_path(r"<skill>\sculpt-forge\scripts\blender\recipes\signs.py", run_name="signs_recipes")`; never use `run_name="__main__"` (it runs the whole demo set). Pass the font as a full path, and rebuild with CLI 4.2.3 before export if the scene is 5.x
- Several signs in one script use the same `set_name` and palette. If roles differ within one folder, the engine writes an extra `<set>_pal_<sha8>.png` (measured), so the set ends up with several palette sheets
- This example does not pass `hold`, so there is still fan shading on the plate face. For real signs pass `hold={}` as in the demo; signs with square posts, stepped bases or screen frames use `hold={"hold_reach": 0.0, "hold_share": 0.08}` (values in `DemoSet.props` section 7)

## 6. demo CLI

```powershell
$blender = '<blender-4.2.3>\blender.exe'
$skill   = '<skill>'
$sf      = "$skill\sculpt-forge\scripts\blender"
$work    = '<project>\work\signs'

& $blender -b --factory-startup -t 6 -P "$sf\recipes\signs.py" -- --out $work
& $blender -b --factory-startup -t 6 -P "$sf\recipes\signs.py" -- --out $work --only 1nfx_sign_stop --budget 3600 --no-render
```

Always cap threads: `QARunner.run` passes `-t <bpy.context.scene.render.threads>` to the child Blender (`validate_sculpt`, `validate_prop`, `render_sculpt`), so children use as many threads as a parent run with `-t 6`, and run one at a time via `subprocess.run`. Never run several families at once

| Option | Default | Meaning |
| --- | --- | --- |
| `--out <dir>` | `<temp>\sculpt_forge_signs` | output folder |
| `--only id1,id2` | all pieces | build only these demo ids |
| `--engine-dir <dir>` | auto-detect | folder containing `sculpt_forge.py` |
| `--font <ttf>` | prop-forge's TitanOne | font of the puffy word |
| `--voxel` | 0.005 | voxel for every piece |
| `--budget` | 0 (uses each piece's budget) | override every piece's budget |
| `--no-qa` | | skip `validate_sculpt`, `validate_prop` and render |
| `--no-render` | | skip `render_sculpt.py` |
| `--res` | 900 | render image size |

Output: `<id>.blend`, `_high/<id>_high.blend`, `1nfx_sign_pal.png`, `qa/<id>.json` and `.log` (`validate_sculpt --target prop --high`), `qa/sculpt_qa.json`, `qa/validate_prop.log`, `renders/` (clay, zebra, colour, turntable, lineup) and `signs_report.json`. Printed lines: `SIGNS_PROP`, `SIGNS_PARTS`, `SIGNS_QA`, `PROP_QA`, `SIGNS_RENDER`, `SCULPT_QA fail=N warn=M`, `SIGNS_DONE`. Headless returns exit code 1 when any piece has a `SCULPT_QA` fail

## 7. Measured demo

Blender 4.2.3, 2026-11-24, voxel 0.005, `lod_dist` 120, set `1nfx_sign`, engine with `SurfaceRefiner`, QA gate v2 (`references/qa.md` section 3.1), one family run `-t 10` via `run_seq.ps1`. Column `hold` is the `"hold"` value in `DemoSet.props`

| id | recipe | `hold` | Size (m) | tris / budget | tris/m² | s | `SCULPT_QA` | `validate_prop` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `1nfx_sign_word` | `lobed_plaque_sign` CAFE, `piping_radius` 0.05 | `{}` | 1.90 × 0.33 × 2.13 | 3,820 / 3,900 | 662 | 17.9 | fail=0 warn=3 (`folds` 4 edges, `normal_error`, `deviation` p95 1.42 mm) | 0 / 0 |
| `1nfx_sign_stop` | `stop_sign` BUS, `text_back=False` | `{}` | 0.78 × 0.54 × 2.94 | 2,448 / 2,500 | 697 | 12.6 | fail=0 warn=3 (`dihedral` p90 43.5°, `normal_error`, `deviation` p95 2.58 mm) | 0 / 0 |
| `1nfx_sign_arrow` | `arrow_pillar` PARK | `{"hold_reach": 0.0, "hold_share": 0.08}` | 1.31 × 0.70 × 2.55 | 3,624 / 3,700 | 689 | 8.6 | fail=0 warn=3 (`folds` 11 edges 0.013%, `normal_error`, `deviation` p95 1.06 mm) | 0 / 0 |
| `1nfx_sign_totem` | `totem` INFO | `{"hold_reach": 0.0, "hold_share": 0.08, "hold_flat": 0.001}` | 1.06 × 0.56 × 2.14 | 3,864 / 3,950 | 673 | 11.6 | fail=0 warn=1 (`normal_error`) | 0 / 0 |
| `1nfx_sign_shop` | `squircle_sign` MART, `rim_radius` 0.048 | `{}` | 1.08 × 0.46 × 1.44 | 2,940 / 3,000 | 662 | 19.2 | fail=0 warn=4 (`dihedral` p90 36.5°, `folds` 2 edges, `normal_error`, `deviation` p95 1.93 mm) | 0 / 0 |
| `1nfx_sign_script` | `script_plaque` hello | `{}` | 1.31 × 0.36 × 0.72 | 1,910 / 1,950 | 665 | 16.8 | fail=0 warn=5 (`split_edges` 3.9%, `dihedral` p90 37.5°, `folds` 3 edges, `normal_error`, `deviation` p95 1.25 mm) | 0 / 0 |

Whole set `SCULPT_QA fail=0 warn=19` (before `hold`, with gate v2 fail=0 warn=25; old gate fail=1 warn=30), `validate_prop` every file fail=0 warn=0, render 6/6. WARN `flat_panels` (triangular fan shading around letters) is gone on every piece. The builder default is still `face_puff` 0.0, and the demo no longer passes `face_puff`

Measured fixes:

| Change | Result |
| --- | --- |
| `hold={}` on every piece (word/shop/stop without `face_puff`) | fan shading on plate faces gone on every sign: word warn 5 → 3, shop 5 → 4, stop 4 → 3, script 5 → 5 (`flat_panels` gone, replaced by `dihedral`). But arrow and totem got `deviation` FAIL p95 4.7 / 4.4 mm (panel border pins of the square post, stepped base and screen frame starve small parts of budget) |
| arrow / totem `hold_reach` 0 | totem passes (warn 1) but has dark triangles on the sticker plate; arrow still FAIL `deviation` 4.60 mm |
| arrow `hold_share` 0.05 + `hold_area` 0.05 | fail=0 but dark triangles on the post head under the sign |
| arrow / totem `hold_reach` 0 + `hold_share` 0.08 (totem + `hold_flat` 0.001) | passes with smooth image: arrow warn 3 `deviation` 1.06 mm, totem warn 1 (demo values) |
| shop `panel_tilt` 25 | `normal_error` p99 18.9° FAIL, so not used |

The rows below were measured with the old gate before `hold` existed:

| Change | Result |
| --- | --- |
| word `face_puff` 0.04 + `piping_radius` 0.042 → 0.05 | fail 1 → 0: roughness 3.26 → 2.09° (the domed face is a large curved surface the quadric fits well; a thicker tube gets more sides per radius) |
| shop `face_puff` 0.04 + `rim_radius` 0.04 → 0.048 | fail 1 → 0: roughness 3.85 → 2.14° |
| word / shop `face_puff` 0.025 | still FAIL roughness 3.33 / 3.21° |
| stop `face_puff` 0.035 | fail 1 → 0: `deviation` p95 3.19 → 2.98 mm (only barely) |
| stop `double_sided=False` | fail=0 `deviation` 2.94 mm but the back of the sign is blank; not used as default |
| stop budget 2,560 | still FAIL `deviation` 3.05 mm |
| script `rim_radius` 0.056, `tube_radius` 0.024, `thickness` 0.1, `face_puff` 0.04/0.06, budget 2,000 | roughness 3.3-4.5° still FAIL (`face_puff` makes the script float/sink, `deviation` 3.8-4.8 mm) |
| script `panel_tilt` 20 (pulls face normals flat harder) | face waviness gone but `normal_error` p99 15.6° FAIL, so not used |

Budget per part (`SIGNS_PARTS`) shows where the budget goes: cloud sign plate 1,273 / piping 926 / letters 531 + outline 320 / post base 507 / post 263; totem body 957 / sticker 727 + art 432 / gold tube 402 / letters 516 + outline 220. One tube around a sign eats 10-25% of budget

Demo budgets are set around 660-700 tris/m² (this work's ceiling ~700), enough when `hold` is set for smooth faces and tubes ≥ 4.8 cm thick. Words with very curved letters (S, O, C) or many small parts: set `hold` and widen tubes before adding budget

## 8. Common errors

| What you see | Key shown | Cause | Fix |
| --- | --- | --- | --- |
| clay: diagonal fan or cross marks on flat plate faces (below the squircle divider, script face, arch face); zebra: bands radiating from panel corners | `flat_panels` WARN (tilt mean 15-41°) | a large flat plate is left with a few big triangles running from letter bases to the edge, and transferred normals tilt at the corners | `hold={}` (measured: gone on every sign at the same budget); no need to add budget or bulge the face |
| dark triangles on small plates (sticker, post head), or square post edges and screen frames faceted after adding `hold` | `deviation` FAIL p95 4-5 mm | `hold_reach` moves panel borders, and pins at 15% of budget lock many small panels, leaving too little budget for small parts | `{"hold_reach": 0.0, "hold_share": 0.08}` (+ `hold_flat` 0.001 if slightly curved panels get pinned); measured on arrow and totem |
| clay: letters crumpled, plate edges and tubes segmented; zebra: sawtooth broken bands | `lumpiness` (old gate FAIL roughness 3.2-3.9°) | the old gate counted the curvature of edge tubes and rounded edges as lumps; gate v2 measured against high gives 0.2-0.3° | if zebra still really breaks on large surfaces widen the edge tube 15-20%; letters must be ≥ ~0.15 m tall at voxel 5 mm |
| colour: curved words faceted, outline color line sawtoothed | `deviation` FAIL, `sagitta` WARN | low budget per area (SHOP at 3,000 = 670 tris/m²: deviation p95 4.83 mm, sagitta p99 5.1 mm) | budget 4,000 (≈ 890 tris/m²) passes `fail=0` (measured) |
| clay: the arch and ring of `stop_sign` are faceted | `deviation` p95 ~3 mm, `dihedral` p90 43° | 13 sub-parts share budget 2,500 (two edge tubes, disc ring, two-face star) | `hold={}` gives 2.58 mm (measured), or `double_sided=False` (2.94 mm but a blank back) |
| clay: script tube segmented, script plate face wavy fanning from letter bases | `split_edges`, `dihedral` | the script eats 38% of the piece's budget; face waves are normals tilted by the letter-base fillets spread over large triangles | `hold={}` flattens the face (measured); do not use `face_puff` with script (letters float). Bands circling regularly around the tube are design |
| word hits the edge tube or passes the plate edge | | no `max_width` passed when calling `layered_word` yourself | ready builders compute `max_width` already; when calling yourself set it to the width inside the edge tube minus 0.1-0.24 m |
| several palette sheets in one folder | | several scripts use the same `set_name` with different roles | one set one palette (`DemoSet.palette` or the same dict for every piece) |

All image-reading rules are in `references/qa.md` section 5. Zebra bands circling regularly along sign-head scallops, tubes and letters are design; bands broken and scattered on smooth plates are a problem

## 9. QA gate

1. Build and read `SCULPT_PROP` (or `SIGNS_PROP`); tris must not exceed budget
2. `validate_sculpt.py --blend <out>\<id>.blend --high <out>\_high\<id>_high.blend` must give `SCULPT_QA fail=0`, and every WARN must be explainable (the demo does it for every piece in `qa/<id>.log`)
3. `render_sculpt.py`, then open every `<id>_clay.png`, `<id>_zebra.png`, `<id>_colour.png`, `<id>_turntable.png`; check plate faces, letters and the back (word and icon on both faces)
4. prop-forge `validate_prop.py --blend <out>` must give `RESULT fail=0 warn=0` on every file
5. Export with `export_prop.py --format native --max-res 512 --shared-ytd <set>_tex` (without `--factory-startup`) per `references/pipeline.md` section 13
6. Report that it is not tested in game until the owner sees it themselves. Check at night too: dark brown signs need glow points or light-colored bodies (`references/smooth-craft.md` section 14)

Every demo piece passes `SCULPT_QA fail=0` (gate v2 + `hold`). The remaining WARNs (`normal_error` at letter grooves, `deviation` 1-2.6 mm, `dihedral` of small tubes and rings, `folds` a few edges) are explained per section 8. A new piece that FAILs must not be delivered as is: fix per the section 8 table and measure again
