# Screen and Sound

## Who sees what

From `HandleWeaponDamage` in `core/cl_main.lua`

| Person | Receives |
| --- | --- |
| Victim (hit/killed) | **Full-screen image + sound** from `Screen` |
| Killer | **Sound only** from `Kill.Screen.sound`, no image |
| Bystanders | Only see particles |

So the image is what the victim sees; it must not block vision to the point of being unplayable

## NUI contract

```lua
Screen = { image = "x.png", sound = "x.mp3", duration = 2000, volume = 0.3 }
```

| Part | Value |
| --- | --- |
| File location | `1nfx_weaponskin/html/img/effect/` (and copy into `1nfx_preview/html/img/effect/` too so the `+ TEST EFFECT` button on the Preview page loads the same new image/sound) |
| File name | Must pass `^[\w.-]+$`; no spaces or Thai |
| `duration` | client clamps to 100–5000 ms; common values are 2000 and 3000 |
| `volume` | 0–1, default 0.3, most use 0.3 |
| Display | `#warpper` full screen `background-size: cover` |
| Animation | opacity 0 → **0.8** over 20–70% → 0 |

## Image specs

- 1920×1080 transparent background
- **Leave the center 50–60% clear**; keep the emphasis at the edges
- Never put important elements within 8% of the edges, because `cover` crops on non-16:9 screens
- Maximum opacity ends up 80% because of the animation
- Animated WebP is allowed (`thunderx_anim.webp`, `elys.webp`)

Existing files: 41 PNGs averaging 1.7 MB, 4 WebPs averaging 365 KB. Keep PNG no more than 2 MB, and convert to WebP if a converter exists

### make-screen.ps1

```powershell
scripts\make-screen.ps1 -OutFile x.png -Preset gothic -Primary '#f5efe2' -Secondary '#0b0b10' -Glow '#ffe9b8' -Seed 7
```

Presets (17): `gothic` `bolt` `drip` `hearts` `frost` `circuit` `pixel` `bubbles` `nebula` `tactical` `oni` `dragon` `chains` `shatter` `cyber_hud` `sakura_slash` `holy_halo`

`oni` draws tooth marks in four corners, sakura petals, sparks and the characters 鬼影 bottom center (using `[char]0x9B3C` + `[char]0x5F71`, no kanji embedded in the .ps1 file because PowerShell 5.1 reads it as ANSI); needs Yu Gothic or MS Gothic when generating

Uses only `System.Drawing`, nothing to install. Output is about 350 KB–2 MB. Use for quick prototypes or 2D graphic skins, but **never use flat 2D drawings on realistic / carbon / metal / dark fantasy skins** because in game they look like cartoon clip art; use `render_fx_assets.py` below instead

### render_fx_assets.py (commercial-grade 3D Blender Cycles)

For commercial-grade skins on server `[1nfx]` (on par with `carbon.png`, `eclipse.png`, `royalblood.png`), sculpt and render 3D screen frames with headless Blender Cycles:

```powershell
& "C:\Tools\blender-4.2.3-windows-x64\blender.exe" -b --factory-startup -P scripts\blender\render_fx_assets.py -- `
    --prefix onikage `
    --out-screen "<1nfx_weaponskin\html\img\effect>" `
    --out-ptfx "<weapon_onikage\source\fx3d>" `
    --primary "#dc0008" --secondary "#c4913a" --dark "#07070a" --samples 44
```

- Creates both `<prefix>.png` (Hit: sharp 3D carbon armor frame around the screen edge) and `<prefix>_kill.png` (Kill: layered 3D carbon armor + 3D oni horns + blood ruby crystals + carbon smoke along the edges) plus a 3D sprite set to embed in `.ypt`
- Forces the central 75–82% of the screen to exactly `alpha = 0` (`center50_max_alpha = 0`), no tint over the center and no blocking of the crosshair
- Uses Cycles `CPU` + `OpenImageDenoise` to avoid the hanging PTX compile problem of new-architecture GPUs in Blender 4.2 (a full set renders in about 10–15 seconds)

### render_clean_screens.py (7 studio-grade clean screen frames, Pure-NumPy SDF)

For every commercial skin line (`street_arcade`, `street_racing`, `mono_street`, `mecha_armor`, `clean_lux`, `kawaii_mascot`, `sweet_confection`, `holy_gothic`, `velvet_venom`, `obsidian_beast`) use **`scripts/blender/render_clean_screens.py`** through Blender Python (no extra libraries, takes ~1.5–2.5 s, and **asserts `center60_max_alpha == 0` on every file**):

```powershell
& "C:\Tools\blender-4.2.3-windows-x64\blender.exe" -t 10 -b --factory-startup --python-exit-code 1 `
  -P scripts\blender\render_clean_screens.py -- `
  --preset street_arcade --id popcore --out "<effect_dir>" `
  --primary "#f3ddc1" --accent "#ff3a98" --glow "#29e8ff" --secondary "#ffd43b" --dark "#181a22"
