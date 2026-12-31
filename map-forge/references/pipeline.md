# Map Forge Pipeline (Blender 4.2.3 + Sollumz 2.9 + PyMateria GEN8)

Technical manual from `.blend` structure to the FiveM `stream/` package, plus a checklist of every point that tends to break in the real game.

## 1. Per-piece `.blend` file contract (`.ydr` Contract)

1. **File name = main mesh name:** `<id>.blend` must contain a mesh named `<id>` (`[a-z0-9_]`, lowercase only) with Transforms applied (`location=(0,0,0)`, `rotation=(0,0,0)`, `scale=(1,1,1)`)
2. **Origin at the real placement floor (`z = 0`):** the point that touches the walk floor is at `z = 0.0` (for a main sky island plaza the main walk level is at `z = 0.0`; base structure/beams under the island may extend down to `z < 0` as needed, so prop and warp coordinates are easy and 100% accurate)
3. **Mandatory RAGE attributes:**
   - UV Layer named **`"UVMap 0"`** (World-Scale Tiled UV, 1 UV unit = 1.5–3.0m)
   - Vertex Color Layer named **`"Color 1"`** (`BYTE_COLOR`, `CORNER`), set per the `#FF00FF` rule + Cycles AO in `shaders-lighting-vcol.md` (never leave empty, otherwise colors go wrong or pitch black by day)
4. **Custom Properties on the Material (read automatically by `export_map.py`):**
   - `map_forge_shader` (or `prop_forge_shader`): `.sps` name such as `"normal_spec.sps"`, `"default.sps"`, `"emissive.sps"`, `"emissivenight.sps"`, `"glass_env.sps"`, `"cutout.sps"`, `"water_fountain.sps"`
   - `map_forge_bumpiness` (default `1.0`)
   - `map_forge_spec_int` (default `0.25`)
   - `map_forge_spec_falloff` (default `40.0`)
   - `map_forge_spec_fresnel` (default `0.85`)
   - `map_forge_emissive_mult` (default `2.0`)
   - Name image nodes in the Shader Tree `"DiffuseSampler"`, `"BumpSampler"`, `"SpecSampler"` (or `"DetailSampler"`) so the converter binds them to Sollumz shader nodes automatically
5. **Custom Properties on the main Object (`root["map_forge"]` or `root["prop_forge"]` JSON string):**
   - `"collision_material"`: e.g. `"CONCRETE"`, `"WOOD_SOLID_MEDIUM"`, `"METAL_SOLID_MEDIUM"`, `"STONE"`, `"GRASS"`, `"GLASS_SHOOT_THROUGH"`
   - `"lights"`: (optional) list of lights to embed into `Drawable.lights` directly (format in `templates/map-spec.example.json`)
6. **Separate collision boxes (`<id>_col_0`, `<id>_col_1`, ...):**
   - clean mesh with no non-manifold or zero-area triangles, normals pointing outward (`recalc_face_normals`)
   - walk floors and stairs must match the real floor level (difference `< 0.02m` at warp points and walkways)
   - small decorations or low fences need no detailed mesh; use clean box/slab colliders

## 2. Shared `.ytd` & PCA DXT1/DXT5 Compression

- **Pack every texture into one `.ytd`** (e.g. `<map>_tex.ytd`) and set `node.texture_properties.embedded = False` in every `.ydr`
- **Set `hdTextureDist = lodDist` in `.ytyp`:** stops the game dropping mips into a blurry image when players stand 20–40 m away
- **DXT1 vs DXT5:**
  - All opaque surfaces (`Diffuse`, `Normal`, `Spec`) encode as **DXT1 (BC1, 4 bpp)**: half the VRAM of DXT5 and very sharp with PCA endpoint fitting (`dds_codec.py`)
  - Use **DXT5 (BC3, 8 bpp)** only for sheets with real transparency (`decal`, `cutout`, `glass_env`, `emissive_alpha`) with 8 rounds of RGB bleed to prevent black edges around lettering
- **DirectX Normal Flip:** files ending `_n.png` get the green channel flipped (`G = 1.0 - G`) before every `.dds` encode

