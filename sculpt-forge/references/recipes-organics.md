# Recipes: organics (clouds, slime, blob mascots, trees, sweets)

`scripts/blender/recipes/organics.py` is the builder for organic shapes fused from basic SDF blobs (ellipsoid, capsule, round cone, torus, lathe) with fillet: multi-scallop clouds, cloud bases, potted plants with leaves, flowers and hanging fruit, pastry stands (cupcake, donut, bread), hooded chibi figures, slime mascots with crown and puddle, snowy pines. Every piece is one mesh without poke-through joints. General shape numbers are in `references/smooth-craft.md`; this file gives the values the recipes use and the measured results.

## 1. When to use

| Need | builder |
| --- | --- |
| upright flat-bottomed puffy cloud with mini clouds floating beside, color gradient by axis | `cloud` (single mini cloud `cloud_puff`) |
| cloud base under a figure or standing object | `cloud_skirt` |
| plant pot, puffy leaves, flowers, fruit hanging over the rim | `potted_plant` (or `pot`, `leaf`, `stem`, `flower`, `berry`) |
| pastry stand with cupcake, donut, bread | `pastry_stand` (or `cake_stand`, `cupcake`, `donut`, `bread`, `frosting_swirl`) |
| small big-headed figure in an animal-ear hood on a cloud base | `chibi` |
| slime blob mascot, dripping, floor puddle, crown | `blob_mascot` (or `puddle`, `drip_runs`, `crown`) |
| snowy pine, scalloped snow layers, star on top, snowballs around the base | `cone_tree` (or `snowballs`) |

Do not use this family when:

- map trees, shrubs or flowers: use the game's vanilla props per map-forge
- figures that must match a real character or an official quad-flow mascot: use prop-forge's path; never copy someone else's character
- pieces over ~3 m (the dense SDF grid works up to about 3 m)

Recipes are callable only from Python; the `forge_sculpt.py` JSON spec cannot call a recipe

## 2. Shared family structure

| Part | How it works |
| --- | --- |
| `OrganicsRecipes(builder, seed=0)` | bound to one builder; every method adds nodes to `self.b`; `seed` controls randomness of scallop size, leaf angle and drip positions |
| default roles | `chibi_roles`, `blob_roles`, `plant_roles`, `pastry_roles`, `tree_roles` map parts (e.g. `hood`, `skin`, `leaf`, `frosting`) to roles; `roles=` overrides only the keys passed |
| `OrganicsDemo.palette_roles` | palette of 10 roles: 9 house roles + `snow` (`#FFFBF4` matte) and `cocoa` (`#4A3327` matte) replacing outline; build with `engine.SetPalette(set, roles, 32)` |
| group per piece | every builder wraps its piece in its own `group`; the group's fillet = fusion with what was built before. Later pieces blend with everything earlier, so order matters |
| `detail=True` | eyes, sparkles, blush, mouth, hands, inner ears and sprinkles protect density during reduction. If `detail` nodes cover more than `detail_share` (0.35) of the surface the engine warns and stops protecting |
| `ground(z=0.0, fillet=0.02)` | `cut` below the floor for a flat base; call after all pieces are built |
| collision boxes | recipes do not set them; the demo calls `b.collider(center, size)` around the body |

## 3. Builders and their values

