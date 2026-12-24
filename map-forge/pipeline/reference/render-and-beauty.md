# Textured renders, the prop catalogue and the beauty checklist (ref)

## Render

`python -I scripts/map_render.py <build dir> [--cluster NAME] [--views oblique,eye,night,top] [--frame 30]` renders a
map_build output with real GTA V textures: every game and live-server model within 90 m (server ymaps and models replace
the game's copies), the new entities, sky and sun, a night view with the models' own lamps, and an eye-level camera
1.7 m up with a clear line of sight to the new entity (five sight lines tried). Output `<build>/render/<cluster>/sheet.jpg`
+ `render.json` (`missing_models` must be empty) + `report.json`. Models, textures and the area's entity list are cached
per name in `%LOCALAPPDATA%/infrontofx/maprender/cache`, so a second render of an area runs no CodeWalker (oblique 60 m:
9-27 s; first run 55-89 s). A model that cannot be read is listed once in `cache/missing.json`; `EZ_RENDER_RETRY=1`
retries. Label "render ไม่ใช่ภาพในเกม". Approximate: GTA shaders (spec, detail, tint, parallax, wind), decals, vertex AO,
wetness, sky and weather, LOD. Not drawn: MLO interiors (use `mlo_render.py`), water.xml water, peds, vehicles. Night is
the weakest view: street-lamp distant lights are not drawn.

Added in ref:
- `--cams cams.json`: fixed cameras, each written to `cam_<name>.png`. One entry:
  `{"name": "store", "eye": [x, y, z], "target": [x, y, z], "lens": 22, "time": "day"|"night", "caption": "..."}`.
  `--views none` renders only these. After moving a piece, move its camera too: a camera left behind can stand inside a wall.
- `--snow`: white on upward faces, for a snow theme. It is a picture effect only; in game the snow depends on the weather.
- A build's own models and textures are dropped from the cache when the `.ydr`/`.ytd` is newer, so a rebuilt kit shows at once.
- What-if world: `EZ_MAP_SNAPSHOT_PTR=<latest.json>` makes the renderer read a copy of the snapshot instead of the live one (an old map
  left out, a file swapped). Give the copy its own folder name and use the same files as the spec's `world`. Example:
  `<WORK_DIR>/job-white/clean_snap.py`, `render5.sh`.
- `<build>/hide.json` `[{"model", "pos"}]` takes base-game props out of the picture. Their trunks and posts may be baked into the area's
  `.ybn` as capsules and boxes (`#prim` in the gate): hiding only the model leaves invisible walls in game. ref: 536 of them in
  `hei_ch3_12_17.ybn`; `clear17.py` writes a copy without them.
- A closed base: `seal.py` there walks a 0.6 m person from outside to the middle with the gates shut. Run it once with a gate leaf removed; it must then say OPEN.
- `missing_models` not empty: the render leaves a hole there. Look up the row's scale and the archetype's box first (ref: one
  row was scaled 19.8 times, a 10 x 6 x 10 m box on the new building). Then check whether any live file name hashes to it, with
  other archetypes of the same .ytyp as the control. No file = nothing to draw; say it was not confirmed in game.

## Catalogue

`python -I scripts/map_catalog.py search "<words>" --max-size <m> [--cat bench|lamp|planter|tree|plant|fence|barrier|sign|bin|umbrella|seat|table] [--source server] [--props]`
(0.24 s over 160,208 rows: 159,375 base-game archetypes + 833 server models), then
`map_catalog.py sheet "<words>" ... --out x.jpg` for a textured contact sheet (thumbnails cached). Run
`map_catalog.py build --refresh` after a new snapshot. Categories are guessed from names: add `--cat` to drop bench
grinders from "bench". Base-game rows from DLC packs newer than the server's build 3095 (mp2024_01 onward, 3,762 rows)
are hidden: clients do not have them (ref placed an `m25_2_` planter that never showed). `--source newdlc` lists them.
Not covered: archetypes that newer builds moved into `update.rpf` itself carry no pack name and still show.

## Beauty checklist (grade every sheet with it before anyone sees it)

1. The new piece sits on the ground at eye level: no gap, no sinking, base not hidden by a bush.
2. Its scale matches people (1.7 m eye line), benches, kerbs and doors next to it.
3. Colours and materials match the area (Rockford white plaster, casino orange and dark trims) and look deliberate.
4. It blocks no path, doorway, parking bay, kerb ramp or sight line to a sign.
5. It faces where people come from: front towards the main walkway or road.
6. It follows the area's grid: parallel to kerbs or walls, evenly spaced, not crooked.
7. It reads at a distance (oblique view): its silhouette is not lost in palms or clutter.
8. At night it is lit or glows on purpose and does not sit in a black hole.
9. Plants and props come from the catalogue in the area's style, not random fillers.
10. Nothing floats, clips or doubles an existing prop (top view against the gate's overlap result).
11. The view still reads as GTA V: textures load, nothing grey, `missing_models` empty.
