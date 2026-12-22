# Recipes: round things (cup, base, puck, lamp, jar, marker)

`scripts/blender/recipes/rounds.py` is the builder for shapes revolved around z: stacked puck bases with trim rings, trophy cup on a numbered base, coins, lifebuoy, padded drum, lantern, honey jar with flowing syrup and lid, ground marker ring. Every piece is `lathe`/`round_cyl`/`torus` in SDF filleted together. Raised work (shield, laurel leaves, plaque) follows the curved lathe surface rather than a flat sheet stuck on. General shape numbers are in `references/smooth-craft.md`; this file gives the values the recipes use and the measured results.

## 1. When to use

| Need | builder |
| --- | --- |
| round dais, award base, display base, several tiers with trim rings | `pedestal` (or `puck`, `torus_trim`) |
| trophy cup on a numbered base, shield, laurel leaves | `trophy` (or `trophy_cup`, `numbered_plinth`, `shield_relief`, `laurel`) |
| thick rounded coin with edge ring and raised emblem on both faces | `coin` |
| alternating-pattern lifebuoy | `lifebuoy` |
| padded drum or barrel with vertical scallops, top cushion and trim rings | `padded_drum` (or `fluted_drum`, `cushion`) |
| floor or hanging lamp, glowing glass | `lantern` |
| jar, urn, vase, syrup flowing around the rim, lid with knob | `vase` + `pour_glaze` + `lid` |
| ground marker ring, no collision box | `ring_marker` |

Do not use this family when:

- map-scale circles (round plaza, spiral stairs, curb): use `SweepBuilder` (`references/map-pieces.md`) or `references/recipes-mapkit.md`
- box-shaped vessels: use `references/recipes-containers.md`
- small round parts of another prop: call `puck`/`coin` in that piece's own builder

Recipes are callable only from Python; the `forge_sculpt.py` JSON spec cannot call a recipe

## 2. Shared family structure

| Part | How it works |
| --- | --- |
| `RoundsRecipes(engine=None, engine_dir=None)` | loads `sculpt_forge` itself (`self.sf`); every method takes builder `b` as first argument |
| `RoundsPalette.roles()` | 10 roles: 9 house roles (`honey` and `gold` are gloss) + `glow` (`#FFE9B8` emissive) |
| `RoundsPalette.scheme("house" / "pastel")` | slot `body`, `accent`, `dark`, `metal`, `warm`, `glow`, `stripe`, `drum`, `band`, `soft`, `roof` → role |
| puck `rim` | fraction of height used as edge radius: 0.5 = fully rounded (puck rule 50%), 0.25-0.35 = flatter top |
| lathe + Chaikin | `dome`, `bulge`, `recess` turn the puck from `round_cyl` into a `lathe` whose profile goes through `smooth` rounds of Chaikin (default 2) |
| relief on curved surfaces | `lathe_relief`/`laurel`/`pour_glaze` build a shell offset from the lathe profile then intersect with the outline extruded along `azimuth` (-90 = front, -Y), so relief is evenly thick and curves with the surface |
| color patterns on existing shapes | `paint_band` (flat color band flush with the surface), `raised_band` (band raised 3 mm), `paint_sectors` (alternating sector pattern) are made from a copy grown 0.05-2 mm then cut with `cut` |
| return value | dict with `node`, `top`, `radius`, `profile`/`outer` (profile line for placing relief), usable for the next piece |

The demo creates builders with `SculptBuilder("<set>_<key>", budget, lod_dist, colliders, set_name, archetype, voxel, palette, default_role)`, budget per piece

## 3. Builders and their values

