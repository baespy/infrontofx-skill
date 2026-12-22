# City Parcel: placing a map over a real GTA V city block

Lessons from 7 rounds on a central school job (V3-V8 on block `dt1_20`, game build 3095). Use when the map is not floating but replaces a real city parking lot, building or park. Such work breaks on leftover vanilla content (flickering ground, popping signs, invisible walls, floating props) more than on the map itself

## 1. Choosing and surveying the parcel

- Score the parcel before modeling: flat ground (`ΔZ <= 0.05m` best), buildings to remove, tunnels/garage ramps, distance to other key points, overlapping script zones (safezone, farm spots, carGen). A parcel removing `0` buildings with no `SLOD3`/emissive needing surgery goes much faster
- Survey real edges from game files, not by eye: measure sidewalk/wall/retaining wall edges every `8-10m` (X, Y, Z of the edge), then write the footprint from those numbers
- Check before removing: no other resource uses the buildings to be removed, no other map resource places entities in the parcel, no water quad (`water.xml`) in the area and no `.fxap` overlaps
- Buildings players use (condo garage ramps, main road sidewalks, trees in front of neighboring buildings): wrap around them, do not build over

## 2. Full-parcel footprint (wall-to-wall)

- Real parcels are almost never rectangles; use **several convex polygons** (quad/6-gon) following the real edges side by side instead of one big rectangle. A single rectangle always leaves strips of old asphalt at the edges
- On non-road sides overlap outward `0.05m`; sides meeting a road sidewalk line up exactly, and **keep the original road sidewalk**. Cutting the sidewalk once opened `159` fall-through points
- Edges against low walls or grass mounds: extend the floor until it hits the wall, then close with a stone plinth about `0.48m` tall under the wall instead of leaving a jagged grass strip
- Newly extended areas must be landscaped (grass, trees, benches, lamps), not left as bare concrete, and keep the middle plaza open for gatherings. If the owner asks for an open plaza, never place a fountain or plinth in the middle

## 3. Clearing vanilla (override, never delete game files)

Fix by streaming modified files with the same names in the map resource (load via `CodeWalker.Core.dll` with PowerShell `Add-Type` then `GameFileCache.Init` to read RPF)

| Leftover | Method that works |
| --- | --- |
| props/signs/shrubs/lamps in `.ymap` | sink entities: `Z -= 350`, `lodDist = 1`, `parentIndex = -1` (do not remove from the array so LOD parent indexes do not shift) |
| billboards/trees still showing after sinking | new builds load the `patchday*` ymap set over the `hei_*` set; override **both sets** at every level (`strm_0`, `long_0`, `critical_0`, root) |
| self-spawning parked cars | delete `CarGenerators` inside the parcel bounds |
| old ground flickering through (Z-fighting) | in `<area>_ground*.ydr` and `_lod` delete flat ground triangles whose centroid is inside the parcel, then push straddling vertices `-0.28m` below the new floor, keeping original walls and retaining walls |
| removed building still visible from afar | remove every level: HD, `_lod`, `_slod*`, emissive, LOD lights and children in `*_slod_children.ydd` out to ~15 km |
| invisible walls | collision of removed buildings/mounds is still in the area `.ybn`; cut only prims in the parcel above the new floor (e.g. `maxZ < 0.78m` for grass mounds) and keep wall/sidewalk collision |

Make the "clutter" box `5-10m` wider than the parcel on every side. Things at the box edge (lamps behind buildings, shrub rows) once survived because the box was too narrow by `0.7m`

## 4. Anti-vehicle barrier (AVB) and collision

- A downtown pedestrian plaza needs an **anti-vehicle barrier**: invisible collision sheets around the plaza hitting only vehicles (values that passed: `type_flags = 0x00000020`, `include_flags = 0x020001C0`, `48-72` tris). Pedestrians pass 360°, cars cannot enter. Leave gaps at the drop-off loop roads where cars are meant to enter
- Vehicle spawn/storage points sit outside the AVB on flat road-level floor, vehicle heading parallel to the road so it can leave immediately
- Brand props used by scripts (from resources in `[prop]`): set `lod_dist >= 120m` (`55m` disappears seen from height) and `ensure [prop]` before the map resource in `server.cfg`