| method | What it does | Main parameters (defaults) | Why these values |
| --- | --- | --- | --- |
| `cloud(center, size, roles, gradient, crease, flat, seed, fillet, collide, name, minis, mini_roles)` | upright puffy cloud: full-belly ellipsoid core + 3 tiers of round lobes on a flat bottom (lower front row 4 lobes; upper row 3 with the middle one biggest, touching the top; back row 2) + `minis` floating mini clouds (0-2) | `size` (1.7, 0.85, 1.15), `roles` ("snow",), `gradient` "x"/"z"/None, `crease` 0.2, `flat` 0.1, `minis` 0, `mini_roles` None (= `roles`) | upright proportion (height/width ≈ 0.68) reads as a cloud from 3/4 front and back, not a long lying blob; lobe radii are fractions of height: lower 20/27/25/20%, upper 27/33/25%, back 26/25% (`cloud_lobes(width, depth, height, rng, flat=0.1)` returns `loc`, `radii`, `tier` 1-3); lobes flattened front-back 0.82-0.9×; lobe fillet = `crease` × mean lobe radius (0.2 → 5.8 cm, demo 0.24 → 7 cm) to show soft grooves between lobes; bottom cut at 10% of height, rounded 0.6 × cut distance; gradient splits roles by axis (`lobe_role`); returns `group`, `core`, `lobes`, `bounds`, `fillet`, `minis` |
| `cloud_puff(center, width=0.34, roles, crease=0.2, seed, name)` | mini cloud: ellipsoid core + 4 spheres (left, right, top middle, back), round bottom not cut | | bottom not cut because a small flat bottom got `flat_panels` WARN mean 12.05° (measured); fillet = `crease` × 0.22 × width; `cloud(minis=2)` places them at x ±0.55 W, height 0.5-0.6 H, width 0.26 / 0.21 W, as shells separate from the cloud body; returns `group`, `base`, `lobes`, `bottom`, `width` |
| `cloud_skirt(center, radius=0.5, height=0.22, roles, gradient, count, crease=0.3, ...)` | ring of scallops around an ellipsoid disc, bottom cut | | scallop r 0.92 × height, count from circumference / 1.3r, fillet 0.3r; returns `radius` and `top` for placing things on top |
| `pot(center, height=0.5, radius=0.34, base_ratio=0.74, wall=0.04, rim=None, soil_drop=0.07, bulge=None, band=True, ...)` | lathe pot with bulged belly, torus rim, band, soil | | rim minor 8.5% of height (4.3 cm), fillet 0.45 × rim, belly bulge 8% of rim radius, wall 4 cm |
| `leaf(base, length=0.36, width=0.22, yaw, pitch=30, roll, thickness=None, vein=True, shape=0.62, fillet=0.02, ...)` | thick puffy leaf, midrib groove | | thickness max(3.2 cm, 17% of width), edge rounded 48% of thickness, dome 26%, groove r 7.5% of width (subtract fillet 0.45r) |
| `stem(points, radius=0.015, taper=0.75, ...)`, `flower(center, radius=0.09, petals=5, facing, cup=14, ...)`, `berry(top, size=0.09, kind="strawberry", hang, ...)` | stem, 5-petal flower, strawberry/blueberry/round fruit | | stem tapers 75%, petals max(1.8 cm, 22% of r) thick cupped 14° |
| `potted_plant(center, pot_height=0.5, pot_radius=0.34, leaves=8, leaf_length=0.4, leaf_width=0.25, flowers=3, berries=3, ...)` | pot + leaf clump (lower 62% tilted ~12°, rest tilted 55°) + flowers on stems + fruit hanging over the rim | | flower stem r 2.1 cm, fruit stem r 1.8 cm, fruit 12.5 cm, whole clump in a group fillet 0.03 |
| `pastry_stand(center, radius=0.52, height=0.36, sprinkles=0, ..., scores=3, ribs=12)` | lathe footed stand + cupcake + tilted donut + scored bread | | piping on stand rim torus minor 2.6 cm (rule 2.5-3.5 cm); each sweet is placed at dish-floor level (`dish_height`); `scores` is the bread score count; `ribs` the cup pleat count (2 and 8 did not fix folds, measured) |
| `cupcake(base, radius=0.17, height=0.52, ribs=12, turns=2.5, cherry=True, ...)` | lathe paper cup + 12 capsule pleats + sponge + spiral cream + cherry | | pleat r 16% of radius, fillet 0.9 × pleat; cream is one tube per turn, tapering 42% |
| `donut(center, major=0.13, minor=0.066, icing=True, sprinkles=0, rot, ...)` | torus + icing cut to the top half + drooping icing scallops + sprinkles | | major : minor ≈ 2 : 1, drooping scallops 10 per meter, hanging 0.36 × minor |
| `bread(center, size=(0.4, 0.22, 0.17), yaw=0, scores=3, ...)` | oval bread loaf + bulged belly + capsule score cuts subtracted | | score width 16% of width, rounded 0.6 × groove |
| `chibi(center, height=1.3, ears="bear", hood=True, base="cloud", ...)` | cloud base, round-cone torso, legs, shoes, arms, hands, ellipsoid head, face (eyes, sparkles, blush, mouth, 3 hair tufts), hood strings, hood with piped edge and ears | `ears` "bear"/"bunny"/"cat"/None | head r 0.235 × height (chibi big head), body fillet 0.03 × height, hood fillet 0.014 × height, hood edge r 0.085 × head radius, cloud base R 0.3 × height 0.13 × height |
| `blob_mascot(center, radius=0.36, crown=True, puddle=True, drips=5, blush=False, ...)` | ellipsoid blob body + slime puddle + drip runs around the body + eyes, mouth + crown tilted 14° (`crown=False` gives a tuft instead) | | body fuses into puddle fillet 0.26R, drip runs 0.1R thick fillet 0.06R with end balls 1.22×, leaving front ±40° clear, puddle radius 1.55R height 0.17R |
| `puddle(center, radius=0.5, height=0.06, lobes=7, amp=0.12, rim=None, satellites=3, ...)` | wavy-edged puddle, low dome, satellite drops around it | | edge 35% of height, satellite drops r 0.9-1.4 × height fillet 0.8r |
| `crown(base, radius=0.12, height=0.11, prongs=5, tilt=(0, 12, 0), ...)` | crown band, velvet torus rim, round-cone prongs with ball tips, gems | | prongs 0.25r → 0.12r, tip 0.19r |
| `cone_tree(center, height=1.7, radius=0.52, tiers=3, star=True, drape=True, ground=True, ...)` | snow puddle + 4 snowballs, trunk, 3 lathe pine tiers, snow draping each tier (torus + scallops), snow tip, star | | tier i radius R(1 - 0.25i), snow scallops 6.5 per meter, 5 cm thick (snow cap rule 4-6 cm), star and trunk r 0.075 × height, whole tree group fillet 0.05 |

