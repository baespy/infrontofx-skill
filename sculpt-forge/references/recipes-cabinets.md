# Recipes: cabinets and machines

`scripts/blender/recipes/cabinets.py` is the builder for floor-standing toy-style cabinets, 0.7-2.5 m: ATM, claw/gacha machine, shop kiosk with roof and awning, flight-case counter and a two-door cake cabinet. All use a truly rounded `pillow_box` body on a rounded base; front panels are raised modules or grooves filleted into the body, with no dark line frames around panels. General shape numbers are in `references/smooth-craft.md`; this file gives the values the recipes use and the measured results.

## 1. When to use

| Need | builder |
| --- | --- |
| ATM with recessed screen, keypad, card slot, cash slot, puffy word, dripping icing cap | `atm` |
| claw or gacha machine, glass dome on a cabinet, crank, coin slot | `claw_machine` |
| shop kiosk, counter, four posts, cushion roof, striped awning, word sign | `market_kiosk` |
| shop counter, road-case shape with bumper guards, corner caps, handles | `flight_case` |
| two-door cabinet, feet, pillow crown, bead row | `cake_cabinet` |
| other cabinets | assemble from the parts in section 4 |

Do not use this family when:

- safes: use `vault_safe` in `references/recipes-containers.md`
- the set of crisp low-poly 2,400-4,800 tris archetypes that need no smoothness: use prop-forge
- pieces over ~3 m tall or architectural pieces: use `SweepBuilder` (`references/map-pieces.md`)

Recipes are callable only from Python; the `forge_sculpt.py` JSON spec cannot call a recipe

## 2. Shared family structure

| Part | How it works |
| --- | --- |
| `CabinetsRecipes(theme="house", roles=None, font=None)` | `theme` `house` (cream/caramel/ink + honey/gold) or `pastel` (pink/mint/sky) maps slots such as `shell`, `body`, `panel`, `trim`, `base`, `screen`, `glass`, `key` to roles; `roles` overrides slots one by one |
| `palette(cell_px=32)` | set palette of 11 roles: 9 house roles in `references/smooth-craft.md` + `glass` (`#D6EAF4` gloss) + `screen` (`#FFE9BC` emissive) |
| `EngineLoader.builder_class(engine, hold=True, settings=None)` | returns `CabinetSculptBuilder` (`PlanarHoldMixin` + `SculptBuilder`) if the engine's `reduce`, `protection`, `clean_collapse`, `snap_role_lines`, `relabel_faces`, `discard` signatures match what the mixin needs; otherwise returns plain `SculptBuilder` without warning. `settings` is a dict overriding mixin values per piece (accepted keys: `PlanarHoldMixin.settings` = `hold_angle`, `hold_area`, `hold_share`, `hold_reach`, `hold_tilt`, `hold_flat`; other keys ignored) |
| `PlanarHoldMixin` | after the intermediate reduction: `dissolve_limit` 2° finds flat panels ≥ 0.01 m², moves panel border vertices toward the truly flat surface (tilt ≤ 1°) by at most `hold_reach` 2 cm, triangulates, then pins vertices up to 15% of budget; the real reduction avoids the pins, so front panels stay flat with straight borders. Results are in the report's `planar_hold` (`regions`, `pins`, `snapped`). Caution: border moving (`hold_reach`) plus pins makes small protrusions on panels (latch, middle band) get reduced away, and `dissolve_limit` 2° merges gently curved pillow surfaces (door bulged 1.6 cm) into non-flat n-gons that fold inside out when triangulated. Fix per piece with `settings`: `{"hold_reach": 0.0}` disables border moving; `{"hold_flat": 0.001}` holds only n-gons whose every vertex is within 1 mm of the plane (`planar_enough`); default `hold_flat=None` is unchanged |
| `group` per zone | every builder splits groups by joint: body with base, front panel, word sign, icing, so each zone has its own fillet (section 5) |
| collision boxes | `add_collider` adds boxes around body and roof/dome; every builder returns `parts["colliders"]` |
| `suggest_budget(area_m2, density=560.0, extra=0.15, minimum=1800)` | budget from surface area: area × 1.15 × 560 rounded to hundreds |

