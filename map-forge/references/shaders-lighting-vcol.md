# RAGE Shaders, Vertex Color Lighting & Embedded Lights

All material, light and Vertex Color recipes below are verified from real `.ydr` binaries of 12 production maps

## 1. The secret of RAGE Vertex Color (`Color 1` / `DIFFUSE`)

In GTA V / FiveM the `RGBA` channels of vertex color (`Color 1`, type `BYTE_COLOR`, domain `CORNER`) are **not** multiplied straight into surface color like ordinary games; the RAGE engine uses them separately to control day/night lighting:

| Channel | Role in GTA V RAGE Engine | Recommended for exterior surfaces | Recommended for interior/under lamps (Interior / Under Lamp) |
| --- | --- | --- | --- |
| **R (Red)** | **Natural Daylight / Sky Ambient** | `160–255` (multiply Cycles AO into this channel!) | `20–90` (dark to outside sky light) |
| **G (Green)** | **Artificial Night Ambient** | **Always `0`!** (never 255, or walls glow deceptively at night) | `80–200` (graded bright only under lamps or in rooms) |
| **B (Blue)** | **General AO / Indirect Bounce** | `160–255` (multiply Cycles AO into this channel!) | `140–255` |
| **A (Alpha)** | **Tint / Blend Mask** | `255` (fully opaque) | `255` |

### `#FF00FF` iron rule for outdoor maps
- The standard value pro studios use on outdoor architecture (`tops_uptown_garagejob`, `tops_v2_rebel`, `id1_33_hospital`, `id1_33_ground`) is **`RGBA = (255, 0, 255, 255)`** (`#FF00FF`)
- **AAA upgrade recipe (Cycles AO + RAGE Split):**
  1. Bake Ambient Occlusion with Cycles (e.g. 32–64 samples) giving `ao` in range `0.0..1.0`
  2. Compress the range so it is not pitch dark: `ao_soft = 0.58 + 0.42 * ao` (crevices about `148`, open areas `255`)
  3. Write into `"Color 1"` per vertex corner:
     - **General exterior surfaces:** `R = ao_soft`, `G = 0.0`, `B = ao_soft`, `A = 1.0`
     - **Surfaces under a pavilion roof with lamps:** `R = ao_soft * 0.75`, `G = 0.25–0.45` (only near lamps), `B = ao_soft`, `A = 1.0`
     - **Roads/plazas lit by street lamps:** grade `G` as a soft circle `0.0 -> 0.40` only under lamp post positions