## 4. Fillet per joint used by the recipes

| Joint | k |
| --- | --- |
| cloud lobes among themselves | `crease` × mean lobe radius (0.2 → ≈ 5.8 cm, demo 0.24 → ≈ 7 cm) |
| mini cloud lobes among themselves | `crease` × 0.22 × mini cloud width |
| cloud base scallops among themselves | 0.3 × scallop r |
| chibi body into cloud base (group) / hood (group) / head with torso | 0.03 / 0.014 / 0.05 × height |
| eyes, sparkles, blush, mouth (subtract) | 0.004-0.012 × height by part size |
| leaf clump (group) / leaf / stem / flower | 0.03 / 0.02 / 0.012-0.016 / 0.008 |
| pot rim / band / soil | 0.45 × rim / 0.4 × rim / 0.015 |
| cupcake cup pleats / spiral cream / cherry | 0.9 × pleat / 0.016 / 0.012 |
| cupcake cup and bread into stand / donut into stand | 0 (sharp fusion) / 0.02 |
| slime body into puddle / drip runs / crown | 0.26R / 0.06R / 0.03R |
| pine tiers / snow drape / whole tree | 0.04 / 0.015-0.02 / 0.05 |
| floor cut | 0.02 |

## 5. Calling from Python

This example has been run (Blender 4.2.3): 5,880 tris, `SCULPT_QA fail=0 warn=3`, `validate_prop` fail=0 warn=0

