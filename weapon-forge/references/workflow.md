# Workflow and tools (full text)

The original step list and the full tool catalog, moved here from `SKILL.md` on 2026-11-24. `SKILL.md` keeps the short Quick path. Machine paths are written as `<blender-4.2.3>` and `<home>`; `scripts/doctor.ps1` prints the real ones.

## Original step list

Before starting, run `scripts/doctor.ps1` and check `references/server-catalog.md` to avoid duplicate names and find similar skins that can be opened for study (important rule on Windows PowerShell: every command referencing a path containing `[resources]`, `[weapon]`, `[1nfx]` or `[core]` **must always use `-LiteralPath`**, and when copying folders with square brackets use `robocopy` or `[System.IO.File]::Copy` instead of `Copy-Item -LiteralPath "$src\*"`)

1. **Take the brief:** set name, wanted weapons, style; freely break the brief into **6 axes** per `references/universal-sculpt-craft.md` (use the 25 families in `references/style-families.md` only as inspiration and starting points, not a fixed preset menu)
2. **Write the spec:** copy `templates/skin-spec.example.json` to `weapon_<id>/source/spec.json`
3. **Check originality:** follow the "Original hard rules" section below
4. **Model:** (main path) write `weapon_<id>/source/build_<id>.py` importing `lib_weapon_craft.py` (or use `forge_weapon.py`/`clean_forge.py` as starters), run preview, view `<id>_sheet.png`, fix and rerun until settled, then `--bake 1024 --icons`. If interactive sculpting is needed, use Blender MCP per `references/blender-mcp.md`, and before every bake check with `validate_model.py` + the bone/collision-bounds contract in `references/bone-and-memory-safety.md`. If the owner already has an AI model, whether a single piece or a whole set in one file, use `split_ai_set.py` instead of code modeling, and view the preview before baking
5. **Particle:** first read `references/particles.md`, `references/vfx-weapon-field-study.md` and the memory ceilings in `references/bone-and-memory-safety.md`, then start from the closest theme (`scripts/ptfx/ptfx.ps1 themes` then `new -Theme <t> -Name <id>`) or write a design from `templates/ptfx-design.example.json`, tune the palette to the set, add the set's signature layer (set sheet, `glyph`, owner's image), run `ptfx.ps1 build`, read every `ERROR` `WARN` `NOTE` line, view `<dict>.preview.png` and `<dict>.sprites.png`, fix and rerun until timing, color and size are settled
6. **FX and linking files:** put the design in the spec's `fx.ptfx` (or `fx.theme` when using a theme directly, which also picks matching screen and sound presets), create screen frames with `lib_weapon_craft.ScreenCanvas` or `render_clean_screens.py` (7 styles) / `render_fx_assets.py` (enforce `center60_max_alpha = 0`), then run `scripts/new-skin.ps1` to get `.ypt`, full-screen images, separate hit and kill sounds, Lua, meta, SQL; view the output every time
7. **Export:** path A uses Sollumz; if not installed on this machine, ask the owner before installing. Path B uses `export_ydr.py`: first read the fix points in `references/modeling-pipeline.md`, then check with `inspect-ydr.ps1` until there is no FAIL
8. **Mandatory bone and memory gate (Mandatory Gate):** review the whole `.ydr` model, `.ytd`/`.ypt` files, meta (`<AttachBone>gun_root</AttachBone>` no more than 12 entries per block) and Lua code against every item of **`references/bone-and-memory-safety.md`** before importing into the server
9. **Integrate:** back up files then follow `references/integration.md`, run `scripts/check-skin.ps1` until no FAIL; after updating the skin in the server run `scripts/catalog-weapons.ps1` before handing to the owner for in-game QA

## Tools