## 5. Syncing script coordinates

A moved or enlarged map = every script coordinate in radius must move too (warp, NPC, garage/pound/trunk, shop, blip, safezone, farm-job exclusion zones, vehicle storage, emotes, activities)

- Scan the config of every resource within `120-150m` for old coordinates, objects spawned at a fixed Z (duplicate/floating cabinets) and zone rings blocking the plaza
- Every point's Z comes from a raycast of the map `.ybn` (`scripts/blender/probe_floor.py --points`), no guessing: a marker `+1.49m` above the floor floats in mid-air; pass criterion `±0.02m`
- The `[E]` interaction point sits `2.0m` from the cabinet face (the cabinet has collision thickness), interaction radius `2.0m`
- Face props/signs toward the target: a prop's front is local `-Y`, so `heading = atan2(ux, -uy)` where `(ux, uy)` is the vector to the target
- Safezone/exclusion radius >= distance from the farthest parcel corner to the center + the camera distance players fly-view at (an exclusion zone `85m` still popped the HUD sign at `~86m`; had to expand to `115m`)
- Back up every resource file before editing, run `lint-resource.mjs` against the backup (no new error/warning) and edit only coordinate lines

## 6. Multi-stage QA (offline, before delivery)

| Stage | Pass criterion |
| --- | --- |
| load all files (CodeWalker load all) | `BAD = 0`, no forbidden files (old parcel stuff, `.lua`) in `stream/` |
| archetype + `_manifest.ymf` | `MissingArch = 0`, `MissingYmfDeps = 0`, brand props `lod_dist >= 120m` |
| walk floor across the full parcel | grid `0.5-1.0m` on every polygon `holes = 0` (`probe_floor.py --grid`) |
| 4-side seams | probe outside every edge `OUTER_4SIDE_VOIDS = 0` (walkable floor present, no drop deeper than `< -3.2m`) |
| props on the ground | `NO_FLOOR = 0`, `REAL_FLOAT = 0` (`probe_floor.py --ymap`) |
| AVB | horizontal rays around the plaza `AVB_GAPS = 0` |
| script coordinates | every point `±0.02m` |
| vanilla clearing | `UNSUNK_KEY_CLUTTER = 0`, `GROUND2_ZFIGHT_VERTS = 0`, buildings to keep still there |
| deployed files | SHA-256 matches build for every file, neighboring resources untouched |

Walk-floor audits count only collision people can walk on (mover/stairs bounds hitting ped); skip `hi@`/`ma@` files, foliage, river and vehicle-only AVB, otherwise you get false passes

## 7. Measured budgets (block ~60x62m up to 148x114m)

| Item | Passing value |
| --- | --- |
| custom `.ydr` | 12 pieces, HIGH total `17,000-35,400` tris (ceiling `40,000`), MED `20-50%` and LOW `4-35%` of HIGH |
| shared `.ytd` | 38-48 textures, `2.7-3.6 MB` VRAM, `used = all`, `unused = 0` |
| resource | `8.5-10 MB` (incl. `.ydr` modified vanilla ground ~4.8 MB), Lua `0.00ms` |
| entities | 167-225 (`flags = 32`), non-shadow 68-74%, 16-17 embedded lights `maxLightOv = 3` |

## 8. Receiving pictures from the owner

Each in-game picture = 1 bug: crop to the spot, scan that XY box across every `.ydr`/`.ymap`/`.ybn` (entity name, texture, Z range) until the source file is found, fix at the source, then add a counter to a QA stage so the bug cannot return. After delivery tell the owner to restart the server and clear client cache when `.ytd`/`.ydr`/`.ybn`/`.ymap` changed
