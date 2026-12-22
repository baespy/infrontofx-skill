# Recipes: boxes, chests and safes

`scripts/blender/recipes/containers.py` is the builder for box-shaped storage 0.7-1.1 m: padded box, striped stash box with cream lid, open treasure chest with coins, wheel safe, corner-capped crate and gift box. Every one is a single SDF piece with truly rolled edges; things stuck on the surface (ribbons, patches, labels) use `conformal` to hug the pillowed surface instead of placing flat sheets. General shape numbers are in `references/smooth-craft.md`; this file gives the values the recipes use and the measured results.

## 1. When to use

| Need | builder |
| --- | --- |
| padded box, rolled pillow edges, seam groove, patch and hanging tag | `padded_cube` |
| raised-stripe stash box, scalloped cream lid, drips, sprinkles, cherry, word sign | `striped_box` |
| treasure chest, openable domed lid, coins piled inside and spilling in front, heart padlock | `loot_chest` |
| safe, studded ring door, spoke wheel, hinges, keypad | `vault_safe` |
| iron-framed crate, corner caps, diagonal braces, pillow lid, handles | `corner_crate` |
| gift box, overhanging lid, two-way ribbon, bow | `gift_box` |

Do not use this family when:

- tall floor cabinets with screen or roof (ATM, kiosk, claw machine): use `references/recipes-cabinets.md`
- round vessels (jar, urn, cup, drum): use `references/recipes-rounds.md`
- sharp low-poly background crates: use prop-forge archetype `crate`/`chest`

Recipes are callable only from Python; the `forge_sculpt.py` JSON spec cannot call a recipe

## 2. Shared family structure

| Part | How it works |
| --- | --- |
| `ContainersRecipes(theme="house", roles=None, seed=7)` | `theme` `house` or `pastel` maps slots (`body`, `trim`, `wood`, `accent`, `metal`, `frost`, `stripe`, `wrap`, `ribbon`, `knot`, `cherry`, `sprinkles`) to roles; `seed` controls random positions of sprinkles, coins and drips |
| `palette(cell_px=32)` | 9 house roles; `honey` is gloss in this family (satin in other families). When combining several families in one set, use one palette for all |
| `builder_class(sf, hold=True)` | returns `ContainerSculptBuilder` (`PanelHoldMixin` + `SculptBuilder`); `hold=False` gives plain `SculptBuilder` |
| `PanelHoldMixin` | reserves 7% of budget (`hold_reserve`), reduces to 93% of budget, then finds flat panels (same-material faces within ≤ 3° of each other, ≥ max(0.004 m², 4× the median face)) whose edge normals tilt ≥ 4°, adds a holding loop ring min(14 mm, 0.2 × panel width) thick projected onto the SDF surface, and reverts panels that flip faces (up to 5 rounds). Result stored in `panel_hold` of the reduction report |
| `conformal(b, hosts, cutter, role, rim=0.006, join=0.005, name)` | surface hugging a host: expand the host (`round_box`/`pillow_box`) by `rise` then intersect with a cutter (patch, ribbon, label) to get a piece curved like the real pillow, `rise` thick |
| `pillow_host(size, radius, bulge, loc, rise)` | host for `conformal` on a `pillow_box` surface |
| `suggest_budget(size, density=600.0, extra=0.2, minimum=1500)` | budget from box area: 2(wd + wh + dh) × 1.2 × 600, rounded to hundreds |
| `loc` | every builder places at `loc` (the box floor) and returns `colliders`, `size`, `root` |

Edge radius of `striped_box`, `loot_chest`, `vault_safe`, `gift_box` is a fraction of the shortest side (`radius=0.07` on a 0.72 m side = 5 cm); the demo builds with `size_class="medium"`, `lod_dist` 100

## 3. Builders and their values

