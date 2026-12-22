# Details (full text)

The golden rules with every number, original intro, step list, commands and tool catalog, moved here from `SKILL.md` on 2026-11-24. `SKILL.md` keeps the short Quick path. Machine paths are written as `<blender-4.2.3>` and `<project>`.

## Golden rules

Original heading: Golden rules of studio-grade maps (the 6 things that turn "junk/cartoon" work into professional work)

1. **Clear division of roles (Hero Shell 5-15% + Native GTA V Props 85-95%):** model `.ydr` yourself only for the main architecture (plaza floor, curbs, stairs, pavilion, roof, arches, brand signs, fountain); for trees, shrubs, flowers, street lamps, benches, bins, bollards and fences use **genuine GTA V props** placed in `.ymap` (realistic leaves, wind, street lights turning on automatically at night, and **0 MB extra VRAM**)
2. **Never use a Smart-UV Single Atlas on large plazas:** a 60-120 m plaza crammed into one atlas gets only ~10 px/m (looks like blurry/jelly plastic); use **World-Scale Tiled PBR** (`1 UV = 1.5–4.0 เมตร`) with `normal_spec.sps` (Diffuse + DirectX `-Y` Normal + Specular) for 250-500 px/m sharpness
3. **micro-swatch + Shared YTD technique keeps VRAM 0.6–5 MB:** flat colors/steel edges/trim use small `4x4`–`32x32` px swatches, tiled surfaces use `256x256` or `512x512` (max `1024x1024` only for the main logo or hero floor), encoded as **PCA DXT1 (4 bpp)** for opaque surfaces and **DXT5 (8 bpp)** only for alpha/decal sheets, packed into one `.ytd`
4. **RAGE Vertex Color (`Color 1`) separates day/night light (`#FF00FF`):** in GTA V channel `R` = daytime sky light (Natural Ambient + AO), `G` = artificial light at night (Artificial Ambient), `B` = Indirect/General AO. Outdoor walls/floors **must set `G = 0`** (base `(255, 0, 255, 255)` then multiply Cycles AO into `R` and `B`) so day has crevice shading depth and night is realistically dark without glowing plastic
5. **Real night lighting:** embed `Drawable.lights` lights (`POINT` warm / `SPOT` sign spot / 12-tri invisible emitter) with `time_flags = NIGHT` paired with GTA V lamp posts (`prop_streetlight_11c`, `prop_wall_light_15a`, `prop_ind_light_03c`)
6. **100% fall protection for Sky Maps:** Dual Collision: both embedded `BoundGeometryBVH` in `.ydr` and **Static World `.ybn`** in real world coordinates, bound in `.ymap` with `content_flags = 65` (`HAS_ENTITIES_HD | HAS_PHYSICS`) and `physics_dictionaries = [ybn_name]`

## Original intro

Build studio-quality FiveM maps that are **realistic, sharp, smooth at 144-200 FPS with the lowest file size/VRAM** using **Clean Hero Architecture Shell + World-Scale Tiled PBR + RAGE Day/Night Vertex Color + Embedded Lights + Native GTA V Prop Dressing**

All standards and budget numbers in this skill are engineering lessons from binary analysis of 12 production maps across 6 types (Sky AFK, Spawn Lobby, Airdrop/Warzone, Garage/Hub, Rebel/Outpost, Hospital/MLO). No mesh, texture or logo from other maps is in this skill

## Original step list

1. **Take the brief and pick an Archetype:** state the map type (Sky AFK / Spawn Lobby / Airdrop-Warzone / Garage-Hub / Rebel-Outpost / City-MLO), brand and color tone (e.g. `billie-ui` or `1nfx-ui`), world coordinates `(x, y, z)`, warp point/zone bounds and target budget from `references/studio-benchmarks.md`
2. **Concept images (before modeling every new map):** generate 2 views (Overview 3/4 + Player Eye-Level POV) for the owner to review and approve tone/layout before 3D modeling starts
3. **Write the map layout spec (`map-spec.json`):** copy `templates/map-spec.example.json` to `work/<map>/source/map-spec.json`, set `anchor` coordinates, list architectural pieces (modular or hero shell), GTA V prop positions from `references/gta-prop-catalog.md`, light positions `Drawable.lights`, and `vanilla_ytyps`
4. **Model the architecture and prepare PBR + RAGE Vertex Color:**
   - Model with Blender 4.2.3 CLI (saved as `BLENDER-v402` so both 4.2.3 and 5.3 can open it)
   - Build real architectural forms (posts, beams, floor mouldings, trusses, roofs, awnings, stairs, fences, planter edges), not bare boxes or cartoon blobs
   - Lay World-Scale Tiled UV (`"UVMap 0"`), set material shader + parameters per `references/shaders-lighting-vcol.md`, bake Cycles AO into `"Color 1"` keeping `G = 0` on exterior surfaces (or grade `G` only under lamps/indoors)
   - Create separate collision boxes `<id>_col_0` fitting the real floor level (tolerance `< 0.02m` at warp points)