| Script | Purpose |
| --- | --- |
| `scripts/blender/lib_weapon_craft.py` | **[Main path] universal sculpting library (Universal Bespoke SDK)**: `WeaponForge` + `put_sdf_smooth`/`put_object` (links `sculpt-forge`), `blade_loft` (`hollow_grind`) + `glow_spine_strip`, `extrude_poly_2d`/`extrude_loops_2d`, `tube_along_path`, 10 organic/ornament 3D sculptors (`sculpt_bow_3d`, `sculpt_wing_pair`, `sculpt_horn_pair`, `sculpt_crystal_cluster`, `sculpt_crown_3d`, `sculpt_drip_collar`, `sculpt_tsuka_wrap`, `sculpt_animal_ears`, `sculpt_flame_fin`, `sculpt_chain_links`), 3 main per-slot chassis (`sculpt_knuckle_chassis`, `sculpt_pistol_chassis`, `sculpt_bottle_vessel`), `DecalCanvas` (21 SDF methods), `MaterialKit` (14 symmetric shaders), `ScreenCanvas`, `finish_weapon` (all 7 slots) and `finish_kill_prop`, for sculpting weapons of any shape and style from scratch per `references/universal-sculpt-craft.md` |
| `scripts/blender/clean_forge.py` | Reference example script for clean designer / Street-Arcade / Motorsport / Mono (`poolcue` + `bottle`) |
| `scripts/blender/forge_weapon.py` | Build 7-slot models in 20+ styles from a spec (supports multi-edge 3D blades + blood grooves, 3D dragons, curved 3D Oni masks, Bottle/Knuckle/Revolver slot archetypes and `--ydr`) |
| `scripts/blender/render_clean_screens.py` | Create clean `1920×1080` RGBA screen frames in 7 styles (`street_arcade`, `motorsport`, `mono_editorial`, `mecha_hud`, `starburst_clean`, `cloud_lace`, `gothic_filigree`) with Pure-NumPy SDF and a hard-assert `center60_max_alpha = 0` |
| `scripts/blender/render_fx_assets.py` | Sculpt and render 3D VFX with Blender Cycles (CPU + OpenImageDenoise): 3D Forged-Carbon/Gold/Ruby screen frames `1920x1080` (`center alpha = 0`), 3D PTFX sprites/sheets (`slash`, `seal`, `katana_cross`, `blades`, `shards`) and a `512x128` seamless ribbon texture |
| `scripts/blender/import_ai_model.py` | Convert external models (AI/bought: glb, fbx, obj) into a weapon-slot model: orient (`--pca`), strip floating debris (`--strip-islands`), scale, reduce polys, bake texture (`--bake-mode lit|color`), add skeleton and `--ydr`; see `references/modeling-pipeline.md` |
| `scripts/blender/split_ai_set.py` | Split a whole AI set in one file (or one piece) into weapon-slot models: count pieces, orient axes from shape, place grips, reduce polys, bake with lighting and materials, recolor, add skeleton |
| `scripts/ptfx/ptfx.ps1 themes`, `new -Theme t -Name id` | 36 reference particle themes (including `brick`, `arcade_clean`, `motorsport`, `mono_drip`, `sky_thunder`, `singularity`, `spectral_cross`, `plush_cloud`, `orbit_beat`, `cozy_pet`, all with Hold/Hit/Kill) and a command to write a new set's design from a theme |
| `scripts/ptfx/ptfx.ps1 build -Spec design.json -Out <stream>` | Build an original `.ypt` from design: 94 self-drawn sprites (95 including `image`), 29 ready-made sheets, 79 layer recipes (supports `emissiveKeys` and `accelKeys`), then read back, compare every value with real files (lint) and output preview images |
| `scripts/ptfx/ptfx.ps1 recipes`, `sprites`, `preview` | View layer recipes and ready-made sheets, view every sprite, simulate effect images from a design or any `.ypt` (8 side time points + top view) |
| `scripts/ptfx/ptfx.ps1 inspect`, `textures`, `lint`, `decompile`, `census` | Summarize effects as text, extract textures to PNG, check a file with build criteria, unpack to JSON, check file structure; use to study existing particles |
| `scripts/new-skin.ps1 -Spec x.json -OutRoot <[weapon]>` | Create the resource, particle from `fx.ptfx` or `fx.theme`, images, hit and kill sounds, Lua, patch |
| `scripts/make-screen.ps1` | 17 kinds of full-screen images |
| `scripts/make-sound.ps1` | 18 kinds of synthesized sounds |
| `scripts/check-skin.ps1 -SkinType X [-Root <[1nfx] or [weapon]>]` | Check completeness at every point (supports both full-server `mainserver` mode and standalone `[weapon]` package mode) |
| `scripts/doctor.ps1` | Report which tools are ready and what is missing |
| `scripts/catalog-weapons.ps1 -WeaponRoot <[weapon]> -OutMd references/server-catalog.md -OutJson references/server-catalog.json` | Re-read all skins on the server; run when adding or removing a skin |
| `scripts/blender/validate_model.py` | Check a `.blend` against the weapon-slot contract, works headless and in live Blender |
| `scripts/blender/export_ydr.py` | Create `.ydr` (RSC7 v165) / `.ytd` (v13) / `.dds` (DXT5 + mipmaps) without Sollumz; passes every `inspect-ydr.ps1` check and is proven to load in game |
| `scripts/inspect-ydr.ps1 -Path x.ydr -Slot knife` | Check `.ydr` structure against rules from real models |

