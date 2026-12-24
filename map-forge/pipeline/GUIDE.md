
# Map pipeline

Scripts are in `pipeline/scripts/` beside this file; run them with `python -I` and forward-slash paths. Nothing here installs
anything on a server: a map change goes live only after a person grades the sheet. Every result is a render of
map files, not an in-game capture; say so, and say what was not checked (in-game look, LOD at distance, streaming).

## 0. Setup

`node scripts/pipeline.mjs doctor` (pack root) says what this machine can do, `node scripts/pipeline.mjs setup` fetches what is free to fetch. Start every script below as `node scripts/pipeline.mjs map <script> <arguments>`: it sets Blender, CodeWalker, csc, the game folder and the snapshot folder, so no path has to be typed. A path such as `pipeline/scripts/map_build.py` in this guide names that same script.

Set by hand only what cannot be found: `EZ_GTA_DIR` (GTA V folder), `BLENDER`, and for a snapshot of a live server `EZ_SERVER_SSH`, `EZ_SERVER_KEY`, `EZ_SERVER_ROOT`. A server on this same machine needs none of the three: point `world` at its files. `work/...` below means the project's work folder. `ref` marks a lesson from an earlier job.

One question about a rule: `node scripts/lookup.mjs <words> --area map` prints only that section.

## 1. The live map snapshot (what "the real map" means)

- Server maps: `python -I pipeline/scripts/map_snapshot.py` takes a fresh read-only snapshot of every LIVE map resource of
  YOUR server (`EZ_SERVER_SSH` + `EZ_SERVER_ROOT`; server.cfg `ensure` by name or by `[category]`; about 1 min: list, one ssh
  tar stream, MapKit dump) into `<EZ_SNAPSHOT_ROOT>/<UTC time>/world_live.csv`, with `files.txt` (including `.ytd` listings
  for `map_gate` `txd` verification, never pulled or dumped), `manifest.json` (date, `"ytd_listed": true`, live resources,
  `live_ytd_resources`, resources that are NOT started, files CodeWalker cannot read) and `<EZ_SNAPSHOT_ROOT>/latest.json`
  pointing at it. Use `latest.json`'s `world_csv` as the spec's `world`, and say the snapshot date in the report. Take a new
  one when the latest is older than the last map change you know of. Check `box_root` in manifest.json: a snapshot of the
  wrong server makes every gate meaningless (`EZ_EXPECT_FILES` makes the run fail when files you know are live are missing).
  Unreadable files stay boxes or names only: escrow-encrypted .ydr, .yft (fragments), SLOD .ydd.
- Base game: `map_build.py` adds it by itself (`MapVanilla.exe` reads the Steam GTA V files through CodeWalker's
  GameFileCache, +-40 m around each placement, about 12-24 s), minus anything the server streams over it.

## 2. Pick the route

| Job | Route |
|---|---|
| Put existing props (game or ours) at points | **placement**: `map_build.py spec.json` |
| New ground piece: plaza, stage, platform, building shell | **area**: `map_area.py area.json` (prop-pipeline builds the .ydr/.ytyp, collision .ybn is made in world space, then the placement route) |
| Find where something fits | `map_find_spot.py <world.csv> <model .ydr/.obj> x y --radius 30 --heading h --vanilla` (clear and flat spots, nearest first) |
| Switch a map off or remove files | `map_borrow.py <resources root> <map resource>` first: other resources may use its textures or models (ref: map_casino held the zone tape and the jail walls). Exit 3 = something borrows it |
| Interior (MLO), empty rooms | `map_mlo.py spec.json [--mutations]` (spec in its header; `map_mlo.py demo <dir> --mutations` gates a two-room test interior in about 60 s): .ytyp CMloArchetypeDef (limbo 0, rooms, portals, entity sets), interior-space .ybn with room ids, .ymap CMloInstanceDef, all read back and checked against base-game MLO facts (`map_mlo.py vref`) |
| A real building with an interior (façade, glass, doors, rooms, props) | `mlo_building.py` / `map_mlo.py` with `shell.parts`: read `pipeline/reference/mlo-building.md` first |
| A road that joins the existing map (+ NPC path nodes) | `map_road.py road.json [--mutations]`: read `pipeline/reference/road.md` first |
| Lights: street lamps, glowing signs, interior lights | `map_lights.py lights.json [--mutations]`: read `pipeline/reference/lights.md` (value ranges from 22,759 game lights) |
| A large area (diagonal >= 40 m or >= 2,000 tris) | add a LOD chain: `map_lod.py spec.json`, read `pipeline/reference/lod.md` |
| Show it so people can judge the look | `map_render.py <build dir>` (real game textures, day/eye/night/top) + the beauty checklist; pick props with `map_catalog.py search`: `pipeline/reference/render-and-beauty.md` |