5. **6-angle Visual QA:** render with Blender 4.2.3 or check live with Steam Blender 5.3 MCP per `references/blender-live.md`, at least 6 angles: Overview 3/4, Top-Down Layout, Player POV at warp point, Hero Structure Close-up, Seating/Walkway Detail, and Underside/Edge Check. Open and look at every real image before passing
6. **Export GEN8 binary game files:** run `scripts/blender/export_map.py` (without `--factory-startup` so Sollumz + PyMateria load) to get `.ydr`, shared `.ytd`, static world `.ybn`, `.ytyp`, `.ymap`, `_manifest.ymf` and a resource folder with `fxmanifest.lua`
7. **Full binary check:** run `scripts/blender/inspect_map.py` on folder `stream/` until `MAP_INSPECT_PASS fail=0`, checking: RSC7 header, FVF (`TEXTURE0`/`TANGENT0`/`DIFFUSE` R/G/B channels), YTD VRAM & mipmaps, YBN floor Z & CollisionFlags, YMAP `content_flags`/quaternions/extents, `_manifest.ymf`
8. **Deliver and QA in game:** place the resource (never touch/delete a resource with `.fxap` without owner confirmation), back up config before editing, and report clearly what was verified in Blender/PyMateria vs what awaits the owner's test on the real server

## Commands

```powershell
$blender = '<blender-4.2.3>\blender.exe'
$skill   = '<project>\.claude\skills\infrontofx\map-forge'

# 1. Export the whole map from map-spec.json + folder build/props/*.blend + build/textures/*.png
& $blender -b -P "$skill\scripts\blender\export_map.py" -- --spec work\my_map\source\map-spec.json --props work\my_map\build\props --textures work\my_map\build\textures --out work\my_map\my_map_pkg

# 2. Inspect and analyze any map binary (your own or a map in the project)
& $blender -b -P "$skill\scripts\blender\inspect_map.py" -- --dir work\my_map\my_map_pkg\stream --spec work\my_map\source\map-spec.json

# 3. Inspect only a stream folder (checks VRAM/tris/vcol/lights/YBN/YMAP budgets without a spec)
& $blender -b -P "$skill\scripts\blender\inspect_map.py" -- --dir work\my_map\my_map_pkg\stream --json work\my_map\build\inspect_report.json

# 4. Raycast .ybn: script coordinates/warp points, props on the ground, and a hole-free walk grid
& $blender -b -P "$skill\scripts\blender\probe_floor.py" -- --ybn work\my_map\my_map_pkg\stream --points work\my_map\source\points.json --ymap work\my_map\my_map_pkg\stream\my_map.ymap --grid -40,-40,40,40,1.0 --zlo 29.9 --zhi 30.9
```

## Tools