| method | What it does | Main parameters (defaults) | Why these values |
| --- | --- | --- | --- |
| `puck(b, radius, height, rim=0.5, z=0, xy=(0, 0), dome=0, bulge=0, recess=0, role, fillet, op, collide, detail, smooth=2)` | rounded disc | | edge `rim` × height, `dome` top bulge, `bulge` side bulge, `recess` bottom recess |
| `torus_trim(b, host_radius, z, minor=0.025, sink=0.3, ...)` | trim ring around a host | | sunk 30% of minor (sleeve rule 30-50%), minor 2.5 cm (torus ring rule 1.5-3 cm) |
| `pedestal(b, tiers, z=0, trim_role=None, trim_minor=0.025, trim_sink=0.3, joint_fillet=0.02, trim_fillet=0.01, collide=True)` | stacked pucks per `tiers`; each tier starts at the lower tier's shoulder minus its own edge; trim ring at every joint | `tiers` = list of dict (`radius`, `height`, `rim`, `dome`, `bulge`, `recess` first tier only, `role`, `detail`) | demo: lower tier r 0.60 height 0.24 rim 0.35, upper r 0.49 height 0.30 rim 0.25, ring minor 2.6 cm, coin on the pedestal `double_sided=False` (star on the front face only, returns budget to the pedestal wall); tier `detail` causes a fail (measured) |
| `numbered_plinth(b, digit="1", radius=0.31, height=0.32, base_radius=0.36, base_height=0.13, rim=0.25, base_rim=0.5, ...)` | two-tier base + surface-following raised plaque + puffy digit | `plaque_size` (0.2, 0.135), `plaque_relief` 0.014, `digit_height` 0.1, `digit_relief` 0.016, `digit_depth` 0.035 | plaque raised 1.4 cm (relief rule 1-2 cm), digit protrudes 1.6 cm from plaque |
| `trophy(b, cup_height=1.15, digit="1", z=0, ..., plinth=True, handles=True, shield=True, laurel=True, font=None, leaves=6)` | numbered base + lathe cup with torus rim + two handles + three-layer raised shield + two laurel branches | all sizes scale from `cup_height` (h) | base r 0.35h lower tier r 0.40h, handle r 0.032h (3.7 cm) fillet 0.022, rim minor 0.026h, shield 0.27h × 0.30h raised 0.014h, laurel leaf 0.085h × 0.034h raised 0.012h |
| `coin(b, radius, thickness, center, rot=(90, 0, 0), edge=0.3, dome=None, rim=True, emblem="star", emblem_size=0.48, double_sided=True, ...)` | lathe coin bulged both faces, edge ring, star, heart or text emblem | | edge 30% of thickness, bulge 3% of r, ring minor 0.075r at 0.15r from edge, emblem relief 0.16 × thickness + 0.85 × bulge |
| `lifebuoy(b, major=0.2, minor=0.062, center, rot=(90, 0, 0), segments=8, role, stripe_role, fillet=0.012)` | torus ring + `segments` alternating sectors | | pattern uses `paint_sectors` (grown 2 mm, edge 1.5 mm) |
| `padded_drum(b, radius=0.52, height=0.62, base_radius=0.78, base_height=0.14, staves=16, bulge=0.045, buoy=True, buoy_azimuth=-128, ..., base_dome=0.0, cushion_dome=0.06)` | puck base + vertically scalloped drum + bottom and top trim rings + cushion + lifebuoy leaning on the side tilted 9° | | 16 scallops bulging 4.5% of R (rule 14-18 scallops, 4-5%), drum fused to base 0.025, trim ring minor 3-3.4 cm sunk 42%, cushion bulge 6 cm and flat base face (formerly 3.5 cm / 1.2 cm: low wide domes caused wobble 2.5°) |
| `fluted_drum(b, radius=0.5, height=0.6, staves=16, bulge=0.045, sharpness=0.55, edge=None, ...)` | vertically scalloped cylinder from an extruded outline | | edge min(0.1R, 0.12 × height) |
| `lantern(b, height=1.12, z=0, bars=6, frame_role, glass_role, roof_role, metal_role, foot_role, hanger=True, collide=True, bar_radius=0.024, hanger_minor=0.021, band_edge=0.024)` | puck base, lathe lamp base, glowing glass, bottom and top bands, 6 bars, lathe roof, finial, hanging loop | all sizes × `height` / 1.12 | bar r 2.4 cm, glass rim 0.06 (almost sharp edge) bulging 2.2 cm, emissive only on glass; bar 3 cm / loop 2.8 cm / rounded band 2.8 cm made roughness worse (measured) |
| `vase(b, height=0.78, belly_radius=0.42, foot_radius=None, neck_radius=None, lip_radius=None, belly_at=0.44, shoulder_at=0.86, lip=True, ...)` | lathe jar with full belly, shoulder, neck, mouth | defaults foot 0.58, neck 0.72, mouth 0.80 × belly radius | returns `outer` (outer surface line) for `pour_glaze` and `lathe_relief` |
| `pour_glaze(b, curve, z_top, z_edge, thickness=0.018, depth_in=0.025, drips=7, drip_length=(0.08, 0.17), drip_width=(0.05, 0.075), seed=3, ..., drip_fillet=0.022)` | 1.8 cm syrup shell covering the top of `z_edge` with drips | | drips 5-7.5 cm wide (rule 5-8 cm) 8-17 cm long, drips fuse into shell edge 0.022 |
| `lid(b, radius, z, dome=0.11, knob_radius=0.06, role, knob_role, fillet=0.012)` | dome lid + knob neck + round knob | | knob fuses into lid 0.022 |
| `ring_marker(b, radius=0.72, tube=0.05, disc=0.036, inner=0.62, dome=0.014, recess=0.018, pad=0.02, icon="star", icon_size=0.24, arrow=True, ...)` | round disc + light inner disc + torus ring + raised icon + arrow tab | | ring R 0.72 minor 5 cm (ground ring rule R 0.6-0.8 m minor 4-5 cm); the demo sets `ring_role` and `arrow_role` to `glow` |

