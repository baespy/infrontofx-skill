# Prop pipeline

One command from a turnaround picture, a model file or kit code to a checked `.ydr` + `.ytyp` with textures, LODs and collision. Start scripts as `node scripts/pipeline.mjs prop <script> <arguments>` from the pack root (`doctor` first): it sets Blender, CodeWalker and Python. A path such as `pipeline/scripts/build_prop.py` names that same script. Nothing here installs anything on a server; a prop goes live only after the owner has seen the sheet.

Sollumz may be installed as an extension or as an old-style add-on. PyMateria is optional: without it the binary files are written by CodeWalker from the XML and read back the same way. No graphics card: set `INFRONTOFX_CPU=1` and the check pictures are rendered on the processor. `node scripts/pipeline.mjs test prop` builds three props from nothing to a passed gate.

One question about a rule: `node scripts/lookup.mjs <words> --area prop`.

## 1. Pick the route before modelling (decide it in the plan)

| Situation | Route |
|---|---|
| The game already has a fitting prop | Place or retexture it; no new model, this skill is not needed |
| A design exists as a **turnaround**: front, right side and back on a plain light background, one scale | `turnaround` source: shape = intersection of the silhouettes, the design painted on by projection. Hard-surface, roughly symmetric objects (kiosks, signs, machines, crates) that are flat-sided or seen from a distance; a hero prop uses the sheet for outlines only, section 2a. Get the sheet from an image generator: "orthographic turnaround sheet: front view, right side view, back view, same scale, side by side, plain white background, no perspective, no shadow" |
| A free model fits | Poly Haven (CC0) through the headless Blender MCP, saved as `.blend`, then the `file` source |
| Map structures and decor that repeat or snap together (walls, columns, stairs, railings, floors, stage, gazebo, fountain, signs) | `procedural` source with a kit: a Python builder on `kitlib` (section 2b). Exact sizes, seams, LODs and collision boxes come from code, not from decimation |
| You model it yourself in Blender (bevel, subdivision, curves) | Save the `.blend`, `file` source. Do not hand-place boxes and call it done: an earlier code-placed kiosk was rejected by the reviewer |
| Organic or curved shapes a turnaround cannot hold, hero props, furniture, plants | an image-to-3D generator (for example Tripo, Smart Mesh mode, never HD: server lag); its ~5-11k tris still go through `max_tris` to the budget below, with LODs and a normal map |
| Animated sky effect | XML route (`pipeline/scripts/cw.ps1 frombin`) |

## 2. Build

Write a `spec.json` (keys in `pipeline/scripts/propkit.py` docstring):

```json
{"name": "inf_example", "out": "work/<issue>-<prop>/build",
 "source": {"type": "turnaround", "dir": "work/<issue>-<prop>/ta", "bevel_m": 0.012},
 "height_m": 2.0, "max_tris": 10000, "texture_max": 1024, "collision": "box", "lod_dist": 100, "flags": 32}
```

`{"type": "file", "path": "x.blend|.glb|.fbx|.obj", "yaw_deg": 0}` for a model. The front faces +Y.

```
python -I pipeline/scripts/build_prop.py spec.json --sheet <turnaround.png>    # turnaround route (splits the sheet into source.dir)
python -I pipeline/scripts/build_prop.py spec.json                             # file route
```

Steps and what each one proves: `turnaround` (views, masks, glow areas, atlas) → `relief` (regions of raised parts and
pockets, when `source.relief` is set) → `prep` (import, scale to height_m,
origin at the base centre, decimate to max_tris, textures out) → `textures` (DDS DXT1/DXT5, power of two, mips) →
`export` (lint first, then Sollumz native + CodeWalker XML) → `verify` (fresh Blender reads the files back, renders) →
`mockup` (only with `ingame`) → `gate`. About 8 to 25 s in total, 25 s more with a mock-up. `--from <step>` re-runs from a step. On a failure read `<out>/build.log`.

Before building a turnaround, look at `ta/debug_masks.png` once: red = outline, green = glow areas. Tune
`turnaround_args` (`--glow h0,h1,smin,vmin`, `--bg-tol`) when the glow catches the body or misses the lights.

### Real 3D detail, LODs, collision, normal maps

A turnaround alone is the intersection of silhouettes: everything inside the outline is flat paint, which reads
as a picture stuck on. Add these to every hero prop:

- **Relief layers** (`source.relief`, keys in `pipeline/scripts/relief.py`): `depth_m > 0` raises a part (screen bezel, side
  shells, emblem), `< 0` cuts a pocket. Regions: `pick` (colour flood fill from a seed pixel of that view; the
  background is never filled), `rect`, `poly`, or `logo` (outline = the logo file's own alpha, painted into the atlas,
  `hue` recolours it). Use the real brand mark file, never
  an AI-drawn one. Check `ta/debug_relief_<view>.png` once (green = raised, blue = pocket). Keep raised parts that the
  side silhouette already contains shallow (2-3 cm): side IoU drops as they grow (kiosk 0.99 → 0.93 at 2.5 cm).
- **Triangle budgets** (High LOD, from 90 game props): bench 2000, bin 1200, barrier/cone
  400, road sign 100, vending 800, ATM 400, kiosk/box 800, bus stop/phone box 1800, street light 2000. Set
  `"category"` and the gate warns over budget. A one-off hero prop may pass it, but then needs LODs. Bevels cost most:
  `max_tris` 2500 on the kiosk looked the same as 4372 (same IoU and colour numbers).
- **LODs**: `"lods": [0.4, 0.15]` (Medium, Low as fractions of High) and `"lod_dists": [30, 60, 120]`. Game props
  have a Medium LOD at 20-45 % of High from 20-60 m on 60 of 90 props; the gate warns when a prop over 400 tris has none.
- **Collision**: `"collision": "boxes"` stacks boxes by height slabs that follow the outline (`collision_slabs`,
  default 10; equal slabs merge, a plain box gives 1).