| File | Role |
| --- | --- |
| `scripts/blender/export_map.py` | automatic FiveM GEN8 map export from `map-spec.json` + `.blend` + `.png`: encodes the Shared `.ytd` (PCA DXT1/DXT5 + flips Normal G channel to DirectX `-Y`), converts PBR to Sollumz shaders (`normal_spec.sps`/`default.sps`/`emissive.sps`/`emissivenight.sps`/`glass_env.sps`/`cutout.sps`/`water_fountain.sps`), embeds `Drawable.lights`, embeds collision + builds Static World `.ybn`, creates `.ytyp`, `.ymap` (mixing custom + vanilla GTA V props), `_manifest.ymf` and `fxmanifest.lua` |
| `scripts/blender/inspect_map.py` | FiveM map binary inspection and analysis tool using PyMateria: checks RSC7, counts tris/geoms/FVF/`TANGENT0`/`DIFFUSE` (warns immediately if an outdoor map has `G > 40` or tris exceed budget), checks VRAM/mips/format of `.ytd`, checks floor Z and `CollisionFlags` of `.ybn`, checks `content_flags`/quaternion/streaming extents of `.ymap`, checks `_manifest.ymf` and summarizes `MAP_INSPECT_PASS fail=0` |
| `scripts/blender/probe_floor.py` | vertical raycast into `.ybn` with PyMateria: checks floor Z under script coordinates/warp points (`--points`, tolerance `tol`), props in `.ymap` on the ground (`NO_FLOOR`/`REAL_FLOAT`), hole-free walk grid (`--grid`) and summarizes `PROBE_PASS fail=0` |
| `scripts/blender/dds_codec.py` | vectorized PCA DXT1 (BC1, 4 bpp) / DXT5 (BC3, 8 bpp) DDS encoder with linear mipmaps, RGB bleed against black edges and unsharp mip |
| `scripts/blender/fetch_polyhaven.py` | search and pull CC0 textures from Poly Haven with Blender's Python (`--dry-run` view only), convert to the formats GTA V shaders need, and record a source manifest |
| `templates/map-spec.example.json` | map layout spec template (Sky Plaza + Vanilla Props + Embedded Lights) |
| `templates/fxmanifest.lua` | standard `fxmanifest.lua` template `this_is_a_map "yes"` + `DLC_ITYP_REQUEST` |

## Original reading table

| Task | Read |
| --- | --- |
| tris, VRAM, disk budgets, 6 map type structures, Single-Shell vs Modular vs MLO, Pattern E organic curved island plaza for brand prop sets, what makes a map look expensive vs cheap | `references/studio-benchmarks.md` |
| RAGE Shaders recipes (15 main shaders + real parameter values), RAGE Vertex Color (`#FF00FF`), DirectX `-Y` Normal, embedded lights `Drawable.lights` and 12-tri light emitter | `references/shaders-lighting-vcol.md` |
| field-tested genuine GTA V prop library (trees, flowering shrubs, street lamps, benches, fences, rocks, furniture), Z embed distances, `_manifest.ymf` and `h4_*` Cayo DLC cautions | `references/gta-prop-catalog.md` |
| Export/Collision/YMAP/YTYP/YBN/YMF/MLO pipeline, GTA V inverted quaternion, Shared YTD DXT1/DXT5, FiveM install and QA | `references/pipeline.md` |
| Using Blender MCP (4.2.3 vs 5.3 `BLENDER17`), `-LiteralPath` rule, 6-angle visual check checklist | `references/blender-live.md` |
| maps replacing a real city block: parcel survey, full-parcel footprint, clearing vanilla content (sinking props, `patchday*`, original-ground Z-fighting, SLOD, invisible collision), AVB against cars, script coordinate sync, multi-stage QA | `references/city-parcel.md` |
| free CC0 PBR textures and HDRI from Poly Haven: selection, converting Normal to DirectX `-Y`, roughness to spec, pow2 resize, DDS encoding, packing into Shared `.ytd` | `references/polyhaven-cc0.md` |
| hero pieces needing smooth curves (rounded plaza edges, curved stairs with rounded nosing, swept curved rails, arches, planters, organic islands) | infrontofx's `sculpt-forge` skill (file `sculpt-forge/SKILL.md` in the parent folder), then come back and export with `scripts/blender/export_map.py` |

## Original hard rules

- **100% original:** never copy mesh, texture, `.ydr`, `.ytd`, logos or layouts directly from another studio's map; only engineering principles and standard proportions may be used
- **Never touch `.fxap`:** never edit, delete or try to unpack any resource with `.fxap`. If a map change is needed where a `.fxap` resource already exists, tell the owner to move/disable it in `server.cfg` themselves
- **Report truthfully:** `MAP_INSPECT_PASS fail=0` and Blender EEVEE renders confirm file structure and initial look but are **not** a test on a real FiveM server; always tell the owner it has not been walked in game until the owner tests and confirms
- **Lua rules (for add-on scripts such as warp points/AFK zones):** write only per `../SKILL.md` of `infrontofx` (OOP module table, no comments, no file-level `local function`, 4 spaces, double quotes, trailing comma)