| method | What it does | Main parameters (defaults) | Why these values |
| --- | --- | --- | --- |
| `padded_cube(b, ...)` | 12-edge pillow tubes on the edges + pillow core + seam groove + star or heart patch + hanging heart tag | `size` 0.9, `puff` 0.06, `seam` 0.22, `groove` 0.012, `crease` 0.016, `spread` 0.5, `tag` True, `patch` "star"/"heart"/None | face bulge `puff` × side = 5.4 cm (padded box rule 5-7%), seam 22% of half-side from edge (rule 20-25%), edge tube r ≈ 6.2 cm computed from seam distance and groove 1.2 cm, `crease` is the fillet between core and edge tubes |
| `striped_box(b, ...)` | skirt base, box body, raised stripes on four sides, pillow cream lid, cream scallops, drips, sprinkles, cherry, word on a plaque | `size` (0.95, 0.72, 0.72), `radius` 0.07, `stripe` 0.085, `rise` 0.007, `skirt` 0.07, `frost` 0.06, `overhang` 0.022, `per_m` 5.5, `scallop_thickness` 0.045, `drop` 0.08, `drips` 5, `label` "STASH", `letter_height` 0.09, `plaque_size` (0.5, 0.16), `label_outline` False, `sprinkles` 6, `sprinkle_radius` 0.015, `sprinkle_length` 0.05, `cherry` True | edge 7% = 5 cm (stash box ~7%), lid 6 cm thick overhanging 2.2 cm (rule 4-6 / 2-4 cm), scallops 5.5 per meter hanging 8 cm 4.5 cm thick (formerly 8 per meter 3.6 cm thick, small scallops overran budget), stripes 8.5 cm wide raised 7 mm, single-layer dark letters 9 cm tall on a 0.5 × 0.16 plaque (two-layer outline 7 cm tall consumed the most dihedral and normal error in the piece), 6 sprinkle rods r 1.5 cm long 5 cm |
| `loot_chest(b, ...)` | chest body, recessed front panel, top and bottom edge tubes, 4 corner pillow tubes, straps, side stars, heart padlock, hasp, keyhole, domed lid rotating around the hinge, gold filling the chest bulging into a mound, rimmed coins on the mound, coins stacked in front | `size` (0.9, 0.6, 0.48), `radius` 0.07, `lid` 0.24, `open_deg` 105, `wall` 0.045, `bolster` 0.04, `straps` True, `lock` True, `coins` 9, `spill` 3, `stars` True, `coin_radius` 0.055, `coin_thickness` 0.022, `mound_height` 0.11, `coin_spread` 0.76, `coin_sink` 0.006, `coin_blend` 0.01 | edge 7% = 3.4 cm (chest ~7%), gold is a `pillow_box` filling the cavity (edges sunk 1.5 cm into the walls, top 2 cm below the chest rim, bulging 11 cm, slot `hoard` = honey) so there is no groove around the cavity floor; coins are a `ContainerMath.coin_profile` lathe (edge rounded 34% of thickness, raised rim 20% of radius, face recessed 22% of thickness) r 5.5 cm thick 2.2 cm; 9 coins tilted along the mound, sunk 6 mm, fillet 1 cm; `spill` stacks two coins + places one beside; `open_deg` 0 = closed lid (no cavity or gold pile); two collision boxes (body + rotated lid) |
| `coin(b, center, radius=0.055, thickness=0.022, normal=(0, 0, 1), spin=0.0, rot=None, role=None, fillet=0.004)` | one rimmed coin (lathe) facing per `normal` or `rot` | used with `loot_chest` or to place single coins |
| `vault_safe(b, ...)` | base, pillow body, front piping, recessed door, ring + studs, hub, wheel spokes with ball ends, hinges, keypad with screen | `size` (0.9, 0.78, 1.0), `radius` 0.085, `plinth` 0.08, `ring` 0.2, `tube` 0.03, `studs` 12, `stud` 0.017, `spokes` 3, `keypad` True, `piping` True | edge 8.5% = 6.6 cm (safe 5-7 cm on a 0.8 m body), body bulge 1.2-1.6 cm, piping r 1.8 cm, ring minor 3 cm sunk 45% |
| `corner_crate(b, ...)` | body panels, 12 edge beams, front and back diagonal braces, pillow lid, 8 corner caps, side handles with hand grooves | `size` (0.95, 0.75, 0.7), `rail` 0.07, `cap` 1.65, `inset` 0.02, `lid_puff` 0.035, `brace` True, `handles` True, `rail_roll` 0.4, `cap_roll` 0.32 | beam rounding `rail_roll` × `rail` = 2.8 cm, corner cap 1.65 × `rail` = 11.6 cm rounded `cap_roll` 32%, lid bulge 3.5 cm |
| `gift_box(b, ...)` | box, overhanging pillow lid, two-way surface-hugging ribbon, ribbon tails, oval knot, two bow loops | `size` (0.8, 0.8, 0.62), `radius` 0.06, `lid` 0.14, `overhang` 0.028, `ribbon` 0.09, `rise` 0.008, `bow` 1.0, `tails` True | edge 6% = 3.7 cm, lid rounding 0.4 × lid thickness, ribbon 9 cm wide 8 mm thick hugging the surface via `conformal`, bow loops closed tube r 2.2-3.5 cm × `bow` |