Particle, image and sound tools use only the PowerShell 5.1 that ships with Windows; model work uses Blender (`doctor.ps1` reports the found location, previous default `<blender-4.2.3>\blender.exe`) and can connect directly via the `blender` MCP server (`<home>\blender-mcp\uv.exe`). Do not write helper scripts that force the owner's machine to install a separate Python or Node

Path structure in `mainserver`: system resources are in `resources\[resources]\[1nfx]` (`1nfx_weaponskin`, `1nfx_inventory`, `1nfx_assetsimg`), weapon resources in `resources\[resources]\[weapon]` (`weapon_core`, `weapon_<id>`), and the item registry in `resources\[core]\1nfx_core\items.json` (always use `-LiteralPath` in PowerShell!). External study folders (if present) are for direction only; never put others' files, models or textures into our work

## Original intro

Create a new weapon set for server `[1nfx]` from one spec, producing models, textures, icons, particle (self-designed `.ypt`), full-screen images, sounds and system linking files

Particle is what the owner cares about most and wants detailed. Every set must have its own effects, at least Hold, Hit and Kill designed per `references/particles.md`, with at least one layer unique to the set; build must give `RESULT ok` with no unexplained `WARN`, and preview and sprite images must be viewed by eye before every delivery

## Original reading table

| Task | Read |
| --- | --- |
| **[Mandatory gate before delivery] Prevent broken bones, effects dropping to `(0,0,0)` and memory leaks/game crashes (`.ydr` Skeleton + Lua Bone Guard + PTFX/Streaming Release)** | **`references/bone-and-memory-safety.md`** |
| **[Main path] Free sculpting of any shape and style from scratch (`lib_weapon_craft.py` + `sculpt-forge` + 3D `Kill.Prop`)** | **`references/universal-sculpt-craft.md`** |
| Choose a style (25 families including `street_arcade`, `street_racing`, `mono_street`, `mecha_armor`, `clean_lux`, `brick_modular`), 7 composition rules, colors, patterns, `style` values | `references/style-families.md` |
| Studio-grade clean work (`Poolcue`/`Bottle` silhouette, molded rounded edges, 2D vector stickers `aspect_v`, night colors, VFX hierarchy) | `references/clean-studio-craft.md` |
| Size, tris budget, bone, weapon slots | `references/weapon-anatomy.md` |
| Modeling, Hero Brick/Stud poly rules, bake, shader, export | `references/modeling-pipeline.md` |
| Split AI models into weapons, values per shape, known problems | `references/modeling-pipeline.md` section `split_ai_set.py` and `templates/ai-set.example.json` |
| Particle themes, own design, layer recipes, sprites and multi-frame sheets, Hold/Hit/Kill rules, axes per phase, proven results, Lua-side config | `references/particles.md` |
| Advanced keyframe recipes from real files (`twinkle_glints`, `emissiveKeys`, `accelKeys`, 2-layer ribbon), per-slot `DamagePlayback` rules, `Kill.Prop` 3D Finisher, 4 Shader/UV-Scroll levels (`.ycd`) and mistakes never to repeat | `references/vfx-weapon-field-study.md` |
| `.ypt` structure, value units, sheet frame grids, what lint checks, low-level spec, game texture list, all `ptfx.ps1` commands | `references/ptfx-format.md` |
| Full-screen images and sound | `references/screen-sound.md` |
| System integration, paths in `mainserver` and QA | `references/integration.md` |
| All 26 `blender` MCP tools, `-LiteralPath` rule, AI models | `references/blender-mcp.md` |
| All skins on the server, used names, real statistics | `references/server-catalog.md` (full list in `server-catalog.json`) |