Other helpers: `smooth_profile(profile, iterations=2)`, `raised_band`, `paint_band`, `paint_sectors`, `lathe_relief`, `shield_relief`, `laurel`, `trophy_cup`, `cushion` and `RoundsMath` (`puck_profile`, `coin_profile`, `cup_profile`, `vase_profile`, `lid_profile`, `shield_outline`, `drip_outline`, `fluted_outline`)

## 4. Fillet per joint used by the recipes

| Joint | k |
| --- | --- |
| pedestal tiers / trim ring | 0.02 / 0.01 |
| coin on pedestal (demo group) / coin edge ring / coin emblem | 0.03 / 0.008 / 0.006 |
| cup with base (group `cup`) / rim / handles | 0.02 / 0.012 / 0.022 |
| shield / shield inner field / shield star / laurel | 0.008 / 0.005 / 0.004 / 0.008 |
| plaque on base / digit | 0.007 / 0.005 |
| drum with base / trim ring / cushion / lifebuoy | 0.025 / 0.012 / 0.02 / 0.014 |
| lamp base / glass / band / bars / roof / finial / hanging loop | 0.02 / 0.01 / 0.014 / 0.014 / 0.016 / 0.02 / 0.014 |
| syrup (group) / drips / mask edge | 0.012 / 0.022 / 0.008 |
| lid / knob neck / knob | 0.012 / 0.02 / 0.022 |
| marker inner disc / ring / icon / arrow | 0.006 / 0.018 / 0.01 / 0.016 |

## 5. Calling from Python

This example has been run (Blender 4.2.3): 2,548 tris, `SCULPT_QA fail=0 warn=3`, `validate_prop` fail=0 warn=0

