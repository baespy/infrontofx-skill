# Clean Pro-Studio Weapon Craft (Street-Arcade, Minimal Designer & Commercial Standard)

This document summarizes studio-grade commercial rules for 2D/3D modeling, night lighting/color and VFX behavior for clean-style weapon sets (`street_arcade`, `street_racing`, `mono_street`, `mecha_armor`, `clean_lux`, `pop_arcade`, `clean_scifi`), extracted from studying **60 sets** of real commercial FiveM weapon skins (21 sample image sets + 39 in-game demo clips: YouTube 23 + TikTok 16)

> **Originality Rule:** everything in this file is visual engineering and proportion principles only. **Never copy set names, logos, watermarks, characters/mascots or textures of other creators.** Every set must get a new name, a newly designed emblem and a completely new detail layout

---

## 1. Clean Silhouette Discipline (`Clean Silhouette Envelope`)

The number 1 difference between real commercial studio work and generic procedural work is **controlling the `silhouette` edge to be crisp, smooth and tight to real weapon anatomy**:

| Weapon slot | Clean proportion limits | Do not (Anti-Patterns) |
| --- | --- | --- |
| **`Poolcue`** | **Slim straight billiard-cue shape (`max_radius_xy <= 0.022 m`)**, length `0.82–0.85 m` (`Z ∈ [-0.14, +0.69] m`). Zones: collar + body-hugging bumper rails + 1 flush-set 3D round emblem + tight rounded cue tip | No large winged scepter heads, giant crescents, or clutter protruding mid-shaft (unless the owner explicitly orders a "magic staff/glaive/scepter" brief) |
| **`Bottle` (short knife/dagger)** | **Compact tactical/designer knife**: `Z ∈ [-0.055, +0.285] m` (length `~0.33–0.35 m`), edge faces `+X`, spine `-X`, hand guard (`bolster`) width `<= 0.044 m`, with slim armored spine rails tapering to the tip and a chamfered pommel ring | No widening the guard like a greatsword, no blunt square block at the blade root, no flat blade without a `shinogi` ridge |
| **Grip points (`Grip Safety`)** | The `Gun_GripR` range (`Z ∈ [-0.038, +0.032]`) and `Gun_GripL` on `Poolcue` (`Z ∈ [+0.355, +0.465]`) use smooth fine-grooved rubber grip or smooth rounded sleeve (`Ø 27–32 mm`) | No spikes, thorns or protruding plates in the palm area |

---

## 2. Stain-Free Satin Surfaces + Molded Rounded Edges (`Noise-Free Satin & Molded Fillets`)

Studio-grade clean work **does not use messy procedural Voronoi / Noise** on smooth surfaces like rust/stone weapons:

1. **Molded/CNC rounded edges (`Molded Rounded Fillets`):**
   - All armor parts, side rails, grip frames and blade spines use `1.4–2.4 mm` rounded bevel (`2–3 segments`, `profile ≈ 0.55`) to catch soft rim highlights when baked into `emissive.sps`
2. **Clean satin light + AO only in joint grooves (`Clean Cavity AO`):**
   - Main surfaces (`satin_cream`, `satin_pink`, `charcoal`, `rubber_grip`) use smooth clean shading, contrasted with **strong Ambient Occlusion only in deep joint grooves `0.8–1.2 mm`** and soft Rim Fresnel (`10–16%`)
   - Anodized metal blades (`fade_blade`) use smooth gradients (4–5 `gradient stop`s, e.g. purple → hot pink → coral orange → gold) mixed with fine `anisotropic hairline brush` and an `edge gleam` line on the cutting edge
3. **One shared flush 3D emblem across the set (`Shared Signature Medallion`):**
   - Use a flush-set 3D round emblem (`flush recessed bezel + chrome rim + puffy dome + 3D icon`) on the `Poolcue` collar and the `Bottle` guard pivot to instantly tie the set into one family

---

## 3. Storytelling with 2D Vector Graphics at True UV Proportion (`Aspect-Corrected Decal Atlas`)

For `street_arcade`, `pop_arcade`, `mono_street` and `clean_scifi`, premium feel comes from **razor-sharp vector stickers printed on the parts**:

1. **Use `scripts/blender/clean_forge.py` + `GraphicCanvas` (Pure-NumPy SDF, no separate Pillow/Python install):**
   - Draw shapes with Signed Distance Field (SDF) with subpixel anti-aliasing: diagonal warning stripes (`hazard_stripes`), gradient dots (`halftone_band`), triangle warning sign (`caution_badge`), crossed circle sign (`no_badge`), stars, lightning, barcodes and crisp pixel lettering (`PLAY`, `01`, `1UP`)
2. **Correct Signed-Distance Box formula for `rect()`:**
   - Never use only `hypot(max(|dx|-hw, 0), max(|dy|-hh, 0))` when `radius = 0`, because inside the rectangle you get `sdf = 0`, making alpha `0.5` (half faded)! Use the full formula:
     ```python
     sdf = np.hypot(np.maximum(dx, 0.0), np.maximum(dy, 0.0)) + np.minimum(np.maximum(dx, dy), 0.0) - radius
     ```
     so inside the box is truly negative (`alpha = 1.0`, fully opaque)
3. **Correct `aspect_v` by each part's real surface area (never use 1:1 on long rods!):**
   - `aspect_v = physical_height_V / physical_width_U`
   - Real examples:
     - **`Poolcue` sleeve** (`circumference ≈ 0.094 m`, `height ≈ 0.520 m`): use `av_p ≈ 5.4` and keep the visible `V` range clear of the metal collar (`Z = 0.355..0.475` is covered by the left-hand sleeve -> never place text across the collar joint!)
     - **`Bottle` spine armor plate** (`width ≈ 0.0155 m`, `height ≈ 0.1345 m`): use `av_b ≈ 8.4`, as a separate `blade_atlas.png` apart from `poolcue_atlas.png`
   - Letter sizes `cell_u` / `cell_v` must be set so `cell_v * physical_H ≈ (1.25–1.40) * cell_u * physical_W`, so letters do not stretch tall or get cut (`PLAY`, `01`, `1UP`, no more than 4 letters on narrow signs)

---

## 4. Day and Night Color/Contrast Rules (`Day & Night 3-Value Blocking`)

Combat and Preview screens in FiveM happen both at noon sun and at night (never make pure white / light silver weapons with thin lines, because at 3–4 m in GTA V sunlight they look as dull as a white PVC pipe!):

- Limit the palette to **3 clearly contrasting values (Dark Anchor + Bright Shell + Vivid Accent)**:
  - **Dark Anchor (`35–45%`):** carbon black/obsidian (`#0c1018`) on grip sleeves, spine armor, zone bands and frame edges: keeps the silhouette crisp in strong sun
  - **Primary Shell (`40–50%`):** white ceramic/warm cream/brushed chrome (`#edf5fc`, `#f3ddc1`): reads clearly late at night
  - **Vivid Accent (`10–15%`):** saturated set color (`#0098ff` → `#48e8ff`, `#ff3a98`, `#9eff00`) in crystal glass slots and `2.8–3.8 mm` thick light grooves (thick enough to read at 3–4 m camera distance!)
- **Controlled glow (`Controlled Emissive`):** bright only in inlay grooves, blade edge or emblem, not the whole weapon glowing white and swallowing detail under PostFX Bloom

---

## 5. VFX Hierarchy That Does Not Block Sight (`Tiered Non-Occluding VFX: Hold < Hit < Kill`)

From studying 24 real combat clips:

1. **Hold (light, clean, does not cover the character):**
   - Double ribbon lines (`ribbon_trail` with `blend: "normal"` paired with `ribbon_halo` with `blend: "add"` `alpha <= 0.25`) + icons floating off the body at only `3–5 per second` (`gravity: -0.25..-0.35`, `attach: 0`)
2. **Hit (fast, sharp, no eye-searing flash):**
   - Done within `0.50–0.58 s` (small `flash` `0.50–0.55 m` + `energy_slash` + `impact_star` + `shape_burst` in `normal` blend, clear color without white-out)
   - Full-screen Hit image (`1920×1080`) faint only on the outer edge (`10–14%`), and the center `60–75%` must be **exactly `alpha = 0`**
