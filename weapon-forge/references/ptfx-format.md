# .ypt Structure and Reference Data

Read this file when you must write a low-level spec yourself, interpret `inspect` output, fix tools in `scripts/ptfx/`, or look up game texture names; for general design work `particles.md` is enough

## Tools

All in `scripts/ptfx/`, C# compiled by PowerShell automatically on first use (DLL kept in `%TEMP%\weapon-forge-ptfx`), nothing to install

| Command | Purpose |
| --- | --- |
| `ptfx.ps1 themes` | List the 27 ready-made themes (including `brick`) |
| `ptfx.ps1 new -Theme t -Name id -Out <folder> [-Colors "primary=#.."]` | Write a new set's design from a theme |
| `ptfx.ps1 recipes` | List layer recipes, sprite shapes and ready-made sheets |
| `ptfx.ps1 sprites [-Spec design.json] -Out x.png` | Overview of all sprites, or only a design's |
| `ptfx.ps1 build -Spec design.json -Out <folder> [-Core core.ypt]` | Build `<dict>.ypt`, read it back to check, lint, preview and sprite images |
| `ptfx.ps1 preview -Spec design.json` or `-Path x.ypt` | Simulated images at 8 time points from the side plus one top view, per effect |
| `ptfx.ps1 lint -Path x.ypt` | Check any file with the same criteria as build |
| `ptfx.ps1 textures -Path x.ypt -Out <folder> [-Name tex]` | Extract embedded textures as PNG (DXT1/3/5, ATI1/2, ARGB, A8, L8) |
| `ptfx.ps1 inspect -Path x.ypt` | Summarize all effects as text |
| `ptfx.ps1 decompile -Path x.ypt -Out x.json [-Full]` | Unpack into a low-level spec; `-Full` shows all fields including defaults |
| `ptfx.ps1 census -Path x.ypt` or `-Roots a,b` | Check every byte is read, no dangling pointers |
| `ptfx.ps1 roundtrip -Roots a,b` | Unpack and reassemble, comparing every struct; use to test after fixing tools |
| `ptfx.ps1 defaults -Roots a,b` | Regenerate `ptfx-defaults.json` from real files |
| `ptfx.ps1 ranges -Roots a,b` | Regenerate `ptfx-ranges.json` from real files |
| `ptfx.ps1 stats -Roots a,b -Out x.txt` | Statistics of the whole corpus |

After fixing a `.cs` file run three things: `roundtrip` on a folder with real `.ypt`s must be no worse than `pass=158 fail=5` (those five originals are themselves abnormal), `census` must give `clean=162 failed=0`, and building all 20 themes must give `RESULT ok ... errors=0 warnings=0` for each. The folder scanner skips resources with `.fxap`

Data files

| File | Content | Hand-editable? |
| --- | --- | --- |
| `ptfx-defaults.json` | Most common value of every field in every struct and each technique's shader variable set; the builder starts from these and overwrites with the spec, so nobody's effect is copied | No, regenerate with `defaults` |
| `ptfx-ranges.json` | Value ranges (min, max, p1, p99 and the value set when there are no more than 24 values) of 2,730 fields from 183 files, 107 texture names and 964 effects of `core.ypt` | No, regenerate with `ranges` |
| `ptfx-archetypes.json` | 69 layer recipes | Yes |
| `ptfx-sheets.json` | 23 ready-made sheets (including `sheet_brick`) | Yes |
| `ptfx-themes.json` | 27 themes (including `brick`) with matching screen and sound presets | Yes |

Source: `YptCore.cs` (resource read/write and struct tables), `YptSpec.cs` (low-level spec), `YptDesign.cs` (design → spec), `YptTex.cs` with `YptTexFx.cs` (sprite and sheet drawing), `YptTexDecode.cs` (texture decode), `YptLint.cs` (ranges and checker), `YptPreview.cs` (simulator), `YptBuild.cs` (top-level commands), `YptInspect.cs`, `YptStats.cs`, `YptJson.cs`

### What Lint checks