Every builder accepts `roles` (overrides slots) and `loc`; the random source uses `seed` of `ContainersRecipes` (or `seed=` of `striped_box`/`loot_chest`)

## 4. Fillet per joint used by the recipes

| Joint | k |
| --- | --- |
| pillow core with edge tubes (`crease`) | 0.016 |
| patch / icon / label `conformal` (rim, join) | 0.006-0.01, 0.004-0.012 |
| box body with skirt / base | 0.012 / 0.015 |
| stripes (group) | 0.006 |
| cream lid (group) / scallops / drips | 0.01 / 0.012 / 0.01 |
| sprinkles / cherry / stem | 0.004 / 0.012 / 0.006 |
| chest corner pillow tubes / edge tubes / straps | 0.012 / 0.01 / 0.006 |
| lock / hasp / keyhole | 0.006 / 0.005 / 0.003 |
| coins (`coin_blend`) / gold filling the chest | 0.01 / 0.02 |
| safe door (subtract) / ring / studs / hub / spokes | 0.012 / 0.01 / 0.004 / 0.008 / 0.006 |
| crate beams (group) / corner caps (group) / diagonal braces | 0.012 / 0.008 / 0.01 |
| bow loops / knot | 0.014 / 0.012 |
| floor cut | 0.006-0.008 |

`striped_box` drips use fillet 0.01, below the 1.2-1.6r rule of the drip (r 1.8-2.6 cm), and small studs or buttons use 0.003-0.004; both are narrow joints where folds can occur

## 5. Calling from Python

This example has been run (Blender 4.2.3): 4,234 tris, `SCULPT_QA fail=0 warn=4`, `validate_prop` fail=0 warn=0. At the demo budget of 3,300 it got `folds` FAIL (section 7)

```python
import importlib
import os
import sys


class VaultBox:
    def __init__(self, skill, out_dir):
        self.skill = skill
        self.out_dir = out_dir

    def module(self, name):
        folder = os.path.join(self.skill, "sculpt-forge", "scripts", "blender", "recipes")
        if folder not in sys.path:
            sys.path.insert(0, folder)
        return importlib.import_module(name)

    def build(self):
        ctr = self.module("containers")
        engine = ctr.EngineLoader.load()
        recipes = ctr.ContainersRecipes(theme="house", seed=7)
        builder = ctr.ContainersRecipes.builder_class(engine)
        b = builder("1nfx_cafe_safe", budget=4500, voxel=0.004, size_class="medium", lod_dist=100.0, set_name="1nfx_cafe", archetype="vault_safe", palette=recipes.palette(), default_role="cream")
        recipes.vault_safe(b)
        return b.build(self.out_dir)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    result = VaultBox(argv[0], argv[1]).build()
    print("VAULT_BOX tris={} blend={}".format(result["tris"], result["blend"]), flush=True)


if __name__ == "__main__":
    main()
```