3. **Kill (bold, readable late at night but not white-out):**
   - Ground `pop_seal` uses `blend: "normal"` + `emissive: 2.6–3.2` (crisp color day and night, less additive overflow) + `ground_shock` + parabolic icon fountain (`accelKeys`) + floating mid-air ring (`popcore_kill_burst`)
   - Full-screen Kill image (`1920×1080`): 4-corner frame in the weapon's style, center `60%` left clear (`alpha = 0`) so it does not block continuous aiming in multi-player fights

---

## 6. Using `scripts/blender/clean_forge.py`

```powershell
$b = 'C:\Tools\blender-4.2.3-windows-x64\blender.exe'

# 1. Run a quick preview (check proportions, stickers, round emblem and collar joint)
& $b -t 10 -b --factory-startup --python-exit-code 1 `
  -P ".claude\skills\infrontofx\weapon-forge\scripts\blender\clean_forge.py" -- `
  --spec "resources\[resources]\[weapon]\weapon_<id>\source\spec.json" `
  --out "resources\[resources]\[weapon]\weapon_<id>\source" --preview --samples 24

# 2. Bake 1024 + 96x96 icon pair + export .ydr/.ytd into stream/
& $b -t 10 -b --factory-startup --python-exit-code 1 `
  -P ".claude\skills\infrontofx\weapon-forge\scripts\blender\clean_forge.py" -- `
  --spec "resources\[resources]\[weapon]\weapon_<id>\source\spec.json" `
  --out "resources\[resources]\[weapon]\weapon_<id>\source" `
  --bake 1024 --icons --ydr "resources\[resources]\[weapon]\weapon_<id>\stream" --samples 32
```

> **Hardware rule for this machine:** always pass `-t 10` and run no more than 3 Blender processes at once (recommended: 1 at a time, sequentially)

---

## 7. Guide to 4 Clean Commercial Lines & Compact Kill VFX Options (upgraded from case studies of 3 more lines)

Besides `street_arcade` (cream-pink-stickers), commercial work has 3 more clean forms that can be reproduced systematically with `clean_forge.py` and themes in `ptfx-themes.json`:

| Line | Silhouette and signature 3D details | Palette / night material mode | VFX & Screen Overlay recipe |
| --- | --- | --- | --- |
| **`street_arcade`** | Slim straight `Poolcue` + rounded side rails + puffy 3D emblem; `Bottle` smooth-spine armored knife + gradient blade | Warm cream + hot pink + charcoal + yellow/cyan (`satin` + `fade_blade`) | `arcade_clean` theme + 4-corner frame with star emblem (`center alpha = 0`) |
| **`street_racing`** *(Motorsport)* | Smooth straight `Poolcue` with checkered band (`style.checker: true`) + twin neon coil rings; `Bottle` tactical knife with sawtooth spine (`style.sawback: true`) + neon-glowing edge | Matte carbon black (`#111316`) + graphic white (`#f5f7fa`) + neon lime (`#9eff00`) + red stripe (`#ff2a3a`) | `motorsport` theme: lime ribbon + white exhaust puffs on hold, lime flames + black-white checkered squares on hit/kill, diagonal checkered-flag corner frames (Hit 2 corners / Kill 4 corners) |
| **`mono_street`** *(Monochrome Hype)* | **Twin Black/White Colorway** packs on the same shape + **`style.sawback: true`** + **metal ball-chain hangtag on the collar/guard (`style.hangtag: true`)** clear of the palm zone | Pure black-white (`#111216` / `#f4f4f6`) + brushed chrome (**no neon at all**) | `mono_drip` theme: slim wide-whipping white ribbon + white symbols (`∞`/`✦`) on hold, **black charcoal smoke `shadow_smoke` (`normal`) cut by bright white sparks and 4-point stars** on hit/kill (reads clearly day and night!), Editorial screen frame (cracked-glass corner + diagonal tape stripe + top-right label) |
| **`kawaii_mascot`** *(exception: cute/plush line)* | Only when the owner directly orders a cute style: candy-stripe shaft + 3D bow at the guard + cute 3D head on top; cloud-wave edged knife + tiny charm on a chain at the guard | Milk white + soft pink + lavender + peach + gold (soft vinyl `gloss`) | Puffy white cartoon clouds (`blend: "normal"`) around a pink core + 4/5-point stars floating up + lacy cloud-edge frame with an oval opening at screen center (`alpha = 0`) |

