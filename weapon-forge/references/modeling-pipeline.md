# Modeling Pipeline

## Tools on this machine

Run `scripts/doctor.ps1` before starting, because status can change. Latest check 2026-11-15:

| Tool | Status |
| --- | --- |
| Blender 4.2.3 (CLI & Export) | Present: `C:\Tools\blender-4.2.3-windows-x64\blender.exe` (used to save `.blend` in `BLENDER-v402` format, openable in both 4.2.3 CLI and 5.3 GUI: never save over `source/*.blend` as the 5.0+ `BLENDER17`!) |
| Steam Blender 5.3 (Live GUI + MCP) | Present: `C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe` with `bl_ext.lab_blender_org.mcp` (`localhost:9876`, how to run in `references/blender-mcp.md`) |
| `blender` MCP | **Present and ready (`READY`):** `<home>\blender-mcp\uv.exe` connects 26 tools (both CLI headless mode `*_for_cli` and Live GUI mode, full manual in `references/blender-mcp.md`) |
| Sollumz, PyMateria | **Absent** (use `scripts/blender/export_ydr.py` to compile RSC7 `.ydr`/`.ytd` directly) |
| CodeWalker | **Absent** (use `scripts/inspect-ydr.ps1` and `scripts/ptfx/ptfx.ps1` to inspect binary structure instead) |
| System Python, Node, ffmpeg, texconv | Not in PATH; use Blender Python (`bpy`) with PowerShell 5.1 instead (`python.exe` in WindowsApps is a Microsoft Store shortcut) |
| GTA V | Machine-dependent (if absent, take standard bone sizes and positions from `references/weapon-anatomy.md` and `validate_model.py`) |

The latest Sollumz is 2.9.0 (Aug 2026); per this release's manifest it needs Blender 4.2.0 or later, installed as an extension from `https://repo.sollumz.org/` ([install docs](https://docs.sollumz.org/getting-started/installation)). The add-on loads `szio` itself when enabled; `pymateria` is a Windows-only option requiring acceptance of the [Cfx agreement](https://static.cfx.re/PyMateria-License-Agreement.pdf) in preferences. Installing changes the owner's machine, so ask first

## lib_weapon_craft.py (main route: free sculpting of any form and style, from scratch)

For new skin sets of any style (no fixed preset needed), create a set-specific script at `weapon_<id>/source/build_<id>.py` and `import lib_weapon_craft as wc` (full manual in **`references/universal-sculpt-craft.md`**):

- **Free blade and hard-surface assembly:** `WeaponForge` + `lathe`, `loft`, `blade_loft(z0, z1, shape_fn, hollow_grind=...)` + `glow_spine_strip` (any blade shape: drop-point, tanto, katana, karambit, cloud-wave edge, wavy kris, crystal, through scythe), `extrude_poly_2d` / `extrude_loops_2d`, `tube_along_path(helix_points(...), aspect=...)`, `puffy_medallion`, `dangling_charm`, `sawback_row`, `rivet_row`
- **Organic and ornament 3D part sculptors (10 builders) + per-slot main chassis (3 builders):**
  * 3D ornaments: `sculpt_bow_3d`, `sculpt_wing_pair` (`angel`/`bat`/`butterfly`/`mecha`), `sculpt_horn_pair` (`oni`/`dragon`/`ram`), `sculpt_crystal_cluster`, `sculpt_crown_3d` (`royal`/`gothic`/`graffiti`), `sculpt_drip_collar`, `sculpt_tsuka_wrap`, `sculpt_animal_ears` (`cat`/`bunny`/`fox`/`bear`), `sculpt_flame_fin`, `sculpt_chain_links` (3D chain links truly interlocked along a curve)
  * Parametric per-slot chassis: `sculpt_knuckle_chassis`, `sculpt_pistol_chassis`, `sculpt_bottle_vessel` (automatically match `Gun_GripR`/`Gun_Muzzle` distances and `validate_model.py`)
- **Organic/smooth puffy (SDF):** use `forge.put_sdf_smooth(...)` to fuse parts with built-in OpenVDB VOXEL remesh, or sculpt mascot pieces/puffy letters with **`sculpt-forge`** and merge them with `forge.put_object(...)`
- **2D graphics (`DecalCanvas`, 21 methods) + symmetric materials (`MaterialKit`, 14 shaders) + full 7-slot export + `Kill.Prop`:** `DecalCanvas` (Pure-NumPy SDF with `aspect_v` correction, including `filigree_scroll`, `petal_scatter`, `tiger_stripes`, `circuit_traces`, `graffiti_drips`, `micro_barcode`, `rivet_seam_plate`, `edge_gleam_fade`), `MaterialKit` (front-back symmetric Dual-Softbox lighting + `flip_back=True`, including `pearl_iridescent`, `damascus_steel`, `quilted_grip`, `obsidian_veins`, `velvet_lacquer`, `glass_shell`), `ScreenCanvas` (`center60_max_alpha=0`), `finish_weapon(...)` and `finish_kill_prop(...)`

