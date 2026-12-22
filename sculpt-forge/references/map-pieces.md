# Map Pieces: curved map pieces with SweepBuilder

`scripts/blender/sculpt_sweep.py` models curved architectural pieces 3-40 m that SDF cannot handle (a dense grid works to about 3 m at voxel 1 cm): rounded-edge plazas, curved and straight stairs with rounded nosing, handrails, arches, planters, ring curbs and inlaid floor light strips. Every piece is built at two levels, dense (very fine) and game (to budget), then normals transfer from dense to game with a hard-edge guard. The result is a `.ydr` shell under map-forge's hero shell contract. This file uses only bpy, bmesh, mathutils, numpy and stdlib; it imports nothing from `sculpt_forge.py` or map-forge.

## 1. Steps

1. Plan the map per `map-forge/SKILL.md`: map type, anchor, budget, positions of genuine GTA props. Use genuine props for trees, benches and street lamps; do not model them
2. Write a Python builder (class + `main()`) using `SweepBuilder`, one `begin_shell` per `.ydr`; every shell shares an origin with the walk surface at z = 0
3. `finish(props_dir, lamps)` gives `<props>/<shell>.blend` and a report; read `tris`, `reduce.over_budget`, `dihedral`, `floor`, `colliders`, `vcol` of every shell
4. `map_spec()`, then fix anchor, positions and vanilla props per map-forge
5. `export_map.py` (without `--factory-startup`) must give `MAP_EXPORT_PASS ... fail=0`, then `inspect_map.py` must give `MAP_INSPECT_PASS fail=0`. This is the gate for map pieces
6. (Recommended) `validate_sculpt.py --blend <props>` and `render_sculpt.py`, view clay/zebra/colour images; target map results are background information, not a gate (section 9)
7. Report that it is not tested in game. In-game checklist: walk the plaza and every stair step (collision is stepped, not a ramp), check at 23:00 that floors do not glow and that light strips and inlaid lights turn on only at night

## 2. demo

```powershell
& $blender -b --factory-startup -P "$sf\sculpt_sweep.py" -- --demo --out '<project>\work\sweep' --export
```

Options: `--demo` (required, otherwise only prints `SWEEP_USAGE`, so exec via MCP is safe), `--out <dir>`, `--export` (runs `export_map.py` and `inspect_map.py` without `--factory-startup`), `--no-render`, `--quick`, `--map-forge <dir>` (default looks at `../../../map-forge/scripts/blender`), `--blender <exe>`, `--prefix <p>` (default `1nfx_sweep`), `--samples <n>` (AO, default 48). `--demo` deletes every object in the current file first; CLI only

Outputs: `props/<shell>.blend`, `textures/` (PNG + DDS), `renders/` (clay, tex, vcol, normal and normal-difference heat images), `map-spec.json`, `sweep_report.json`, `sweep_demo_all.blend` (incl. dense), `pkg/stream/` and `inspect_report.json`

Measured (Blender 4.2.3, 2026-11-24): 10.6 s total (geometry, normals, AO and save 1.6 s)

| shell | tris (dense) | Main results |
| --- | --- | --- |
| `1nfx_sweep_plaza` 12 m plaza with varying edge + planter + gold line | 4,504 (60,188) | dihedral p90 15.0°, floor matches 100% (465 points) |
| `1nfx_sweep_stairs` quarter-circle curved stairs, 8 steps + light strips | 4,732 (50,228) | dihedral p90 22.5°, 34 points of steps hidden under the plaza skipped |
| `1nfx_sweep_rail` 120° curved railing | 7,898 (277,712) | no light strip, G = 0 |
| `1nfx_sweep_arch` 4 m arch + base + lamp | 5,568 (98,556) | average G 19 near the lamp, 1 `Drawable.lights` light |

export: `MAP_EXPORT_PASS ydr_ok=4 fail=0 textures=10`, `.ybn` 4,508 prims, shared `.ytd` 10 texture (VRAM 0.21 MB), `.ymap` `content_flags` 65. inspect: `MAP_INSPECT_PASS fail=0 warn=0`. Vertex-level normals differ from dense by no more than 0.21-0.56°. On-screen normal images (low vs dense, same camera): stairs mean 0.24° p99 2.40°, rail 0.24° / 3.68°, plaza edge 0.11° / 0.99°, arch 0.35° / 2.89°; pixels differing over 5° 0.03-0.6%