## 3. Dual Collision System (prevents players warping and falling from the sky, 100%)

Sky Maps or Custom Islands floating high in the air (`z = 200..800m`) often have the problem of **players warping in before the prop entity finishes streaming collision and falling to the ground**. The production fix is **Dual Collision**:

1. **Embedded Collision in `.ydr`:** embed `BoundComposite -> BoundGeometryBVH` in every `.ydr`
2. **Static World Collision (`.ybn`):** combine all collision boxes of walkable structures (in real world coordinates `origin + item["pos"]` rotated by `yaw_deg`), split by collision material (`CONCRETE`, `WOOD`, `STONE`, `GRASS`), then export as a single `<map>_col.ybn` file
3. **Bind `.ybn` in `.ymap`:**
   - `md.content_flags = 1 | 64` (= `65`, i.e. `HAS_ENTITIES_HD | HAS_PHYSICS`)
   - `md.physics_dictionaries = [CombinedHashString(ybn_name)]`
   - Check `CollisionFlags` of every child bound completely: `MAP_TYPE_MOVER | MAP_TYPE_WEAPON | MAP_TYPE_COVER | MAP_TYPE_VEHICLE`

## 4. YMAP rules, inverted quaternion and Extents

- **CRITICAL: GTA V YMAP Quaternion Convention:** GTA V stores entity quaternions in `.ymap` **Inverted (`q.inverted()`)** compared with Blender `Euler -> Quaternion`!
  - Writing to `.ymap`: `q_gtav = Euler((rx, ry, rz), "XYZ").to_quaternion().inverted()`
  - Reading back to verify: `q_raw = Quaternion((e.rotation.w, e.rotation.x, e.rotation.y, e.rotation.z))` then `q_raw.inverted().to_euler("XYZ")`
  - If you forget `.inverted()`, every asymmetrically rotated piece (pavilions, signs, benches) faces mirrored left-right!
- **Standard Entity Flags (CRITICAL: prevents the `Error GTA5_b3889.exe+93C0B2 — Pool Full, Size == 256` crash!):**
  - Use **`flags = 32`** (`FLAG_STATIC_PROP`) as the standard value for every entity (confirmed identical on all 4 real studio maps in `sadddsa`: `ubbu_airdrop`, `ubbu_afk`, `ubbu_mainschool`, `ubbu_warzone_freeforall`, which use only `[32]` or `[32, 33]`)
  - **Never** put bits `524288 | 1048576` (`flags = 1572896`) on ordinary entities in `.ymap`, because they reserve slots in the 256-size reflection/dynamic proxy pool, filling it at once when a map has 200+ entities near city/coast areas
  - `lod_level = ORPHANHD`, `priority_level = REQUIRED`, `parent_index = -1`
  - `ambient_occlusion_multiplier = 255`, `artificial_ambient_occlusion = 255`
- **Rockstar standard Collision `include_flags` (prevents static-vs-static broadphase noise):**
  - `type_flags` of static `.ybn` / `.ydr` use `MAP_TYPE_MOVER | MAP_TYPE_WEAPON | MAP_TYPE_COVER | MAP_TYPE_VEHICLE` (and `MAP_TYPE_HORSE`)
  - **`include_flags` must never have `MAP_TYPE_*` mixed in**: use Rockstar's canonical 17-flag mask (`PED_TYPE | RAGDOLL_TYPE | VEHICLE_BVH_TYPE | VEHICLE_NON_BVH_TYPE | OBJECT_TYPE | PLANT_TYPE | PROJECTILE_TYPE | EXPLOSION_TYPE | WEAPON_TEST | CAMERA_TEST | AI_TEST | SCRIPT_TEST | WHEEL_TEST | GLASS_TYPE | HORSE_* | FORKLIFT_FORKS_TYPE`)
- **Single-Sided Backface Culling on logo signs/posters (CRITICAL):**
  - Single quad sign sheets (`explicit_uvs`) **must not** go through `bmesh.ops.recalc_face_normals()`, because Blender flips an open sheet's normal inward, so it looks fine in Blender EEVEE (double-sided) but GTA V / CodeWalker backface-culls the whole sheet!
  - Separate `explicit_uvs` from `recalc_face_normals()`, enable `mat.use_backface_culling = True` in the preview render script and always check the outward vertex normal in `.ydr`