## forge_weapon.py (starter helper / reference)

```powershell
$b = 'C:\Tools\blender-4.2.3-windows-x64\blender.exe'
& $b -b --factory-startup --python-exit-code 1 -P scripts\blender\forge_weapon.py -- --spec spec.json --out DIR --samples 16
```

| Option | Effect |
| --- | --- |
| `--spec` | spec file, see `templates/skin-spec.example.json` |
| `--out` | output folder, `weapon_<id>\source` recommended |
| `--only poolcue,bat` | build only some slots |
| `--bake 1024` | bake textures for every piece, then switch to a single material |
| `--icons` | render `icon_<slot>.png` at 96×96, transparent background |
| `--no-sheet` | skip rendering the overview |
| `--focus 0.85,1.0` | zoom the overview into a height range of the piece (fraction 0–1), for tip detail |
| `--yaw 55` | rotate pieces about the long axis before render for a 3/4 or front view (knuckles always rotated an extra -90°) |
| `--ydr [DIR]` | automatically create `.ydr` (RSC7 v165) + `.ytd` (v13) + `.dds` (DXT5) into `stream/` (requires `--bake`), with Sollumz 2.6+ tags (`sollumz_drawable`, `Bound Composite` + `Bound Box`) in the `.blend` |

Outputs: `<id>_sheet.png`, `<model>.blend`, `<model>_d.png` + `<model>_d.dds` (if baked), `<model>.ydr` + `<model>.ytd` (if `--ydr`), `forge_report.json` giving tris and bbox

A full 7-piece set with bake takes tens of seconds on this machine, so many iterations are possible

## Sculpting loop

1. Write the spec, then run without bake
2. **Open `<id>_sheet.png` every time**; compare with the family DNA and the look check in `style-families.md`
3. Edit `style`/`palette` or add new pieces in `forge_weapon.py`, then rerun
4. Only once it settles, `--bake 1024 --icons`
5. Run `validate_model.py` on every `.blend` and fix until no FAIL. Decide Z-range WARNs piece by piece, e.g. a katana in the Bottle slot is intentionally overlong

```powershell
& $b -b --factory-startup --python-exit-code 1 -P scripts\blender\validate_model.py -- --blend model.blend
```

Forge output is **a base with correct scale and structure**, not yet promo-image finish. To continue by hand or by further script edits: relief carvings (Virgin Mary, full dragon), lettering, fine-detail stickers. The tris budget has lots left (forge uses about 1k–9k of 25k), so detail can be added

### Adding new parts

- Flat motifs: add in `motif_loops()` as coordinate loops -1…1; nested inner loops become holes
- Turned parts: `lathe([(r, z), ...], seg)`
- Strands/spirals: `tube(helix(...), radius)`
- Place on a shaft: `badge_on_shaft()`; place on a blade: `badge_on_face()`
- Put into the model with `forge.put(bmesh, key, matrix)`, `key` ∈ `primary secondary accent glow grip metal`

## clean_forge.py (for clean designer / Street-Arcade / Minimal work)

When the owner asks for a clean, street-arcade or minimal skin (`street_arcade`, `clean_lux`, clean `pop_arcade`), use `scripts/blender/clean_forge.py` with `references/clean-studio-craft.md` instead of `forge_weapon.py`:

```powershell
$b = 'C:\Tools\blender-4.2.3-windows-x64\blender.exe'
& $b -t 10 -b --factory-startup --python-exit-code 1 -P scripts\blender\clean_forge.py -- --spec spec.json --out DIR --preview --samples 24
& $b -t 10 -b --factory-startup --python-exit-code 1 -P scripts\blender\clean_forge.py -- --spec spec.json --out DIR --bake 1024 --icons --ydr STREAM_DIR --samples 32
```

- **Highlights:** straight slim `Poolcue` silhouette (`max_radius_xy <= 0.022 m`), compact designer `Bottle` knife (`bolster <= 0.044 m`), `1.4–2.4 mm` rounded cast edges, satin surface without messy noise, anodized gradient blade; supports switches `style.checker` (2×2 checkers), `style.sawback` (saw-tooth spine) and `style.hangtag` (hand-safe metal ball-chain tag), with a Pure-NumPy 2D vector SDF sticker engine (`GraphicCanvas`) with per-piece `aspect_v` correction (`<id>_poolcue_atlas.png` and `<id>_blade_atlas.png`), front-back symmetric lighting + flipped back UV so lettering is not mirrored, `1024` bake, paired `96×96` icon renders (`COMPONENT_SKIN_*` + `skin_*`), standard skeleton + Sollumz tags and `.ydr`/`.ytd` export in one command