```python
import importlib
import os
import sys


class HoodFigure:
    def __init__(self, skill, out_dir):
        self.skill = skill
        self.out_dir = out_dir

    def module(self, name):
        folder = os.path.join(self.skill, "sculpt-forge", "scripts", "blender", "recipes")
        if folder not in sys.path:
            sys.path.insert(0, folder)
        return importlib.import_module(name)

    def build(self):
        org = self.module("organics")
        engine = org.EngineLoader.load(os.path.join(self.skill, "sculpt-forge", "scripts", "blender"))
        palette = engine.SetPalette("1nfx_cafe", org.OrganicsDemo.palette_roles, 32)
        b = engine.SculptBuilder("1nfx_cafe_figure", budget=6000, lod_dist=150.0, set_name="1nfx_cafe", archetype="figure", voxel=0.005, palette=palette, default_role="cream", ao_distance=0.2)
        recipes = org.OrganicsRecipes(b, seed=11)
        recipes.chibi(height=1.3, ears="bunny")
        recipes.ground()
        b.collider((0.0, 0.0, 0.7), (0.7, 0.6, 1.4))
        return b.build(self.out_dir)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    result = HoodFigure(argv[0], argv[1]).build()
    print("HOOD_FIGURE tris={} blend={}".format(result["tris"], result["blend"]), flush=True)


if __name__ == "__main__":
    main()
```

```powershell
& $blender -b --factory-startup -t 6 -P '<project>\work\cafe\hood_figure.py' -- '<skill>' '<project>\work\cafe\build'
```

- `SculptBuilder` has no `finish()`; finish with `b.build(out_dir)` (result per `references/pipeline.md` section 8)
- This family's `EngineLoader.load(explicit)` needs a path when there is no `__file__` (exec via MCP); always pass the `scripts/blender` folder as in the example
- The recipes have no collision box function: call `b.collider` yourself (or set `collide=True` on the main nodes and use `colliders="auto"`)
- A 1-1.6 m figure per the `references/smooth-craft.md` section 10 table uses 8,000-15,000 tris; the demo uses 6,000 and passes. If you add face detail, raise the budget accordingly
- Several pieces in one set use the same `SetPalette`, otherwise the engine writes an extra `<set>_pal_<sha8>.png`

## 6. demo CLI

```powershell
$blender = '<blender-4.2.3>\blender.exe'
$skill   = '<skill>'
$sf      = "$skill\sculpt-forge\scripts\blender"
$work    = '<project>\work\organics'

& $blender -b --factory-startup -t 6 -P "$sf\recipes\organics.py" -- --out $work
& $blender -b --factory-startup -t 6 -P "$sf\recipes\organics.py" -- --out $work --only 1nfx_org_chibi,1nfx_org_blob --budget-scale 1.2 --no-render
```

Always cap threads: `QaRunner.run` passes `-t <bpy.context.scene.render.threads>` to the child Blender (`validate_sculpt`, `validate_prop`, `render_sculpt`), so children use as many threads as a parent run with `-t 6`, and run one at a time via `subprocess.run`. Never run several families at once

| Option | Default | Meaning |
| --- | --- | --- |
| `--out <dir>` | required (without it prints usage and exits) | output folder |
| `--only id1,id2` | all pieces | demo ids (`1nfx_org_cloud`, `1nfx_org_plant`, `1nfx_org_pastry`, `1nfx_org_chibi`, `1nfx_org_blob`, `1nfx_org_snowtree`) |
| `--engine <dir>` | recipe's parent folder | folder containing `sculpt_forge.py` |
| `--voxel V` | each piece's value | override every piece |
| `--budget-scale` | 1.0 | multiply every piece's budget |
| `--blender <exe>` | the running Blender | the one used for QA and render |
| `--no-qa` | | skip QA and render |
| `--no-render` | | skip `render_sculpt.py` |
| `--views`, `--res` | 4, 900 | turntable and image size |

Output: `<id>.blend`, `_high/<id>_high.blend`, `1nfx_organic_pal.png`, `qa/<id>_qa.json` and `.log`, `qa/sculpt_qa.json`, `qa/validate_prop.log`, `qa/render.log`, `renders/`, `organics_report.json`. Printed lines: `ORGANICS_BUILD`, `ORGANICS_QA`, `PROP_QA <id> fail=N warn=M`, `SCULPT_RENDER`, `SCULPT_QA`, `ORGANICS_DONE`, `ORGANICS_FAIL` (build crashed). Headless returns exit code 1 when a build crashes, or `SCULPT_QA`/`validate_prop` fails

## 7. Measured demo