- **Anti-Jump Sky Barrier (prevents jumping off the sky edge, 100%):**
  - For floating map edges (Lobby / AFK / Sky Airdrop), make the visible guard frame only `1.2–1.3m` tall (or arena wall `14–16m`) but build an **invisible collision wall** `0.65m` thick from below the floor `-2.8m` up to `+14.0m..+24.0m`, corners overlapping tightly on all 4 sides + floor `2.75–3.35m` thick against warping through it
- **Multi-Arena Instancing (`arenas` in `map-spec.json`, lesson from `sadddsa/ubbu_airdrop`):**
  - For maps with several separately located arenas (e.g. 3 Airdrop zones GANG / FAMILY / CITIZEN 700m+ apart), model **only one set** of Hero `.ydr` + Shared `.ytd` + `.ytyp`, then set `"arenas": [...]` to export separate `<arena>.ymap` + `<arena>_col.ybn` per arena (loads only the arena the player is in, tight BVH, VRAM of 1 arena, and `inspect_map.py` checks every arena)
- **Extents Calculation:**
  - `entities_extents_min/max`: true world-space AABB of all entities (after rotating with `q`, not `q_gtav`)
  - `streaming_extents_min/max`: expanded on every axis by each entity's `lod_distance` so the game starts loading the map when players are 250–400 m away, and it must cover the warp point in X/Y/Z 100%

## 5. `_manifest.ymf` & `fxmanifest.lua`

- `_manifest.ymf` uses XML format `<CPackFileMetaData>` declaring `imapDependencies_2` linking the `.ymap` name to every `.ytyp` used (both our custom `.ytyp` and vanilla `.ytyp` such as `v_trees`, `v_bush`, `v_traffic_lights`, `v_fences`, `h4_prop_h4_ground_cover`)
- `fxmanifest.lua` uses a clean structure per `templates/fxmanifest.lua`:
  - declare `this_is_a_map "yes"`
  - declare `data_file "DLC_ITYP_REQUEST" "stream/<ytyp_name>.ytyp"`
  - **Never** put `.ydr`/`.ytd`/`.ymap`/`.ybn` files in `files { ... }` (FiveM loads the `stream/` folder automatically; list the `.ytyp` there as well as in `DLC_ITYP_REQUEST`: when a line is missing the model can stay undrawn while its collision is there)

## 6. MLO overview (buildings with interiors)

For buildings with interiors (e.g. hospital, council, casino):
- declare in `.ytyp` as `ArchetypeDefinitionMlo` instead of `ArchetypeDefinition`
- split `rooms` (`limbo` room index 0 always + each interior room) and `portals` (doors/windows linking rooms and linking `limbo` to outside)
- place interior decorations as `mlo.entities` bound to that room's `attached_objects` so the game does not render room contents when the player is outside the building
- set room Vertex Color `R` low (`20–70`) and use `G` (`100–200`) with `Drawable.lights` or the room's `timecycle`, so interior mood lighting is controlled independently of outside sun

## 7. Common errors and immediate fixes