The demo creates builders with `size_class="hero"`, `stage_ratio=2.0`, `lod_dist` 120 (kiosk 150) and per-piece budgets

## 3. Ready builders

Numbers in parentheses are defaults in meters. Cabinet body radius = `radius_pct` × shortest side (minimum 12 mm)

| method | What it does | Main parameters | Why these values |
| --- | --- | --- | --- |
| `atm(b, ...)` | base, body, recessed screen, 3 × 4 keypad + 3 side keys, card slot, cash slot, raised heart, puffy word, scalloped icing cap, drips and two side streams | `width` 0.78, `depth` 0.6, `height` 1.62, `plinth` 0.12, `radius_pct` 0.09, `label` "ATM", `beads` False, `seed` 5 | body edge 9% of depth = 5.4 cm (rule ATM 4-5 cm, cabinets 7-10%), screen 0.44 × 0.30 in a 4 cm bezel, word 0.16 m tall with 1.1 cm outline (6.9%, rule 5-8%), icing cap 5.2 cm thick, 3 cm overhang, 2.2 cm scallops, 6 scallops per meter (rule 4-6 / 2-4 / 2-4 cm), drips 10-22 cm long r 2.3-3.2 cm |
| `claw_machine(b, ...)` | rounded-base body, recessed prize slot, glass dome, torus collar, lid, top button, crank, coin slot, raised stars on both sides | `width` 0.72, `depth` 0.66, `base_h` 0.9, `dome` 0.31, `plinth` 0.09, `radius_pct` 0.12 | edge 12% = 7.9 cm (between cabinet and toy block), collar minor 3.4 cm covering the dome-body joint (torus collar rule 1.5-3 cm), lid edge rounded 42% of lid height, two collision boxes (body + dome) |
| `market_kiosk(b, ...)` | base, counter, top, front groove with cushion panel and star, 4 posts with balls at the foot, cushion roof, word sign on the roof, awning, bead row | `width` 1.36, `depth` 0.76, `counter` 1.0, `roof_z` 2.06, `roof_h` 0.16, `plinth` 0.1, `stripes` 9, `label` "SHOP", `beads` True | body edge 6.5 cm (8.5%), top 7.5 cm thick with 3.3 cm edge (44%, slab rule 35-50%), posts Ø 8.4 cm (rule 8-10 cm), roof bulged 2 cm on top, sign 8 cm thick with 42% edge, beads Ø 3.8 cm (rule 3-4 cm), demo uses voxel 0.006 because it is 2.5 m tall |
| `flight_case(b, ...)` | box body, bumper guards on every edge and a middle band, 8 corner caps, front groove with star cushion panel, two latches, rivets on the body next to the guards, side grip recess + handle | `width` 1.2, `depth` 0.62, `height` 0.96, `lift` 0.03, `radius_pct` 0.06, `guard` 0.08, `guard_roll` 0.42, `guard_rails` True, `cap_radius` 0.045, `rivet_radius` 0.018, `pin_radius` 0.012 | body edge 6% = 3.7 cm because the 8 cm guards already cover the edges, guard rounding 0.42 × 8 = 3.4 cm (formerly 0.3 = 2.4 cm, narrow flat ridge looked faceted), corner caps 13 cm rounded 4.5 cm protruding 1.8 cm, middle band at 0.76 × height, rivets r 1.8 cm placed on the flat body surface (on the rounded guards only gold triangle scraps remain) |
| `cake_cabinet(b, ...)` | cabinet on round feet, pillow crown, two door grooves, pillow doors, raised hearts, knobs, bead row under the crown | `width` 0.84, `depth` 0.58, `height` 1.36, `feet` 0.08, `radius_pct` 0.1, `beads` True, `bead_radius` 0.03, `bead_pitch` 2.2, `bead_drop` 0.04, `bead_proud` 0.012, `bead_detail` False | edge 10% = 5.8 cm, door groove 1.8 cm deep with 0.8 cm fillet (groove rule 1-2.5 cm, fillet 0.8-1.2 cm), doors bulged 1.6 cm, crown bulged 1.2 cm on top, 12 beads Ø 6 cm hanging 4 cm below the crown, sunk 1.2 cm into the body (formerly 22 beads Ø 3.8 cm tucked under the crown hem, eating 34% of budget and creating folds) |