## Hero Brick / Modular Stud sculpting rules and lessons from real models

Deep analysis of 29 reference image sets (`Downloads/weaponphoto`) and teardown of the old `weapon_lego/source/*.blend` structure found key lessons, mandatory for the `brick_modular` family and all modular sculpting:

1. **Avoid the radial stud poly trap around cylinders (`37,276-tri` Radial Stud Trap):**
   - *Actual problem found:* the old `w_me_lego_poolcue.blend` modeled the cue shaft with over 700 26-segment cylindrical studs around it, with bottom caps buried inside the model, reaching `37,276 tris` (over the weapon slot ceiling of `25,000 tris`)
   - *Hero Brick standard:* enlarge the block grid ~25% to **Hero Pitch `10–12 mm`** (stud diameter `6.0 mm`, height `2.0–2.2 mm`) so it reads at GTA V third-person distance; build cylinder studs with **10–12 segments, open bottom (`open-bottom cap`)**, only `20–36 tris/stud`, placed only on 1–2 hero ridge rows alternating with SNOT flat plates (`60–140` studs per piece total, comfortably in the `4,500–14,000 tris` budget)
2. **SNOT smooth grip zones (`Gun_GripR` & `Gun_GripL` Hand-Safe Zones):**
   - No studs, spikes or sharp fins within `±0.055 m` of `Gun_GripR` on every slot, and of `Gun_GripL` (`Z ≈ +0.29 m`) on `poolcue`. Use SNOT (`Studs Not On Top`) flat plates or a rounded-chamfer Technic grip so fingers do not sink through studs during hold and swing animations
3. **Block seam grooves (`0.8 mm` Seam Groove) and Cavity AO under `emissive.sps`:**
   - Servers favor `emissive.sps` to keep colors bright in all lighting, so adjacent same-color plastic plates with no shadow groove instantly melt into one flat mass at `3–8 m` and at far mip levels. Leave `0.6–0.8 mm` wide seam grooves (`seam groove` / `chamfer`) between blocks and always bake **Cavity AO `25–35%` darker** into `_d.dds` (every main line motif must be `>= 4 mm` wide)
4. **Recessed glow points (`Recessed Translucent Cores`):**
   - Do not just paint neon strips floating on the surface. Embed lights (`1×1 round plate`, clear energy core or light vents) `1–2 mm` deep into armor grooves or blocks so the opaque block edge crisply frames the light when bloom is on
5. **Check missing images, sync `Bound Box`, beware `glob.glob` and purge Orphan Datablocks before Export:**
   - In Python scripts, never use `glob.glob` directly on paths containing `[resources]` or `[weapon]` (because `glob` reads `[...]` as a character set, like PowerShell `-Path`); always use `os.listdir(d)` or `glob.escape(d)`
   - Run `get_blendfile_summary_missing_files_for_cli` (or check `bpy.data.images`) to prevent missing image paths like `//...\3433.dds`, which render bright purple
   - After every mesh shape change, recompute `<model>.col` size and position (`Bound Composite` → `Bound Box`) from real vertex coordinates (never leave `Bound Box.001` floating outside the model) and run `orphans_purge` per the contract in `references/bone-and-memory-safety.md`

### Six key lessons from real sculpting via Live Blender MCP (`LegoMocForge`, `weapon_lego` v4.5 Authentic Brick-Built Classic LEGO MOC Edition)

1. **`LegoMocForge` True Interlocking Shell-Voxel architecture (real LEGO bricks on the outer shell only):**
   - When the owner wants a weapon that looks **assembled entirely from real square LEGO bricks (`Authentic Brick-Built MOC`)**, never sculpt a smooth bar with fake studs stuck on. Subdivide a `3D integer stud grid` into staggered interlocking masonry bricks (`staggered running-bond`: `4×2`, `3×2`, `2×2`, `4×1`, `3×1`, `2×1`, `1×1`), **outer shell only (`outer-shell-only`)**, leaving the inside hollow to keep the whole piece within `< 28,000 tris`!
   - Use `gap = 0` with a **`45°` `chamfer` of `0.55 mm`** around every brick, giving a crisp `1.1 mm` V seam with **`zero light leaks`**, and no nested black block inside to poke out at corners
   - Automatically place **10-sided open-bottom (`20 tris/stud`)** 3D cylinder studs on every exposed step, setting **`stud_dir = -1`** for the LEGO bottle held at the neck (`Bottle` in `w_me_<id>_knife`) so studs on the shoulder and cap point naturally up toward the cap!