Structure pass: every numeric value of a built file (about 20,000 values per file) compared with `ptfx-ranges.json`. A value outside the range of all real files, or an integer no file has ever used, is a `WARN`. This pass is what caught that an effect should not have more than 7 layers

Design pass: referenced textures must be embedded or belong to `core.ypt`, requested frames must not exceed the sheet grid, size and alpha must not be zero at every key, keyframe times must be ordered 0 to 1, `start` must be less than `end`, `rate` layers must emit at least one particle, `velocity` sprites must have speed, dictionary and effect names must not collide with the game's, concurrent particle count against budget

Running `lint` on other creators' files finds many errors (unused rules, duplicate keyframe times) that the game tolerates. The criteria are deliberately stricter than the game needs so that our files are clean

## Hierarchy

```
ptxFxList (file)
├─ texture dictionary        embedded images
├─ drawable dictionary       models for ptfx_model (the builder leaves it empty)
├─ effect rules              names Lua calls
│   └─ event emitters        StartRatio–EndRatio window of each layer
│       ├─ emitter rule      where, how many, lifetime, speed
│       │   └─ domains       creation (spawn point), target (direction), attractor
│       └─ particle rule     look and behaviour
│           ├─ behaviours    Age, Velocity, Size, Colour, Rotation, ...
│           └─ shader vars   textures and shader values
```

Emitter rules and particle rules can be shared by several events. Every dictionary is sorted by joaat of the name, ascending

## Low-level spec

`decompile` gives JSON with `textures`, `effects`, `emitters`, `particles`; field names match the tables in `YptCore.cs` (`Schema`); fields equal to default are not shown. `build` accepts the same format, so you can write it yourself when design cannot do something

Keyframes (KFP) are written as `[[t, x, y, z, w], ...]` where `t` is 0–1 of particle life (or of the emitter window); values between keys are linearly interpolated; Min/Max pairs are each particle's random range

### Units and meaning