- **When to use pure white `(255, 255, 255, 255)`?** only for `emissive*.sps` materials or specs where the owner asks for full brightness 24 h (but realistic maps should not use it on the whole island's floors/walls, because at night it looks flat and deceptively bright)

## 2. RAGE Shader recipes actually used (Verified Production Presets)

Sorted by real usage frequency in production maps, with verified parameter values:

| Shader | Used for | Required Samplers | Key parameters (Verified Defaults) |
| --- | --- | --- | --- |
| **`normal_spec.sps`** | **Main workhorse!** paving stone, wood, concrete, brick, metal, marble | `DiffuseSampler`, `BumpSampler` (DX `-Y`), `SpecSampler` | `bumpiness=0.8..1.2`, `specMapIntMask=1.0`, `specularIntensityMult=0.15..0.55` (matte stone 0.15, coated wood 0.30, metal 0.65), `specularFalloffMult=25..100`, `specularFresnel=0.75..0.97` |
| **`normal.sps`** | matte surfaces needing no separate gloss control (plaster, soil, grass) | `DiffuseSampler`, `BumpSampler` | `bumpiness=1.0`, `specularIntensityMult=0.125`, `specularFalloffMult=100.0`, `specularFresnel=0.97` |
| **`default.sps`** | flat color, micro-swatch `4x4`, secondary/under-base parts | `DiffuseSampler` | `wetnessMultiplier=1.0` |
| **`normal_spec_detail.sps`** | large floors or walls wanting fine grain up close | `DiffuseSampler`, `DetailSampler`, `BumpSampler`, `SpecSampler` | `detailSettings=[0.6, 0.6, 8.0, 8.0]`, `bumpiness=0.5..1.0`, `specularIntensityMult=0.5..1.0`, `specularFalloffMult=30.0`, `specularFresnel=0.8` |
| **`decal.sps`** / **`normal_spec_decal.sps`** | floor logo, road lines, stains, wall stickers | `DiffuseSampler` (DXT5 alpha) [+ `Bump`/`Spec`] | place above floor `0.008–0.015m` against Z-fighting, `specularIntensityMult=0.125`, `specularFalloffMult=100.0` |
| **`glass_env.sps`** | skylight roof glass, building glass, glass guard rails | `DiffuseSampler` (DXT5 alpha 20–45%), `BumpSampler`, `SpecSampler` | `bumpiness=1.0`, `specularIntensityMult=0.125..0.5`, `specularFalloffMult=400.0`, `specularFresnel=0.97` |
| **`cutout.sps`** / **`cutout_fence.sps`** | mesh fences, fretwork iron, leaves/vines | `DiffuseSampler` (DXT5 hard alpha) | `HardAlphaBlend=1.0`, `wetnessMultiplier=1.0` |
| **`emissive.sps`** | lamps, signs glowing all day | `DiffuseSampler` | `emissiveMultiplier=1.5..3.5` (never above 5.0 or bloom breaks) |
| **`emissivenight.sps`** | **Top recommendation for outdoor windows/light signs!** lit only at night | `DiffuseSampler` | `emissiveMultiplier=1.0..2.5` (no glow by day and **nearly black by day**: thin LED strips on steps/bright floors once became black dotted lines across the plaza; hide under stair nosing or use `Drawable.lights` instead) |
| **`emissive_alpha.sps`** / **`emissivestrong_alpha.sps`** | neon letters on transparent background, glowing symbols | `DiffuseSampler` (DXT5 alpha) | `emissiveMultiplier=1.0..2.5` |
| **`water_fountain.sps`** / **`water_poolenv.sps`** | fountain basin, reflecting pool, decorative stream | (Water shader uses no ordinary diffuse) | **Clear resort fountain recipe (`dt1_13_fountainwater.ydr`):** `FogColor=[0.46, 0.78, 0.86, 0.16]`, `SpecularFalloff=2000.0`, `SpecularIntensity=10.0`, `RippleScale=0.20`, `RippleBumpiness=0.55` + light stone basin floor (`CREAM`) + PTFX `core` (`ent_amb_fountain_double`, `ent_amb_fountain_pour`, `ent_amb_water_splash_wide`) in `client/fountain.lua` (distance-streamed, 0.00ms) |

### Floodlit 24/7 PvP Stadium Vertex Color recipe (for Airdrop / Warzone played at night `21:30 / 23:00 / 01:00`)
- Instead of flat `emissive.sps` over the whole arena (which removes daytime shading and looks like a toy), use **`normal_spec.sps` / `default.sps`** with **Floodlit Stadium VCol**:
  - `R = ao_soft` (`0.72..1.0` gives realistic crevice shading under daytime sun)
  - **`G = 0.56..0.66` (`145..168`)** instead of `0` so at night the arena is evenly bright across the turf like a floodlit stadium, enemies 100% visible without deceptive glow (set `budgets.max_outdoor_vcol_g = 175` in `map-spec.json`)
  - Embed high-intensity `POINT` lights on 8 spotlight masts around the arena edge for warm night light and shadow

## 3. DirectX `-Y` Normal Map and Specular Map rules

- **Normal Map (DirectX Convention):** Blender and OpenGL tools use `+Y` (Green up), but GTA V RAGE uses **DirectX (`-Y`)**! Always flip the green channel before encoding `*_n.dds`: `G = 1.0 - G` (script `export_map.py` handles it automatically when the file name ends `_n.png`)
- **TANGENT0 Vertex Stream:** every geometry using `normal*.sps` or `glass_env.sps` must have `TANGENT0` in the Vertex Buffer (Sollumz creates it automatically when the mesh has `"UVMap 0"` and uses a `normal*`-family shader; `inspect_map.py` verifies)
- **Specular Map (`*_s.png`):** stored grayscale/RGB where brightness (0.0–1.0) is reflection strength (stone/plaster `0.12–0.28`, coated wood `0.25–0.45`, tile/marble `0.45–0.70`, metal/brass `0.65–0.90`)
- **Matte outdoor stone and plaster (latest in-game measurement, replaces default `map_forge_spec_int = 0.25`):** set `specularIntensityMult <= 0.085–0.09` on every light matte stone/plaster shader; higher values under GTA sun make cream plazas blinding white. Pair with albedo calibration in `studio-benchmarks.md` (Visual Craft item 6). The spec map values above still apply to glossy tile, marble, coated wood and metal

## 4. Embedded light recipes `Drawable.lights` (Verified Production Recipes)

From dissecting 49 real lights in production maps, 4 main recipes are ready to use:

| Recipe | `type` | `color` (RGB) | `intensity` | `falloff` (m) | `falloff_exp` | `cone_in / out` | `corona_size / int` | `time_flags` | `flags` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **A. Warm Night Plaza Fill** (garden lamp/pavilion) | `POINT` | `[255, 224, 168]` | `2.0–3.5` | `18.0–35.0` | `64.0–128.0` | `0 / 0` | `0.6 / 0.4` | `HOUR_18..HOUR_06` | `0` (best FPS savings) |
| **B. Wide Sky Island Ambient** (covers wide plaza) | `POINT` | `[255, 227, 166]` | `3.0` | `80.0–100.0` | `256.0` | `0 / 0` | `0.0 / 0.0` | `HOUR_18..HOUR_06` | `0` |
| **C. Soft Interior / Porch Lamp** (under eaves/room) | `POINT` | `[255, 250, 240]` | `1.0–1.8` | `5.0–10.0` | `128.0–256.0` | `0 / 0` | `0.0 / 0.8` | `NIGHT` | `CAST_STATIC_GEOM_SHADOWS` |
| **D. Hero Accent Spot** (on brand sign/fountain) | `SPOT` | brand color or `[255, 238, 200]` | `6.0–12.0` | `6.0–15.0` | `64.0–128.0` | `25 / 75–90` | `0.0 / 0.5` | `HOUR_18..HOUR_06` | `CAST_STATIC_GEOM_SHADOWS` |
| **E. Arena Floodlight** (PvP/Warzone) | `POINT` | `[255, 255, 255]` | `12.0–15.0` | `150.0–200.0` | `100.0` | `0 / 0` | `0.0 / 0.0` | `NIGHT` | `0` |

### "Invisible Light Emitter" 12-Triangle technique
Pro studios make 1 tiny prop (box size `0.01m`, 12 tris, hidden inside a lamp/under a fountain/in front of a sign) with a `SPOT` or `POINT` light embedded in `.ydr`, then place it as many times as wanted via `.ymap` (set `lod_distance = 60..120`, `flags = 537526304` or `32`)
- **Pros:** adjust light angle, height and count from `map-spec.json` without re-exporting the main shell, and keep lights with `CAST_DYNAMIC_GEOM_SHADOWS` to no more than **4–6 per scene** to keep 144+ FPS