Every builder takes `roles` (overrides slots) and returns a dict of nodes plus `colliders`

## 4. Components for assembling your own

`face_y` is the y of the front surface (front is -Y). Raised parts sit in front of `face_y`; parts sink into the surface by `embed`

| method | What it does | Defaults and reasons |
| --- | --- | --- |
| `body(b, size, base_z=0.0, center=(0, 0), radius=None, radius_pct=0.085, puff=0.0, role=None, fillet=0.0, collide=False)` | `pillow_box` body | radius max(12 mm, `radius_pct` × short side) per the cabinet rule 7-10% and visible edges ≥ 12 mm |
| `plinth(b, size, base_z=0.0, center=(0, 0), roll=0.45, role=None, fillet=0.0)` | `round_box` base | edge 45% of the short side (almost fully curved base) |
| `panel(b, center, size, face_y, depth=0.02, corner=0.03, edge=None, puff=0.0, embed=0.015, role=None, fillet=0.01, op="union", detail=False)` | raised rounded rect panel on the XZ plane | protrudes 2 cm, sunk 1.5 cm, edge 0.45 × protrusion |
| `pocket(b, center, size, floor_y, corner=0.03, rim=0.008, role=None, op="subtract")` | groove down to `floor_y` | rounded groove edge 8 mm (rule 0.8-1.2 cm) |
| `recessed_screen(b, center, size, face_y, depth=0.02, bezel=0.04, bezel_depth=0.028, corner=0.03, rim=0.008, gap=0.012, roles=None, fillet=0.012)` | bezel + groove + emissive screen | screen recessed behind rounded bezel, light only in the screen (emissive 5-15% of surface) |
| `keypad(b, center, face_y, cols=3, rows=4, key=(0.054, 0.036), gap=0.012, key_depth=0.016, plate_depth=0.022, side_keys=3, side_key=(0.07, 0.042), roles=None, fillet=0.01)` | backing plate and keys in group `keys` (fillet 0.004, `detail=True`) | keys protrude 1.6 cm rounded 0.48 × min(height, 2 × protrusion), side keys use slots `ok`/`clear`/`cancel` |
| `slot_module(b, center, face_y, size=(0.12, 0.07), depth=0.026, slit=(0.08, 0.012), slit_depth=0.016, corner=None, roles=None, fillet=0.01)` | raised frame + slot cut | module protrudes 2.6 cm (rule 2-4 cm) |
| `letters(b, body, center, face_y, height=0.15, depth=0.026, puff=0.010, outline=0.014, outline_depth=0.012, lift=0.013, rise=0.022, max_width=None, roles=None, fillet=0.006)` | two-layer puffy word with `text` | letters protrude 2.2 cm from the outline (rule 2-3 cm); always set `max_width` |
| `beads(b, points, radius=0.019, closed=False, pitch=1.9, blend=0.3, role=None, fillet=0.008, detail=False)` | bead row | Ø 3.8 cm spaced 1.9r, fused 0.3r; `detail=True` protects beads from the real reduction (measured on the cake: deviation 20 mm FAIL because the remaining budget was not enough for the body; do not use on long rows) |
| `relief(b, shape, center, face_y, depth=0.024, edge=0.01, puff=0.006, embed=0.01, role=None, fillet=0.008, plane="XZ", rot=(0, 0, 0))` | raised icon from a `Shapes` dict | protrudes 2.4 cm, edge 42% of protrusion |
| `icing_cap(b, size, top_z, center=(0, 0), thickness=0.052, overhang=0.03, sink=0.012, lobes_per_m=6.0, amp=0.022, dome=0.01, roles=None, fillet=0.02)` | icing cap `scalloped_rect` | follows the rule for a cap over the top: 4-6 cm thick, 2-4 cm overhang, 2-4 cm scallops |
| `edge_drips(b, size, top_z, center=(0, 0), offset=0.012, front=(2, 0.34), sides=3, back=3, length=(0.10, 0.22), radius=(0.023, 0.032), seed=5, roles=None, fillet=0.016)` | drips around the cap edge, `front` = (count, center gap) | default fillet 0.016 is below the drip's 1.2-1.6r rule; when assembling yourself pass `fillet=0.035` (kiosk in `references/qa.md`: 39 → 0 folds) |
| `cape_runs(b, size, top_z, center=(0, 0), drop=(0.62, 0.5), radius=(0.036, 0.03, 0.025), inset=0.014, roles=None, fillet=0.018)` | long streams at the two front corners | tapered radius 3.6 → 2.5 cm, ball end 1.2r |
| `awning(b, width, top_z, front_y, depth_back, stripes=9, length=0.27, thickness=0.05, tilt=24.0, wrap=2, puff=0.014, roll=0.0, roles=None, fillet=0.003)` | alternating-color U-strip awning wrapping `wrap` strips per side | 5 cm thick bulged 1.4 cm (rule 4-5 cm, 1-1.5 cm), strip width = width / `stripes` |
| `corner_caps(b, size, base_z, center=(0, 0), cap=0.13, radius=0.045, proud=0.018, levels=("bottom", "top"), role=None, fillet=0.01)` | 4 or 8 pillow corner caps | |
| `edge_guards(b, size, base_z, center=(0, 0), guard=0.08, proud=0.012, cap=0.13, rails=True, mid=None, role=None, fillet=0.008, roll=0.3)` | bumper guards on vertical edges, horizontal edges and middle band `mid` | rounded `roll` × `guard` (`flight_case` passes 0.42) |
| `rivets(b, points, radius=0.012, sink=0.4, normal=(0, -1, 0), role=None, mirror_x=True, fillet=0.004)` | rivets sunk 40% of r | |

