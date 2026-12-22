# Recipes: map piece set (mapkit)

`scripts/blender/recipes/mapkit.py` is a set of curved map pieces on `SweepBuilder` for plazas and gardens: rounded-edge plaza with inlaid gold line, curved inlaid bands, round dais with wraparound steps and a light strip on every step, kidney planter with under-lip light, curved wooden bench, puffy bench, low light posts, railing with curved ribs, arches flowing into a wavy wall, leaf canopy, and an SDF ornament lantern. Every `begin()` is one `.ydr` shell that can be placed at several positions. Output passes map-forge's hero shell contract and exports with `export_map.py`. `SweepBuilder`, path, profile, hard-edge guard and UV are covered in `references/map-pieces.md`; this file only states what the kit adds and the measured results.

## 1. When to use

| Need | builder |
| --- | --- |
| large plaza with bullnose edge and an inlaid gold line around | `plaza_slab` |
| curved inlaid band with edge lines on both sides | `inlaid_band` (path from `s_curve` or `figure_eight`) |
| round dais with wraparound steps, a light strip per step, inlaid riser lights | `dais_steps` |
| kidney planter, under-lip light, real lights around it | `kidney_planter` |
| curved slatted wooden bench, tube legs | `curved_bench` |
| curved puffy bench, light strip at the base | `puffy_bench` |
| low light post, glowing bars, real light at the head | `light_post` |
| curved railing, stone curb, outward-curving ribs, balusters | `ribcage_rail` |
| arch flowing into a wavy wall, light strips under arch and under cap | `arch_wave_wall` |
| twisted leaf canopy on two leaning posts | `leaf_canopy` |
| smooth SDF ornament placed in a shell | `ornament_lantern` |
| other shapes | `sweep`, `tube`, `trim`, `slab`, `prism_collider`, `wall_collider` |

Do not use this kit when:

- smooth props under ~3 m that players walk up close to: use the `SculptBuilder` family (`references/recipes-signs.md` to `references/recipes-rounds.md`)
- trees, shrubs, street lamps, ordinary benches that the game already has as vanilla props: use vanilla props per map-forge (the demo places 3 vanilla shrubs in the planter via `map_spec`)
- whole-map layout, anchor or MLO: use map-forge (`map-forge/SKILL.md`)

## 2. Kit structure

| Part | How it works |
| --- | --- |
| `MapKitRecipes(prefix="1nfx_mk", tex_dir=None, palette="house", engine_dir=None, turn_deg=4.0, embed=0.015)` | loads `sculpt_sweep`, creates `SweepBuilder(prefix)` and 15 roles with textures in `tex_dir`; `embed` 1.5 cm is how far legs, walls and bases sink below z = 0 to avoid floating gaps; `turn_deg` is the max turn angle per chord of game-level paths |
| role | `paving` (`normal_spec.sps` brick 1.2 × 0.6 m tile 2.4 m 512 px), `stone`, `step`, `band`, `shell`, `cushion`, `soil` (`default.sps` stone pattern 256 px), `wood` (wood pattern tile 1.2 m), `slat` (`normal_spec.sps` slats D/N/S 256 px), `gold`, `metal`, `post`, `panel` (swatch 16 px), `glow` (`emissivenight.sps` × 1.6, `#E8B04B`), `lamp` (`emissivenight.sps` × 2.2, `#FFF1D6`). Walkable roles: `paving`, `step`, `band`. `palette="pastel"` changes the colors of band, panel, cushion, wood, step, slat, gold |
| `begin(name, collision="CONCRETE", budget=12000, lod=200.0, placements=None)` | starts shell `<prefix>_<name>` (`placements` = list of ((x, y, z), yaw degrees), default one point at the origin). Later commands go into this shell. One shell can be placed at several points (demo light posts 4 points) |
| `add_light(light, lamp)` | adds the shell's `Drawable.lights` and a lamp for computing channel G |
| `MapKitLight.point(pos, intensity=2.0, falloff=4.0, color=(255, 199, 122), exponent=32.0, corona=0.35)` | warm POINT light `#FFC77A` (2700-3000 K), `time_flags` NIGHT, no shadows, static |
| `MapKitLight.lamp(pos, radius=3.5, g=0.35, self_radius=None, self_g=None)` | channel G lamp: `self_radius`/`self_g` for the owning shell, `radius`/`g` for neighboring shells |
| `finish(props_dir, ao=True, ao_distance=1.6, ao_samples=48, save=True, high=True)` | closes every shell with `SweepBuilder.finish` (no AO), places all shells at their real positions, bakes AO together with Cycles, writes `Color 1` (section 4), meta `style` = `sculpt_mapkit_v1`, saves `<props>/<shell>.blend` and `<props>/<shell>_high.blend` (dense combined parts, used with `validate_sculpt`); returns a report per shell |
| `map_spec(map_name, center=(0, 0, 520), warp=None, vanilla=None, budgets=None)` | map-forge spec: one entity per placement + vanilla props, `archetype_type` = `plaza_kit` |
| `export(out_dir, spec_path, props_dir, tex_dir, blender=None, map_forge=None)` | runs `export_map.py` and `inspect_map.py` without `--factory-startup` |
| `validate(props_dir, json_path)`, `qa_renders(props_dir, out_dir, qa_json)` | `validate_sculpt.py --target map` and `render_sculpt.py` |