## 3. Example builder

Has been run: build 0.8 s, plaza 4,714 tris + stairs 340 tris, `MAP_EXPORT_PASS ydr_ok=2 fail=0`, `MAP_INSPECT_PASS fail=0 warn=0`

```python
import importlib
import json
import os
import sys


class CafePlaza:
    def __init__(self, skill, out_dir):
        self.skill = skill
        self.out_dir = out_dir

    def library(self):
        folder = os.path.join(self.skill, "sculpt-forge", "scripts", "blender")
        if folder not in sys.path:
            sys.path.insert(0, folder)
        return importlib.import_module("sculpt_sweep")

    def build(self):
        ss = self.library()
        path = ss.SweepPath
        profile = ss.SweepProfile
        b = ss.SweepBuilder("1nfx_cafe")
        b.standard_roles(os.path.join(self.out_dir, "textures"))
        outline = path.blob_radial((0.0, 0.0, 0.0), [6.0, 6.5, 6.2, 6.6, 6.0, 6.3], start_deg=0.0)
        b.begin_shell("1nfx_cafe_plaza", collision_material="CONCRETE", budget=30000, lod_dist=300.0)
        b.rounded_slab(outline, thickness=0.6, edge_radius=0.18, top_z=0.0, top_role="paving", rim_role="stone", name="plaza")
        b.trim_line(path.offset(outline, -0.45, True, 0.0), width=0.05, closed=True, role="gold", name="plaza_trim")
        b.ring((0.0, 0.0, 0.0), 1.2, profile.bullnose_curb(0.25, 0.3, 0.08, role="stone"), role="stone", name="curb", collide=True)
        b.planter((3.2, 2.0, 0.0), radius=0.7, height=0.5, name="planter")
        b.begin_shell("1nfx_cafe_steps", collision_material="CONCRETE", budget=20000, lod_dist=300.0)
        b.straight_stairs((0.0, -5.6, 0.0), -90.0, 2.4, steps=4, rise=0.15, run=0.4, nosing_radius=0.05)
        report = b.finish(os.path.join(self.out_dir, "props"), lamps=[{"pos": [3.2, 2.0, 1.2], "radius": 3.0, "g": 0.35}])
        spec = b.map_spec("1nfx_cafe_map")
        with open(os.path.join(self.out_dir, "map-spec.json"), "w", encoding="utf-8") as handle:
            json.dump(spec, handle, indent=1)
        return report


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    report = CafePlaza(argv[0], argv[1]).build()
    print("CAFE_PLAZA " + json.dumps({k: v["tris"] for k, v in report["shells"].items()}), flush=True)


if __name__ == "__main__":
    main()
```

```powershell
$mf = "$skill\map-forge\scripts\blender"
$out = '<project>\work\cafe_map'
& $blender -b --factory-startup -P '<project>\work\cafe_map\cafe_plaza.py' -- $skill $out
& $blender -b -P "$mf\export_map.py" -- --spec "$out\map-spec.json" --props "$out\props" --textures "$out\textures" --out "$out\pkg"
& $blender -b -P "$mf\inspect_map.py" -- --dir "$out\pkg\stream" --spec "$out\map-spec.json" --json "$out\inspect_report.json"
```

Through MCP: exec `sculpt_sweep.py` into a namespace where `__name__ == "__main__"` (prints usage only), then use `ns["SweepBuilder"]`, `ns["SweepPath"]`, `ns["SweepProfile"]`. Results in 5.3 match 4.2.3 in every number, but the shell must be saved by 4.2.3 before export

## 4. Roles, shells and builders

`SweepBuilder(prefix="sweep", tex_dir=None)` holds roles, shells and three quality levels (`SweepBuilder.Path` = `SweepPath`, `SweepBuilder.Profile` = `SweepProfile`)

`standard_roles(tex_dir, tile_size=256)` creates temporary textures and roles:

| role | shader | texture | tile | Walkable |
| --- | --- | --- | --- | --- |
| `paving` | `normal_spec.sps` (bumpiness 0.9, spec 0.3 / 48 / 0.9) | Diffuse + Bump + Spec 256 px, brick pattern 1.2 × 0.6 m | 2.4 m | yes |
| `stone` | `default.sps` | 256 px | 2.0 m | yes |
| `step` | `default.sps` | 256 px | 2.0 m | yes |
| `arch`, `metal`, `soil` | `default.sps` | swatch 16 px | | |
| `gold` | `emissive.sps` (mult 1.6) | swatch `#F2B860` | | |
| `glow` | `emissive.sps` (mult 2.0) | swatch `#FFF1D6` | | |

`add_role(name, shader="default.sps", color="#cccccc", tile=2.0, emissive=False, textures=None, params=None, swatch=None, walkable=False)`: `textures` maps `DiffuseSampler`/`BumpSampler`/`SpecSampler` to PNGs; `params` (`bumpiness`, `spec_int`, `spec_falloff`, `spec_fresnel`, `emissive_mult`, `wetness`) become the `map_forge_*` of the material named `<prefix>_<role>`. Diffuse files starting with `swatch_` or `trim_` count as swatches (UV collapsed to a point). Walkable roles are used for floor and collision checks

`begin_shell(shell_id, collision_material="CONCRETE", budget=40000, lod_dist=300.0, lights=None)` starts a new `.ydr` (lowercase id, budget capped at 40,000). `lights` is a list of `Drawable.lights` stored in `map_forge` meta. Every later command adds pieces and collision boxes to this shell

| builder | Signature (short) | What it does |
| --- | --- | --- |
| `sweep` | `sweep(path, profile, closed=False, caps="flat"\|"round"\|"none", frame=(0,0,1)\|"rmf", role=None, name="sweep", collide=False, vary=None, part=None, cap_role=None, collider_profile=None, normal_mode="transfer")` | sweeps a 2D profile along a path, domed caps allowed; `vary=(corner, fn(point, s), rmax)` varies one corner radius with distance |
| `lathe` | `lathe(profile, center=(0,0,0), start_deg=0, end_deg=360, role=None, name="lathe", caps=True, collide=False, part=None, collider_profile=None, normal_mode="transfer")` | revolves a profile (x = radius, y = z); the pole at r = 0 is a correctly oriented fan |
| `rounded_slab` | `rounded_slab(outline, thickness, edge_radius=0.3, edge_segments=None, bottom_radius=0.0, top_z=0.0, top_role="paving", rim_role="stone", bottom_role=None, top_spacing=1.25, radius_fn=None, name="slab", collide=True)` | rounded-edge plaza or dais; top/bottom Delaunay, game has interior points every 1.25 m for AO; `radius_fn(point, s)` changes the edge radius (e.g. reduced to stair nosing); collision box top is exactly at `top_z` |
| `arc_stairs` | `arc_stairs(center, inner_radius, start_deg, end_deg, steps=8, rise=0.15, run=None, outer_radius=None, nosing_radius=0.04, top_z=0.0, back=0.3, embed=0.02, descend="out"\|"in", top_nosing=False, role="step", nose_role=None, trims=True, trim_width=0.05, trim_setback=0.05, trim_inset=0.12, trim_role="gold", name="stairs", collide=True)` | curved stairs with rounded nosing (game 4 segment per 90°), sharp 90° back corner, one light strip per step, stepped collision, `run` default (outer - inner) / (steps - 1) |
| `straight_stairs` | `straight_stairs(origin, yaw_deg, width, steps=6, rise=0.15, run=0.4, nosing_radius=0.04, top_z=None, back=0.3, embed=0.02, top_nosing=False, role="step", nose_role=None, trims=True, ...)` | straight stairs, same profile; `yaw_deg` = direction walking down; first step one rise below `top_z` and extends `back` under the plaza |
| `rail` | `rail(path, height=1.0, post_spacing=1.5, post_radius=0.028, top_profile=None, mid_rails=(0.36, 0.68), mid_radius=0.014, foot_radius=None, foot_height=0.014, embed=0.02, overhang=0.06, role="metal", foot_role=None, name="rail", collide=True, collider_width=0.12)` | D-shaped handrail with domed ends, evenly spaced round posts with rounded pads, mid rails, thin-wall collision along the path |
| `arch` | `arch(center, span=4.0, height=4.4, thickness=0.45, depth=0.6, corner_radius=0.12, yaw_deg=0.0, foot_z=0.0, embed=0.05, profile=None, role="arch", trim=True, trim_width=0.06, trim_role="glow", trim_from=0.35, plinth=(0.8, 0.9, 0.24, 0.06), plinth_role="stone", name="arch", collide=True)` | semicircular-head arch (under span/2 it is a segmental curve), rounded rect section, light strip under the curve, rounded bases both sides |
| `planter` | `planter(center, radius=0.85, height=0.55, wall=0.09, soil_drop=0.08, role="stone", soil_role="soil", embed=0.02, name="planter", collide=True)` | lathe planter with bullnose rim, soil sheet, cylinder collision |
| `ring` | `ring(center, radius, profile, role="stone", name="ring", collide=False)` | revolves a profile at a radius, e.g. ring curb |
| `trim_line` | `trim_line(path, width=0.05, closed=False, frame=(0,0,1), face="up"\|"in"\|"out", height=0.003, embed=0.004, role="gold", name="trim", part=None, caps="flat")` | thin strip raised 3 mm sunk 4 mm for light or gold lines; game piece only (automatic normals), not reduced |