## 5. Fillet per joint used by the recipes

| Joint | k |
| --- | --- |
| body with base (group `shell`/`base`/`counter`) | 0.024-0.026 |
| front module (group `front`) | 0.012 |
| keys among themselves (group `keys`) | 0.004 |
| puffy word (group `label`) | 0.006 (front body 0.8 × of outline) |
| icing (group `icing`) / drips / streams | 0.02 / 0.016 / 0.018 |
| subtract grooves (prize slot, front groove, door groove) | 0.008-0.012 |
| dome, lid, button of the claw machine | 0.012-0.022 |
| posts and post-foot balls | 0.02 |
| roof and sign on roof | 0.024 / 0.03 |
| awning strips among themselves | 0.003 |
| bumper guards and corner caps (group `case`) | 0.008-0.012 |
| beads / rivets | 0.008 / 0.004 |

## 6. Calling from Python

This example has been run (Blender 4.2.3): 3,136 tris, builder `CabinetSculptBuilder`, `SCULPT_QA fail=0 warn=3`, `validate_prop` fail=0 warn=0

```python
import importlib
import os
import sys


class ClawCabinet:
    def __init__(self, skill, out_dir):
        self.skill = skill
        self.out_dir = out_dir

    def module(self, name):
        folder = os.path.join(self.skill, "sculpt-forge", "scripts", "blender", "recipes")
        if folder not in sys.path:
            sys.path.insert(0, folder)
        return importlib.import_module(name)

    def build(self):
        cab = self.module("cabinets")
        engine = cab.EngineLoader.load()
        recipes = cab.CabinetsRecipes(theme="pastel")
        builder = cab.EngineLoader.builder_class(engine)
        b = builder("1nfx_cafe_claw", budget=3200, voxel=0.005, stage_ratio=2.0, lod_dist=120.0, set_name="1nfx_cafe", archetype="gacha", palette=recipes.palette(), default_role="pink")
        recipes.claw_machine(b)
        result = b.build(self.out_dir)
        result["builder"] = builder.__name__
        return result


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    result = ClawCabinet(argv[0], argv[1]).build()
    print("CLAW_CABINET tris={} builder={} blend={}".format(result["tris"], result["builder"], result["blend"]), flush=True)


if __name__ == "__main__":
    main()
```