## 3. Builders and their values

Numbers in parentheses are defaults in meters

| method | What it does | Main parameters | Why these values |
| --- | --- | --- | --- |
| `plaza_slab(outline, thickness=1.0, rim_radius=0.3, rim_segments=6, top_role="paving", rim_role="stone", bottom_role="stone", spacing=1.25, edge_inset=0.55, edge_width=0.05, edge_role="gold")` | thick plaza, bullnose edge, Delaunay top with a point every 1.25 m for AO, gold line 0.55 m from the edge | | edge 30% of thickness (map slab rule 25-35%), edge line 5 cm |
| `inlaid_band(path, width=1.6, closed=False, line_width=0.05, z=0.0, band_role="band", line_role="gold", height=0.003, embed=0.004)` | flat inlaid band + edge lines on both sides; trims self-overlapping lines at tight curves | demo width 1.5 m | edge line 5 cm, band raised 3 mm sunk 4 mm (studios use 2.5-3 m bands) |
| `dais_steps(radius=1.9, steps=4, rise=0.15, run=0.40, nosing=0.04, back=0.30, strip_w=0.055, strip_setback=0.06, pad_every=1.7, pad_len=0.12, pad_h=0.06, ...)` | round top `steps` × `rise`, ring steps with rounded nosing, light strip `glow` on every step, inlaid riser lights `lamp`, stepped collision boxes | | nosing 4 cm (real 2-3 cm, toy 5-8 cm), light strip 5.5 cm set 6 cm from nosing (rule 5-6 cm), riser lights 12 × 6 cm every 1.7 m (studios 1.5-2 m) |
| `kidney_planter(length=4.6, width=2.3, dent=0.38, height=0.55, wall=0.10, lip_r=0.045, overhang=0.06, soil_drop=0.09, glow_w=0.03, lights=2, light_radius=3.2, ...)` | kidney-shaped wall, protruding rounded lip, CDT soil sheet every 0.45 m, outward-facing light strip under the lip, real lights around, prism collision | | lip rounded 4.5 cm protruding 6 cm, light strip 3 cm (under-cap rule 3-5 cm), lights 1.6 × 3.2 m placed 0.32 m from the edge at 0.30 m height (studios: one light per 4-6 m planter, range 3-4 m) |
| `curved_bench(radius=3.0, length=2.4, seat_h=0.45, depth=0.46, slats=4, slat_t=0.045, gap=0.018, supports=2, support_r=0.028, ...)` | 4 slats along the arc, U tube legs with 7 cm rounded bends, thin-wall collision | demo length 2.6 m | slats 4.5 cm thick rounded 45%, tube legs r 2.8 cm 12 sides |
| `puffy_bench(radius=4.0, length=2.6, seat_h=0.44, depth=0.52, crown=0.03, top_r=0.13, glow=True, ...)` | cushion section bulged 3 cm, top edge rounded 13 cm, domed ends, light strip 3 cm at 5.5 cm height | demo length 2.8 m | top edge 25% of depth |
| `light_post(height=1.9, size=0.24, corner=0.035, bar_w=0.045, bar_gap=0.05, head_h=0.16, cap=0.06, intensity=2.0, falloff=4.0, ...)` | rounded base, rounded square post, two `lamp` bars through front and back, glowing head, cap, POINT light at head center | | post 1.6-2.0 m, bar 4-5 cm per rule, light 2.0 range 4 m |
| `ribcage_rail(path, height=1.05, top_r=0.035, curb_w=0.2, curb_h=0.1, baluster_r=0.015, pitch=0.28, rib_every=3.4, rib_r=(0.10, 0.05), rib_rise=0.85, rib_bend=1.25, rib_sweep=105, side=1.0, glow=True, ...)` | bullnose stone curb, domed-end top rail tube, upright ribs tapering 10 → 5 cm curving out on radius 1.25 m, balusters every 28 cm, 2.5 cm light strip on the curb, 16 cm wall collision | | map rail r 3.5 cm (rule ≥ 3.5 cm), baluster r 1.5 cm 12 sides |
| `arch_wave_wall(span=3.6, height=4.2, arch=(0.52, 0.62, 0.16), cap=(0.26, 0.44, 0.10), wall_t=0.22, wall_len=7.2, wall_z=(2.1, 3.0), waves=3, fillet=0.9, end_fillet=0.7, intrados_w=0.06, intrados_from=1.0, cap_glow_w=0.035, light=True, ...)` | single path: arch leg → half circle → down → 0.9 m curve in → 3-span wave cap → 0.7 m curve down → foot; section gradually changes from 0.52 × 0.62 to 0.26 × 0.44, slat wall under the cap, light strips under cap and under arch, light at the arch | | no seam between arch and wall because it is a single sweep; light 2.2 range 5 m |
| `leaf_canopy(length=8.0, width=2.6, height=3.1, droop=0.35, bow=0.5, twist=14, sag=0.10, edge_r=0.05, rib_every=0.8, spine_r=0.045, posts=(0.32, 0.68), post_r=0.07, lean=0.35, panel_t=0.024, glow=True, light=True, ...)` | leaf edge tube, double-sided leaf sheet 2.4 cm thick, ribs every 0.8 m, center spine, two leaning posts with round bases, light strip under the spine, light under the leaf | | leaf twisted 14°, sag 0.35 m |
| `ornament_lantern(loc=(0, 0, 0), height=1.6, work_dir=None, voxel=0.007, budget=2200, high_tris=150000)` | sculpts the lantern with `SculptBuilder` (target library), then puts low into the shell's game and high into its dense, with prism collision | | bridge from SDF into a shell; demo 2,156 tris 4.6 s, deviates from dense by no more than 0.052° |