2. **Genuine classic gloss LEGO ABS palette with no sci-fi neon (`Pure Classic Glossy ABS`):**
   - For a classic toy-brick brief, no sci-fi neon lines (glowing blue `emit`); use only genuine bright glossy ABS colors: red `#dd1a21`, yellow `#fac80a`, blue `#0057a8`, white `#f4f4f2`, light grey `#a5aab0`, dark grey `#4c5157` and black `#1b1e23`, and pick archetypes matching the real slot (e.g. `Bottle` = LEGO bottle built of real bricks, `Poolcue` = cue built entirely of LEGO bricks)
3. **No spikes and no bloated blocks (`Anti-Spike & Anti-Blob Discipline`):**
   - Never add spikes, saw teeth, vampire fangs or trident heads, and never use several `chaikin` passes on square bricks (which bloats blocks into sausages). Use only sharp corner cuts (`0.55 mm` `45°` brick chamfer or `chamfer_poly_2d`), and keep `shape2d` inner hole lines from crossing the outer edge (`EVEN_ODD` fill inversion trap)
4. **`shape2d` Symmetric Extrude trap (`cu.extrude + cu.bevel_depth`):**
   - In Blender Curve 2D, `cu.extrude` plus `cu.bevel_depth` pushes thickness out on **both `+Z` and `-Z`** (`total thickness = 2 × (extrude + bevel_depth)`); when using it for a core frame, always budget thickness for both sides
5. **Fixing Z-Fighting around knuckle finger holes (`Knuckle` Ring & Brick Stepping):**
   - Step the thickness and radius of each finger-hole rim layer so no planes overlap (`zero coplanar Z-fighting`), with the SNOT smooth palm bar on the `+Y` side and the front brick stud plate pointing `-Y`
6. **Dual `Knife`/`Bottle` slot and grip center contract (`Dual-Slot & Grip Center Contract`):**
   - Keep the height of `w_me_<id>_knife` (e.g. LEGO bottle `Z ∈ [-0.058, +0.205] m`) passing `validate_model.py` (`fail=0 warn=0`) in **both slots** (`--slot bottle` and `--slot knife`), with the grip zone center `Z ∈ [-0.015, +0.025] m` exactly at `(0, 0)`

## Importing external models (AI-generated 3D or bought)

Code forging suits a correctly scaled base. For promo-image-level detail use an external model. If the file has several weapons, use `split_ai_set.py` per the next section; if it has one, the same tool is still recommended because it previews the hand points before bake. `import_ai_model.py` suits a quick single-piece trial. If the model is tilted, add `--pca`

```powershell
& $b -b --factory-startup --python-exit-code 1 -P scripts\blender\import_ai_model.py -- --src bottle.glb --slot bottle --id onikage --out DIR --tris 14000 --bake 1024
```

| Option | Effect |
| --- | --- |
| `--slot` | `poolcue` `bottle` `machete` `knife` `bat` `knuckle` `revolver`: sets orientation, length, grip point and default tris budget |
| `--length`, `--grip` | Override target length (m) and grip position (fraction from the butt). Defaults match the slot's real size. If the shape differs from the slot, e.g. a katana in the Bottle slot use `--length 0.8 --grip 0.33`, or a karambit `--length 0.2 --grip 0.4` |
| `--flip` | Swap ends (melee rotates about X, guns about Z) |
| `--rot x,y,z` | Extra rotation (degrees) after axis alignment |
| `--pca` | Align main axis with Principal Component Analysis (SVD) for models tilted in the file |
| `--strip-islands 0.04` | Delete small floating pieces (fraction of total volume) before merging meshes; `0` disables |
| `--bake-mode lit|color` | `lit` (default) converts PBR Principled BSDF to a 3-point studio + Fresnel rim + AO before baking `EMIT`; `color` keeps color only |
| `--tris`, `--bake` | tris budget and texture size (use 2048 for very fine detail) |
| `--ydr [DIR]` | Create `.ydr` + `.ytd` + `.dds` directly after bake |

Script steps: import, merge meshes, align axes by bounding box (melee longest=Z, knuckle thinnest=X longest=Z, gun longest=X), scale, put the grip point at origin (guns put the muzzle at x=0.245), decimate, bake color from the fine mesh onto new UVs, add skeleton, save `.blend` + sheet + icon. Output names match forge, so `new-skin.ps1` can follow