```powershell
& $blender -b --factory-startup -t 6 -P '<project>\work\cafe\claw_cabinet.py' -- '<skill>' '<project>\work\cafe\build'
```

- `SculptBuilder` has no `finish()`; finish with `b.build(out_dir)` (result per `references/pipeline.md` section 8)
- Always print the builder's name; if you get `SculptBuilder` the engine changed its signature and planar hold is not working
- `EngineLoader.load(explicit=None)` finds `sculpt_forge.py` from the argument, the recipe's parent folder, env `SCULPT_FORGE_SCRIPTS`. Under MCP pass the `scripts/blender` folder directly, or load with `runpy.run_path(..., run_name="cabinets_recipes")` (never `__main__`)
- Several cabinets in one set use the same `recipes.palette()` for every piece, otherwise the engine writes an extra `<set>_pal_<sha8>.png`

## 7. demo CLI

```powershell
$blender = '<blender-4.2.3>\blender.exe'
$skill   = '<skill>'
$sf      = "$skill\sculpt-forge\scripts\blender"
$work    = '<project>\work\cabinets'

& $blender -b --factory-startup -t 6 -P "$sf\recipes\cabinets.py" -- --out $work
& $blender -b --factory-startup -t 6 -P "$sf\recipes\cabinets.py" -- --out $work --only atm --budget 5200 --no-render
& $blender -b --factory-startup -t 6 -P "$sf\recipes\cabinets.py" -- --out "$work\pastel" --theme pastel --only claw_machine,cake_cabinet
```

Always cap threads: `run_blender` passes `-t <bpy.context.scene.render.threads>` to the child Blender (`validate_sculpt`, `validate_prop`, `render_sculpt`), so children use as many threads as a parent run with `-t 6`, and run one at a time via `subprocess.run` (wait for one to finish before starting the next). Never run several families at once. On a machine that loses power under heavy load, run one family at a time and do not open a second Blender meanwhile

The demo spec has a `hold` key (dict passed to `builder_class(..., settings=...)`): `1nfx_cab_case` uses `{"hold_reach": 0.0}`, `1nfx_cab_cake` uses `{"hold_flat": 0.001}`, other pieces use defaults

| Option | Default | Meaning |
| --- | --- | --- |
| `--out <dir>` | required (without it prints `CABINETS_USAGE` and exits) | output folder |
| `--only a,b` | all pieces | demo ids or method names (`atm`, `claw_machine`, `market_kiosk`, `flight_case`, `cake_cabinet`) |
| `--theme` | `house` | `house` or `pastel` |
| `--engine <dir>` | auto-detect | folder containing `sculpt_forge.py` |
| `--font <ttf>` | engine default font | font of the puffy word |
| `--budget N`, `--voxel V` | each piece's value | override every built piece |
| `--plain` | | disable planar hold, use plain `SculptBuilder` |
| `--no-qa` | | skip `validate_sculpt` and `validate_prop` (still renders) |
| `--no-render` | | skip `render_sculpt.py` |