Helpers: `sweep(path, profile, ..., turn=None, profile_b=None, mix=None, scale=None)` (change section along distance with `profile_b` + `mix`, or scale with `scale` such as `Taper`), `trim(path, width=0.05, face="up"/"in"/"out", height=0.003, embed=0.004, role="glow")`, `tube(path, radius, caps="round", segments=None, taper=None)`, `slab(outline, thickness, edge_radius=0.3, ...)`, `prism_collider`, `wall_collider`, `figure_eight`, `s_curve` and classes `KidneyOutline`, `Taper`, `Blend`, `LeafShape`

## 4. RAGE vertex colour (`Color 1`)

| Channel | Value the kit writes |
| --- | --- |
| R and B | 0.58 + 0.42 × AO (Cycles, distance 1.6 m, 48 sample, all shells placed at real positions and occluding each other); hideable faces get R 148 |
| G | 0 outdoors; near a lamp = g × (1 - smoothstep(0, radius, d)), taking the maximum over all lamps |
| A | 255 |
| emissive role faces (`glow`, `lamp`) | 255 on every channel |

Rules:

1. Outdoors G = 0 always; G 0.25-0.45 only within lamp radius. RAGE uses channel G as artificial night light, so surfaces with high G glow all night
2. `inspect_map` warns when a drawable's average outdoor G exceeds 45 (spec `max_outdoor_vcol_g` 45)
3. A single-placement shell gets G from its own lamps (`self_radius`/`self_g`) and from other shells' lamps whose radius reaches its box. Multi-placement shells share one drawable at every point, so they get only their own lamps
4. Kit lamp radii: light post 3.6 m / 0.35 (self 0.55 m / 0.30), planter 3.2 m / 0.32 (self 1.92 m / 0.22), arch and leaf canopy 4.0 m / 0.30 (self 2.0 / 1.5 m, 0.22 / 0.20)
5. Place outdoor shells clear of other shells' lamp radii, or lower the lamp's `light_radius`/`g`. Never fix it by overpainting colors after `finish`