```powershell
& $blender -b --factory-startup -t 6 -P '<project>\work\cafe\vault_box.py' -- '<skill>' '<project>\work\cafe\build'
```

- `SculptBuilder` has no `finish()`; finish with `b.build(out_dir)` (result per `references/pipeline.md` section 8)
- `EngineLoader.load(explicit=None)` finds `sculpt_forge.py` from the argument, the recipe's parent folder or env `SCULPT_FORGE_SCRIPTS`. Under MCP pass the `scripts/blender` folder directly or load with `runpy.run_path(..., run_name="containers_recipes")` (never `__main__`)
- Several boxes in one set use the same `recipes.palette()`, otherwise the engine writes an extra `<set>_pal_<sha8>.png`

## 6. demo CLI

```powershell
$blender = '<blender-4.2.3>\blender.exe'
$skill   = '<skill>'
$sf      = "$skill\sculpt-forge\scripts\blender"
$work    = '<project>\work\containers'

& $blender -b --factory-startup -t 6 -P "$sf\recipes\containers.py" -- --out $work
& $blender -b --factory-startup -t 6 -P "$sf\recipes\containers.py" -- --out $work --only gift_box --budget 3400 --no-render
& $blender -b --factory-startup -t 6 -P "$sf\recipes\containers.py" -- --out "$work\pastel" --theme pastel --seed 11
```

Always cap threads: `run_blender` passes `-t <bpy.context.scene.render.threads>` to the child Blender (`validate_sculpt`, `validate_prop`, `render_sculpt`), so children use as many threads as a parent run with `-t 6`, and run one at a time via `subprocess.run`. Never run several families at once

| Option | Default | Meaning |
| --- | --- | --- |
| `--out <dir>` | required (without it prints `CONTAINERS_USAGE` and exits) | output folder |
| `--only a,b` | all pieces | demo ids or method names (`padded_cube`, `striped_box`, `loot_chest`, `vault_safe`, `corner_crate`, `gift_box`) |
| `--theme` | `house` | `house` or `pastel` |
| `--engine <dir>` | auto | folder containing `sculpt_forge.py` |
| `--budget N`, `--voxel V` | each piece's value | override every piece built |
| `--seed` | 7 | seed for random positions |
| `--no-qa` | | skip `validate_sculpt` and `validate_prop` (still renders) |
| `--no-render` | | skip `render_sculpt.py` |

The CLI always uses `PanelHoldMixin`; disable only from Python (`builder_class(sf, hold=False)`)

Output: `<id>.blend`, `_high/<id>_high.blend`, `1nfx_ctr_pal.png`, `qa/<id>_qa.json` and `.log`, `qa/containers_qa.json`, `qa/validate_prop.log`, `renders/`, `containers_report.json`. Printed lines: `CONTAINERS_BUILD`, `CONTAINERS_QA`, `CONTAINERS_PROP_CONTRACT`, `CONTAINERS_RENDER`, `CONTAINERS_DONE`, `CONTAINERS_FAIL` (build crashed). Headless returns exit code 1 when a build crashes or `SCULPT_QA` fails

## 7. Measured demo

Blender 4.2.3, 2026-11-24, theme `house` (gift box uses pastel roles), builder `ContainerSculptBuilder`, set `1nfx_ctr`, engine with `SurfaceRefiner`, one family run `-t 6` via `run_seq.ps1`