### Compact No-Seal Kill VFX rule (for PvP / street / mono / toy / clean ice lines)
- **Not every set needs a ground magic circle or giant light pillar (over 75% of the 39 real commercial clips have no ground circle!):** for `clean_tech`, `street_racing`, `mono_street`, `crystal_sleek` and `kawaii_mascot`, using **localized burst effects or high-contrast vertical beams** (lime flames + checkers, black `shadow_smoke` + bright white sparks, lightning/ice spears striking vertically + sharp swirl, or white cartoon cloud pillar + stars) feels cleaner, makes corpse state easier to read in multi-player fights, and is lighter in night scenes
- `clean_forge.py` supports extra switches in `spec.json -> "style"` right away: `"checker": true` (2×2 checkerboard instead of diagonal stripes), `"sawback": true` (sawtooth spine on blade back), and `"hangtag": true` (hand-safe metal ball-chain hangtag)

---

## 8. Iron "Do Not Repeat" Rules ("Anti-Lotus & Anti-Fantasy-Toy Law": lessons from 39 real clips & the `GLACIA v1–v2` fixes)

From the failure of `GLACIA v1–v2` (which the owner pointed out directly: *"เหมือนดอกบัว ไม่คลีน ไม่เหมือน 39 คลิปที่ส่งมา"* (looks like a lotus, not clean, not like the 39 clips sent)) to the new standard **enforced as the default for every set in `lib_weapon_craft.py`**:

| What broke in the old approach (never repeat!) | New enforced rule in `weapon-forge` (Clean Pro-Studio Default) | Real tool in `lib_weapon_craft.py` |
| --- | --- | --- |
| **Poolcue head flared like a lotus (`X ±68 mm`)**: wings/crystal rods splayed around the scepter tip like an RPG magic staff | **Poolcue must always be a slim straight shaft (`max_r <= 21 mm`)!** Even for crystal/ice/lightning themes, use a CNC straight shaft + `0.9 mm` shadow grooves + thin `1.8 mm` inlay light strip + slim single-axis crystal spear tip (`<= 20 mm`): **never splay petals/wings sideways** unless the owner explicitly says "magic scepter/big wings/big-head mascot" | `sculpt_sleek_cue(forge, style="clean_tech" \| "street_clean" \| "crystal_sleek" \| "chrome_wrap")` + `sculpt_ball_chain_tag(...)` |
| **Bottle fantasy sword with a giant guard (`108 mm`) + cartoon triangle spikes stuck on the blade back + blunt cylinder handle** | **Bottle / Knife must be a modern knife with real anatomy!** Curved handle with 3 finger grooves (`ergonomic grip`) + chamfered CNC scales + flush Torx screws + compact single-side finger guard (`bolster <= 36 mm`) + flat sharp ground blade (Tanto / M9 Bowie / Karambit / Stiletto), no plastic-lump spikes on the spine! | `sculpt_tactical_knife(forge, style="cyber_tanto" \| "m9_bowie" \| "karambit" \| "stiletto_clean")` |
| **Voronoi crack texture/glow over the whole grip**, looking messy and glaring like a plastic toy | **Clean surface rule `70 / 20 / 10`:** `65–75%` smooth surface without noise specks (pearl white ceramic, matte anodized black, brushed chrome), `20%` real CNC grooves + matte diamond-pattern rubber grip + crisp TrueType graphics `2048px`, `5–10%` thin sharp inlay light lines | `setup_clean_studio()` + `pbr_clean_ceramic` / `pbr_clean_anodized` / `pbr_knurled_grip` / `pbr_brushed_chrome` / `pbr_clean_frost_glass` / `pbr_inlay_glow` / `pbr_clean_decal` |
| **Blocky `5×7` pixel letters** on weapon stickers | **Always use TrueType Vector `2048×2048`** (fonts `Bahnschrift`, `Impact`, `Segoe UI Black`, `Consolas` via Windows `.NET System.Drawing` anti-aliased) so letters, diagonal stripes, checkers, barcodes are as crisp as real studio screen printing | `render_vector_decal(out_path, w=2048, h=2048, commands=...)` |
| **Hit/Kill frame 50% thick covering the screen + murky ground magic circle** | **PvP-Clean Default:** Hit screen faint only at corners `<= 14%` (or fully off for pure PvP), Kill screen `<= 24%` (`center60_max_alpha = 0`), Kill VFX favor sharp vertical elements or dense smoke cut by white sparks instead of an opaque ground circle | `extract_screen_overlay(..., center_rx=0.40, center_ry=0.39)` + Compact Kill themes in `particles.md` |