## Original hard rules

**Bone and memory safety (Mandatory Pre-Ship Gate).** Never skip **`references/bone-and-memory-safety.md`**:
- The `.ydr` model must have `Gun_Root` at `(0,0,0)` identity, child bones not stacked at the origin, `ChildParentIndices` in sets of 4 pairs for SIMD, `BlendWeights` summing to exactly `1.0`, no NaN normals and no leftover orphan datablocks
- Lua code must separate `boneIndex` (`GetPedBoneIndex` / `GetEntityBoneIndexByName`) from `boneTag` (`57005`, `28422`, `31086`), check `DoesEntityExist` and `boneIndex ~= -1` with a safe fallback before every native call, and never let effects or props appear at world `(0,0,0)`
- Every streaming asset (`RequestNamedPtfxAsset`, `RequestModel`, `RequestAnimDict`, `RequestWeaponAsset`, `RequestStreamedTextureDict`) needs a timeout and release code (`RemoveNamedPtfxAsset`, `StopParticleFxLooped` + `RemoveParticleFx`, `SetModelAsNoLongerNeeded` + `DeleteEntity`, `RemoveAnimDict`, `RemoveWeaponAsset`, `SetStreamedTextureDictAsNoLongerNeeded`) at all 5 state cut points: weapon switch, skin switch, Ped model change, death/respawn and `onResourceStop`

**Originality.** The styles in `style-families.md` are reference categories for art direction and inspiration only (not a fixed preset menu):

- Never copy their models, logos, watermarks, set names or specific mascots
- Create a new name and new emblem every time, differing from the source at least in main shape and dominant pattern
- Never use real trademarks, such as fashion brand, tournament or game character names

**Locked files.** Resources with `.fxap` are Cfx escrow; never decrypt, extract or edit files inside; only file lists may be used as reference. Examples open for study are `weapon_elys`, `weapon_extreme`, `weapon_lego`, `weapon_white_rabbit`, `weapon_eclipse`, `weapon_halloween`, `weapon_flood_bite`, `weapon_effects`, `weapon_core`; never copy other creators' dictionaries into new work

**System files.** `new-skin.ps1` does not touch live files; editing meta, config, `items.json` needs a backup first; running SQL and restarting the server need the owner's confirmation

**Working together.** Another session may be editing this folder; check last-modified time before editing a file, and never let two agents make the same skin at once

**Particle.** Specs from `decompile` and images from `textures` are study documents; never put other creators' textures into our sets, and `build` will not assemble a decompiled spec unless `-AllowDerived` is passed, which is usable only for files we made ourselves. Dictionary and effect names must start with the set id; one effect has no more than 7 layers; Hold and Hit attach to bones whose axes differ from the world, use `gravity` instead of `dir: "up"` (see the axis table in `particles.md`). Themes are starting points, not finished work: commercial work must always have a set-unique layer

**Report honestly.** Clearly separate what was checked from what is untried in game. A `.ypt` that builds with `RESULT ok` means the structure is correct and every value is within ranges real files use, not an in-game result: nobody has yet loaded a file produced by this builder in game. Preview images are simulations and synthesized sounds have not been heard; the owner must judge. When the owner reports what they see in game, fix the recipe defaults and update the "Proven and not yet proven" section in `particles.md`

## Original code style

Lua added follows `infrontofx-skill`: 4 spaces, double quotes, trailing comma, no comments in produced Lua