| id | method | voxel | Size (m) | tris / budget | tris/m² | s | `SCULPT_QA` | `validate_prop` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `1nfx_ctr_padded_cube` | `padded_cube` | 0.005 | 1.01 × 1.03 × 0.95 | 2,442 / 2,600 | 526 | 8.1 | fail=1 warn=1: `lumpiness` wobble 1.92° | 0 / 0 |
| `1nfx_ctr_striped_box` | `striped_box` | 0.005 | 1.02 × 0.82 × 0.93 | 2,900 / 2,900 | 705 | 11.9 | fail=1 warn=5: `dihedral` p90 50.7° | 0 / 0 |
| `1nfx_ctr_loot_chest` | `loot_chest` | 0.004 | 0.96 × 1.09 × 1.05 | 3,346 / 3,350 | 700 | 27.5 | fail=0 warn=5 | 0 / 0 |
| `1nfx_ctr_vault_safe` | `vault_safe` | 0.004 | 0.95 × 0.87 × 1.01 | 3,060 / 3,300 | 628 | 15.9 | fail=0 warn=5 | 0 / 0 |
| `1nfx_ctr_corner_crate` | `corner_crate` | 0.005 | 1.01 × 0.81 × 0.77 | 2,796 / 2,800 | 710 | 5.5 | fail=1 warn=1: `lumpiness` wobble 2.21°, roughness 4.03° | 0 / 0 |
| `1nfx_ctr_gift_box` | `gift_box` | 0.005 | 0.87 × 0.87 × 0.80 | 2,756 / 2,800 | 804 | 5.0 | fail=0 warn=3 | 0 / 0 |

Whole set `SCULPT_QA fail=3 warn=20` (before fixes fail=7: chest 3, striped box 2, crate 1, padded box 1), `validate_prop` `TOTAL files=6 fail=0` warn 0 on every file

Measured fixes (`validate_prop` fail=0 warn=0 on every row):

| Change | Result |
| --- | --- |
| `loot_chest` 31 coins r 4 cm on an ellipsoid mound → 9 + 3 rimmed coins r 5.5 cm thick 2.2 cm on cavity-filling gold, budget 3,200 → 3,350 | fail 3 → 0: `dihedral` p90 61 → 43°, `folds` 60 → 7 edges (0.26% → 0.01%), `normal_error` p99 40 → 3.7°; colour reads as coins, not molten gold |
| same `loot_chest` but the gold is an ellipsoid mound | still fail 3: the mound touching the cavity floor makes a groove around the pile (fold at z ≈ 0.36 m) |
| `loot_chest` budget 3,800 / 3,200 | 3,800 passes but 795 tris/m² exceeds the ceiling; 3,200 `deviation` 4.9 mm FAIL; use 3,350 |
| `striped_box` scallops 5.5/m thick 4.5 cm + 6 large sprinkles + single-layer 9 cm sign, budget 3,000 → 2,900 | fail 2 → 1: `normal_error` p99 17.1 → 5.3° passes; `dihedral` p90 60.4 → 50.7° still FAIL (the word sign is still 1 in 3 of edges > 45°) |
| `striped_box` without the sign | fail=0 (`dihedral` p90 43°) but loses the STASH sign, so not the default |
| `striped_box` `per_m` 4.5, `drips` 4, flat painted stripes | reduction broke (tris below budget, cherry and skirt lost, `deviation` 46-175 mm); do not use |
| `padded_cube` budget 2,300-3,200, voxel 0.004/0.0035, `crease` 0.026, `puff` 0.085, `spread` 0.8 | wobble 1.8-3.0° in every variant; not a density issue |
| `corner_crate` `lid_puff` 0.06 | wobble worsened 2.47°; `rail_roll` 0.48 + `cap_roll` 0.4 broke the reduction (`deviation` 81 mm) |
| `vault_safe` budget 4,500 (old engine) | 4,234 tris, `fail=0 warn=4` |
| `gift_box` budget 3,400 (old engine) | 3,326 tris, `fail=0 warn=2` |

## 8. Common errors