Demo results (average outdoor G 0-255): plaza 2.8, dais 0, planter 12.8, slat bench 67.3, puffy bench 0, light post 29.6, railing 0, arch 3.7, leaf canopy 2.2. The slat bench sits 1.2 m from the planter, almost entirely inside two planter lamp radii, so `inspect_map` warns `high outdoor DIFFUSE.G (65.3 > 45.0)`

## 5. Light posts and light strips

- Real lights are stored as `Drawable.lights` in the shell's `map_forge` meta and exported into `.ydr` (demo 5 lights: planter 2, light post 1, arch 1, leaf canopy 1), color `#FFC77A` NIGHT range 3.2-5 m
- `light_post` 1.9 m tall, two `lamp` 4.5 cm bars through front and back from 0.32 m to below the head, 16 cm glowing head, POINT light at head center, intensity 2.0 range 4 m. Studios place posts every 12-15 m; the demo places 4 around a 30 × 22 m plaza
- Every light strip is a `trim` (raised 3 mm sunk 4 mm, game level only, not reduced, automatic normals). In the kit: dais steps 5.5 cm, riser lights 12 × 6 cm, under planter lip 3 cm, puffy bench base 3 cm, rail curb 2.5 cm, under wall cap 3.5 cm, under arch 6 cm (`lamp` starts at z ≥ 1 m), under canopy spine 2 cm
- `glow` and `lamp` use `emissivenight.sps`, lit only at night and plain light colors by day. The plaza and band gold lines are `gold` (`default.sps` swatch), not glowing
- Hide light strips under nosings, caps and lips; floors stay dark, and keep glowing area at 5-15% of the surface (`references/smooth-craft.md` sections 13-14). Shader and detailed light setup are in `map-forge/references/shaders-lighting-vcol.md`

## 6. Chord rules for curves