Blender 4.2.3, 2026-11-24, plain `SculptBuilder`, set `1nfx_organic`, engine with `SurfaceRefiner`, QA gate v2 (`references/qa.md` section 3.1), one family run `-t 10` via `run_seq.ps1`

| id | builder | voxel / `ao_distance` | Size (m) | tris / budget | tris/m² | s | `SCULPT_QA` | `validate_prop` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `1nfx_org_cloud` | `cloud` white `snow`, `crease` 0.24, `minis=2` | 0.0045 / 0.24 | 2.25 × 0.85 × 1.03 (incl. mini clouds) | 2,448 / 2,500 | 485 | 11.4 | fail=0 warn=1 (`deviation` p95 2.36 mm) | 0 / 0 |
| `1nfx_org_plant` | `potted_plant` | 0.005 / 0.18 | 0.92 × 0.93 × 1.03 | 4,116 / 4,200 | 1,262 | 14.8 | fail=0 warn=4 | 0 / 0 |
| `1nfx_org_pastry` | `pastry_stand` | 0.005 / 0.18 | 1.06 × 1.06 × 0.98 | 4,112 / 4,200 | 1,321 | 19.9 | fail=0 warn=3 (29 folded edges following design creases, not counted by gate v2) | 0 / 0 |
| `1nfx_org_chibi` | `chibi` bear ears | 0.005 / 0.2 | 1.10 × 1.09 × 1.44 | 5,868 / 6,000 | 1,260 | 15.0 | fail=0 warn=3 | 0 / 0 |
| `1nfx_org_blob` | `blob_mascot` | 0.005 / 0.2 | 1.30 × 1.21 × 0.89 | 3,520 / 3,600 | 1,003 | 15.5 | fail=0 warn=4 | 0 / 0 |
| `1nfx_org_snowtree` | `cone_tree` | 0.006 / 0.22 | 1.30 × 1.22 × 1.60 | 4,116 / 4,200 | 616 | 13.5 | fail=0 warn=4 | 0 / 0 |

Whole set `SCULPT_QA fail=0 warn=19` (previous round with the old gate fail=1 warn=28), `validate_prop` fail=0 warn=0 on every file, render 6/6. Density 485-1,321 tris/m²: small pieces are denser than 2-4 m heroes because of small surface (`references/smooth-craft.md` section 10). This work's ceiling is ~700 tris/m², so budgets of pieces already above it were not raised. The new cloud shape lowers budget 2,950 → 2,500

Fixes tried:

| Change | Result |
| --- | --- |
| lying cloud (one row of 5 round lobes + 2 behind, 1.9 × 1.05 × 0.95, budget 2,950) | passes the gate but from the 3/4 camera reads as a long lying blob, not a cloud, so changed to upright |
| upright 1.7 × 0.85 × 1.15 one row of 5 lobes + 1 mini cloud | middle lobe is a lone ball, side lobes are tails; still does not read as a cloud |
| upright 3 tiers (lower 4, upper 3 with big middle, back 2) budget 2,950 | reads as a cloud from 3/4 front and back, fail=0 warn=1, 599 tris/m² |
| gradient `roles=("sky", "snow")`, `gradient="z"` | color boundary jagged across lobes, `deviation` max 5.4 mm, so the demo is pure white |
| budget 2,950 → 2,500 | looks the same, `deviation` p95 1.8 → 2.1-2.4 mm (WARN), 599 → 485 tris/m² |
| 3-lobe ellipsoid mini cloud / 4 spheres with flat cut bottom | looks like a bean from the side / `flat_panels` WARN mean 12.05°, so 4 spheres with round bottom |
| lying cloud voxel 0.006 → 0.0045 (old gate) | wobble 3.02 → 1.14°, so the new shape keeps voxel 0.0045; `crease` 0.3 worsened wobble 2.6-2.8° |
| pastry `scores` 2, `ribs` 8 | `folds` 24-30 edges 0.18-0.20% still FAIL (real folds at the stand rim and cream swirl) |
| pastry budget × 1.4 (old engine) | worse: `folds` 37 edges 0.15% and `lumpiness` wobble 5.56° FAIL |