## 5. path and profile

`SweepPath` (all static; points are (x, y, z), 2D points get z = 0):

| tool | Use |
| --- | --- |
| `catmull_rom(points, closed=False, alpha=0.5, step=0.01, z=None)`, `bezier(anchors, handles_out, handles_in, closed=False, step=0.01)` | smooth curve through points |
| `line(p0, p1, step=0.05)`, `arc(center, radius, start_deg, end_deg, z=None, step_deg=0.25)`, `rounded_rect(center, width, depth, radius, z=None)` | basic lines |
| `blob(points, z=None, step=0.01)`, `blob_radial(center, radii, start_deg=0.0, z=None)`, `radial(center, radius_fn, z=None, step=0.02)` | closed organic outline (counterclockwise) |
| `offset(points, distance, closed=True, z=None)` | parallel line (positive = outward when counterclockwise) for curbs and light strips |
| `sector(points, center, start_deg, end_deg)`, `trim(points, s0, s1)`, `extend(points, d0, d1)`, `point_at(points, s)` | cut a range, extend ends, find a point at a distance |
| `resample(points, closed, max_turn_deg, max_len, max_sagitta)` | resample points by angle, length and sagitta |
| `frames(points, closed, up)` | sweep frame: `up=(0,0,1)` upright, or `"rmf"` rotation-minimizing |
| `arch_curve(center, axis, half_span, height, z_start)`, `transform2d(points, angle_deg, offset)`, `arc_segments(radius, angle, sagitta)`, `smoothstep(e0, e1, x)` | helpers |

`SweepProfile` is a cross-section in the frame's (x, y) plane: x points `t × up` (outward of the line when walking counterclockwise), y up. Corner radius 0 = sharp corner (split normal); corners with radius = smooth

| profile | Use |
| --- | --- |
| `round(radius)`, `half_round(radius, base=0.0)` | tubes, rails, half-round edges |
| `rounded_rect(width, height, radius)` | arch or beam section |
| `bullnose_curb(width, height, front_radius, back_radius=0.01, anchor=0.5)` | curb |
| `handrail(width, height, bottom_radius=None)` | D-shaped handrail |
| `band(width, height=0.003, embed=0.004, face="up")` | light strip band |
| `slab_edge(thickness, top_radius, bottom_radius=0.0, ...)` | plaza edge (x = 0 is the outer edge) |
| `stairs(steps, rise, run, nosing_radius, top_z=0.0, back=0.3, embed=0.02, top_nosing=False, ...)` | stair cross-section |
| `custom(points, radii=0.0, closed=True, role=None, segments=None)` | custom, per-corner radius allowed |
| `with_radius(i, r)`, `mirrored_x()`, `shifted(dx, dy)` | modify a profile |

Three quality levels:

| Level | Path | Profile arc |
| --- | --- | --- |
| game | turn no more than 4° per segment, segment no longer than 0.6 m, chord sagitta no more than 4 mm (tightened to max(1.5 mm, 5% of smallest profile radius)) | sagitta 2.5 mm, 4-8 segment per 90° (at least 16 per circle) |
| dense | 0.75°, 8 cm, arc steps of 4.5° | very fine (lathe sagitta 0.2 mm) |
| collider | 10°, 1.5 m | 1-2 segment per 90° |

## 6. `finish()` and normals

`finish(props_dir, lamps=None, ao=True, ao_distance=1.6, ao_samples=48, save=True)` works shell by shell: build game and dense meshes, triangulate, reduce to budget, transfer normals + hard-edge guard, join with numpy + `normals_split_custom_set`, outward-facing manifold collision boxes, then bake AO with Cycles CPU (every shell occludes the others), write `Color 1`, meta and save a file per shell; returns a report

hard-edge guard (`transfer_normals(lo, hi, guard_deg=20.0, nudge=0.0015)`): `POLYINTERP_NEAREST` Data Transfer gives loops on 90° sharp edges normals from the wrong side face (110-1,213 loops per piece, off by up to 90°), so the guard resamples normals from dense at a point 1.5 mm into the loop's own face for every loop on a sharp-edge vertex and every loop differing over 20°. The sampled value must be within 60° of the face normal; otherwise it resamples at 0.1 mm from the corner, then 35% into the face; failing that, it keeps the old value or uses the face normal (fixes bench normal_error p99 16.2° → 8.4°). Never remove the guard

Over budget reduction: planar dissolve 0.5° on the specified flat faces first (plaza underside, stair body), then COLLAPSE with ratio ≥ 0.25 only on reducible pieces over 400 tris (light strips are not reduced), and mark edges > 60° sharp. Tested at budget 2,600: 5,348 → 2,562 tris. If `over_budget` is true, lower quality or split the shell; do not rely on collapse because it destroys the parametric topology

## 7. RAGE vertex colour and UV

- `Color 1` BYTE_COLOR / CORNER: R = B = 0.58 + 0.42·AO (AO from Cycles, distance 1.6 m, 48 spp), G = 0 outdoors, or g × (1 - smoothstep(0, radius, d)) near a lamp from `lamps=[{"pos": [x, y, z], "radius": r, "g": 0.25-0.45}]`; emissive role loops = 255 on every channel; A = 255. Written through `color_srgb` because Sollumz exports `color_srgb` × 255
- Keep lamp radii small: `inspect_map` warns when average outdoor G > 45 (demo arch 19, example plaza 14.9). Hidden or buried faces can get AO = 0 (R 148) with no visual effect
- Single world-tiling UV layer `UVMap 0`: textured roles use 1 UV = `tile` meters (paving 2.4 m, stone/step 2.0 m), following the sweep line; swatch roles collapse UVs to a point (low VRAM). Never put a smart UV atlas on the same sheet as a large plaza
- Material named `<prefix>_<role>` has `map_forge_shader` and `map_forge_*`; image nodes named `DiffuseSampler`/`BumpSampler`/`SpecSampler`; PNGs with pre-encoded DDS are in `<out>/textures`; `normal_spec.sps` pieces get TANGENT0 from `UVMap 0`

## 8. Shell files and map spec