```python
import importlib
import os
import sys


class HoneyJar:
    def __init__(self, skill, out_dir):
        self.skill = skill
        self.out_dir = out_dir

    def module(self, name):
        folder = os.path.join(self.skill, "sculpt-forge", "scripts", "blender", "recipes")
        if folder not in sys.path:
            sys.path.insert(0, folder)
        return importlib.import_module(name)

    def build(self):
        rnd = self.module("rounds")
        recipes = rnd.RoundsRecipes()
        engine = recipes.sf
        s = rnd.RoundsPalette.scheme("house")
        palette = engine.SetPalette("1nfx_cafe", rnd.RoundsPalette.roles())
        b = engine.SculptBuilder("1nfx_cafe_jar", budget=2600, lod_dist=120.0, set_name="1nfx_cafe", archetype="pot", voxel=0.004, palette=palette, default_role=s["body"])
        pot = recipes.vase(b, height=0.78, belly_radius=0.42, foot_radius=0.25, neck_radius=0.30, lip_radius=0.335, role=s["body"], lip=False)
        recipes.pour_glaze(b, pot["outer"], 0.77, 0.56, role=s["warm"])
        recipes.lid(b, 0.35, 0.745, dome=0.11, knob_radius=0.062, role=s["accent"], knob_role=s["metal"])
        return b.build(self.out_dir)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    result = HoneyJar(argv[0], argv[1]).build()
    print("HONEY_JAR tris={} blend={}".format(result["tris"], result["blend"]), flush=True)


if __name__ == "__main__":
    main()
```

```powershell
& $blender -b --factory-startup -t 6 -P '<project>\work\cafe\honey_jar.py' -- '<skill>' '<project>\work\cafe\build'
```

- `SculptBuilder` has no `finish()`; finish with `b.build(out_dir)` (result per `references/pipeline.md` section 8)
- `RoundsRecipes(engine_dir=None)` finds `sculpt_forge.py` from the argument, env `SCULPT_FORGE_DIR` or folders around the recipe file. Under MCP pass `engine_dir=r"<skill>\sculpt-forge\scripts\blender"` or pass the loaded engine module as `engine=`
- Relief must use the `outer`/`profile` line of the actually built piece (value the method returns). A self-computed profile that does not match makes relief float or sink
- For markers that need no collision pass `colliders=0` to the builder; `validate_prop` then reports `no collision (marker / decoration)` as OK
- Several pieces in one set use the same `SetPalette`, otherwise the engine writes an extra `<set>_pal_<sha8>.png`

## 6. demo CLI

```powershell
$blender = '<blender-4.2.3>\blender.exe'
$skill   = '<skill>'
$sf      = "$skill\sculpt-forge\scripts\blender"
$work    = '<project>\work\rounds'

& $blender -b --factory-startup -t 6 -P "$sf\recipes\rounds.py" -- --out $work
& $blender -b --factory-startup -t 6 -P "$sf\recipes\rounds.py" -- --out $work --only pedestal --budget-scale 1.1 --no-render
& $blender -b --factory-startup -t 6 -P "$sf\recipes\rounds.py" -- --out "$work\pastel" --variant pastel --set 1nfx_roundp
```

Always cap threads: `ToolRunner.call` passes `-t <bpy.context.scene.render.threads>` to the child Blender (`validate_sculpt`, `validate_prop`, `render_sculpt`), so children use as many threads as a parent run with `-t 6`, and run one at a time via `subprocess.run`. Never run several families at once. `RoundsDemo.builder(key, budget, voxel, default_role, archetype, colliders="auto", lod_dist=120.0, **extra)` forwards other `SculptBuilder` kwargs (e.g. `stage_ratio`, `detail_share`)

| Option | Default | Meaning |
| --- | --- | --- |
| `--out <dir>` | required | output folder |
| `--only a,b` | all pieces | key: `trophy`, `pedestal`, `drum`, `lantern`, `honeypot`, `marker` |
| `--engine-dir <dir>` | auto | folder containing `sculpt_forge.py` |
| `--set` | `1nfx_round` | set name (id is `<set>_<key>`) |
| `--variant` | `house` | `house` or `pastel` |
| `--voxel V` | each piece's value | override every piece |
| `--budget-scale` | 1.0 | multiply every piece's budget (minimum 500) |
| `--no-qa` | | skip `validate_sculpt` and `validate_prop` |
| `--no-render` | | skip `render_sculpt.py` |
| `--views`, `--res` | 4, 900 | turntable and image size |