Output: `<id>.blend`, `_high/<id>_high.blend`, `1nfx_cab_pal.png`, `qa/<id>_qa.json` and `.log` (`validate_sculpt --high`), `qa/cabinets_qa.json`, `qa/validate_prop.log`, `qa/render.log`, `renders/` and `cabinets_report.json` (`builder`, `builds[].planar_hold`, `qa`, `prop_contract`). Printed lines: `CABINETS_BUILD`, `CABINETS_QA`, `CABINETS_PROP_CONTRACT`, `CABINETS_RENDER`, `CABINETS_DONE`, `CABINETS_FAIL` (build crashed). Headless returns exit code 1 when a build crashes or `SCULPT_QA` fails

## 8. Measured demo

Blender 4.2.3, 2026-11-24, theme `house`, builder `CabinetSculptBuilder`, set `1nfx_cab`, engine with `SurfaceRefiner` (edge flip after reduction), one family run `-t 6` via `run_seq.ps1`

| id | method | voxel | Size (m) | tris / budget | tris/m² | s | `SCULPT_QA` | `validate_prop` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `1nfx_cab_atm` | `atm` | 0.005 | 0.89 × 0.70 × 1.61 | 4,116 / 4,200 | 702 | 12.3 | fail=0 warn=5 | 0 / 0 |
| `1nfx_cab_gacha` | `claw_machine` (role pastel) | 0.005 | 0.80 × 0.79 × 1.59 | 3,136 / 3,200 | 693 | 5.4 | fail=0 warn=2 | 0 / 0 |
| `1nfx_cab_kiosk` | `market_kiosk` | 0.006 | 1.77 × 1.05 × 2.51 | 8,031 / 8,200 | 600 | 16.0 | fail=0 warn=4 | 0 / 0 |
| `1nfx_cab_case` | `flight_case`, hold `{"hold_reach": 0.0}` | 0.005 | 1.25 × 0.70 × 1.01 | 3,624 / 3,700 | 687 | 8.3 | fail=1 warn=3: `lumpiness` roughness 3.43° | 0 / 0 |
| `1nfx_cab_cake` | `cake_cabinet`, hold `{"hold_flat": 0.001}` | 0.005 | 0.92 × 0.67 × 1.37 | 3,332 / 3,400 | 682 | 6.0 | fail=0 warn=4 | 0 / 0 |

Whole set `SCULPT_QA fail=1 warn=18` (before the fix fail=5: case 2, cake 3), `validate_prop` `TOTAL files=5 fail=0 warn=0`, render 5/5. planar hold: atm 35 panels 378 pins, kiosk 90 panels 486 pins, case 42 panels 403 pins (snapped 0), cake 16 panels 106 pins, gacha 17 panels 171 pins

Measured fixes:

| Change | Result |
| --- | --- |
| case: panel border moving off (`hold_reach` 0) | `deviation` p95 5.94 → 0.73-1.21 mm, latch and middle band fully back in colour, fold area 0.06% → 0 |
| case `hold_reach` 0 across the family | atm got a new `lumpiness` FAIL (roughness 2.04 → 3.95°), so set it only per piece via the spec's `hold` |
| case `guard_roll` 0.3 / 0.36 / 0.42 / 0.5, `guard` 0.09, `guard_rails` False, `radius_pct` 0.08, budget 3,760 | roughness stays 3.0-3.9° in every variant (still FAIL); use 0.42, the best (3.02-3.43°); budget cannot rise because of the ~700 tris/m² ceiling |
| cake `hold_flat` 0.001 | inverted face on the pillow door gone (fold area 0.199% → 0.015%) |
| cake beads r 0.026 pitch 2.0 / r 0.03 pitch 2.2 (hanging below the crown) | fail 3 → 0 for both; chose r 0.03: `dihedral` p90 51 → 34.4°, `normal_error` p99 14.4 → 4.7° |
| cake `bead_detail=True` | fail=4 (`deviation` 20 mm), never use |
| atm budget 4,200 → 5,200 (old engine) | 5,096 tris, `fail=0 warn=5` (`dihedral` p90 41.4° WARN), `validate_prop` 0 / 0 |

## 9. Common errors