| Where | Field | Value |
| --- | --- | --- |
| Effect | `NumLoops` | 0 = play once, -1 = endless loop |
| Effect | `DurationMin/Max` | seconds |
| Effect | `ZoomScalarKFP` | percent (min, max); 100 = true size; scales the whole effect including distances and speeds |
| Effect | `DistanceCullingCullDist`, `...FadeDist` | meters |
| Event | `StartRatio`, `EndRatio` | fraction of duration |
| Emitter | `IsOneShot` | 1 = emit once, `SpawnRateOverTimeKFP` is the particle count; 0 = particles per second |
| Emitter | `ParticleLifeKFP` | (min, max) seconds |
| Emitter | `SpeedScalarKFP` | (min, max) m/s along the direction from spawn point to a point in the target domain |
| Emitter | `SizeScalarKFP`, `AccnScalarKFP`, `DampeningScalarKFP` | percent, 100 = unchanged |
| Domain | `DomainType` | 0 box, 1 sphere, 2 cylinder, 3 attractor |
| Domain | `IsPointRelative` | target measured from each particle's spawn point |
| Domain | `SizeOuterKFP`, `SizeInnerKFP` | meters; particles spawn between inner and outer |
| Size | `WhdMinKFP`, `WhdMaxKFP` | (width, height) meters; trails use the height field as ribbon width |
| Size | `TblrVelScalarKFP` | stretch with velocity |
| Colour | `RGBAMinKFP`, `RGBAMaxKFP` | 0–1 per channel |
| Colour | `EmissiveIntensityKFP` | brightness multiplier; real files median 14, p90 120 |
| Rotation | `InitialAngle*`, `Angle*` | degrees, degrees per second |
| Acceleration | `XYZMin/Max` | m/s², negative Z falls |
| Dampening | `XYZMin/Max` | larger stops faster; real files median 1 |
| MatrixWeight | `MtxWeightKFP` | 1 = follows the emitter, 0 = stays in the world |
| AnimateTexture | `AnimRateKFP`, `LastFrameID`, `LoopMode` | frames per second, last frame |
| Particle rule | `TexFrameIDMin/Max` | random start frame range |
| Particle rule | `BlendSet` | 0 normal, 1 additive |
| Particle rule | `DrawType` | 0 sprite, 1 model, 2 trail |
| Sprite | `AlignmentMode` | 0 faces camera (78%), 1 along travel direction, image height points along velocity (19%), 2 perpendicular to `AlignAxis` in world axes (things lying on ground or water use 0,0,1), 4 like 2 but in emitter axes (aircraft exhaust rings) |
| Light | `IntensityKFP`, `RangeKFP` | intensity (real files median 64 because most are explosions; small items use 0.2–3) and range in meters (median 3) |
| Trail | `TexInfoKFP`, size | ribbon width is in the height field of `Whd`; common `TexInfo` is (5,5,11,11) → (5,5,0,0). Ribbons likely connect particles of the same emitter in spawn order (inferred from the game's candle flame, which emits 4 per second from one point); effect not yet seen in game |

On-screen size = `Whd` × emitter `SizeScalarKFP`/100 × effect `ZoomScalarKFP`/100 is the sprite's full width, not half. An empty KFP means no adjustment; the builder sets both to 100 so `size` in design is plain meters. Almost all game effects use `Zoom` 5–50 with `Whd` many times larger than real, so when reading `inspect` output of other files always multiply back

Emitter axes: X right, Y forward, Z up. A cylinder (`DomainType` 2) has its long axis along Y. `Acceleration.ReferenceSpace` 0 (93.8% of rules) is used for gravity, so it always works in world axes

### Quantitative statistics and engineering ceilings from the real corpus (`254` `.ypt`, `1,498` Effects, `2,923` ParticleRules)

Extracted by `YptStats::Run` and `Linter::CheckFile` over all `254` `.ypt` files in the corpus without `.fxap`:

| Binary field / engine | `p10` | `Median` | `p90` | `Max` found | Safe target (`Hold` / `Hit` / `Kill`) | Failure when ceiling exceeded |
| --- | --- | --- | --- | --- | --- | --- |
| **`EventEmitters` count per Effect** | `1` | `2` | `6` | **`7`** (`0` files over 7) | Hold `2–5`, Hit `3–5`, Kill `5–7` (if `8–14` needed split off `+<id>_kill_veil`) | Over `7` risks corrupting RAGE's emitter sort array (**`0` of `1,498` real effects exceed 7**) |
| **`EffectRule.DurationMax` (Looped `NumLoops=-1`)** | `1.00 s` | `1.00 s` | `10.00 s` | `30.00 s` | **`1.0 – 1.3 s`** | Too long a cycle makes the `StartRatio`/`EndRatio` windows drift |
| **`EffectRule.DurationMax` (One-Shot)** | `0.80 s` | `1.10 s` | `3.00 s` | `100.00 s` | Hit: **`0.50 – 0.65 s`**; Kill: **`1.90 – 2.30 s`** | Lingers over respawn or stacks heavily on consecutive kills |
| **`Emitter.ParticleLife`** | `0.22 s` | `1.24 s` | `5.00 s` | `20.00 s` | Hold: **`0.35 – 1.25 s`**; Hit: **`0.16 – 0.55 s`**; Kill: **`0.25 – 2.15 s`** | `>3 s` on Hold leaves ghost particles floating after holstering; `>8 s` eats the central pool quota |
| **`SpawnRateOverTime` (continuous `/s`)** | `3.0 /s` | `22.0 /s` | `122.3 /s` | `2,000 /s` | Ribbon: **`28 – 36 /s`**; floating debris/sparks: **`4 – 14 /s`** | `>150 /s` with 10 players holding drains GTA V's particle vertex buffer (`~2048–4096` points) |
| **`SpawnRateOverTime` (`IsOneShot=1` Burst)** | `1` | `10` | `80` | `10,000` | Seal/main flash: **`1 – 4`**; Hit burst: **`8 – 18`**; Kill debris: **`12 – 28`** | Thousands yank the frame rate and silently drop the next particle sets |
| **`SpawnRateOverDist` (`/m` moved)** | `0.0 /m` | `4.0 /m` | `19.6 /m` | `40.0 /m` | Ribbon trail: **`20 – 28 /m`**; others: **`0`** | `0` on a ribbon breaks the line during fast swings; `>35 /m` overlaps too solidly while running |
| **Particles alive at once (`Peak Alive`)** | `3` | `18` | `95` | `711+` | Hold: **`<= 35`**; Hit: **`<= 55`**; Kill: **`<= 120`** | Over budget in group fights makes particles vanish or fills the PTFX pool |
| **`Colour.EmissiveIntensity`** | `1.0` | `14.0` | `120.0` | `722.0` | Solid/plastic `normal`: **`1.8 – 3.0`**; neon `add`: **`3.8 – 12.0`** | `>50` makes night bloom blow out white, swallowing all detail |
| **`EffectRule.ZoomScalar`** | `25` | `100` | `150` | `438` | Always set **`100`** (`SizeScalar = 100`) | Odd values like `(6,7)` force compensating `scale = 0.08` or `2.0` in Lua and wreck the culling sphere |
| **`.ypt` file size** | `14 KB` | `118 KB` | `1,420 KB` | `14,361 KB` | **`80 – 650 KB`** (hard ceiling `< 1,200 KB`) | Big files slow `HasNamedPtfxAssetLoaded` and eat more `gfx` memory pages than needed |

**3 binary rules never to break:**
1. **`ParticleEffectsList.Name` must match the `.ypt` file name 100%** (lowercase `[a-z0-9_]+`), and never use main-game prefixes (`core`, `scr_*`, `cut_*`, `des_*`, `ent_*`, `veh_*`, `weap_*`) because it overwrites GTA V explosion and cutscene effects server-wide
2. **Force `DXT5` (`BC3`) or `DXT1` (`BC1`), power-of-two size (POT `128`–`512`) with full mipmaps.** Never embed `A8R8G8B8` (4x larger) and never use NPOT sizes (`300×300`, `500×500`, `1256×1256`)
3. **No Orphaned Texture or Orphaned Rule left in the file:** every texture in `TextureDictionary` must be used by an `EventEmitter` (real case found: `spakeffect3.ypt` carried an unused `4096×4096` image, wasting `32 MB` of graphics memory pages for nothing)

`AnimateTexture` value sets the game's rules use

| Used for | `LoopMode` | `IsScaledOverParticleLife` | `IsHeldOnLastFrame` | `IsRandomised` | `AnimRate` | Number of game rules |
| --- | --- | --- | --- | --- | --- | --- |
| Unfurling smoke | 1 | 1 | 1 | 0 | 6–11 | 253 |
| Fire, bubbles (loop) | 1 | 0 | 0 | 0 | 18–30 | 87 |
| Blood (plays then holds) | 0 | 0 | 1 | 0 | 24–40 | 14 |
| Lightning, splashes (random frame) | 0 | 0 | 0 | 1 | 1–15 | 19 |

`TexFrameIDMin/Max` is the random start frame range, while `LastFrameID` is the last frame of playback. A rule without `AnimateTexture` holds the start frame, which is how to do "random image per particle"

Techniques actually used: `RGBA_lit_soft` 38%, `RGBA_lit` 16%, `RGB_lit_soft` 16%, `RGB_soft` 11%, `RGBA_soft` 5%. `RGB_*` group means textures without alpha, usually used additive; `*_lit` receives scene lighting (smoke, debris); `*_soft` fades where intersecting surfaces

A KFP's `RandomIndex` is the random generator number; KFPs with the same number randomize together. The builder assigns unique numbers within a rule

## Resource files

RSC7 version 68: the system section holds all structs, the graphics section holds pixels. The writer places every block without straddling pages, uses same-size pages, no more than 127 pages per section, and leaves 4 KB after the page map like real files. Built textures are DXT5 with mips down to a 4 px short side; set `"format": "argb"` in texture when uncompressed is wanted

## Multi-frame textures

The game does not store the frame grid in the `.ypt` (no field in particle rule, shader variable or texture gives column and row counts); it is bound to the **texture name**. Two consequences, both confirmed from real files:

1. A texture with a new name is drawn whole as a single frame, whatever `TexFrameID` or `AnimateTexture` are set to. Several commercial skins embed single images (1024×2048 fire, cat paw) with leftover frame values from the template rule, and the image comes out whole
2. A texture embedded under a game name is frame-cut by that name's grid, even if the image inside or its size differs from the game's (758 rules in real files do this, e.g. `ptfx_multi_sheet_002_debris` at 1024 px instead of the game's 256 px)

Design sheets use point 2: the builder embeds our sheet under a game name with a matching grid, choosing from this list in order and skipping names another layer in the same file references from the game

| Grid | Usable names (in selection order) |
| --- | --- |
| 2x2 | `ptfx_fishes`, `ptfx_casino_chips`, `ptfx_flower_petals`, `ptfx_rubble`, `ptfx_cig_smoke_sheet` |
| 3x3 | `ptfx_muzzle_core_02`, `ptfx_smoke_static_rgba` |
| 4x4 | `ptfx_insects_rgb`, `ptfx_multi_sheet_004_debris`, `ptfx_multi_sheet_003_debris`, `ptfx_multi_sheet_002_debris` |
| 5x5 | `ptfx_bubbles_trail_anim`, `ptfx_flipbook_fire_rgb` |
| 6x6 | `ptfx_smoke_billow_anim_rgba`, `ptfx_smoke_thin_anim` |
| 7x7 | `ptfx_steam_anim`, `ptfx_blood_spray`, `ptfx_smoke_wispy_anim` |

Frames count from top left, rightwards row by row. Sheets are built with mips as long as a cell stays at least 16 px wide, so neighboring frames do not bleed. `Sprite.UVClip` stays 0 (96% of real files), so the game draws the full cell without trimming to the original game shape

Game sheet grids, read directly from texture images (`ptfx.ps1 textures -Path core.ypt`)

| Grid | texture |
| --- | --- |
| 2x2 | `ptfx_bubbles_sheet` `ptfx_casino_chips` `ptfx_embers_rgb` `ptfx_flower_petals` `ptfx_glow_rgb` `ptfx_sparks` `ptfx_sparks_arcing_anim` `ptfx_water_jets` `ptfx_cig_smoke_sheet` `ptfx_fishes` `ptfx_flare` `ptfx_rubble` `ptfx_smoke_new_plumes` `ptfx_water_splashes_sheet` `ptfx_water_splashes_sheet_b` `ptfx_gloop` `ptfx_glass_dots_sheet` `ptfx_fine_debris_sheet` |
| 4x1 | `ptfx_bullet_tracer` `ptfx_bush_twigs` `ptfx_grass_blades` `ptfx_fire_tail` `ptfx_water_dripping_rgb` |
| 8x1 | `ptfx_blood_spurt` `ptfx_blood_squibs` |
| 1x2 | `ptfx_muzzle_02` |
| 3x3 | `ptfx_smoke_static_rgba` `ptfx_muzzle_core_02` |
| 4x4 | `ptfx_multi_sheet_002_debris` `ptfx_multi_sheet_003_debris` `ptfx_multi_sheet_004_debris` `ptfx_muzzle_core_rgb` `ptfx_insects_rgb` |
| 5x5 | `ptfx_flipbook_fire_rgb` `ptfx_bubbles_trail_anim` |
| 5x10 | `ptfx_fire_v2` |
| 6x6 | `ptfx_smoke_thin_anim` `ptfx_smoke_billow_anim_rgba` `ptfx_water_splash_kick` |
| 7x7 | `ptfx_smoke_wispy_anim` `ptfx_steam_anim` `ptfx_blood_spray` |

## Game textures

Reference by name in a layer's `texture` directly. The frames column is the frame count game rules actually use; if more than 1, set `frames` (start frame range) or `anim.last` to no more than this minus one. Names not in this table cannot be referenced; lint reports them as errors

| texture | size | format | frames | game rules using it | usual technique |
| --- | --- | --- | --- | --- | --- |
| `ptfx_smoke_wispy_anim` | 1024x1024 | DXT5 | 49 | 418 | RGBA_lit_soft |
| `ptfx_gloop` | 256x256 | DXT5 | 4 | 110 | RGBA_lit_soft |
| `ptfx_multi_sheet_002_debris` | 256x256 | DXT5 | 16 | 95 | RGBA_lit |
| `ptfx_glow_rgb` | 512x512 | DXT1 | 4 | 81 | RGB_lit_soft |
| `ptfx_water_jets` | 256x512 | DXT5 | 3 | 74 | RGBA_lit_soft |
| `ptfx_water_splashes_sheet_b` | 512x512 | DXT5 | 4 | 69 | RGBA_lit_soft |
| `ptfx_multi_sheet_003_debris` | 256x256 | DXT5 | 16 | 57 | RGBA_lit |
| `ptfx_muzzle_core_rgb` | 512x512 | DXT1 | 16 | 51 | RGB_lit |
| `ptfx_glass_dots_sheet` | 128x128 | DXT5 | 4 | 38 | RGBA_lit |
| `ptfx_fire_v2` | 1024x2048 | DXT1 | 50 | 37 | RGB_soft |
| `ptfx_smoke_new_plumes` | 256x256 | DXT5 | 4 | 32 | RGBA_lit_soft |
| `ptfx_water_splashes_sheet` | 512x512 | DXT5 | 4 | 30 | RGBA_lit_soft |
| `ptfx_water_dripping_rgb` | 64x256 | DXT5 | 4 | 28 | RGB_lit |
| `ptfx_embers_rgb` | 256x256 | DXT1 | 4 | 27 | RGB_lit_soft |
| `ptfx_flipbook_fire_rgb` | 1024x1024 | DXT1 | 25 | 25 | RGB_soft |
| `ptfx_smoke_thin_anim` | 512x512 | DXT5 | 36 | 25 | RGBA_lit_soft |
| `ptfx_multi_sheet_004_debris` | 128x128 | DXT5 | 16 | 22 | RGBA_lit |
| `ptfx_glow` | 128x128 | DXT5 | 1 | 20 | RGBA_lit_soft |
| `ptfx_ribbon_solid_pour` | 512x64 | DXT5 | 1 | 19 | RGBA_lit |
| `ptfx_bubbles_sheet` | 512x512 | DXT5 | 4 | 15 | RGBA_lit_soft |
| `_explosion_fireball_rgba` | 2048x1024 | DXT5 | 32 | 15 | RGBA_lit_soft |
| `ptfx_bubbles_trail_anim` | 512x512 | DXT5 | 25 | 15 | RGBA_lit_soft |
| `ptfx_sparks_arcing_anim` | 128x128 | DXT5 | 4 | 14 | RGBA_lit_soft |
| `ptfx_smoke_spikes` | 128x256 | DXT5 | 1 | 14 | RGBA_lit |
| `ptfx_blood_spray` | 512x512 | DXT5 | 49 | 14 | RGBA_lit_soft |
| `ptfx_smoke_billow_anim_rgba` | 1024x1024 | DXT5 | 36 | 14 | RGBA_lit_soft |
| `_explosion_fireball` | 1024x1024 | DXT1 | 36 | 14 | RGB_lit_soft |
| `ptfx_grey_square` | 32x32 | DXT5 | 1 | 13 | RGBA_lit_soft |
| `ptfx_sparks` | 128x128 | DXT5 | 4 | 13 | RGBA |
| `ptfx_ribbon_water_pour` | 512x64 | DXT5 | 1 | 10 | RGBA_lit |
| `ptfx_ribbon_gen_test` | 512x128 | DXT5 | 1 | 10 | RGBA_lit_soft |
| `ptfx_rubble` | 512x512 | DXT5 | 4 | 10 | RGBA_lit_soft |
| `ptfx_muzzle_02` | 512x512 | DXT5 | 2 | 10 | RGB_lit |
| `ptfx_smoke_static_rgba` | 512x512 | DXT5 | 9 | 10 | RGBA_lit_soft |
| `ptfx_smoke_sheet_6` | 2048x2048 | DXT5 | 36 | 9 | RGBA_lit_soft |
| `ptfx_flat_glow_rgb` | 512x256 | DXT1 | 1 | 9 | RGB_lit_soft |
| `ptfx_bullet_tracer` | 128x256 | DXT5 | 4 | 8 | RGBA_lit_soft |
| `ptfx_grass_blades` | 128x128 | DXT5 | 4 | 8 | RGBA_lit |
| `ptfx_insects_rgb` | 1024x1024 | DXT5 | 15 | 7 | RGBA_lit_soft |
| `ptfx_white_wash_uni` | 512x512 | DXT5 | 4 | 7 | RGBA_lit_soft |
| `ptfx_flipbook_fire1_rgb` | 2048x2048 | DXT1 | 25 | 6 | RGB_soft |
| `ptfx_glow_impact_rgb` | 128x128 | DXT1 | 1 | 6 | RGB_lit |
| `ptfx_ribbon_smoke` | 512x128 | DXT5 | 1 | 5 | RGBA_lit_soft |
| `ptfx_liquid_pour` | 32x128 | DXT5 | 1 | 5 | RGBA_lit |
| `ptfx_water_splash_kick` | 512x1024 | DXT5 | 36 | 5 | RGBA_lit_soft |
| `ptfx_cig_smoke_sheet` | 256x256 | DXT5 | 4 | 5 | RGBA_lit_soft |
| `ptfx_water_wake_blur` | 128x256 | DXT5 | 1 | 4 | RGBA_lit_soft |
| `ptfx_fishes` | 512x512 | DXT5 | 4 | 4 | RGBA_lit_soft |
| `ptfx_water_spike` | 512x512 | DXT5 | 4 | 4 | RGBA_lit_soft |
| `ptfx_bush_twigs` | 128x128 | DXT5 | 4 | 4 | RGBA_lit |
| `ptfx_starbursts_rgb` | 256x256 | DXT1 | 1 | 3 | RGB_soft |
| `ptfx_fire_tail` | 512x512 | DXT1 | 4 | 3 | RGB_soft |
| `ptfx_exp_spark_glows` | 128x128 | DXT5 | 1 | 3 | RGBA_lit_soft |
| `ptfx_bubbles` | 512x512 | DXT5 | 4 | 3 | RGBA_lit_soft |
| `ptfx_muzzle_01` | 256x256 | DXT5 | 2 | 3 | RGB_lit |
| `ptfx_blood_spurt` | 1024x512 | DXT5 | 8 | 3 | RGBA_lit_soft |
| `ptfx_bullet_tacer_heat` | 256x1024 | DXT1 | 1 | 3 | RGB_lit_soft |
| `ptfx_muzzle_core_02` | 1024x1024 | DXT5 | 9 | 2 | RGB_lit |
| `ptfx_steam_anim` | 256x256 | DXT5 | 49 | 2 | RGBA_lit_soft |
| `ptfx_multi_sheet_006_mist` | 256x256 | DXT5 | 1 | 2 | RGBA_lit |
| `_explosion_clown_fireball_rgba` | 1024x1024 | DXT5 | 25 | 2 | RGBA_lit_soft |
| `ptfx_ribbon_candle_flame` | 256x128 | DXT5 | 1 | 2 | RGBA |
| `ptfx_casino_chips` | 128x128 | DXT5 | 4 | 2 | RGBA_lit |
| `ptfx_flower_petals` | 256x256 | DXT5 | 4 | 2 | RGB_lit |
| `ptfx_fine_debris_sheet` | 128x128 | DXT5 | 4 | 2 | RGBA_lit |
| `ptfx_lens_mud_splatter` | 512x512 | DXT1 | 4 | 2 | RGB_lit_screen |
| `ptfx_lens_water_drop` | 256x256 | DXT5 | 4 | 2 | RGB_lit_screen_refract_normalspec |
| `ptfx_glow_flat_rgb` | 512x256 | DXT1 | 1 | 2 | RGB_lit_soft |
| `ptfx_smoke_loop` | 512x512 | DXT5 | 1 | 2 | RGBA_lit_soft |
| `ptfx_flare` | 512x1024 | DXT5 | 4 | 1 | RGB_lit_soft |
| `ptfx_lens_water_drop_blurry` | 256x256 | DXT5 | 1 | 1 | RGB_lit_screen_refract_normalspec |
| `ptfx_afterburner_rings_rgb` | 256x256 | DXT1 | 1 | 1 | RGB_lit |
| `ptfx_snow_flake` | 256x256 | DXT5 | 1 | 1 | RGBA |
| `ptfx_model_multi_objects_02` | 256x256 | DXT5 | 1 | 1 | RGB_lit |
| `ptfx_noodles` | 64x64 | DXT5 | 4 | 1 | RGBA_lit |
| `ptfx_blood_squibs` | 512x256 | DXT5 | 8 | 1 | RGBA_lit_soft |
| `ptfx_bullet_tracer_rg` | 128x256 | DXT5 | 3 | 1 | RGBA_soft |
| `ptfx_palm_fronds` | 64x64 | DXT5 | 2 | 1 | RGBA_lit |
| `ptfx_ribbon_solid_liquid` | 256x64 | DXT5 | 1 | 1 | RGBA_lit |
| `ptfx_lens_snow_drop` | 256x256 | DXT5 | 1 | 1 | RGBA_lit_screen |
| `ptfx_firework_flare` | 128x128 | DXT1 | 1 | 1 | RGB_lit |
| `ptfx_ribbon_fire` | 512x128 | DXT5 | 1 | 1 | RGBA_lit |
| `ptfx_fire_v3` | 2048x2048 | DXT1 | 49 | 1 | RGB_lit_soft |
| `ptfx_star_rgb` | 32x32 | DXT1 | 1 | 1 | RGB_soft |
| `ptfx_water_splashes_sheet_c` | 256x256 | DXT5 | 4 | 1 | RGBA_lit |
| `ptfx_model_multi_objects_05` | 256x256 | DXT5 | 4 | 1 | RGBA_lit |
| `ptfx_model_metal_panel` | 128x64 | DXT1 | 1 | 0 |  |
| `ptfx_model_multi_objects_04` | 256x256 | DXT1 | 1 | 0 |  |
| `ptfx_heathaze_n` | 256x256 | DXT1 | 1 | 0 |  |
| `ptfx_multi_sheet_004_debris_s` | 256x256 | DXT1 | 1 | 0 |  |
| `ptfx_gloop_n` | 256x256 | DXT1 | 1 | 0 |  |
| `ptfx_model_afterburner` | 128x128 | DXT5 | 1 | 0 |  |
| `ptfx_model_banknote` | 256x256 | DXT5 | 1 | 0 |  |
| `ptfx_muz_distortion_n` | 512x512 | DXT5 | 1 | 0 |  |
| `ptfx_model_pine_cone` | 128x128 | DXT1 | 1 | 0 |  |
| `ptfx_model_shell_ends` | 256x256 | DXT1 | 1 | 0 |  |
| `ptfx_model_coins_leaves` | 256x256 | DXT5 | 1 | 0 |  |
| `ptfx_lens_water_running_n` | 1024x1024 | DXT1 | 1 | 0 |  |
| `ptfx_model_feather` | 256x256 | DXT5 | 1 | 0 |  |
| `ptfx_lens_water_drop_n` | 256x256 | DXT1 | 1 | 0 |  |
| `ptfx_model_shotgun_shell` | 256x256 | DXT1 | 1 | 0 |  |
| `ptfx_model_pistol_shell` | 256x256 | DXT1 | 1 | 0 |  |
| `ptfx_lens_water_drop_blurry_n` | 256x256 | DXT1 | 1 | 0 |  |
| `ptfx_model_snow` | 128x128 | DXT1 | 1 | 0 |  |
| `ptfx_model_paper_torn` | 256x256 | DXT5 | 1 | 0 |  |
| `ptfx_model_multi_objects_01` | 256x256 | DXT1 | 1 | 0 |  |
| `ptfx_model_glass_shard1` | 128x128 | DXT5 | 1 | 0 |  |