```

| Preset (`--preset`) | Screen edge design (`1920×1080` RGBA, `center60_max_alpha = 0`) | Suits line / family |
| --- | --- | --- |
| `street_arcade` | Rounded cream-charcoal armor corner frames + diagonal warning stripes + puffy 3D star emblems in 4 corners + top-bottom halftone dots | `street_arcade`, `pop_arcade` |
| `motorsport` | 2×2 diagonal checkered-flag corners (Hit 2 corners / Kill 4 corners) + lime-red neon speed lines | `street_racing` |
| `mono_editorial` | Sharp hairline cracked glass top left + diagonal tape stripe top right + black-white Hangtag label (Kill) | `mono_street`, `silver_chain` |
| `mecha_hud` | Riveted metal armor corner frames in mech cockpit style + side Telemetry scale lines + top-bottom bars | `mecha_armor`, `clean_scifi` |
| `starburst_clean` | Crisp white 4/8-point star flares around the edges + floating pearl sparkles at the outer edge (clear and easy on the eyes) | `kawaii_mascot`, `clean_lux`, `pastel_jewel`, `cozy_pet` |
| `cloud_lace` | Pastel scalloped lace frame with an oval opening at center + puffy glossy 3D clouds in 4 corners + upright stars/hearts floating at the outer edge | `kawaii_mascot`, `sweet_confection`, `pastel_jewel` (`plush_cloud`) |
| `gothic_filigree` | Gothic church crest at top edge and silver-gold thorn vines/scrollwork in 4 corners + faceted gems + thin dark edge shadow (center 100% clear) | `holy_gothic`, `velvet_venom`, `obsidian_beast`, `silver_chain` (`spectral_cross`) |

### 3D Cycles Clean Perimeter Screens (main standard for commercial skins, no AI Clipart smell!)

> [!CAUTION]
> **Real in-game lessons (`GLACIA v1` & `v3`):**
> 1. Flat 2D NumPy triangles/snowflakes (`v1`) look like MS-Paint clip art
> 2. Using `image-generator` for symmetrical fairytale scrollwork around all 4 sides (`v3`) **is instantly recognizable as "AI made"** and cluttered (`46%` coverage) compared with real commercial images on the server such as `winterfrost.png` (cracked ice glass + sharp faceted crystals only at bottom corners + thin cold mist) or `eclipse.png` (sharp energy streaks on a thin dark edge)

For commercial skins (ice / carbon / metal / sci-fi / clean fantasy):
1. **Sculpt and render true 3D corner frames in Blender 4.2 Cycles (`film_transparent = True`, orthographic `1920×1080`)**, e.g. 3D beveled cracked frosted glass pieces + sharp faceted obsidian-ice crystals placed only in 2 corners (Hit `<= 12–16%`) or 4 slightly asymmetric corners (Kill `<= 22–28%`), plus razor-sharp hairline glass cracks and thin outer-edge mist (**never symmetrical fairytale scrollwork around all 4 sides!**)
2. Enforce **`center60_max_alpha == 0`** (`x ∈ [384..1536]`, `y ∈ [216..864]`) on every file, and always copy into both `1nfx_weaponskin/html/img/effect/` **and** `1nfx_preview/html/img/effect/`
3. Use `lib_weapon_craft.extract_screen_overlay(..., mode="dark_bg")` only when importing black-background Cycles renders or real studio images that have been visually checked to have no cluttered AI scrolls at the edges

### Free-form set-specific screen frames with `lib_weapon_craft.ScreenCanvas` (street/flat graphic work only)

When a skin has an identity not covered by the 7 presets above (e.g. a music beat circuit frame, set-specific flower petals, floating lantern frame or specific sketch pattern), write the compositing code in `weapon_<id>/source/build_<id>.py` through **`lib_weapon_craft.ScreenCanvas`**, which runs on Pure-NumPy SDF and enforces the center check automatically:

```python
sc = wc.ScreenCanvas(1920, 1080)
sc.vignette("#ff8fc7", strength=0.35, power=2.0)
sc.cloud_scallop_border(col_hex="#fff6fb", rim_hex="#ff9ec6", depth_px=82.0, puffs=14)
# Draw extra set-specific SDF shapes with sc.over(col_rgb, alpha_mask), outer edge only
path, c60_max, cov = sc.save_verified(os.path.join(effect_dir, f"{sid}_kill.png"))
```

- `sc.save_verified(path)` fades out the central `60%` area (`x ∈ [384..1536]`, `y ∈ [216..864]`) and does `assert c60 == 0` every time before saving the PNG; never skip this guard
- Keep total overlap (`coverage`) at **`10–18%`** for Hit and **`18–32%`** for Kill (avoid edges so thick they cover the minimap or player health bar)

### PvP Zero-Screen-Clutter mode (competitive / lightning / sharp street lines)

From studying 60 real commercial FiveM weapon showcase clips, fast PvP lines (`sky_thunder`, `spectral_cross`, `mono_drip`, `motorsport`) tend **not to cram thick screen frames on Hit**:
- **Level 1 (Hit Ultra-Light / Kill Framed):** Hit uses only very faint corner lines or flares (`coverage <= 12%`, `duration = 900–1200 ms`), then the full-edge frame on Kill (`duration = 1800–2200 ms`)
- **Level 2 (PvP Zero-Hit-Screen):** leave `Hit.Screen.image` empty (set only `sound` so the impact is heard clearly) and show an image only on `Kill.Screen`
- **Level 3 (Pure PvP Audio-Only):** when the owner clearly says no edge images at all, set only `sound` in `Hit.Screen` and `Kill.Screen` with no `image`, so the center view stays `100%` clear through the whole fight

## Sound specs

Existing files: 39 mp3 averaging 71 KB, 4 ogg averaging 30 KB, 4 wav averaging 396 KB

| Slot | Length | Note |
| --- | --- | --- |
| Hit | No more than 1 second | Plays often, so must not annoy |
| Kill | 1–2 seconds | A clearer finishing sound |

### make-sound.ps1

```powershell
scripts\make-sound.ps1 -OutFile x_hit.wav -Preset bell -Kind hit -Seed 7
```

| Preset | Character | RMS hit/kill (dBFS) | Recommended volume |
| --- | --- | --- | --- |
| `bell` | Bell | -18.6 / -16.6 | 0.3 |
| `thunder` | Lightning strike | -23.1 / -22.0 | 0.4 |
| `chime` | Note-running chime | -14.7 / -18.4 | 0.25 |
| `toy` | Bouncy toy | -14.5 / -12.7 | 0.25 |
| `glitch` | Digital breakup | -14.9 / -14.9 | 0.25 |
| `coin` | Game coin | -9.8 / -9.8 | 0.12 |
| `splash` | Water splash | -17.7 / -17.4 | 0.3 |
| `slime` | Viscous liquid | -17.9 / -17.5 | 0.3 |
| `cosmic` | Upward sweep with echo | -13.9 / -16.9 | 0.25 |
| `blade` | Blade slice | -19.8 / -21.5 | 0.35 |
| `gunmetal` | Heavy metal | -23.8 / -26.0 | 0.45 |
| `oni` | Low drum + sword slash (kill has low resonance) | -21.0 / -20.8 | 0.35 / 0.4 |
| `dragon_roar` | Deep resonant dragon roar + slicing wind | -19.5 / -18.2 | 0.35 |
| `chain_whip` | Whipping, clashing iron chain | -17.2 / -16.4 | 0.3 |
| `shatter_glass` | Glass/crystal shattering | -16.8 / -15.9 | 0.28 |
| `holy_choir` | Sacred church choir chord | -18.0 / -16.5 | 0.3 |
| `katana_sheathe` | Samurai sword swish + sheathing (`chink`) | -18.9 / -17.8 | 0.32 |
| `cyber_blast` | Cyber laser pulse + sub bass | -16.1 / -15.4 | 0.25 |

Output is WAV 16-bit mono 44.1 kHz, 69–138 KB, peak -1 dBFS. The volume values above are computed from loudness, not actually listened to, so the owner must listen and judge

Synthesized sounds are original. If the owner brings sounds from elsewhere, ask the source and usage rights

## In the skin spec

`new-skin.ps1` always creates two sound files: `<id>_hit.wav` (short) and `<id>_kill.wav` (longer, with a tail) from `fx.sound.preset`. For a kill sound in a different style set `fx.sound.kill_preset`. One full-screen image serves both Hit and Kill unless `fx.screen.kill_preset` is set (plus `kill_primary`, `kill_secondary`, `kill_glow` for different colors), which adds `<id>_kill.png`

Choose sound and image to match the particle: a Hit with `slash_arc` pairs with `blade` or `katana_sheathe`, a Kill with `rune_circle` and `pillar` pairs with `holy_choir` or `bell`, electric themes pair with `thunder` and the `bolt` image, and so on. The kill sound's emphasis should sit near the Kill `flash` timing (about the first 0.3 seconds)


### Using themes

When the spec has `fx.theme`, `new-skin.ps1` fills missing values in `fx.screen` and `fx.sound` from the theme: hit and kill image presets, hit and kill sound presets, and image colors (primary = theme main color, secondary = dark color, glow = secondary color, including values changed via `theme_colors`). The mapping table for all 36 themes is in `particles.md`, section "Ready-made themes". Values written in the spec always beat theme values, so you may set only `hit_volume` and `kill_volume` and leave the rest to the theme (for studio-grade commercial work, create edge images with `render_clean_screens.py` (7 kinds) or `lib_weapon_craft.ScreenCanvas` instead of `make-screen.ps1`)

The 17 image and 18 sound presets are still the original set, so some themes use the nearest preset instead of a custom one (`casino` uses the `pixel` image, `inferno` uses the `blade` hit sound). If that set is commercial work, consider adding a new preset in `make-screen.ps1` or `make-sound.ps1`