Game-level paths of every kit piece go through `MapKitShape.resample_chord` (dense level uses `SweepBuilder`'s dense: 0.75° and 8 cm, collision 10° and 1.5 m)

| Rule | Value |
| --- | --- |
| turn angle per chord | ≤ `turn_deg` 4°, or the angle giving 1 mm sagitta if larger (R under ~1.6 m may turn more than 4°) |
| chord length | ≤ 0.25 m when R ≤ 10 m, ≤ 0.5 m when R ≤ 30 m, ≤ 1.5 m (`straight`) beyond that or on straight lines |
| sharp corner | points turning > 25° stay corners, not smoothed |
| full circle | `chord_count(R, 360, turn_deg, minimum)` = max(minimum, 360° / turn angle, circumference / chord) |

Resulting numbers: dais step ring R 3.1 m = 90 chords, plaza corner R 5 m over 90° = 32 chords (2.8° per chord), full circle R 10 m = 252, R 30 m = 377. This rule matches `references/smooth-craft.md` section 9 (chord ≤ 0.25 m at R ≤ 10 m, ≤ 0.5 m at R ≤ 30 m). Edges players stand on need ~64 sides per circle seen from distance ≥ R. Never pass a `turn=` coarser than 4° to plaza edges or stairs (bench legs use `turn=10` because they are small tubes with sharp corners)

## 7. Shell budgets

| Item | Value |
| --- | --- |
| budget per shell | `begin(..., budget)`, ceiling 40,000 (`SweepBuilder` cuts it), `inspect_map` warns above 45,000 per drawable |
| demo budgets | plaza 16,000, dais 16,000, railing / arch / leaf canopy 12,000, planter 8,000, slat bench 4,000, puffy bench 3,000, light post 2,400 |
| total map budget | demo `max_total_tris` 48,000, `max_ytd_vram_mb` 4, `max_disk_mb` 8; budget by map type in `map-forge/references/studio-benchmarks.md` |
| railing length | demo railing 7,804 tris over 15.9 m (≈ 490 tris/m: curb 1,008, top tube 1,344 ≈ 84 tris/m, 6 ribs 4,020, 51 balusters 1,224 = 24 each, light strip 208) |
| `lod` | plaza and arch 400, leaf canopy 300, dais 250, railing 200, planter and light post 150, bench 120 (ytyp `lodDist` = `hdTextureDist`) |

Budgets are ceilings; tris counts come from the chord rules and sections, not from budget. No demo shell needed reduction (`collapse_ratio` 1, `over_budget` false). If `over_budget` is true, lower quality or split the shell; do not rely on COLLAPSE (`references/map-pieces.md` section 6)

## 8. Calling from Python

This example has been run (Blender 4.2.3): planter 3,857 tris (average G 12.8), light post 1,048 tris placed at 2 points (G 29.6), `MAP_EXPORT_PASS ydr_ok=2 fail=0 textures=19`, `MAP_INSPECT_PASS fail=0 warn=0`

```python
import importlib
import json
import os
import sys


class CafeCorner:
    def __init__(self, skill, out_dir):
        self.skill = skill
        self.out_dir = out_dir

    def module(self, name):
        folder = os.path.join(self.skill, "sculpt-forge", "scripts", "blender", "recipes")
        if folder not in sys.path:
            sys.path.insert(0, folder)
        return importlib.import_module(name)

    def build(self):
        mk = self.module("mapkit")
        kit = mk.MapKitRecipes("1nfx_cafe", os.path.join(self.out_dir, "textures"), "house")
        kit.begin("planter", "STONE", 8000, 150.0, [((0.0, 0.0, 0.0), 0.0)])
        kit.kidney_planter(4.6, 2.3, 0.38, lights=2, light_radius=3.2)
        kit.begin("post", "METAL_SOLID_MEDIUM", 2400, 150.0, [((-6.0, 3.0, 0.0), 0.0), ((6.0, 3.0, 0.0), 0.0)])
        kit.light_post(1.9)
        report = kit.finish(os.path.join(self.out_dir, "props"))
        spec = kit.map_spec("1nfx_cafe_map", (0.0, 0.0, 520.0), [0.0, -4.0, 520.5, 0.0])
        with open(os.path.join(self.out_dir, "map-spec.json"), "w", encoding="utf-8") as handle:
            json.dump(spec, handle, indent=1)
        return report


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    report = CafeCorner(argv[0], argv[1]).build()
    print("CAFE_CORNER " + json.dumps({sid: [v["tris"], v["vcol"]["G_mean_outdoor"]] for sid, v in report["shells"].items()}), flush=True)


if __name__ == "__main__":
    main()
```

```powershell
$mf  = "$skill\map-forge\scripts\blender"
$out = '<project>\work\cafe_map'
& $blender -b --factory-startup -t 6 -P '<project>\work\cafe_map\cafe_corner.py' -- $skill $out
& $blender -b -t 6 -P "$mf\export_map.py" -- --spec "$out\map-spec.json" --props "$out\props" --textures "$out\textures" --out "$out\pkg"
& $blender -b -t 6 -P "$mf\inspect_map.py" -- --dir "$out\pkg\stream" --spec "$out\map-spec.json" --json "$out\inspect_report.json"
& $blender -b --factory-startup -t 6 -P "$skill\sculpt-forge\scripts\blender\validate_sculpt.py" -- --blend "$out\props" --target map
```

- Map pieces end with `kit.finish(props_dir)`, not `build()`, followed by `map_spec()` and the two export commands
- Repeat a shell with `placements` without rebuilding; every point is an entity of the same drawable
- Never pass `--factory-startup` to export (Sollumz + PyMateria must load). Build must be 4.2.3 (5.x can build, but the files do not open in 4.2.3)
- Never move or rename the output folder after build: shells store absolute texture paths. Tested: it gives `Missing pre-encoded DDS for DiffuseSampler` and `MAP_EXPORT_FAIL ok=0 fail=2`. Rebuild at the new location instead
- Through MCP: `MapKitRecipes(engine_dir=...)` finds `sculpt_sweep.py` from the argument, env `SCULPT_FORGE_DIR`, `__file__`, the working folder and the open `.blend`'s folder. Pass `engine_dir` directly when running from exec

## 9. demo CLI

```powershell
$blender = '<blender-4.2.3>\blender.exe'
$skill   = '<skill>'
$sf      = "$skill\sculpt-forge\scripts\blender"
$work    = '<project>\work\mapkit'

& $blender -b --factory-startup -t 6 -P "$sf\recipes\mapkit.py" -- --demo --out $work --export --validate
& $blender -b --factory-startup -t 6 -P "$sf\recipes\mapkit.py" -- --demo --out "$work\pastel" --palette pastel --quick
```

Always cap threads: `MapKitRecipes.run_tool` passes `-t <bpy.context.scene.render.threads>` to the child Blender (`export_map`, `inspect_map`, `validate_sculpt`, `render_sculpt`), so children use the same thread count as a parent run with `-t 6`, and run one at a time via `subprocess.run`. Kit preview images (`MapKitPreview`) render at 900 × 560 in both normal and `--quick` mode (normal mode used to be 1280 × 800). AO bake uses Cycles on CPU

| Option | Default | Meaning |
| --- | --- | --- |
| `--demo` | required (without it prints `MAPKIT_USAGE` and exits, so exec via MCP is safe) | builds the demo set; deletes every object in the file first, CLI only |
| `--out <dir>` | `<temp>\sculpt_mapkit_demo` | output folder |
| `--prefix` | `1nfx_mk` | shell and texture prefix |
| `--palette` | `house` | `house` or `pastel` |
| `--engine-dir <dir>` | auto-detect | folder containing `sculpt_sweep.py` |
| `--map-forge <dir>` | `<skill>\map-forge\scripts\blender` | location of `export_map.py`/`inspect_map.py` |
| `--blender <exe>` | the running Blender | the one used for export and QA |
| `--samples` | 48 | AO samples |
| `--export` | | runs `export_map.py` + `inspect_map.py` |
| `--validate` | | runs `validate_sculpt.py --target map`, writes `sculpt_qa.json` |
| `--qa-renders` | | runs `render_sculpt.py` into `qa_renders/` (includes `--validate`) |
| `--no-render` | | skip kit preview images |
| `--quick` | | preview samples 16, and no vcol/tex/high/normal close-up images (size 900 × 560 in both modes) |

Outputs: `props/<shell>.blend` + `props/<shell>_high.blend`, `textures/` (PNG before export, DDS after export), `renders/` (`overview_clay`, `overview_tex`, `overview_vcol`, `night_overview`, `night_eye` and close-ups with suffix `_lo`, `_tex`, `_hi`, `_nlo`, `_nhi`, `_nerr`), `map-spec.json`, `mapkit_report.json` (`shells`, `screen_normal_lo_vs_dense`, `export`, `validate`), `mapkit_demo_all.blend`, `work/ornament/`, `pkg/stream/` + `pkg/fxmanifest.lua`, `inspect_report.json`, `sculpt_qa.json`. Printed lines: `MAPKIT_REPORT {...}` (per shell: tris, budget, dihedral p90, max normal err, average outdoor G), `MAPKIT_EXPORT <บรรทัด tag>`, `MAPKIT_VALIDATE <บรรทัด>`

## 10. Measured demo

Blender 4.2.3, 2026-11-24, palette `house`, 30 × 22 m plaza with R 5 m corners, anchor in the sky (0, 0, 520). build 5.8 s, finish (AO + save) 6.7 s, about 30 s total with export, validate and 900 × 560 preview images (`-t 6`, one family run)

| shell | Made of | tris / budget (dense) | Placed | Outdoor G | dihedral p90 | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| `1nfx_mk_plaza` | `plaza_slab` + `inlaid_band` (S-curve 17.4 m) | 6,180 / 16,000 (61,436) | 1 | 2.8 | 15.0° | floor matches collision boxes 100% (957 points) |
| `1nfx_mk_dais` | `dais_steps` + `ornament_lantern` | 9,710 / 16,000 (238,316) | 1 | 0 | 22.5° | 35 riser lights, SDF lantern 2,156 tris, floor 100% |
| `1nfx_mk_planter` | `kidney_planter` | 3,857 / 8,000 (99,300) | 1 | 12.8 | 22.5° | 2 lights |
| `1nfx_mk_bench` | `curved_bench` | 1,992 / 4,000 (123,080) | 1 | 67.3 | 30.2° | G over 45 (section 4) |
| `1nfx_mk_puffy` | `puffy_bench` | 708 / 3,000 (8,190) | 1 | 0 | 18.9° | |
| `1nfx_mk_post` | `light_post` | 1,048 / 2,400 (69,964) | 4 | 29.6 | 22.5° | 1 light |
| `1nfx_mk_rail` | `ribcage_rail` 15.9 m | 7,804 / 12,000 (337,260) | 1 | 0 | 30.0° | 6 ribs, 51 balusters |
| `1nfx_mk_archwall` | `arch_wave_wall` path 21.8 m | 7,028 / 12,000 (135,908) | 1 | 3.7 | 18.0° | 1 light |
| `1nfx_mk_canopy` | `leaf_canopy` 8 m | 7,654 / 12,000 (227,556) | 1 | 2.2 | 22.5° | 1 light |

| Gate | Result |
| --- | --- |
| export | `MAP_EXPORT_PASS ydr_ok=9 fail=0 textures=19`, `.ybn` 7,448 prims (20 collision boxes placed), shared `.ytd` 19 textures VRAM 0.67 MB, `.ytyp` 9 archetype, `.ymap` 15 entity (kit 12 + vanilla 3) `content_flags` 65, disk 1.19 MB, 45,981 tris total, 5 lights |
| inspect | `MAP_INSPECT_PASS fail=0 warn=1` (G of the slat bench) |
| on-screen normal (low vs dense, same view) | rail mean 0.36° p99 4.1°, stairs 0.43° / 5.9°, arch 0.09° / 1.5°, puffy bench 0.31° / 3.0°, leaf canopy 0.34° / 5.1°, light post 0.13° / 2.2°, lantern 0.60° / 11.3°, planter 1.46° / 50.8° and slat bench 1.53° / 47.0° (the red in `_nerr.png` is on the planter soil sheet and the tube leg bends) |
| `validate_sculpt --target map` | current engine (sweep guard normals): `SCULPT_QA fail=0 warn=18`. The earlier run `SCULPT_QA fail=5 warn=19` is background information, not a gate: `normal_error` FAIL on slat bench, leaf canopy, planter, puffy bench, rail (max ~90° from comparing across 90° sharp edges against a combined dense), `interpenetration` WARN on every shell (deliberately separate parts), `walk_surface` WARN on leaf canopy (no surface at z = 0) |

## 11. Common errors

| What you see | Key or line shown | Cause | Fix |
| --- | --- | --- | --- |
| `overview_vcol.png` and night image: whole bench glows though it has no light | `inspect_map` WARN `high outdoor DIFFUSE.G (65.3 > 45.0)` | single-placement shell lies almost entirely inside another shell's lamp radius | move it outside the lamp radius, or lower the neighbor lamp's `light_radius`/`g`, then `finish` again |
| export fails on every drawable | `Missing pre-encoded DDS for DiffuseSampler: <พาธเก่า>`, `MAP_EXPORT_FAIL` | output folder moved or renamed after build | rebuild in the destination folder |
| plaza or stair edge looks faceted in close-up clay | `sagitta` (map) | passed a coarse `turn=` or resampled the path yourself before the kit | use `turn_deg` 4° and the default chord rules; pass a fine path (step 0.02 m) and let the kit resample |
| bench tube legs show red dots at the bends in `_nerr.png` | `normal_error` FAIL, screen p99 47° | r 2.8 cm 12-sided tube bent at 7 cm radius | acceptable at distance; if seen up close, build them yourself with `tube(segments=4)` (16 sides) and measure again |
| planter soil red in `_nerr.png` | screen p99 50.8° | coarse CDT soil (point every 0.45 m) | cover with vanilla shrubs (demo does it via `map_spec(vanilla=...)`) |
| surfaces too lit at night or floor glows | `inspect_map` G WARN, image `night_eye.png` | set `g` > 0.45 or lamp radius too big, emissive role on the floor | G 0.25-0.45, radius equal to the real light range, floors use non-glowing roles |
| `over_budget` is true | report of `finish` | shell too big or too many parts for the budget | lower `rim_segments`, the number of balusters/ribs, or split the shell |
| hard seam between arch and wall | | arch and wall built as two sweeps | use `arch_wave_wall` (single sweep + `profile_b`/`mix`) or do the same yourself |
| `validate_sculpt` FAIL `normal_error` max 90° | target map | compares corner normals across 90° sharp edges against a combined dense | judge with images `_nerr.png` and `MAP_INSPECT_PASS` per `references/map-pieces.md` section 9 |

## 12. QA gate

1. Read the `finish` report for every shell: `reduce.over_budget` false, `floor.within_2cm` 1.0 for walkable shells, collision `non_manifold_edges` 0 and positive volume, `vcol.G_mean_outdoor` ≤ 45, `dihedral.frac_over_30` low (rail 15.7% and slat bench 11.9% come from 12-sided tubes)
2. `export_map.py` must give `MAP_EXPORT_PASS ydr_ok=N fail=0`
3. `inspect_map.py` must give `MAP_INSPECT_PASS fail=0`, and read every WARN. G WARNs must be fixed before delivery
4. (Recommended) open `overview_clay`, `overview_vcol`, `night_overview`, `night_eye` and the `_nerr.png` of every close-up, and run `validate_sculpt.py --target map` as background information
5. Report that it is not yet tested in game. In-game checklist: walk the plaza, dais and every stair step (stepped collision), bump the rails and benches, check at 23:00 that floors do not glow and that light strips and real lights turn on only at night
6. Kit textures are procedural patterns; replace them with real ones per map-forge (e.g. CC0) before use, and place vanilla props per the map-forge layout