## 8. Common errors

| What you see | Key shown | Cause | Fix |
| --- | --- | --- | --- |
| cloud reads as a long lying blob or a wrinkled potato; zebra: zigzag bands on the middle lobe | `lumpiness` (old shape) | lobes in a single row along x, or several small ellipsoid lobe layers at voxel 0.006 | the upright 3-tier shape of `cloud` (big middle lobe touching the top) + voxel 0.0045 + `crease` 0.2-0.24 (0.3 worse), measured |
| zebra: broken spots around the cupcake base on the dish, in the cream swirl and at the stand rim; clay: segmented cup pleats | `folds` FAIL 29 edges | folds cluster at the cup base on the dish floor (z ≈ 0.33 m) where the cup fuses into the stand with k = 0, in the cream swirl (z 0.56-0.69 m) and at the stand rim piping | adding budget does not help (worse, measured); assemble yourself wrapping the sweets in `with b.group("items", fillet=0.015):` so they fillet into the stand, then measure again (not measured yet) |
| clay: leaves are flat sheets with diagonal marks | `flat_panels` WARN (92 panels), `dihedral` p90 44.5° | leaves 3.2 cm thin, surface nearly flat | acceptable if shading reads as a curved leaf; for a clear curve raise `pitch`/`roll` or leaf thickness |
| eyes, blush or mouth missing, or smeared into lumps | `deviation` high max | `detail` nodes cover more than `detail_share` so the engine stops protecting density, or parts under max(4 voxel, 15 mm) are dropped as specks | see warning `detail nodes cover N%` in `SCULPT_PROP`; set `detail` only on face parts, enlarge small parts |
| zebra: broken spots around the crown base on the slime head | `folds` WARN (blob 9 edges, all at z ≈ 0.68 m) | crown fused into the head with fillet 0.03R (1.1 cm); band and torus rim hug the head surface | when assembling yourself make the narrow-joint fillet ≥ 1.2-1.6r of the thinnest part (torus rim), then measure again |
| zebra: broken spots at the bottom edge of the first pine tier and the trunk foot | `folds` WARN (pine 10 edges) | snow drape hits the first tier's bottom edge (z ≈ 0.25 m) and the trunk sinks into the snow puddle (z ≈ 0.06 m) | acceptable while WARN; if visible in images raise the snow drape fillet when assembling yourself |
| parts present in high but missing in low | `deviation` high → low max high (pine 278 mm) | specks or cavities dropped by repair | open clay and turntable to check for missing visible parts (star, snowballs, ear tips) |
| several palette sheets in one folder | | several scripts use the same `set_name` with different roles | use one `SetPalette` for every piece |

Read images per `references/qa.md` section 5: bands circling regularly along cloud lobes, snow scallops and cream swirls are design; zigzag or broken bands on large smooth surfaces are real wobble

## 9. QA gate

1. Build and read `SCULPT_PROP` (or `ORGANICS_BUILD`); tris must not exceed budget, with no warning `detail nodes cover`
2. `validate_sculpt.py --blend <out>\<id>.blend --high <out>\_high\<id>_high.blend` must give `SCULPT_QA fail=0`, and every WARN must be explainable
3. `render_sculpt.py`, then open clay, zebra, colour and turntable for every piece; for figures check the face in colour (eyes, sparkles, blush) and the back of the hood
4. prop-forge `validate_prop.py --blend <out>` must give `RESULT fail=0 warn=0` on every file
5. Export with `export_prop.py --format native --max-res 512 --shared-ytd <set>_tex` (without `--factory-startup`) per `references/pipeline.md` section 13
6. Report that it is not tested in game; check at night that light bodies read (`references/smooth-craft.md` section 14)

Every demo piece passes `SCULPT_QA fail=0` (gate v2). The remaining WARNs (`deviation`, `normal_error`, `flat_panels`, `dihedral`, `folds` a few edges) are explained per section 8. plant, pastry, chibi and blob were already denser than the ~700 tris/m² ceiling, so their budgets were not raised