- `<props>/<id>.blend`: scene `<id>_export`, mesh `<id>` (zero transform, walk surface z = 0), collision boxes `<id>_col_N` in `<id>_collision` (WIRE, `hide_render`, `map_forge_collision` = `mesh`). Saved with `libraries.write` with absolute texture paths: never move the textures folder after build (export already uses `--textures`)
- `root["map_forge"]` = `id`, `style` (`sculpt_sweep_v1`), `collision_material`, `lights`, `tris`, `budget`, `lod_dist`, `dense_tris`, `parts`, `colliders`
- report per shell: `tris`, `dense_tris`, `budget`, `reduce` (`before`, `dissolved_faces`, `collapse_ratio`, `after`, `over_budget`), `parts` (`tris`, `guard_fixed`, `modifier_wrong_side`, `vertex_err`, `interior_err`), `normal_drift_after_join_deg`, `colliders` (`non_manifold_edges`, `degenerate`, `volume_m3`), `vcol` (`R_min`, `R_mean`, `G_mean_outdoor`, `G_max`, `emissive_loops`), `dihedral` (`smooth_p50`, `smooth_p90`, `smooth_max`, `frac_over_30`, `frac_over_45`, `hard_share`, `open_edges`), `floor` (`samples`, `hidden`, `missed`, `max_dz_m`, `within_2cm`), `has_custom_normals`, `all_triangles`, `uv_layers`, `color_attrs`, `bbox`, `blend`
- `map_spec(map_name, center=(0,0,520), warp=None, floor_z=None, vanilla=None, budgets=None)` creates a minimal map-forge spec: `shared_ytd` `<map>_tex`, default budgets (`max_total_tris` 60,000, `max_ytd_vram_mb` 6, `max_disk_mb` 8, `max_outdoor_vcol_g` 45), anchor (ymap, ybn `<map>_col`, warp point 0.5 m above center, `expected_floor_z`), `texture_rules`, `prop_overrides` per shell (lod, collision, lights) and one entity per shell at pos 0. Fix center and add vanilla props per map-forge before real use
- `SweepBuilder.run_tool(blender, script, args, factory=False, timeout=1800)` runs `export_map.py`/`inspect_map.py` in a subprocess and keeps tagged lines
- `SweepPreview(out_dir, resolution, samples)` renders clay/tex/normal/vcol and `compare_normals(png_a, png_b, heat_path)` measures on-screen normal angle between low and dense

## 9. Budgets and gates

| Item | Criterion |
| --- | --- |
| tris per shell | ≤ 40,000 (`inspect_map` warns above 45,000 per drawable); total budget by map type in `map-forge/references/studio-benchmarks.md` |
| export | `MAP_EXPORT_PASS ydr_ok=N fail=0` |
| inspect | `MAP_INSPECT_PASS fail=0` (checks RSC7, FVF incl. TANGENT0, `DIFFUSE` outdoor G, VRAM and ytd mips, floor Z in ybn, ymap `content_flags`) |
| `finish` report | `over_budget` false, `dihedral.frac_over_30` ≈ 0, `floor.within_2cm` 1.0, collision `non_manifold_edges` 0 and positive volume |

`validate_sculpt.py --blend <props>` on shells uses map criteria (`references/qa.md` section 3). The demo gets `SCULPT_QA fail=1 warn=7` although export and inspect pass. Expected: rail FAIL `uv_layers` because every role is a swatch (constant UVs, which default.sps accepts); WARN `interpenetration` on every shell because parts are intentionally separate; stairs WARN `walk_surface` because they go below z = 0; plaza WARN `flat_panels` because meta lacks `normals` (the tool guesses it is weighted); rail WARN `soft_splits` 144 edges. The section 3 plaza example gets the same fail=0 warn=4. Judge with clay/zebra images and `MAP_INSPECT_PASS`

## 10. Known limits

- Not yet tested in FiveM or CodeWalker. Verified: Blender images, `export_map`, `inspect_map` and a PyMateria round trip (NORMAL in `.ydr` matches Blender within 0.035°)
- `export_map.py` exports only the HIGH LOD, no LOD chain (100/55/27/12%); shell lod in ytyp 300 m (about 200 m)
- Per-piece `interior_err` compares against the nearest dense point, so it overstates on thin tubes (mid rail p95 ~6.5°); use the on-screen normal image comparison (p99 ≤ 3.7°) as the criterion
- COLLAPSE fallback destroys topology; minimum ratio 0.25
- Shells must be saved with 4.2.3 for `export_map` (5.x files do not open in 4.2.3)
- The demo anchor is in the sky (0, 0, 520); stairs descend to z -1.2 with no ground under them, and there are no vanilla props
- Textures are placeholders (brick, stone, step 256 px and 16 px swatches); replace with real ones from map-forge (e.g. Poly Haven CC0) before use
- Stair collision is stepped, not a ramp; walking feel is untested
- `straight_stairs`, `ring`, `bullnose_curb` and `planter` passed export/inspect in the section 3 example but have not been tried in game
