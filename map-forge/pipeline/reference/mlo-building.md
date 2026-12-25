# MLO building

`python -I scripts/mlo_building.py <out>` builds the test showroom (14 x 10 m, 4.2 m ceiling, two rooms); for your own
building use `python -I scripts/map_mlo.py spec.json --mutations` with `shell.parts` (spec keys in map_mlo.py's header).

- **Shell = several drawables:** the exterior in limbo plus one per room, each attached to its room. `mlo_shell.py` builds
  them headlessly (Blender + Sollumz): tiled CC0 PBR on `normal_spec.sps` (diffuse, DirectX normal, spec from roughness),
  `glass_pv.sps` with a DXT5 alpha texture, embedded DDS with full mips.
- **Portals** have `kind` door or window. Windows are portals too (real MLOs do that so you can see in and out) and lie in
  the glass plane. Doors are entities with `portal: <name>` (base-game `v_ilev_csr_door_l/r`).
- **Rooms** carry a timecycle that exists in the game: `map_mlo.py tcmods` lists the 1,098 names from the game's 41
  timecycle XML files (`int_carshowroom` is what the base-game `v_carshowroom` uses).
- **Gate** (`mlo_gate.py`, on top of map_mlo's read-back gate): timecycle names exist; textures power of two, with mips,
  embedded, every material read back; normal maps DirectX; glass only in window portals; window glass fills the opening
  and no wall is in it; door open in the ydrs and in collision; floor through each door; floor walkable per room with the
  right room id (100% of a 0.5 m grid in an earlier job); site check against real ground (whole footprint, plinth reaches the
  ground, floor 0 to 0.6 m above it, nothing else in the footprint). 15 mutations; a showroom passes 86/86 hard checks.
- **Render:** `mlo_render.py` makes a sheet (exterior day, through the door, inside, top cut-away). Label it as not
  in-game. Base-game props inside are untextured there; `map_render.py` draws exteriors with real textures.
- **Traps:** CodeWalker prints unknown archetype names as hashes, so map them by joaat (the test parts were placed
  2.3 m too high until then). A collision floor coplanar with the plinth top takes the wrong room id: build one walkable
  surface per spot. Ground on the Paleto beach plateau is 0.8 to 2.6 m, not the -1.6 m further toward the sea.
- **Only the game proves:** occlusion through portals, timecycle look, light bake, door physics, LOD.
- Proof: `<WORK_DIR>/job-mapkit/mlo_building/` (`renders/sheet.jpg`, `build/gate.json`, `report.json`).
  Full run 745 s on a loaded PC (archetype lookup 631 s; 13-27 s when idle).