**`GLACIA v4 → v5` lesson (owner tested in game: "กากมากๆ", very bad):** the `emissive` shader shows baked color as is, so bake-time lighting is the in-game look. `v4` used `world_strength 1.12` + high clearcoat/metallic + several white sleeve segments + several thin stripes; result: black turned silver and the whole grip looked like white PVC pipe. `v5` fixed it with `world_strength 0.55`, `exposure -0.45`, matte black `body` (`roughness ~0.4`, `metallic ~0.25`, `coat ~0.12`), decal `coat <= 0.2`, only 2–3 large color blocks (gradient `#082f8c → #138fe8 → #4fd2ff` across the `v0/v1` range of `gradient`) + 1 large white lettering spot. Before every bake, view the preview and check the black parts are still truly black, not silver-grey

### Table of 8 main lines from 39 clips + 28 sets (original guidance, never copy brands)

| Line | Poolcue silhouette | Bottle / Knife silhouette | Palette & main materials | Signature VFX |
| --- | --- | --- | --- | --- |
| **1. Aerospace Clean-Tech / Frost** | `sculpt_sleek_cue("clean_tech" \| "crystal_sleek")` (`max_r <= 18 mm`) | `sculpt_tactical_knife("cyber_tanto" \| "karambit")` | White ceramic + matte gunmetal + thin cyan inlay strip | Thin ribbon → cyan flash → swirl/vertical spear |
| **2. Monochrome Hype + Hangtag** | `sculpt_sleek_cue("street_clean", has_hangtag=True)` | `sculpt_tactical_knife("m9_bowie", has_hangtag=True)` | Carbon black + chalk white + chrome (no neon) | White ribbon → black smoke cut by bright white 4-point stars |
| **3. Motorsport Racing** | `sculpt_sleek_cue("street_clean")` + TrueType checkers | `sculpt_tactical_knife("m9_bowie")` + neon-glow edge | Carbon black + white + neon lime + red line | Lime ribbon → lime flame + checkers |
| **4. Street-Arcade Designer** | `sculpt_sleek_cue("street_clean")` + vector stickers | `sculpt_tactical_knife("stiletto_clean")` + gradient blade | Warm cream + hot pink + charcoal + anodized blade | Double ribbon → clean stars/lightning + corner frame |
| **5. Clean Crystal / Frost Tactical** | `sculpt_sleek_cue("crystal_sleek")` slim crystal spear tip | `sculpt_tactical_knife("cyber_tanto")` smooth sharp frost blade | Ice white + slate black + chrome + smooth frost sapphire | Thin ice ribbon → vertical ice spear + sharp sparks |
| **6. Sculpted Chrome / Fluid Wrap** | `sculpt_sleek_cue("chrome_wrap")` wrapped tight to the shaft | `sculpt_tactical_knife("stiletto_clean" \| "karambit")` | Gloss black + chrome/white wrap + 1 accent | Accent ribbon → black smoke + flame/orbit |
| **7. Clean Elemental Strike** | `sculpt_sleek_cue("clean_tech")` white-gold or gunmetal | `sculpt_tactical_knife("m9_bowie" \| "stiletto_clean")` | Pearl white-gold or silver-black + blue-white lightning | Lightning running up the shaft → vertical lightning strike from the sky |
| **8. Kawaii Molded Toy** *(only when a cute style is ordered)* | Slim shaft `<= 17 mm` + 1 smooth puffy OpenVDB SDF charm on top | Short cloud-wave edged knife + small charm | Smooth pastel (`pbr_clean_ceramic`) + soft gold | White cartoon clouds + floating stars/hearts |