| What you see | Key shown | Cause | Fix |
| --- | --- | --- | --- |
| zebra: broken spots around the safe spoke ends and around the base | `folds` FAIL 11 edges | folds sit around the spoke end balls (0.09-0.15 m from the door center) that hug the recessed door surface, and at the base-body joint (z ≈ 0.1 m, fillet 0.015) | `spokes=0` or raise budget to 4,500; both pass (measured) |
| colour: coin pile is molten gold; clay: coins are wrinkled lumps; zebra: bands broken all over the pile | `dihedral`, `folds`, `normal_error` FAIL | dozens of small thin coins half sunk in a same-colored mound, and the mound touching the cavity floor forms a groove | the new `loot_chest` defaults: few but thick rimmed coins, cavity-filling gold in a different color from the coins (measured fail=0) |
| clay: sprinkles on the lid are sharp spikes, STASH sign wrinkled | `dihedral` FAIL, `normal_error` FAIL | sprinkles (capsule r 1.1 cm) on a flat lid, two-layer word only 7 cm tall, small dense cream scallops | the new defaults (6 sprinkle rods r 1.5 cm, single-layer 9 cm sign, scallops 5.5/m) fix `normal_error`; `dihedral` p90 ~51° remains on the word sign and scallops. For serious lettering use height ≥ 0.15 m |
| zebra: wide bands waving across large pillow faces while clay looks smooth | `lumpiness` FAIL shading wobble 1.8-2.2° | low wide bulged face and groove around the pillow tubes; transferred normals are not linear in a 12-point patch | budget 2,300-3,200, voxel 0.0035-0.004, `crease`, `puff`, `spread` do not help (measured). Judge with zebra; if unacceptable record the reason per `references/qa.md` section 1 |
| clay: crate beams segmented, beam surface lumpy | `lumpiness` FAIL roughness 4.0° | 12 long beams of small section (7 cm) + diagonal braces, and pillowed corner caps eat 46% of budget | budget cannot be raised (710 tris/m²); no measured passing value yet. Try fewer beams (`brace=False`) and measure |
| tris clearly below budget, `deviation` 40-180 mm, small parts (cherry, skirt) missing from low-poly | `deviation` FAIL | reduction did not converge (`clean_collapse` used all 3 rounds, `panel_hold` skipped high) when a small part overruns budget | revert the value just changed and measure again; results are deterministic, the same values give the same result every time |
| `validate_prop` WARN degenerate triangles | `contract` WARN | reduction left broken triangles on the ribbon or bow | budget 3,400 removes them (measured); the prop-forge gate requires warn=0 |
| ribbon or patch floats off the surface or sinks out of sight | | changed the host's size or `puff` without changing the host in `conformal` | always pass a host with the same size, radius, `puff` and `loc` as the real one (`pillow_host`) |
| several palette sheets in one folder | | several scripts use the same `set_name` with different roles | use one `recipes.palette()` for every piece |

Read images per `references/qa.md` section 5: bands circling regularly around cream scallops, studs and coins are design; broken bands scattered on flat lids or panels are a problem

## 9. QA gate

1. Build and read `SCULPT_PROP` (or `CONTAINERS_BUILD`); tris must not exceed budget
2. `validate_sculpt.py --blend <out>\<id>.blend --high <out>\_high\<id>_high.blend` must give `SCULPT_QA fail=0`, and every WARN must be explainable
3. `render_sculpt.py`, then open clay, zebra, colour and turntable for every piece; look at the back and inside the chest too
4. prop-forge `validate_prop.py --blend <out>` must give `RESULT fail=0 warn=0` on every file
5. Export with `export_prop.py --format native --max-res 512 --shared-ytd <set>_tex` (without `--factory-startup`) per `references/pipeline.md` section 13
6. Report that it is not tested in game. The open chest has a collision box for the rotated lid; try walking into it from behind

Do not ship a demo piece that still fails; use the measured values in section 7 or fix and measure again