Limits tested and not yet tested:
- Tested: a GLB simulated from forge's own katana, rotated and scaled 3x (direction, size, grip and color were correct)
- Not yet tested with a real AI file: head/tail direction cannot be automatic; check the sheet and add `--flip` if reversed. Multiple materials or unusual textures may need adjustment
- `--bake-mode lit` (default) bakes studio light into the texture; `color` keeps color only
- `--strip-islands` does not weld vertices before counting islands, so on GLB it also deletes scraps along UV seams (tested on a GLB karambit: removed 465 islands, 989 of 194,619 tris in total). If holes appear in the model, add `--strip-islands 0`
- Check the commercial-use rights of the model obtained before putting it on the server

## Splitting AI models into weapons (`split_ai_set.py`)

Works on files holding a whole weapon set or a single piece; accepts glb, gltf, fbx, obj

Tested with a real Tripo FBX of the ONIKAGE set (2 million tris, 7 pieces) in every mode, about 2 minutes for the whole set, and with a single-weapon GLB cut from that set. Never yet held in game, and never tried a GLB straight from an AI service

```powershell
$t = '.claude\skills\infrontofx\weapon-forge\scripts\blender\split_ai_set.py'
& $b -b --factory-startup --python-exit-code 1 -P $t -- --src set.fbx --out DIR --mode inspect --id myset
& $b -b --factory-startup --python-exit-code 1 -P $t -- --src set.fbx --config set.json --out DIR --mode preview
```

| Order | `--mode` | What you get | Action |
| --- | --- | --- | --- |
| 1 | `inspect` | Piece list, `overview_front.png` with numbers (+X right, +Z up), `overview_top.png`, `set.draft.json` | Match numbers to weapons. Fewer than the weapon count means pieces are stuck together: regenerate |
| 2 | edit config | | Copy the draft to `weapon_<id>/source_ai/set.json`; full example is `templates/ai-set.example.json` |
| 3 | `preview` | `preview_front.png`, `preview_side.png`, not yet baked | **Always look.** Red dot is `Gun_GripR`, blue dot is muzzle or left hand, white dot is origin. Adjust `grip` so the red dot sits mid-handle (not at the sword guard or knife bow) |
| 4 | `final` | `.blend`, `_d.png`, `_d.dds`, `_sheet.png`, `icon_<name>.png`, `fit_report.json` (and `.ydr`/`.ytd` with `--ydr`) | `--only a,b` redoes specific pieces; `--ydr STREAM_DIR` compiles straight into `stream/` |
| 5 | `sheet` | `<id>_set_front.png`, `<id>_set_back.png` | Compare with the family DNA on both sides (main color, repeated motif, charm must show across the whole set) |
| 6 | `zoom` | `zoom_<name>.png`, left is high-poly, right is the result | `--zoom name,z0,z1,yaw` to tell whether a mark is original or from the bake |

Then run `validate_model.py` and `inspect-ydr.ps1` on every piece with a weapon slot. **Never run `forge_weapon.py --ydr` over `stream/` after splitting AI models with `split_ai_set.py`**, because it overwrites the AI models with procedural ones! Also recommended: copy `.blend`, `_d.png`, `icon_*.png` from `source_ai`/`source_tripo` into `source/` so they match

| Config key | Meaning |
| --- | --- |
| `id` | Set name, used to name models `w_me_<id>_<name>` |
| `grade` | `black`, `gamma`, `red` post-bake color adjustment; `false` disables. For non black-red sets lower `black` and set `red` to 0 |
| `name` | File name, default is `slot`; name bonus pieces yourself, e.g. `scabbard` |
| `slot` | Sets axes, prefix, skeleton and defaults |
| `center` | Center point from inspect; required when the file has several pieces |
| `main` | Rough direction: melee toward the tip, gun toward the muzzle, knuckle along the finger row |
| `sec` | melee toward the edge (becomes +X), gun upward (becomes +Z), knuckle toward the finger rings (becomes +Y) |
| `range` | Compute the axis from this range only, 0 is butt, 1 is tip; e.g. a katana uses `[0, 0.3]` so the grip is straight |
| `fixed` | Use `main` as-is, for curved shapes whose axis cannot be computed, e.g. karambit |
| `flat` | Lock rotation by the thinnest side; on for flat weapons, off for round shapes |
| `length`, `grip`, `tris`, `bake` | Length (m), grip as fraction from the butt, tris budget, texture size |
| `tassel` | Guns only: shrink the under-grip charm by ratio |
| `light` | Bake light direction, normally not needed |

Values that worked from ONIKAGE, checked only from renders and marker dots, not yet held:

| Shape | slot | `length` | `grip` | `tris` | `bake` | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| Dragon-head staff | poolcue | 0.95 | 0.20 | 24000 | 2048 | `range [0.2, 0.8]` measures the shaft only; both hands on the grip pattern |
| Katana | bottle | 0.78 | 0.155 | 20000 | 2048 | Grip mid cord-wrapped handle (tsuka) below the giant-mask guard |
| Long-grip sword | machete | 0.52 | 0.165 | 18000 | 2048 | Grip mid finger grooves on the handle (not at the knife bow) |
| Karambit | knife | 0.28 | 0.28 | 16000 | 1024 | `fixed` along ring to guard; grip mid finger groove above the ring |
| Horned knuckle | knuckle | 0.20 | - | 16000 | 1024 | Length includes horns; default 0.15 is too short |
| Pistol | revolver | 0.34 | - | 22000 | 2048 | `range [0.45, 1]` measured from the slide; align the grip to `Gun_GripR` |

Things actually encountered during the work:

- **AI places weapons tilted like the source image:** aligning by bounding box tilts wrongly, so this tool computes the axis from the shape and uses `main`/`sec` for direction
- **GLB splits along UV seams:** glTF must split vertices along seams; splitting pieces directly breaks into hundreds of parts, so always weld coincident vertices first
- **Guns with ornaments:** do not position a gun by the model's highest point, horns would skew it; position by the barrel. If horns or tassels make the vertical longer than the gun, `validate_model.py` FAILs: fix the model, not the checker
- **Swords/knives in the `bottle` or `knife` slot must not exceed `zMax = 0.45` (recommended `0.32–0.36` m):** if a katana sculpted or pulled from AI goes into `bottle` at full `0.78` m, the blade is nearly twice the reference knife (`flood_bite_knife.ydr`, `Z = -0.053..0.295`). Keep the grip and guard (`tsuba`/`habaki`) proportions 1:1:1, then shrink only the `Z` axis of the blade above the collar (`z > +0.098`) so the tip lands around `zMax = 0.26..0.30` (total length `~0.32` m)
- **Baking color only looks flat:** the server shader is emissive and takes no light, so bake COMBINED under gradient lighting to store metal, gloss, normal map and crevice shadows into the texture
- **Pale colors after bake:** black goes grey and red goes pink; `grade` fixes this. The red booster must protect gold shading, or gold turns red
- **About 25% empty UV:** smart project alone wastes space, so follow with CONCAVE `pack_islands`
- **`Object.bound_box` keeps a stale value** after `mesh.transform`; compute from real vertices
- **Do not set image paths as `//`** before saving the `.blend`: the renderer cannot find the image and shows purple
- **Timestamps in Tripo files may be ahead of the machine** because zip stores time in the server's zone; do not compare file times to check cache
- **`[1nfx]` in PowerShell:** `-like` and `-Path` treat brackets as wildcards; use `-LiteralPath` and `.StartsWith()`

## Materials and shaders

Surveyed from real items:

| Pattern | Skins using it | Traits |
| --- | --- | --- |
| Pure `emissive.sps` | elys, extreme, eclipse, halloween | **The server's main route**: constant brightness in all lighting, shadows painted into the texture |
| `emissive.sps` + `weapon_emissivestrong_alpha` | elys knuckle/machete, white_rabbit | Glowing parts split into another geometry |
| `default.sps` + `emissive.sps` | lego | Body takes normal lighting; glowing parts use a separate 64×64 DXT1 texture |

Textures found: mainly 1024×1024 DXT5, some 2048 DXT1, 64×64 DXT1 for flat colors; embedded in the `.ydr` or a separate `.ytd` named like the model. Latest figures in `server-catalog.md`