| What you see | Key shown | Cause | Fix |
| --- | --- | --- | --- |
| colour: latch is a flat yellow triangle, middle band reduced to a jagged white line across the box front; clay: creases across the front, no latch | `deviation` FAIL (max 43 mm ≈ latch protrusion) | planar hold moved the panel border in 2 cm and pinned it, so the real reduction folded the latch and band down to the pins (`--plain` gives 1.25 mm) | pass `settings={"hold_reach": 0.0}` to `builder_class` (demo case already does: 0.73-1.21 mm). Never pass on numbers alone; open the colour image every time |
| colour: small gold triangle dots on the white bumper guard | | r 1.2 cm rivets placed on the rounded guard were reduced to scraps | move rivets to the flat body surface (`flight_case` does) or make them ≥ 1.8 cm |
| zebra: large dark face folded back on a pillow door | `folds` FAIL (fold area 0.2% from a single face) | `dissolve_limit` 2° merges the gently curved pillow into a non-flat n-gon that folds when triangulated, and pins lock it | `settings={"hold_flat": 0.001}` (demo cake already does) |
| zebra: broken bands as dots at the bead row under the crown | `folds`, `dihedral`, `normal_error` | 22 beads r 1.9 cm tucked under the crown hem make narrow joints on two sides and eat 34% of budget | fewer but bigger beads hanging clear of the crown (`bead_radius` 0.03, `bead_pitch` 2.2, `bead_drop` 0.04, the new defaults). Folds at twin knobs need fillet ≥ 1.2r of the small part when assembling yourself |
| clay: body edges and icing faceted on the ATM | `dihedral` FAIL p90 46.4° | many small parts (15 keys, 11 drips, 2 streams) share budget 4,200 | budget 5,200 passes `fail=0` (measured) |
| zebra: broken spots at post feet, awning strip ends and in the word on the kiosk roof | `folds` FAIL 49 edges | folds sit at the base-body joint (z ≈ 0.1 m), post-foot balls on the top (z ≈ 1.0 m), awning strip ends (strip fillet 0.003) and letters | raise narrow-joint fillet to 1.2-1.6r of the small part when assembling yourself; adding budget alone does not fix folds (`references/qa.md`) |
| clay: diagonal cross marks on front panels | `flat_panels` | planar hold not working (builder fell back to `SculptBuilder`) or panel under 0.01 m² | check `builder` in `cabinets_report.json`, must be `CabinetSculptBuilder` |
| icing drip necks folded | `folds` WARN (ATM 5 edges) | `edge_drips` fillet 0.016 is below 1.2r of the drip | when assembling yourself pass `fillet=0.035` |
| several palette sheets in one folder | | several scripts use the same `set_name` with different roles | use one `recipes.palette()` for every piece |

Read images per `references/qa.md` section 5: zebra bands circling regularly around beads, buttons and icing scallops are design; bands broken and scattered on smooth panels are a problem

## 10. QA gate

1. Build and read `SCULPT_PROP` (or `CABINETS_BUILD`); tris must not exceed budget, and builder must be `CabinetSculptBuilder` unless `--plain` is intentional
2. `validate_sculpt.py --blend <out>\<id>.blend --high <out>\_high\<id>_high.blend` must give `SCULPT_QA fail=0`, and every WARN must be explainable
3. `render_sculpt.py`, then open clay, zebra, colour and turntable for every piece; check in colour that small modules are still real raised objects, not color stains
4. prop-forge `validate_prop.py --blend <out>` must give `RESULT fail=0 warn=0` on every file
5. Export with `export_prop.py --format native --max-res 512 --shared-ytd <set>_tex` (without `--factory-startup`) per `references/pipeline.md` section 13
6. Report that it is not tested in game. Try walking into the cabinet (collision boxes cover roof and dome) and view the emissive screen at night

A demo piece that still fails (`1nfx_cab_case`: `lumpiness` roughness ~3.4° on the guards and rounded body edges, unfixable at the ~700 tris/m² budget ceiling) must not be delivered as is: fix per section 9 and measure again