Output: `<set>_<key>.blend`, `_high/`, `<set>_pal.png`, `qa/<id>.json`, `qa/qa_all.json`, `renders/`, `rounds_report.json` (per piece: `sculpt_qa.lines`, `contract`, `dihedral_deg`, `surface_dev_mm`, `shells` and `summary`). Printed lines: `ROUNDS_PROP`, `ROUNDS_QA <id> SCULPT_QA fail=N warn=M` followed by WARN/FAIL lines, `ROUNDS_CONTRACT <id> RESULT fail=N warn=M`, `SCULPT_RENDER`, `ROUNDS_RESULT`, `ROUNDS_FAIL` (build crashed). Headless returns exit code 1 when a build crashes, or `SCULPT_QA`/`validate_prop` fails

## 7. Measured demo

Blender 4.2.3, 2026-11-24, variant `house`, plain `SculptBuilder`, set `1nfx_round`, engine with `SurfaceRefiner`, one family run `-t 6` via `run_seq.ps1`

| id | builder | voxel | Size (m) | tris / budget | tris/m² | s | `SCULPT_QA` | `validate_prop` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `1nfx_round_trophy` | `trophy` 1.15 m cup digit 1 | 0.005 | 1.44 × 0.97 × 1.58 | 3,920 / 4,000 | 599 | 14.5 | fail=0 warn=5 | 0 / 0 |
| `1nfx_round_pedestal` | `pedestal` 2 tiers + `paint_band` + single-face star `coin` | 0.005 | 1.20 × 1.20 × 1.01 | 2,548 / 2,600 | 630 | 3.8 | fail=0 warn=3 | 0 / 0 |
| `1nfx_round_drum` | `padded_drum` | 0.005 | 1.56 × 1.56 × 0.88 | 3,528 / 3,600 | 510 | 11.1 | fail=0 warn=6 | 0 / 0 |
| `1nfx_round_lantern` | `lantern` | 0.004 | 0.61 × 0.62 × 1.15 | 2,156 / 2,200 | 1,033 | 8.1 | fail=1 warn=5: `lumpiness` roughness 3.82° | 0 / 0 |
| `1nfx_round_honeypot` | `vase` + `pour_glaze` + `lid` | 0.004 | 0.84 × 0.84 × 1.01 | 2,548 / 2,600 | 954 | 7.1 | fail=0 warn=4 | 0 / 0 |
| `1nfx_round_marker` | `ring_marker` (`colliders=0`) | 0.005 | 1.44 × 1.44 × 0.22 | 1,468 / 1,500 | 394 | 2.7 | fail=0 warn=3 | 0 / 0 |

Whole set `qa_fail=1 qa_warn=26` (before fixes fail=3: pedestal, drum, lantern), `validate_prop` fail=0 warn=0 on every file, render 6/6, every piece is 1 shell

Fixes tried:

| Change | Result |
| --- | --- |
| pedestal coin `double_sided=False` at the original budget 2,600 | fail 1 → 0: `deviation` p95 5.17 → 1.40 mm (a two-face star emblem ate budget until the pedestal wall lacked sides) |
| pedestal budget 2,830 (two-face coin) | fail=0 `deviation` 1.59 mm but denser (684 tris/m²) |
| pedestal tiers as `detail` + `stage_ratio` 1.5 | fail=2 (`deviation` 5.05 mm, fold 0.24%) |
| drum `cushion_dome` 0.06 + `base_dome` 0 | fail 1 → 0: wobble 2.50 → 1.16° (WARN), cushion looks puffier |
| drum budget 4,400 / 4,800, voxel 0.004 / 0.0035 | still FAIL wobble 2.3-3.2° (the wobble is on the cushion's low wide dome; not a density issue) |
| lantern `bar_radius` 0.03 + `hanger_minor` 0.028 (+ `band_edge` 0.028 / `bars` 4) | worse roughness 4.35-4.57°; budget cannot be raised (1,033 tris/m²) |
| pedestal budget × 1.4 (old engine) | 3,566 tris (880 tris/m²), `fail=0 warn=4` |

## 8. Common errors

| What you see | Key shown | Cause | Fix |
| --- | --- | --- | --- |
| clay: wide pedestal rim is faceted, lower tier wavy; zebra: stepped broken bands | `deviation` FAIL p95 5-7 mm, `sagitta` WARN | the Ø 1.2 m round piece gets too few sides because small relief (two-face star on the coin) eats budget; the large cylinder wall dominates area in p95 | first cut relief that is not visible (coin `double_sided=False` passes at the original budget, measured), then raise budget |
| zebra: zigzag bands on the cushion and base face, broken spots at the lower trim ring and base, and where the lifebuoy touches the drum | `lumpiness` FAIL wobble 2.4-2.5°, `folds` WARN | wobble sits on low wide domes (cushion bulged 3.5 cm on R 0.5 m, base face bulged 1.2 cm), not on the drum scallops | the new defaults `cushion_dome` 0.06, `base_dome` 0 pass (measured); budget or voxel do not help |
| clay: lamp bars segmented, roof surface lumpy | `lumpiness` FAIL roughness 3.82°, `folds` WARN | 6 bars r 2.4 cm, lamp base and cone roof on a small 2.1 m² piece at 1,033 tris/m² | enlarging bars/loop or fewer bars was worse (measured); needs budget beyond the density ceiling; no passing value yet |
| clay: laurel leaves and shield star are wrinkled scraps on the cup | `dihedral` WARN p90 36.3°, `flat_panels` WARN | thin relief (1.4-2.5 cm) on a 1.58 m cup at 599 tris/m² | passes numerically but look at images before shipping; if wrinkled reduce `leaves` or remove `laurel=False` |
| colour: color bands on the pedestal are sawtoothed | | `paint_band` is flush with the surface; the color boundary depends on voxel | keep the engine's `smooth_roles`/`crisp_roles`, or use `raised_band` raised 3 mm so the boundary is a real step |
| relief floats off the surface or vanishes into the body | `deviation` | passed a `curve` that is not the real piece's profile, or `azimuth` on the wrong side | use the `outer`/`profile` returned by the method and `azimuth=-90` for the front |
| parts present in high but missing in low | `deviation` high → low max high (lamp 205 mm, jar 57 mm) | specks or cavities dropped by repair | open clay and turntable to check for missing visible parts (hanging loop, lid knob) |
| several palette sheets in one folder | | several scripts use the same `set_name` with different roles | use one `RoundsPalette.roles()` for every piece |

Read images per `references/qa.md` section 5: bands circling round objects are normal; bands broken into vertical steps mean too few sides; zigzag bands on scallops are wobble

## 9. QA gate

1. Build and read `SCULPT_PROP` (or `ROUNDS_PROP`); tris must not exceed budget
2. `validate_sculpt.py --blend <out>\<id>.blend --high <out>\_high\<id>_high.blend` must give `SCULPT_QA fail=0`, and every WARN must be explainable; for round objects check `sagitta` especially
3. `render_sculpt.py`, then open clay, zebra, colour and turntable for every piece; check the silhouette of round edges from the side
4. prop-forge `validate_prop.py --blend <out>` must give `RESULT fail=0 warn=0` on every file
5. Export with `export_prop.py --format native --max-res 512 --shared-ytd <set>_tex` (without `--factory-startup`) per `references/pipeline.md` section 13
6. Report that it is not tested in game. Spinning or floating markers are done with a spawn script per `prop-forge/references/integration.md`

Do not ship a demo piece that still fails (`1nfx_round_lantern`) in that state