- **Normal and spec maps**: `"pbr": {"normal": "auto"}` (turnaround: from the texture's light and shade) or
  `{"normal": "file"}` (the model's own map, Poly Haven). The game reads **DirectX** normal maps (green = down),
  stored as plain DXT1 (measured on 7 game textures: curl-free share dx 0.77-0.95 against gl 0.34-0.80). Blender and
  glTF maps are OpenGL, so `source_convention` defaults to `"gl"` and textures.py flips green; Poly Haven `nor_dx`
  files need `"dx"`. The gate re-runs the curl test on the exported map and fails a map that is OpenGL.
- **Mock-up in a real game shot** (until a prop can be captured in game): `"ingame": {"shot", "at", "horizon",
  "cam_h", "yaw", "sun"}` (keys in `pipeline/scripts/preview_ingame.py`). Use a daytime shot of your own server
  (one street shot had the horizon at 468 and the camera 1.72 m from 1 m bollards). Put the base where nothing in the shot stands in front of it: the composite has no occlusion.

## 2a. Hero prop from a design: real parts, not projected paint

A prop players walk up to is built as parts in a `procedural` builder (`kitlib` + `kitparts`), with the design sheet used
for outlines and proportions. The `turnaround` route paints the sheet onto intersected silhouettes: it smears wherever
the body steps in depth. One prop failed three automated image-grade gates on it after every texture fix; the parts build passed its first.
Keep `turnaround` for flat-sided objects seen from a distance, or as a fast draft.

- Reference builders: `work/job-kiosk/` (kiosk: shells, light strips, drawn screens) and
  `work/job-xmasbox/` (crate, ribbon wraps and bow, plates cut from the picture).
- `pipeline/scripts/kitparts.py`: `rrect`, `mirror_x`, `band` (light strip along a polyline), `prism`, `loft`, `ring_prism` (frame
  with a hole), `shell` (one outline from the front, another from the side), `ribbon` (cloth along any path, own UVs),
  `plaque` (picture with alpha as a raised plate), `dome` (the same, puffed: use it for emblems), `chaikin`.
- Read outlines off the sheet in pixels and convert once (`f(px, py)` in kiosk.py). Set `concept_dir` to the split views,
  so the gate measures silhouette IoU: here it is a real number, not near 1 by construction.
- Draw screens, icons and stripes at 4x and shift them with `centred(im, z, tile)`: kitlib UVs are world metres / tile.
- Cutting a plate out of a generated sheet: upscale it first (`upscale.py`, Real-ESRGAN x4), erode the drawn black
  outline off the mask, and fill the rim from pixels well inside, or the bevel shows white or black bleed.
- `shell`: break both outlines at the same heights, else a hair-thin edge clamps the bevel to nothing.
- `clamp=False` and big bevels cost triangles; look at `LINT FAIL triangle budget` first when a build prints no GATE line
  (a failed lint leaves the old renders in place, so an unchanged picture is the sign).
- Generated images: ask for the sheet and the icon picture in one chat so both show the same object.

Sharpness options added for every route: `bc1.py` encodes DXT1 (mean error 0.97 against Pillow's 1.44 on the kiosk atlas,
no 4x4 staircase on colour edges); turnaround `--upscale auto|0|4` and a 2048 atlas; relief outlines traced at 8x;
`--close right:25` closes side-view notches; layer `"flat": true|"median"|"fit"`; spec `normal_max`, `render_scale`,
`sheet_h`; `verify/closeup.png` is what a player 1.2 m away sees. Send that one to the image-grade gate.

## 2b. Procedural kits for maps

For pieces that make up a map.
Reference kit: `work/job-kit/` (`white_plaza.py` builder, `kit.json`, 13 pieces, plaza layout in `plaza/`).

- Builder: `build(piece, args, kit)` in a `.py` file; `kitlib` API is in `pipeline/scripts/kitlib.py` docstring: `box` (bevel),
  `prism`, `lathe`, `sweep` (closed rings), `instance`, `array`, `radial`, `cut` (boolean EXACT, keeps materials),
  `logo` (extrudes a PNG's alpha: every shape with its holes, so a wordmark keeps all letters), `collide(lo, hi, rx_deg)`
  (collision boxes, tilted ramps for stairs), `lod(fn)` (builder-made LODs), `recentre`. Materials: `K.material(key,
  diffuse, normal, rough, tile_m, tint, contrast)`; UVs are world-metre box projection, so one `tile_m` for every
  material keeps one texel density (2 m at 1024 px = 512 px/m).
- Kit file: `python -I pipeline/scripts/build_kit.py kit.json [--only a,b] [--jobs 4]` builds every piece through the normal
  prop gate, then `kit_gate.py`: grid bounds, seam profiles match (IoU on a 5 cm grid), seam solid inside collision,
  texel density within 25 %, triangle budgets per category (406 game models: gazebo 2000, stage 6000, fountain 4000,
  sign 2500, wall 3500, railing 1000, stairs 3000, column 3500, arch 2500). About 150-220 s for 13 pieces.
- Textures: `python -I pipeline/scripts/texgen.py marble|gold <out_prefix> [--veins 0.45] [--tint r,g,b]` makes seamless
  diffuse/rough/normal maps offline (FFT noise, integer vein counts; prints the seam check). Poly Haven had no polished
  veined marble; tinted plaster read as "blurry matte cement" to the image-grade gate.
- Before the grade board: an automated image pre-grade (renders in one folder). One prop went three
  rounds: mirrored logo, cement texture, a G repeated by mark + wordmark, cyan toy water were real; later rounds kept
  finding new polish and also claimed missing parts that were there, so check each redline against the files.
- Then place the kit with map pipeline; pieces built to touch at seams pass its overlap check.

Round 4 (kit `work/job-kit/`, the image gate failed three times, then passed in round 5):

- Shared textures: spec/kit key `txd` names one `.ytd` for the whole kit; `kit_txd.py` builds it and reads it back with
  CodeWalker. 13 pieces went from 33.7 MiB (embedded copies) to 9.5 MiB. The `.ytd` must ship in the same resource.
- Gold and water: `K.material(..., shader='normal_spec_reflect.sps', env=..., params={...})` with an own environment map
  (`texgen.py goldenv|skyenv`), values copied from the game's gold bar. Sollumz has no node for that sampler, so
  `prop_verify` shows gold matte; judge it in `kit_render.py` (approximation, not an in-game look).
- `texgen.py slab` draws slab joints and a tone per slab; `water` the water surface. `"ao": true` bakes corner shade.
- Round pieces: `lathe` uses cylindrical UVs. A small turned piece (circumference well under `tile_m`) gets too dense a
  texture that way and fails the density check: enlarge it or use `uv='box'`.
- Frames, bezels and panels: `kitparts.ring_prism` (one mitred solid), never four butted boxes.
- `kit_render.py kit.json <out> --shots a,b --plaza <map spec.json>`: grade renders and the assembled map; the map spec
  needs `"frame": {"x", "y", "heading"}`. The plan shot is orthographic (perspective made pieces look past the paving).
- Paving a court: first draw the ground height map of the site and fit the court between kerbs and islands. The map gate
  ignores everything lower than 0.15 m above the ground, so for thin or sunk paving a PASS does not prove that nothing
  pokes through: check the height map for anything above the paving top.
- A live model can hold zero-size triangles (three equal corners): invisible, but the map gate reports them as a clash.
  Prove it (edge length 0) and drop exactly those rows from the job's copy of the map data (`plaza/clean_world.py`).

## 3. Gate, then grade

`build_prop.py` exits 0 only when every hard check in `<out>/gate.json` passed: lint, CodeWalker reads the `.ydr`
and `.ytyp` (archetype hash = joaat(name)), CodeWalker's triangle count equals the Sollumz read-back, archetype fields,
collision, embedded DDS with mips, and for a design: silhouette IoU >= 0.85 per view and not mirrored. Since then
also: CodeWalker = Sollumz triangles per LOD and each LOD lighter, every relief layer built, collision boxes inside the
model bounds, `normal_spec.sps` with embedded normal and spec maps plus tangents in the vertex layout, the normal map is
DirectX, and for a turnaround a mean colour difference (dE) <= 15 per view. That last check exists because faces left
without UVs rendered black (dE 26.8 against 7.7) while every other check passed.

- Read `<out>/sheet.jpg` once (concept beside render per view, day, night, a raking detail view that shows depth,
scale with a 1.78 m figure, the in-game mock-up when set, facts). Do not
  open every render; the numbers in `gate.json` decide. A second look goes to a separate reviewer.
- Never show a reviewer a prop whose gate failed. Show the sheet with its label: it is a Blender render of the exported
  files, not an in-game capture. Say what was not checked (in-game look, emissive strength, LOD at distance).
- A prop that glows, scrolls, uses an alpha shader or a new archetype flag, or one a reviewer already could not see, is photographed in game before anyone is asked to look again. A dome prop went to review 6 times (v3 to v6) with "not checked in game" each time; one 0x10000 flag was the cause, already known from a photo. Never set archetype flag 0x10000 on an emissive_alpha prop.
- For a turnaround the IoU is near 1 by construction: there it proves orientation, scale and mapping. For models and
  hand modelling it is the real "does it look like the design" number.

## 4. Free models through the headless Blender MCP

`bash pipeline/scripts/bridge.sh start` runs `blender -b` with the add-on's server on localhost:9876 (no window, no focus,
quits after 30 idle minutes; `status`, `stop`). Then `mcp__blender__search_assets` / `import_asset` (source
`polyhaven`, models at `1k`), `look` (rendered, works headless) and `execute_blender_code` (save with
`bpy.ops.file.pack_all()` and `bpy.ops.wm.save_as_mainfile(filepath=...)`). The bridge switches every paid generator
off; `generate_3d` stays off unless you enable it (it can cost credits). Poly Pizza and Sketchfab are off (need keys): do not sign up.
Credit the source in the work's notes; Poly Haven is CC0. An add-on update can break the bridge (it calls the add-on's
own server class); `smoke.sh` checks it.

## Traps the scripts already handle (do not re-learn them)

UV layer must be `UVMap 0` (else untextured, no warning); colour attribute `Color 1`; embedded textures must be DDS
with mips (PNG refused); the bound box mesh centred on its object; `.ytyp` read back before `.ydr`; txd and physics
dictionary empty, flags 32, lodDist 100 (house values); `mesh.materials.clear()` resets every face to slot 0, so the
indices are saved and restored (the glow faces silently became body faces); YdrDump's
`GEOMETRIES 0` line is unreliable, the gate counts triangles from CodeWalker's XML instead. adding a bmesh
layer (`bm.faces.layers.int.new`) leaves an older layer handle stale, so UVs written through it are silently lost
(fetch handles again after adding a layer); `bmesh.ops.bevel` and `triangulate` rebuild faces and return only the
new ones (pieces are tracked by a face layer instead); the stand-alone CodeWalker.Core writes shader names as
`hash_<joaat(name)>`. a logo traced from an image must map image right to world -X on a +Y-facing face (a viewer in front looks along -Y); +X mirrored every logo and no gate saw it until the selftest kit case. Stacked boxes that share faces break whole-mesh ray parity: test inside per closed island. Boolean n-gons need shoelace area, not a fan, for texel density. Procedural builds drop slivers under 1e-6 m2 or CodeWalker and Sollumz triangle counts differ.

## Measuring a prop job

Baselines: a kiosk 157 active min and 2 rejected models; mesh-to-read-back 13 min with 4 trap
fixes. `build_prop.py` writes per-step seconds to `<out>/report.json`.
