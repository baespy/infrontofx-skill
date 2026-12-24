# Road joining the map (ref)

`python -I scripts/map_road.py road.json [--mutations] [--no-build] [--no-render]`

road.json: `name`, `out`, `target` {x, y[, z]}, `world` (snapshot CSV), `textures` (CC0 diff + nor_gl prefixes for
asphalt, kerb, walk, skirt_sand, skirt_grass) and `cfg` (`hide_ok` patterns for small props that may be hidden, limits).
Example: `<WORK_DIR>/job-mapkit/road/road.json`.

- **Join:** found from the game's own vehicle path nodes, measured on base-game collision with materials (`road_kit.cs`).
  Sealed roads come before tracks; off-road and boat routes are never used. Candidates are tried shortest first until one
  passes the whole gate. ref: the nearest tarmac road needed more than 150 m of ramp, so it joined a named 2-lane
  sand track (Procopio Promenade node 911:334) and ran 146 m (a 9.9 m drop at <= 8%).
- **Build:** centreline + 8% profile over the terrain; carriageway, kerb returns, kerbs, sidewalks, embankment and paint
  as chunks of at most 45 m through prop-pipeline, one collision .ybn per chunk (TARMAC, CONCRETE, PAVING_SLAB,
  SAND_COMPACT, MAP_DYNAMIC), a ymap with street lights, a path file and four renders (join, top, driver, overview).
- **Gate (exit 0 only when it passes):** seam step and angle (ref: step 0.001 m, heading 0.14 deg), grade (7.8%), cross
  slope, radius (29 m min), no terrain poking through, clearance to live objects up to 4.5 m, every file read back,
  collision = visual (0.020 m). 4 mutations: moved join, 15 cm step, too steep, road through a building.
- **Props in the way:** small base-game props go to `hide_props.json` / `hide_props.lua` (a CreateModelHide client
  script). They stay visible until a resource ships that script.
- **NPC traffic:** car AI paths are `nodes<area>.ynd`. FiveM can stream one, but it replaces the WHOLE base-game area
  file; no native adds nodes at runtime. `road_ynd.py` keeps all base nodes and adds the new ones linked to the join
  node. Not proven in game; a dead-end spur makes traffic turn round. Check read-only on the box that no live resource
  already streams the same `nodes<area>.ynd` (the snapshot does not hold .ynd files).
- **Traps:** never `Save()` a cache-loaded YndFile (it drops the links), go through the XML. Street lights are fragment
  models: use their archetype box, not their mesh. An almost flat normal map fails prop-pipeline's DirectX check (the
  kerb ships without one). Every chunk embeds its own textures (21 MB); a shared .ytd would cut that about 4x.
- Proof: `<WORK_DIR>/job-mapkit/road/build/` (gate.json, mutations.json, render/*.png). 181 s with mutations.
