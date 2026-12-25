# Tool list

Start everything from the pack root: `node scripts/pipeline.mjs <map|prop|car|livery|tools> <script> <arguments>`. The header of each script holds its full options. A passed gate is not "finished": pictures from the running game (day, night, eye level, edges, every room) decide.

## Order of a map job

1. Real reference pictures, then a plan from above on real coordinates; the owner approves the plan before a build. Looks to pick from: `concept-forge/SKILL.md`.
2. `map_snapshot` (read only) of the live server, or point `world` at the files on this machine.
3. `map_find_spot`, then build pieces with the prop pipeline.
4. `map_build`, `map_area`, `map_mlo`, `map_road`, `map_lights`; `map_lod` for anything large.
5. The gate runs by itself; then `map_game_check check --stream <stream> --scene <scene csv> --live <snapshot>/files` with exit 0.
6. `map_render <build dir>` (real textures: day, eye level, night, from above) and the list in `pipeline/reference/render-and-beauty.md`.
7. On the test server: `.ytyp` in `DLC_ITYP_REQUEST` and in `files {}`, base-game interiors under the new building off with `DisableInterior`. Walk it, photograph it, measure FPS.

Before a map is switched off or deleted: `map_borrow <resources root> <resource>`; exit 3 means another resource uses its models or textures.

## Map

| Script | Does |
| --- | --- |
| `map_snapshot`, `snapshot_readback` | every live map file into `world_live.csv`; proves that each ymap reads back complete |
| `map_build spec.json` | spec to `.ymap`, read back, gate, preview |
| `map_gate` | readback, archetypes, ground, overlap, extents, names, txd |
| `map_game_check` | what the gate cannot see: registration, LOD order, reversed faces, ground poking through, open interiors, light enough and not too bright |
| `map_area area.json` | new ground: model, world collision, `.ytyp`, gate |
| `map_find_spot <world.csv> <model> x y --radius 30` | clear, flat places, nearest first |
| `map_mlo spec.json --mutations`, `mlo_building` | interiors: rooms, portals, entity sets, collision; `map_mlo demo <dir>` shows two rooms |
| `map_road road.json --mutations` | a road that joins the game's roads, with NPC path nodes |
| `map_lights lights.json --mutations` | lights in models and distant lights; ranges from game lights in `light_ref` |
| `map_lod spec.json` | LOD and SLOD chain, checked by `lod_gate` |
| `map_render`, `map_preview` | pictures with real textures; fast top and oblique sheet |
| `map_catalog search <word>` | props of the game and of the server |
| `ymap_entities` | raw entity list, repair of a split ymap (`fix`) |

## Prop

| Script | Does |
| --- | --- |
| `build_prop spec.json` | mesh or turnaround picture to checked `.ydr` + `.ytyp` and a sheet |
| `build_kit kit.json` | a whole modular kit; `kit_gate` checks the seams, `kit_txd` makes one `.ytd` |
| `turnaround`, `relief` | front, side and back pictures to a model with real depth |
| `texgen`, `textures`, `bc1`, `upscale` | textures and DDS; `upscale` needs a Real-ESRGAN model of your own |
| `cw toxml`, `cw frombin` | XML to binary and back through CodeWalker |
| `preview_ingame` | the prop placed in a game screenshot |

## Tools

`setup` builds the C# programs into the CodeWalker folder of the cache (Windows).

| Tool | Does |
| --- | --- |
| `YdrDump.exe <in.ydr>` | shaders, embedded and referenced textures. Its `GEOMETRIES` and `VERTICES` lines are not reliable: 0 does not mean empty |
| `ListYtyp.exe <in.ytyp>` | archetype names |
| `tools cw/merge-ytyp -Props <resource>` | all `.ytyp` in `_ytyp_source` into one file; the first of two equal names stays; writes nothing when the read-back count differs |
| `tools cw/build-ytyps <resources folder> --out <resource>/stream/<name>.ytyp` | one `.ytyp` for the whole server: takes `_ytyp_source/` of every resource and the streamed files of those that register them; `--dry-run` lists first |
| `YdrXmlTool.exe <cwDir> toxml` | `.ydr` to XML and back |
| `RpfGet.exe` | game files by area or name, read only |
| `flagscan.exe <cwDir> <root>` | collision flags inside `.ydr` files |
| `FixYft.exe <in> <out> <tmp>` | load and save a `.yft` again |
| `tools cw/ymapcheck -Dir <tree> -Gta <GTA>` | parents, archetypes, files that replace game files |
| `tools mapcol/make_ybn` | world collision with material per triangle and room ids |
| `tools mapcol/mapcol-proof`, `mapcol-cmp` | proves that the collision can be walked; compares old and new |
| `tools lightcheck/lightcheck` | night light on every surface that faces up; its limits come from one job, set your own |
| `tools lit-proof/leftout`, `leftwalk` | second opinion on places the light rule skipped |
| `tools declutter/...` | removes chosen street props of the game from the map: `run` (list), `inventory`, `summary`, `bake`, `decl_render`. Needs .NET 8 and Visual Studio Build Tools; expert job |

Extra Python packages: `lupa` for declutter, `torch` for `upscale`; `doctor` checks the rest.