The FiveM community reports a ceiling around 16 MB per `.ytd`/model file, but [no official documentation was found](https://forum.cfx.re/t/recent-server-texture-issues/3384555). One weapon using 1024 DXT5 takes about 1.4 MB, far from the ceiling; use 2048 only when detail really needs it

Forge is designed to match the main route: every material is Emission that computes its own shading (AO, bevel, matcap), so renders match what `emissive.sps` will show, and baking uses `EMIT`

## From Blender to .ydr

Structure forge creates, compared with `weapon_lego/source/*.blend`, the only openable example:

```
<model>             Armature (Sollumz: Drawable)
├─ Gun_Root         Mesh, vertex group Gun_Root, UV "UVMap 0", color "Color 1"
└─ <model>.col      Empty Bound Composite → Bound Box (created automatically by attach_sollumz_hierarchy)
```

There are two routes (route B is proven by loading in a real FiveM server game, with the `crSkeletonData` crash bug fixed on 2026-11-12):

| | Route A: Sollumz 2.9 | Route B: `scripts/blender/export_ydr.py` |
| --- | --- | --- |
| Must install | Sollumz + PyMateria | Nothing |
| File writer | Cfx's `szio` and Materia libraries | Own code assembling the whole RSC7 file |
| Status on this machine | Not installed, so untried | Proven in real game; creates `.ydr` + `.ytd` + `.dds` passing `inspect-ydr.ps1` (`fail=0`) for every slot |

Route A is recommended once Sollumz is installed; route B works immediately without add-ons

### Route A: Sollumz

Based on the 2.9.0 source. Sollumz's [weapon creation](https://docs.sollumz.org/tutorials/creating-weapons-todo) doc page is still empty

1. Open `<model>.blend` (`forge_weapon.py` / `export_ydr.py` already set `sollumz_drawable`, `sollumz_drawable_model`, shader `emissive.sps` and `Bound Composite` → `Bound Box`)
2. Bind the texture to `DiffuseSampler` and enable Embedded. **It must be a `.dds` file**: Sollumz warns and does not embed PNG textures (see `ytd/ytdexport.py`). DDS comes from route B's `source/<model>_d.dds` or `texconv`
3. Export with Format = **Native** and Version = **Gen8 only**. Defaults enable both Native + CW XML and Gen8 + Gen9, which splits files into `gen8/` and `gen9/`. All 90 openable files on the server are RSC version 165
4. Put in `weapon_<id>/stream/`; the file name must match `<Model>` in meta

If running from script, the operator is `bpy.ops.sollumz.export_assets(directory=..., direct_export=True, use_custom_settings=True, target_formats={"NATIVE"}, target_versions={"GEN8"}, limit_to_selected=False)` (read from source, never run). Importing original `.ydr` uses `sollumz.import_assets`; with PyMateria it opens binary files directly, without it you need `.ydr.xml` from CodeWalker

### Route B: export_ydr.py

```powershell
& $b -b --factory-startup --python-exit-code 1 -P scripts\blender\export_ydr.py -- --blend source --out stream
```

Issues found and fixed:

- **In-game crash from `ChildParentIndices` (`skel+0x40`) and `ChildParentIndicesCount` (`skel+0x60`) (proven from a real crash dump, fixed 2026-11-12):** RAGE `crSkeleton::Update()` computes bone matrices in SIMD batches of 4 pairs (`4 × (child_u16, parent_u16) = 8 uint16 = 16 bytes` per depth level of the bone tree), and field `skel+0x60` stores the **`uint16` count (`= len(cparent_pairs) * 2`)**, not a byte count (`0x10` = `16 uint16` = 8 pairs = 32 bytes for 3-bone melee and 4-bone Poolcue; `0x28` = `40 uint16` = 20 pairs = 80 bytes for the 10-bone Revolver). The old version wrote only half the bone pairs but wrote `0x10`/`0x28` at `+0x60`, so `crSkeleton::Update()` overread into the adjacent `BoneIds` hash table, treated a 64-bit heap pointer as a bone index (`0..65535`) and wrote matrices out of bounds, crashing the game immediately when `crSkeletonData` loaded. The current code computes `num_cparent_u16 = len(cparent_pairs) * 2` directly, and `inspect-ydr.ps1` checks every pair
- **`phBoundBox` `MaterialId` at `+0x4C` (fixed 2026-11-12):** must be written as `uint32` (`<fffI`, value `55` or `69`) with `+0x5C` = `0`, not `float(mat_id)` (`0x428a0000`)
- **Bone count at `+0x5E` (fixed):** `build_skeleton_block` writes `<IIIHH` at `+0x50` so the bone count lands exactly at `+0x5E` (`01 00 <nb> 00` at `+0x5C`), matching `wm_elys_knife` and `w_me_lego_knife`
- **Prevent cumulative bloom (fixed):** `image_to_dxt5` checks `img.get("bloomed")` and sets `img["bloomed"] = True`, so reruns do not blur again
- **`RSC7 PageFlags` (`sys_flags`) overflow when `VertexBuffer + IndexBuffer` exceeds `2 MB` (found in `w_me_lego_bat` with `50,346` split-corner verts, fixed 2026-11-16):** when a model has so many sharp chamfer corners that `SysAlloc` grows `mem.buf` from `0x200000` (`2 MB`) to `0x400000` (`4 MB`), the old version precomputed `sys_flags` as only `0xA0000013` (`1 MB`) / `0xA0000014` (`2 MB`), so the decompressed size (`6 MB`) did not match `PageFlags` (`4 MB`), risking RAGE streaming memory overflow. The current `export_ydr.py` always computes `sys_flags = 0xA0000010 | (int(round(math.log2(len(mem.buf)))) - 17)` from the final `mem.buf` size before packing the RSC7 header (`1 MB` → `0xA0000013`, `2 MB` → `0xA0000014`, `4 MB` → `0xA0000015`, `8 MB` → `0xA0000016`)
- **Keeping `<model>_hi.ytd` paired with `<model>_hi.ydr` (fixed 2026-11-16):** if `stream/` already has `<model>_hi.ytd` and `make_hi` is on, `export_ydr.py` automatically rewrites `<model>_hi.ytd` as a `1024×1024` DXT5 11 mips dictionary matching `<model>.ytd` (does not delete it; deletes only with `--no-hi`)
- **Prevent `.001` Armature suffix and duplicate `Bound Box.001`:** in sculpt scripts, always rename the render mesh to `Gun_Root` (and `Gun_Root_high`) **before** calling `bpy.data.objects.new(model_name, arm)`, otherwise Blender appends `.001` to the Armature name and a junk `<model>.001.ydr` appears in `stream/`; call `attach_sollumz_hierarchy` only once per clean scene
- **180° knuckle (`Knuckle`) orientation and grip center coordinates:** when sculpting `knuckle` in code, build directly in world coordinates `(X, Y, Z)` (`X ∈ [+0.011, +0.033]`, SNOT smooth palm bar on `+Y`, 4 finger holes and flat striking stud plate pointing **`-Y`**). Beware the `to_yz` axis function that flips front-back `180°` if copied unchecked, and keep `Gun_GripR` (`Z ∈ [-0.035, +0.032]`) and `Gun_GripL` (`Z ∈ [+0.352, +0.472]`) stud-free with the center exactly at `(0, 0)`
- **Keep Cycles memory steady at `~80 MB` through a whole set:** after baking into a single image, immediately remove the procedural bake materials from the mesh and run `bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)`

Real reference values from the `weapon_lego` set **v4.5 Authentic Brick-Built Classic LEGO MOC Edition**, all 6 slots (`LegoMocForge` in `build_lego_showpiece.py`, real outer-shell LEGO bricks throughout, no sci-fi neon, sculpted and checked via Live Blender 5.3 MCP + saved in `BLENDER-v402` 4.2.3 format, Cycles `EMIT` bake → `1024×1024` DXT5 11 mips, passing `validate_model.py` and `inspect-ydr.ps1` with `fail=0 warn=0` on every file):

| Slot | Model (MOC archetype) | Tris / Geoms / Bones | Main size range | `.ydr` / `_hi.ydr` | `.ytd` / `_hi.ytd` (`1024×1024` DXT5 11 mips) |
| --- | --- | --- | --- | --- | --- |
| `Bottle` + `Knife` | `w_me_lego_knife` (Brick-Built LEGO Bottle) | `16,716` / `1` / `3` | `Z = -0.058 .. +0.205 m` (`stud_dir=-1`, passes both `bottle` & `knife`) | `820 KB` (`839,249 B`) | `484 KB` (`495,926 B`) |
| `Poolcue` | `w_me_lego_poolcue` (Full Brick-Built Cue Stick) | `18,198` / `1` / `4` (`+Gun_GripL`) | `Z = -0.142 .. +0.705 m` | `796 KB` (`815,360 B`) | `447 KB` (`457,469 B`) |
| `Knuckle` | `w_me_lego_knuckle` (Brick-Built Knuckle Duster) | `9,696` / `1` / `3` | `Z = -0.067 .. +0.067 m` | `683 KB` (`699,517 B`) | `479 KB` (`490,356 B`) |
| `Machete` | `w_me_lego_machete` (Brick-Built LEGO Broadsword) | `9,470` / `1` / `3` | `Z = -0.049 .. +0.439 m` | `679 KB` (`695,444 B`) | `460 KB` (`470,802 B`) |
| `Revolver` | `w_pi_lego_revolver` (4-Stud-Wide Brick Revolver) | `24,186` / `2` / `10` (`+Gun_Muzzle`,`WAPClip`) | `X len = 0.362 m, Z = -0.126 .. +0.067 m` | `993 KB` (`1,017,072 B`) | `459 KB` (`469,721 B`) |
| `Bat` | `w_me_lego_bat` (Brick-Built Baseball Bat) | `27,832` / `2` / `3` | `Z = -0.140 .. +0.575 m` | `1,114 KB` (`1,140,556 B`) | `474 KB` (`485,833 B`) |

### Checking the resulting files

```powershell
scripts\inspect-ydr.ps1 -Path stream\model.ydr -Slot knife
```

Every rule is measured from real files: tested against 90 openable `.ydr` files, 88 pass; the other 2 are `thunderxefx` effect props that are not weapons and have no skeleton
Some sets have `<model>_hi.ydr` as an identical copy for high detail (eclipse, lego, extreme poolcue); the elys set has none and works

## UV Animation

For scrolling patterns: a `.ycd` named `clip@<model>` paired with a `.ytyp`, registered with `data_file 'DLC_ITYP_REQUEST'`; see `weapon_white_rabbit` as an openable example