## 3. Placement spec (`map_build.py`)

```json
{"name": "ez_<job>", "out": "work/<issue>-<job>/build", "world": ["<world.csv>"],
 "archetypes": ["<new .ytyp>", "<new .ydr>"],
 "placements": [{"id": "a1", "archetype": "prop_x", "x": 0, "y": 0, "z": 30.0, "heading": 90, "snap": "ground"}],
 "tolerance": {"ground_m": 0.10, "clear_m": 0.05, "visible_m": 0.05}, "borrow_check": null}
```

Per placement: `snap` `ground` (default: base set on the real ped/prop ground found near `z`) or `none` (keep `z`),
`z_offset`, `sink_m`, `lod`, `sxy`/`sz` scale, `q` instead of `heading`. Spec-level `near_model_radius` (default 12 m)
sets how far around each point base-game props get their real models. `declared` gives sizes for archetypes nobody can
read (avoid: ref's guessed tree size was 5.5 m, the real one 18 m). Exit 0 only when the gate passes.

Visible ground and fixed-to-parent placements:
- `snap: "visible"` (or `lift_to_visible: true`) sets the base on the highest VISIBLE (drawable) ground mesh across the
  footprint instead of the collision; `visible_max_m` (default and most allowed: 0.5, the gate FAILS more) is how far above the collision at the same point a
  drawable counts. Only UPWARD faces count (a ceiling or overhang is not ground), each footprint point is compared with
  the collision at its own x, y, and a point standing more than 0.10 m above the median rise (a bench, a kerb) is left out
  of the lift and shows up in the gate instead.
  The drawable ground must be in a `world` CSV (the snapshot's ydrs, or `MapVanilla --names <ground models>` rows plus
  their entities, e.g. a car-dealer run's `vis_vanilla.csv` / `vis_models.csv`); with none found the piece stays on the
  collision and the gate warns. `map_road`: top-level `"snap": "visible"` (or `cfg.lift_to_visible`) lifts the road
  profile the same way; its `visible ground` check always runs.
- Gate `visible-ground` (hard) FAILS a ground piece (`ground_piece: true`, or auto: a slab at most 0.5 m high and at least
  2 m wide: pad, floor, road) when the drawable ground stands more than `tolerance.visible_m` (0.05) above its top across
  its footprint; `visible-ground-warn` (soft) lists any other piece whose base is buried (> 0.05 m) and ground pieces
  with no drawable ground around them ("not measured"). `ground_piece: false` opts a slab out. A ground piece is looked
  at up to 0.5 m over its top. A piece set with snap `visible` is measured against the visible ground in the `ground`
  check and its overlap floor band stands on that ground.
- `attach_to: "<placement id>"` + `offset: [dx, dy, dz]` (parent's local frame, rotated by its orientation, not scaled) +
  optional `heading_offset` (deg): a flag on its pole. x, y, z, snap are ignored; the child may be listed before its parent;
  heading / q are relative to the parent. The child is not overlap-compared with its direct parent (touching or overlapping is
  the design), is exempt from the ground check and has no ground band (all of it is checked against the world), but is
  checked against everything else; the gate `attach` check recomputes parent + offset and FAILS a child more than
  `tolerance.attach_m` (0.05) from its parent's shape (real model, else box) unless the placement says `"attach_free": true`
  (then `attach-free` warns). Duplicate placement ids stop map_build. A missing parent id or a cycle stops map_build before any dump.

Outputs in `out`: `stream/<name>.ymap` (+ copied new files), `gate.json`, `report.json` (seconds per step),
`placements_*.json`, `preview/<cluster>/sheet.jpg` (placements more than 80 m apart get their own sheet). All sheets come
from one Blender run; `--sheets N` renders only the first N clusters, `--no-preview` none. 30 points across the
map, gate 252 s -> 28 s, previews 710 s -> 79 s.

## 4. The gate (`map_gate.py`, run by map_build)

Hard: `readback` (CodeWalker reads the binary ymap back, positions < 5 mm), `archetypes` (each one exists: new files,
server snapshot or base game), `ground` (base within `ground_m` of the real walkable surface), `overlap` (a real
triangle of live collision or visible mesh, or another new entity, inside the entity's real model shape; entities on
the same `attach_to` ancestor chain are skipped and counted in the message, while siblings and everything else are still
compared), `extents` (entity and streaming extents equal the computed values, flags), `names` (prefixed, unused),
`borrowed` when set, `txd` (when the build ships new `.ytyp` files from this build's own inputs — spec `archetypes`,
`extra_stream` and files this build wrote, never stale files left in `out/stream` — every spec `.ytyp` input must exist
at gate time [`archetype file missing: <path>`], parse >= 1 archetype, and resolve its `textureDictionary` in build
inputs, live snapshot `.ytd` listing [by `joaat` of the stem; only live resources in `manifest.json` count, never
stopped resources] or base-game catalog; embedded textures and dictionaries named the same as the drawable count as
present. When the snapshot has `"ytd_listed": true`, any missing build-owned [`prefix` or own names] OR hash-only
dictionary hard-FAILs; on an old snapshot predating `.ytd` listing, prefix-only matches and unnamed hashes drop to soft
WARN `txd-unverified` [`snapshot predates ytd listing, take a new snapshot`] while own-name matches stay hard).
New-vs-new pairs: the 30 cm voxel test only says "near"; an overlap then needs at least 3 surface points of one piece inside the other's closed solid beyond `clear_m`, so modular kit pieces that share a face pass and are listed as "touch without overlapping (kit seams)" (selftest cases `seam_*`, `lap_*`).
Soft (WARN): `overlap-approx` (only a bounding box touches: base-game props without a model, collision primitives),
`footprint` (ground under the footprint varies), `foliage` (a base-game/snapshot `X` box or `T` triangle collision row
tagged `FOLIAGE` anywhere in its `@`-tag chain intersects the entity's oriented box; lists box/tri owner, centre and
box depth or triangle count), `unread-model` (a live `E` row whose origin lies inside the oriented footprint + 0.35 m
and z within base -1.5 m to top of the rotated box + 1.5 m and whose archetype could not be turned into triangles or a
box, separating `no model file` on the server from `model file unreadable`), `txd-unverified` (an unresolved `textureDictionary` that is external/non-build-owned, or a prefix-only / hash-only
dictionary on an old snapshot predating `"ytd_listed": true`; names the archetype, dictionary, checked sources and
unavailable sources, including `"snapshot predates ytd listing, take a new snapshot"` when applicable), sizes not
declared, LOD. A WARN means "look
at the preview".

## 4b. The game check (`map_game_check.py`): required before any swap

`map_gate` passed a police-station map that then looked broken in the real game. This command reads the files that ship:

    python -X utf8 -I pipeline/scripts/map_game_check.py check --stream <stream folder> --scene <map_render cache scene csv> --live <snapshot>/files

The scene is the csv `map_render.py` leaves in `%LOCALAPPDATA%/infrontofx/maprender/cache/scenes` (named x0_y0_x1_y1): render the site once, on the current snapshot.
Exit 0 only when every stopping check passes. `--live` takes the other live maps' ymaps into account.

| Check | Stops the ship | Fails when |
|---|---|---|
| registered | yes (WARN without a manifest) | a model file (.ytyp) is missing from the `DLC_ITYP_REQUEST` lines or from `files` in fxmanifest.lua: its models are NOT drawn, only their collision is there, and the spot looks like flat grey haze without shadow (seen on a car-dealer map over eight rounds). Check the INSTALLED manifest too |
| ymap | yes | an entity entry does not resolve, or other blocks split the entity blocks (complete on disk, but `MapKit dump` and every gate on it stop reading there; repair with `ymap_entities.fix`) |
| lodorder | yes | a far model (LOD/SLOD) stands AFTER its children in the same ymap: the game then never links them and draws the far block over the near building at every distance (seen in game on a police-station map; base game: 0 of 3,852 links) |
| drawn | yes | base-game DRAWN meshes stand up to 1 m over our ground, or within 4 mm under it (flicker), on more than 2 m2: cut the mesh, not only its collision. The line gives the part within 4 mm: only that flickers. An edge of ours that dives under the street is a normal joint: look at it before cutting |
| decals | no (WARN) | game decals (road dirt, lines) lie on our ground. Never cut our ground under them: that opens a hole |
| reflectance | yes | ground median over 0.36 (brightest game pavement) or wall median over 0.71 (game p95) |
| white | yes | light x reflectance over 1.2 (goes white in the game) on more than 10 % of the ground or the walls |
| lit | yes | light of 0.5 on at least 97 % of the ground one can walk to, and no piece with a median over 1.8. "Can walk to" = spread on foot from the game's own ground; what stops a body is the collision (.ybn), in an MLO or a map without collision the modelled walls. Roofs, ground under our own floors and closed blocks are left out; prove it per map with `tools/lit-proof/leftout.py` + `leftwalk.py` |
| mlo-white | yes | a room of a shipped MLO goes white in the same way |
| mlo-pale, mlo-dark | no (WARN) | floor or walls paler than the outdoor limits; floor under the lit rule. The room's timecycle adds light the check cannot compute: pictures from the game decide |
| facing | yes | GTA draws a face only from the side its corners run counter-clockwise; Blender pictures draw both sides, so a wall turned inside out looks fine there (a police-station map went live with 36-39 % of what a person sees missing). Rays from 1.65 m over the walkable ground (and 14 m up): the first face hit must show its front. Fails over 1.0 % of the hits for the map, or 5 % for one model with 200 hits or more. Left out: glass and every other material outside render bucket 0 (alpha, decals, leaves, plants), a thin sheet written twice back to back, eyes inside a solid. The line names the worst models with a place. `--flip` turns every model inside out: it must read over 90 % (a map that is already wrong reads the rest). About 10 to 20 s, numpy only |
| interiors | yes | a game interior (MLO proxy) whose box overlaps our drawn ground, from 3 m below it to 30 m above, is not switched off. The map's client script must call `DisableInterior` at a point (`vector3(x, y, z)` or `GetInteriorAtCoords(x, y, z)`) inside that box, in a .lua file beside the stream folder (its folder or the ones just under it). An emptied placement ymap does not count: the game keeps the interior in its cache and loads its collision. `MloNear.exe` (`MloNear.cs`, built like MapVanilla into `%LOCALAPPDATA%/infrontofx/mapkit`) lists the proxies, cached per box in `maprender/cache/mlonear` (delete the file after a GTA update); the line names the ymap and the box |
| twins | no (WARN) | another live pack streams a file with the same name; which copy the game takes is not proven |
| lights, entities, lod, interior | no (WARN) | outside base-game numbers; nothing has tied them to a fault or to FPS yet. A walk-in building should still be an MLO |

`white` and `lit` both count; a map's own `lightcheck.py` stays blocking too. If the two contradict each other on a real case, do not choose: send the case and the numbers to a human reviewer.
Limits: `game_limits.json` (`ref` rebuilds it). The white limit comes from ONE in-game picture of a night map (a photo-fit script solved its camera):
rough, and blind to shadows, bloom, vertex colour and shader tint. An exception needs a picture from the game, never an allow-list line. Not read: MLO entity sets, models it lists under `note`.
**A pass is not "ready": pictures from the game, day and night, at eye height, edges and rooms, still decide.** After a change to the script run `game_check_selftest.py` (48 cases; the withdrawn map must fail, facing and interiors included). A Blender picture of a map must use `use_backface_culling` on its materials, or it shows what the game does not.

## 5. Area spec (`map_area.py`)

```json
{"name": "ez_<area>", "out": "...", "mesh": "<visual .obj/.glb/.blend>", "collision": "<simple .obj, optional>",
 "at": {"x": 0, "y": 0, "heading": 0}, "world": ["<world.csv>"], "expect_size_m": [10, 9.2, 1.45], "lod_dist": 300}
```

Checks in order: prop-pipeline gate → `visual = collision` (the .ydr box and the collision mesh fill the same space)
→ `size as designed` (catches a model lying on its side) → collision .ybn read back (triangles, world box) → placement
gate. ref test stage: 45 s, all pass.

## 6. Grade

Game-scale rule: a map job is not done when the gate
passes. Render it with `map_render.py` (textured, not the grey sheet), go through the beauty checklist in
`pipeline/reference/render-and-beauty.md` item by item, fix what fails, and only then show it. A whole area needs every layer:
ground and roads joined to the map, buildings (MLO when enterable), set dressing from the catalogue, lights, LOD.

Read one `sheet.jpg` per cluster (before, after top view, oblique Blender render, legend, per-entity ground). Props built by prop-pipeline show textured in the oblique view (their `prep.blend` beside the stream folder), and world triangles standing between the camera and the new pieces are cut away (ref: the casino forecourt view was half a grey wall). Show it labelled
"render, not an in-game picture". Never show a sheet whose gate failed without saying what failed.

## Traps the scripts already handle (do not re-learn them)

- Only collision with `MAP_DYNAMIC` in its type flags stops peds and props. `MAP_VEHICLE` alone is vehicle-only (the
  garage base_11 floor is 0.5 m under the walkable one), `MAP_WEAPON` alone is bullets only.
- A `.ydr` can carry its own collision (`Drawable.Bound`) in model space: placed by each ymap entity. Many custom
  plazas have no `.ybn` floor at all, only this.
- SLOD entities (`lodLevel` SLOD1-4) are drawn only far away, so their drawable meshes are neither obstacles nor
  visible ground (ref: the prison kiosk failed as "inside `cs6_lod_slod2_07`"; selftest `inslod`, `inhdmesh`,
  `inslodhd`, `inlod`; 30-point regression verdicts identical). Plain `LOD` entities still count (the dump has no child
  count and a childless LOD draws up close), embedded collision still counts, and an SLOD row never dedupes away an HD
  placement of the same model at the same spot.
- Collision primitives (boxes, spheres) are read as boxes: never ground, only "approx" overlaps.
- Ymap entity rotation is stored inverted (conjugate) outside MLOs; heading h = +h degrees about Z, front +Y.
- The MLO instance (`CMloInstanceDef`) is the exception: its rotation is stored as is, like entities inside an MLO.
  The game and CodeWalker both apply it unconjugated; a conjugated instance stands at the mirrored heading (ref:
  citadel at +15 instead of 345, proven by in-game rays; ref hall 116 deg off). map_mlo gate `instance orientation`
  compares CodeWalker's world orientation with the spec heading; the mutation `instance rotation stored conjugated` must fail it.
- Decor-script rows with the 4th field `true` run `PlaceObjectOnGroundProperly` at runtime: their config z does not matter
  (model them as `snap: ground`). ref's kiosk `propZ -0.97` from the ped z lands 3 cm above ground: correct.
- OBJ files are Y-up; Blender's importer turns them Z-up and prop-pipeline moves the origin to the base centre. map_area
  does the same to the collision mesh, and the `visual = collision` check catches a mismatch.
- CodeWalker prints a bare hash for names it does not know: map_build names them from the placements.
- Triangles in a `.ybn` are quantised: a read-back matches within about 2.5 cm, not exactly.
- A small object wholly inside a closed mesh with no inner parts touches no triangle. Since ref the gate also casts
  five rays from probe points inside the object: odd crossings on every ray for one owner = inside its solid = hard
  `overlap` fail (selftest case `inblock`; the old code passed it). Open surfaces (terrain, a roof above, one wall) stay
  even on at least one ray. Triangles beyond 40 m are not loaded, so a solid bigger than that can still be missed.
- Flat surfaces inside an entity's shape count as ground only when the collision ground runs continuously from the
  entity's origin to them (`World.ground_walk`: 0.1 m steps, each rising at most 5 cm) and they sit within 0.15 m of
  where the walk ends. That lets a beach whose visible sand is 0.12 m over its collision and rises under a tree pass,
  while a kerb, step, slab or another prop's top still hits (selftest case `kerb`). Never loosen it to a slope cone: a
  first ref version allowed any ground within a 35 % grade and passed ref v6's real 0.22 m kerb 0.6 m from the
  kiosk; the 30-point regression (verdicts must be identical) caught it.
- `World.ground` reads strictly first and accepts a point up to 2 mm outside a triangle's edge only when nothing is
  found: collision chunks read back from .ybn do not share bit-equal vertices, so a point on their seam fell through.
- After any change to mapkit/map_gate, re-run the 30-point regression (`work/job-mapkit/run30/spec.json`
  with a new `out`, `--no-preview`) and diff verdicts and hit owners against its `build/gate.json`; only v6 may
  differ when it was moved.
- MLO entity origins are not always at the model's base (`prop_table_03` origin is 0.4 m above its bottom): use the
  `on_floor` field in map_mlo specs.
- An MLO ships with map_mlo's `stream/_manifest_<name>.ymf` (imap and ytyp `INTERIOR_DATA`, Interiors → bounds), and
  its ytyp is not a `DLC_ITYP_REQUEST`. Without the manifest the game registers no interior proxy and the client
  crashes when the instance streams in (null write at `GTA5_b3889+93AFD7`; ref, proven against a working
  community MLO). The gate check "pack manifest marks the interior" holds this.
- Map configs can point at ground that no longer exists. ref (a beach spot, config z 33.7): no live map
  within 60 m, base ground -1.6 m, and server logs show players warped to z 33.7 logging z -0.6 three seconds later.
  To check a point in play without a client, read log rows with `data.x/y/z` near it; ped z is about ground + 0.98.
- Base-game props within `near_model_radius` (12 m) of a placement get their real model through a second MapVanilla
  call, so a hit on them is exact. Before that fix the ref real-session put a kiosk 0.26 m from the centre of
  `prop_parking_hut_2` and the gate passed: a small object wholly inside a big box touches none of its faces. Boxes are
  now also tested for containment (selftest case `inhut`). Containment inside a closed **mesh** is caught by ray parity
  since ref (see above).
- A build with many plants and lights is gated as TWO specs: stage A = the big structural pieces,
  world without this build's own collision; stage B = plants, lights and dressing, world WITH this build's collision
  (so they find the soil; a hit on it is a real finding, never allow-listed). One spec with both made the 100 m ground
  piece walk every triangle of its own collision: 785 placements ran 100+ min unfinished; split: 121 s + 234 s.
  Time a new gate route on about 60 placements before the full run, and wait for it in the background, never by polling.
- Coordinates in a request can be mixed up (z and heading from one point, x and y from another). Cross-check them
  against the source (the job's README or config) before you build, and say what you changed.

## Known gaps (ref car-dealer run; do these by hand until fixed)

- Visible-ground clearance (ref, fixed from the ref gap): needs the drawable ground in the world CSVs. Base-game
  terrain drawables are not in `world_live.csv`; dump the ground models near the site with MapVanilla `--names` (see the
  car-dealer run's sand probe script) or the check reports "not measured". The lookup takes drawable
  triangles with normal z >= 0.6 within a window around the piece; trees, roofs and walls are not ground.
- Attached ancestor chains (ref 6A, fixed from the ref gap): `attach_to` now exempts the entire ancestor chain
  from `overlap` (a grandchild on an arm on a pole no longer clashes with its grandparent) and notes the skipped pair
  count in the gate message; siblings and everything else are still compared. Remaining gap: because the ancestor skip
  never overlap-tests a child against any ancestor, a grandchild placed wholly inside its grandparent is not caught
  (check the preview on multi-level attach chains).
- `visible-ground` looks up to `visible_max_m` (0.5 m at most) over the highest collision within 1.5 m over the piece's
  base, per footprint point. Where the map has no collision at all it only sees 0.5 m over the piece's top. An awning or
  table with its own upward collision within 1.5 m over a ground piece is reported: look at the preview. Some live floors
  are wound upside down (34 of 8,262 points at a casino, in a jail frame and a garage collision): never filter
  ground by upward normals alone.
- `map_road`: give the drawable-ground CSVs in `visible_world`, never in `world`: their terrain meshes then count as
  obstacles and the spur picks another junction (Paleto, ref). Real-data proof in `work/job-mapkit/road-real/`:
  the ref road passes unchanged, the same road with its end at z 2.42 FAILS (`b_low`, 7 points of beach sand over it) and
  passes with `snap: "visible"` (`f_low_lift`, lifted to 2.51).
- A plaza layout planned with the existing decor removed can clash with that decor once it is kept (its fountain and path stood in the centre of the plaza): make a new layout on the live snapshot first.
- Render fixes of ref (tests in `work/job-mapkit/render-tests/`): `map_render`/`render_assets.Loose` now use the
  newest file of a model across `stream/`, its source folder and the snapshot and print which file each new model came from
  (`model <name> -> <path>`); `mlo_render` resolves a relative output folder against the caller's cwd and draws our own
  interior archetypes from their `.ydr` (give the folder with `--models DIR` or spec `model_dirs`; `<build>/stream` is searched
  too; counts in `<out>/render_stats.json`, anything not drawn is listed under `not_drawn`); `light_render` places its night,
  close and top cameras from where the lights really are (ray-cast clear line) instead of fixed offsets.
- Distant LODLights (ref item 2, `lodlights.py` + `map_lights.py` + `light_render.py`): `map_lights.py` now builds
  the paired `<name>_distantlights.ymap` (`DistantLODLightsSOA`: positions, RGBI, `numStreetLights`, `category`) and
  `<name>_lodlights.ymap` (`LODLightsSOA`: direction, falloff, falloffExponent, timeAndStateFlags, hash, cone/corona
  bytes, parented to `_distantlights`) in `place/stream/`, reads both back via CodeWalker with 0 diffs, gates them
  (`--mutations` covers wrong position, wrong colour/intensity, missing entry, header/prefix), and `light_render.py`
  renders `night_far.png` from 300-600 m (ray-cast clear line) drawing the read-back LODLights as glow points. Still
  game-only: in-game LODLight streaming/fading.
- Peak memory: run one heavy step at a time (map_build, map_render, Blender, MapKit dumps) and not under 12 GB free;
  a whole-area render peaked at 2.9 GB working set / 6.6 GB commit. An earlier `points_inside_solid` sampled 2.5 cm
  surfaces and peaked at 23.6 GB.

- Base-game bushes (`X` box and `T` triangle collision rows tagged `FOLIAGE` anywhere in nested `@` chains) and
  unreadable live entities (using the entity's rotated-box height + 1.5 m) are soft WARNs (`foliage` and `unread-model`)
  in `map_gate` (ref item 7/7b), not hard FAILs: FOLIAGE geometry is coarse and unread entities lack exact mesh
  geometry (same reasoning as `overlap-approx`). When either warns, inspect eye-level renders on all sides to confirm no
  bush or hedge clips through a wall.
- Shared `.ytd` dictionaries referenced by new `.ytyp` files (ref item 5 + review2): `map_snapshot.py` lists `.ytd`
  files in `files.txt` without pulling or dumping them and marks `manifest.json` with `"ytd_listed": true` and
  `live_ytd_resources` (only live resources count; `.ytd` files in stopped resources are ignored). Hard `txd` checks
  only this build's own inputs (`spec.archetypes`, `extra_stream`, and files this build wrote, ignoring stale files left
  in `out/stream`), hard-FAILs if any spec `.ytyp` input is missing at gate time (`archetype file missing: <path>`),
  unreadable, yields 0 archetypes, or if the check crashes. When the snapshot has `"ytd_listed": true`, a missing
  dictionary hard-FAILs whenever it is build-owned (starts with build `prefix` [default `ez_`] or matches this build's
  own archetype/ytd names) OR is hash-only (no sibling `.ytyp.xml`) and resolves nowhere in build inputs, live snapshot
  `.ytd` listing (by `joaat` of the stem) or base-game catalog. On an old snapshot without `"ytd_listed": true`,
  prefix-only matches and unnamed hashes downgrade to soft WARN `txd-unverified` (`"snapshot predates ytd listing, take
  a new snapshot"`) while matches of this build's own names (`own_hashes`) remain hard FAIL; standalone world CSVs with
  no snapshot metadata keep prefix-only hard. Named external dictionaries not found in checked sources remain soft WARN
  `txd-unverified` because the local base-game catalog only lists dictionaries named directly by vanilla archetypes (or
  may be absent/empty).

## Measuring

`report.json` (seconds per step) and `gate.json` per run. Baselines: ref Christmas set took one manual
round of about 7.5 h of planning with no ground or overlap check; the gate finds v1's real clashes (tree inside the
sakura and garage walls) in about 65 s. Placement of 2 kiosks: 38 s with previews.

## Notes from a later round
- `map_gate.py` names check: spec key `allow_names` {"<name>": "<reason>"} lets a base-game override keep its original name without the `ez_` prefix (listed in the gate detail).
- `map_render.py` hiding (render only, the build must still hide them in game): env `EZ_RENDER_HIDE` = json `[[hash,x,y],...]` for live entities; env `EZ_RENDER_HIDE_RECTS` = `"x0,y0,x1,y1,zmax;..."` hides every base and live entity inside. (`<build>/hide.json` still works.)
- `map_snapshot.py`: one server from environment variables, see section 1.