| In-game / Export symptom | Cause | Fix |
| --- | --- | --- |
| warp up to Sky Map then fall to ground | no static `.ybn` or `content_flags` is not `65` | create static world `.ybn` + set `content_flags = 65` + add `physics_dictionaries` |
| outdoor map glows like plastic at night | Vertex Color `"Color 1"` channel `G = 255` | set outdoor `Color 1` to `R=ao, G=0, B=ao, A=255` (`#FF00FF` baseline) |
| floor/walls blurry and jelly-like | Smart-UV single atlas or forgot `hdTextureDist = lodDist` | switch to World-Scale Tiled UV + set `hd_texture_distance = lod_distance` |
| Normal Map grooves inverted (bumps look like dents) | Green channel not flipped to DirectX `-Y` | use `export_map.py` (flips `G = 1.0 - G` automatically for `*_n.png`) |
| Prop rotated wrong left-right | forgot `.inverted()` on the `.ymap` quaternion | invert the quaternion before writing and check round-trip with `inspect_map.py` |
| `h4_*` trees/shrubs do not appear in game | server on game build below 2189 or missing `.ytyp` in `_manifest.ymf` | add `h4_prop_h4_ground_cover` / `h4_prop_h4_trees` in `vanilla_ytyps` or switch to base game `v_bush` |
| Sollumz disappears in headless `-b` script | called `bpy.ops.wm.read_factory_settings(use_empty=True)` or passed `--factory-startup` | never pass `--factory-startup` when exporting; clear the scene with `bpy.data.objects.remove` instead |
| prop or tree pops in late, a whole row vanishes, a door stays shut | the model's own short distance, LOD order, flag 32 on a door | tables in `clean-yards.md` |
| map crashes `<<unknown pool>> Pool Full, Size == 256` | `e.flags = 1572896` set (`524288\|1048576`) or more than 200+ entities near a city zone + `MAP_TYPE_*` mixed into `include_flags` | use `e.flags = 32` on every piece, remove `MAP_TYPE_*` from `include_flags` and keep floating plaza entities `<= 180` |
| logo sign visible in Blender but gone/blank in CodeWalker & FiveM | `recalc_face_normals()` flipped the open quad's normal inward, so RAGE culls it (backface culling) | separate `explicit_uvs` from `recalc_face_normals()`, check outward normal in `.ydr` and enable `use_backface_culling = True` in preview |
| brand prop disappears seen from height/road | `lod_dist = 55m` too short, or prop resource starts after the map | `lod_dist >= 120m` and `ensure [prop]` before the map resource in `server.cfg` |
| original ground flickers through the new plaza, old signs/trees still show, invisible walls (maps on a city block) | vanilla content still there (ground, `patchday*` ymaps, collision of removed buildings) | per `city-parcel.md` section 3: cut and push down original ground, override both `hei_*` and `patchday*`, cut `.ybn` prims in the parcel |
| marker/interaction point floats or sinks | script coordinates use the old floor Z | raycast the new `.ybn` with `scripts/blender/probe_floor.py --points`, tolerance `±0.02m` |
| cream plaza blinding white by day | albedo sRGB `> 0.85` and high specular | albedo `0.74–0.81`, `specularIntensityMult <= 0.09` on matte stone |
| black dotted line across the plaza by day | thin `emissivenight.sps` strip on bright floor | delete the strip or hide it under stair nosing |
| `.blend` file does not open in 4.2.3 | saved over with Steam Blender 5.3 (`BLENDER17`) | always save source files with 4.2.3 (see `blender-live.md`) |

## 8. What has been proven (Live In-Game & CodeWalker Verification Log)

- **CodeWalker / FiveM Live Lessons (`billie_map_lobby` & `billie_map_afk`):**
  - Confirmed `e.flags = 32` + canonical Rockstar `include_flags` fixes the Pool-256 problem and lowers entities from 243 → 169
  - Confirmed `recalc_face_normals` on a single-quad sign makes it vanish in CodeWalker; separating `explicit_uvs` fixes it 100%
  - Confirmed the old `water_fountain.sps` values (dark `FogColor` + `SpecularIntensity=1.0`) look like a solid green square in CodeWalker; switching to the resort recipe + light pool floor + `core` PTFX (`client/fountain.lua`) made the fountain work in FiveM
- **City Parcel on `dt1_20` (V3-V8, build 3095):** 7 fix rounds from the owner's in-game pictures; every bug that reached the game was leftover vanilla content or script coordinates, not the new `.ydr`. Details and QA gates in `city-parcel.md`
  - Confirmed `patchday*` ymaps must also be overridden; sinking only `hei_*` leaves old billboards and trees visible
  - Confirmed cutting original ground triangles + pushing straddling edge vertices `-0.28m` fixes Z-fighting with `0` vertices breaking the original walls
  - Confirmed AVB (`type_flags 0x20`, `include_flags 0x020001C0`) blocks cars 360° while pedestrians pass
  - After changing `.ytd`/`.ydr`/`.ybn`/`.ymap`, restart the server and clear client cache, otherwise the owner still sees old files
