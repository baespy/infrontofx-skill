# VFX & Weapon Field Study

This document summarizes engineering techniques extracted by dissecting real files from large weapon sets and effect packs (readable `.ypt` files totaling **`254` dictionaries / `1,498` effects / `2,923` particle rules**, over `3,724` Lua scripts, over `240` `.ydr`/`.ytd`/`.ytyp`/`.ycd` models and the effect playback system in `1nfx_weaponskin`, without touching `.fxap` files), so that the timing recipes, keyframe curves, shader structures and 3D prop binding can be used to build our own original work safely for client memory

---

## 1. Premium weapon skin architecture (4 cooperating layers)

A weapon set that looks alive and expensive in game does not rely on a model or particles alone; duties split into 4 clear layers:

| Layer | File | Main duty |
| --- | --- | --- |
| **1. Main weapon body** | `w_me_<id>_<slot>.ydr` + `.ytd` | Main shape, PBR material (`normal_spec`) + glow grooves (`normal_spec_emissive`) or clear glass shell (`glass`) |
| **2. Energy shell / moving parts on the weapon** | Outer mesh in `.ydr` or `.ytyp` + `clip@<model>.ycd` | Scrolls UV light bands around the blade (`emissive_additive_uv_alpha`) or auto-rotates rings/wings on the weapon |
| **3. 3-phase particles (`Hold` / `Hit` / `Kill`)** | `<id>_fx.ypt` (built with `ptfx.ps1 build`) | Ribbons following the hand, twinkles, slashes, popping magic seals, sky lanterns and second-beat petal storms |
| **4. 3D Finisher Prop & Screen/Sound** | `Kill.Prop` (low-poly `.ydr` + `.ycd`) + `.png`/`.wav` | Giant sword pillar, crystals, coffin or 3D magic circle rising at the death point, with separate screen-edge art and synthesized sound for hit/kill |

---

## 2. Six particle (`.ypt`) keyframe recipes that make work look expensive

All recipes below have been added to the builder `scripts/ptfx/`; call them via `use` in Design JSON, or start from the new themes (`lantern`, `butterfly`, `velvet`, `pirate`, `spooky`, `sweet`) right away

### 2.1 Multi-phase twinkling stars within one lifetime (`twinkle_glints`)
Instead of emitting particles densely, which wastes the `alive` budget, give particles a longer lifetime (`1.1–1.7 s`) and force `alphaKeys` to brighten and dim 3 cycles in one life:

```json
{
  "use": "twinkle_glints",
  "color": "primary",
  "color2": "accent",
  "rate": 6,
  "alphaKeys": [[0, 0], [0.06, 1], [0.22, 1], [0.27, 0.08], [0.36, 0.08], [0.42, 1], [0.58, 1], [0.64, 0.1], [0.73, 0.1], [0.79, 0.95], [0.9, 0.85], [1, 0]]
}
```

### 2.2 Flickering candlelight in a hollow ring (`lantern_float` + `emissiveKeys`)
For sky lanterns, spirits or holy fireballs floating around a corpse without hiding the character in the middle:
- Spawn in a hollow cylinder (`shape: "cylinder"`, `radius: 1.85`, `inner: 1.15`) so the center stays clear
- Use the new key `emissiveKeys` to oscillate `EmissiveIntensityKFP` like a candle flame in the wind:

```json
{
  "use": "lantern_float",
  "texture": "lantern",
  "color": "#ffd478",
  "emissiveKeys": [[0, 3.2], [0.22, 4.6], [0.45, 3.3], [0.7, 4.5], [0.88, 3.5], [1, 0]]
}
```

### 2.3 Hidden second-beat effect (`delayed_petal_burst` + `accelKeys`)
In a `one-shot` `.ypt`, to have the ground stamp bloom first (`0.0–1.2 s`) and then a petal storm or spirit shards shoot skyward in the second half, without splitting into 2 effects in Lua:
- Emit particles from `t = 0` but hold `alphaKeys` at `0` until `t = 0.56`
- Use the new key `accelKeys` with `0` acceleration at first, then switch on the lifting wind while popping `alpha` up at `t = 0.58`:

```json
{
  "use": "delayed_petal_burst",
  "texture": "petal",
  "color": "#ff9ec6",
  "alphaKeys": [[0, 0], [0.56, 0], [0.62, 0.95], [0.88, 0.85], [1, 0]],
  "accelKeys": [[0, 0, 0, 0], [0.56, 0, 0, 0], [0.58, 0.25, 0.25, 1.35], [1, 0.35, 0.35, 1.6]]
}
```

### 2.4 Ground stamp that overshoots and shrinks back (`pop_seal`)
A magic circle, lotus or pumpkin crest on the ground gains instant impact when `sizeKeys` expands past true size to `1.12x` in the first split second, then shrinks back to `0.98x -> 1.02x`:

```json
{
  "use": "pop_seal",
  "texture": "lotus",
  "color": "secondary",
  "size": 2.1,
  "sizeKeys": [[0, 0.3], [0.16, 1.12], [0.25, 0.98], [1, 1.02]]
}
```

### 2.5 Two-layer ribbon: sharp core + soft light sheath (`ribbon_trail` + `ribbon_halo`)
The trick for a hand-following light line that looks silky soft yet shows a clear core:
- Layer 1: `ribbon_trail` (`blend: "normal"`, `size: 0.10`, `emissive: 2.5`) keeps true color without washing white in daytime
- Layer 2: `ribbon_halo` (`blend: "add"`, `size: 0.20`, `alpha: 0.22`, `emissive: 6`) wraps the outside as a glow
- Layer 3: `shape_float` (`butterfly`, `petal`, or `sparkle`) at a low rate (`rate: 3–4`) left along the swing path

### 2.6 Real ground-lighting flash paired with edge-cutting black smoke (`light_flash` + `shadow_smoke`)
On GTA V's bright grey road at noon, pure `add` effects sink into the sunlight. A `shadow_smoke` underlay (`blend: "normal"`, dark) with a `light_flash` that has a real scene point light (`intensity: 4.5`, `range: 3.8 m`) makes both the edge-cutting darkness and the reflections on nearby characters clear in every weather

### 2.7 Blocks/pieces popping up in a parabola and falling to the ground (`brick_pop_arc` + `accelKeys` + Multi-Color Sheet)
For plastic assembly skins (`brick_modular` / theme `brick` / `lego`), casino coins or crystal shards where multi-color pieces must arc up and fall with real gravity:
- **Never use `IsLit = 1` + `SuperAlpha = 20`:** teardown of the old `lego.ypt` found those values turn bright blocks into dull white lumps in sunlight. Use `blend: "normal"` (`BlendSet = 0`), `IsLit = 0`, `LightingMode = 0`, `SuperAlpha = 1.0`, `emissive: 2.25–2.4`
- **Multi-color in 1 emitter with a sheet under a game slot name:** draw 16 ABS blocks in different colors into a `4x4` sheet (`ptfx_insects_rgb`, e.g. `sheet_lego_bricks` / `sheet_brick`: `2×4` red `#e3242b`, `2×2` yellow `#ffd500`, `1×2` blue `#006cb7`, grey Technic beam `#2f353d`, neon blue `#00eeff`, lime `#9dff00`) and round `1×1` studs into a `2x2` sheet (`ptfx_fishes`), then set `color: "#ffffff"` with a random start frame (`frames: [0, 15]`): a full true-color assortment in 1 layer!
- **Parabolic arc rule matching both in game and in `YptPreview` (`YptPreview.cs:265`):** the `.preview.png` simulator reads acceleration at `t = 0`, so **deliver the upward lift through initial velocity (`dir: [0.0, 0.0, 0.45..0.88]`, `spread: 0.95..1.25`, `speed: [2.2, 5.8]`) and set `accelKeys` Z negative at every stage (`-7.2 → -11.5 → -13.2`)**; this gives an arc up then down onto the ground stamp both in game and in the preview:

```json
{
  "texture": "sheet_lego_bricks",
  "frames": [0, 15],
  "blend": "normal",
  "burst": 12,
  "life": [0.34, 0.52],
  "shape": "sphere",
  "radius": 0.07,
  "dir": [0.0, 0.0, 0.45],
  "spread": 1.25,
  "speed": [2.2, 4.2],
  "accelKeys": [
    [0.00, 0.0, 0.0,  -7.5],
    [0.40, 0.0, 0.0, -11.5],
    [1.00, 0.0, 0.0, -13.2]
  ],
  "drag": 1.15,
  "spin": [-420, 420],
  "size": [0.13, 0.20],
  "sizeKeys": [[0.0, 0.45], [0.14, 1.08], [0.75, 0.95], [1.0, 0.30]],
  "color": "#ffffff",
  "alphaKeys": [[0.0, 0.0], [0.06, 0.98], [0.72, 0.94], [1.0, 0.0]],
  "emissive": 2.35
}
```

- **`YptDesign.cs` schema note:** the top-level key `"effects"` must be a JSON array (`[...]`), hollow sphere/cylinder uses key `"shape"` with `"inner"` (not `spawn`/`innerRadius`), and `"textures"` supports separate `"width"`/`"height"` (e.g. `512` × `128` for a seamless ribbon leaving `alpha = 0` top and bottom edges)

### 2.8 Reference blueprints of 4 `brick_modular` effects (`weapon_lego/stream/lego.ypt`, `331 KB`, `0 WARN / 0 ERR`)
Real structure passing `ptfx.ps1 lint` (`fields=27301 errors=0 warnings=0 notes=0`, `textures=8` POT DXT5 with full mipmaps, `gfx=1.5 MB`):
- **`lego_hold` (`loop: true`, `1.20 s`, 4 layers, `~37 alive`):** (1) `snap_ribbon` brick-stud energy line `512×128` (`rateOverDist: 20`, `attach: [[0,0.55],[0.22,0],[1,0]]`), (2) `floating_studs` round `2x2` studs floating upward with `gravity: -0.24` (`attach: 0`), (3) `micro_bricks` slowly spinning `4x4` bricks (`gravity: -0.18`, `attach: 0`), (4) `plastic_glints` `twinkle_glints` sparkles
- **`lego_hit` (`loop: false`, `0.58 s`, 5 layers, `~39 alive`):** (1) `snap_flash` impact flash `0.14–0.20 s`, (2) `shock_ring` shock wave ring, (3) `scatter_bricks` `12` bricks arcing with `accelKeys` (`-7.5 → -13.2`), (4) `scatter_studs` `14` round studs falling with `gravity: 10.2`, (5) `click_sparks` streak lines
- **`lego_kill` (`loop: false`, `1.95 s`, 7 layers, `~89 alive`):** (1) `baseplate_ground_seal` octagon brick plate + carved Technic holes on the ground (`z = -0.90`, `pop_seal`), (2) `toy_flash_core` center light with dynamic `Light`, (3) `multi_stage_shock_ring`, (4) `brick_fountain_main` fountain of `26` bricks falling onto the seal plate, (5) `stud_geyser_shower` `28` round studs, (6) `second_stage_brick_pop` repeat burst at `start: 0.24`, (7) `celebration_stud_sparkles`
- **Standalone `lego` (`loop: false`, `0.78 s`, 3 layers, `~25 alive`):** compact one-shot at `ZoomScalar = 100`, kept so old EffectMix calling `particleName = "lego"` does not break

---

## 3. Actual playback rules and hidden fields of `1nfx_weaponskin`

Verified directly from `core/sh_mixing.lua:304–352` (`DamagePlayback`) and `core/cl_effects.lua` of the `[1nfx]` server:

### 3.1 Behavior table per weapon slot (very important when designing a set)

| Weapon slot | Hit (not dead `not died`) | Kill succeeded (`died`) | Design caution |
| --- | --- | --- | --- |
| `Poolcue`, `Bottle` | Plays `Hit.Effect` + `Hit.Screen` (but if `Hit.Effect` is unset it does **not** pull `Kill.Effect` instead, and spawns no `Kill.Prop`) | Plays `Kill.Effect` (else fallback to `Hit.Effect`) + `Kill.Prop` + `Kill.Screen` | Define `Hit.Effect` on every slot so swing hits give instant feedback, and put the big highlight in `Kill.Effect` |
| `Revolver` | Always enters `phase = "hit"`: plays `Hit.Effect` (else falls back to `Kill.Effect`) + `Hit.Screen` | Always the same path as `hit` (even if that bullet kills!) | `Hit.Effect.Revolver` must be crisp at `scale = 1.0`, and if there is a `Kill.Prop` on `Revolver` you **must set `on_hit = true` on the first `Revolver` prop**, otherwise the prop is never called |
| `Knuckle`, `Machete`, `Knife`, `Bat` | Plays `Hit.Effect` + `Hit.Screen` fully | Plays `Kill.Effect` + `Kill.Prop` + `Kill.Screen` fully | `Hit.Effect` must be tight (`0.50–0.65 s`) and not block the crosshair on repeated hits |

### 3.2 Advanced fields in Lua `Effect` (`cl_main.lua`)

Beyond `scale`, `offset`, `rot`, `bone`, `attach`, `delay`, `1nfx_weaponskin` supports these motion control keys (and `new-skin.ps1` already passes them through from `spec.json`):

- `ground = true`: before placing the particle, `GetGroundZFor_3dCoord` finds the real ground under the spawn point; suits `Kill` effects whose magic circle must not float at waist height while the body is falling
- `orbit_turns = 1.5`: for looped particles (`isLoop = true` with `duration` in ms), the system rotates the spawn point in a circle around the character every `33 ms` until the turn count completes within `duration`, using `offset.x`/`offset.y` as orbit radius
- `growScale = 2.2`, `growSteps = 12`, `growStepTime = 80`: gradually grows a looped particle from the initial `scale` to `growScale` step by step with `SetParticleFxLoopedScale`

---

## 4. `Kill.Prop` (3D Finisher) architecture and living weapon models

### 4.1 Multi-piece `Kill.Prop` assembly (Parent Ground + Child Billboard/Anim)
`WeaponSkinProps:Play` (`cl_main.lua:3295–3463`) supports one table for all weapons or separate tables by weapon name (`Poolcue = { ... }, Revolver = { ... }`), limited to `12` simultaneous pieces within `15 m`:

```lua
Prop = {
    Poolcue = {
        {
            model = "w_fx_lotus_altar",
            duration = 2600,
            delay = 0,
            ground = true,
            scale = 1.0,
            offset = { x = 0.0, y = 0.0, z = 0.0 },
            rotation = { x = 0.0, y = 0.0, z = 0.0 },
            animDict = "clip@w_fx_lotus_altar",
            animName = "bloom_open",
            animSpeed = 1.0,
            animHoldLastFrame = true,
        },
        {
            model = "w_fx_lotus_halo",
            duration = 2400,
            delay = 180,
            ground = true,
            billboard = true,
            scale = 1.15,
            offset = { x = 0.0, y = 0.0, z = 1.35 },
        },
    },
    Revolver = {
        {
            model = "w_fx_lotus_altar",
            on_hit = true,
            cooldown = 1500,
            duration = 2200,
            ground = true,
            scale = 0.9,
        },
    },
},
```

- **`Kill.Prop` polygon budget:** should be **`150–4,000 tris`** only (a real ground-burst crystal uses just `160 tris` yet looks crisp thanks to clear facets + `emissive` shader)
- `scale` in `Kill.Prop` really works by multiplying basis vectors in `SetEntityMatrix` every frame, so one prop model can be sized differently per weapon slot

### 4.1.1 Four popular `Kill.Prop` blueprints from the real FiveM market (Commercial 3D Finishers)
From studying all **60 sets** of real commercial showcases (YouTube 23 clips + TikTok 16 clips + 21 image sets), 4 3D Finisher patterns impress most while keeping polys and memory clean:

| Finisher pattern | 3D Prop traits (`<= 1,500 tris`) | Placement in `Kill.Prop` | Compatible `.ypt` themes |
| --- | --- | --- | --- |
| **1. Overhead Broadsword Drop (`sword_drop`)** | Silver/chrome metal greatsword plunging into the death point | `ground = true`, `duration = 2200`, `delay = 40`, `offset.z = 0.0` (plunge animation in `.ycd`) | `spectral_cross` (white flames + black smoke + floating crosses) |
| **2. Singularity Black-Hole Sphere (`black_hole`)** | Pitch-black sphere amid a glowing cyan-white mass ring (`~400–600 tris`) | `ground = true`, `offset.z = 1.15`, `duration = 2400`, `delay = 140` (appears as `accretion_vortex` unfurls) | `singularity` (black core `shadow_smoke` + cyan `accretion_vortex` + `ground_shock`) |
| **3. Hovering Chrome Gothic Cross (`chrome_cross`)** | Medium silver chrome gothic cross, still/slowly rotating above the corpse (`~700 tris`) | `ground = true`, `offset.z = 1.10`, `billboard = false`, `delay = 80` | `spectral_cross` or `mono_drip` |
| **4. Winged Emblem / Chibi Finisher (`winged_emblem`)** | Glossy winged pastel heart emblem or original mascot emblem rising up (`~1,200 tris`) | `ground = true`, `offset.z = 1.25`, `billboard = true`, `delay = 100` | `plush_cloud` / `sweet` / `kawaii` (white `normal` cloud + heart petals + 8-point stars) |

> **3D Prop and particle coordination (Zero-Bury Rule):** with a 3D `Kill.Prop` at the corpse center, **never place a large `flash` (`> 1.1 m`) or solid smoke in front of the 3D model for more than `0.25 s`**. Place `shadow_smoke` lower (`z = -0.5..0.0`) or as a hollow ring (`inner > 0.35 m`) so the 3D shape (`sword_drop`, `black_hole`, `chrome_cross`, `winged_emblem`) reads sharp from the first second it appears!

> **PvP Zero-Screen-Clutter rule (seen in over 50% of competitive clips):** serious PvP sets (e.g. `sky_thunder`, `spectral_cross`, `mono_drip`, `motorsport`) usually **use no thick Screen Overlay on Hit** (or only on Kill, thin edge/top corners only) so the player sees the crosshair and next enemy 100% at all times

---

## 4.5 Commercial VFX look and rhythm guide (Commercial VFX Beauty & Choreography, from 60 showcase sets)

Decoding images and real combat video from all 60 sets shows that what separates sellable VFX from ordinary effects is not "more is better" but **day-night contrast, 3-phase timing order and choosing a Kill structure that fits the weapon's personality**:

### 4.5.1 Standard rhythm and particle budget (`Hold < Hit < Kill`)

| Phase | Duration | Layer count | Target `alive` budget | Timing Curve | Anti-clutter rule |
| --- | --- | --- | --- | --- | --- |
| **Hold** | `1.0–1.3 s` (loop) | `2–4` | `18–45` (ceiling 60) | Smooth continuous; `attach = 0` for ribbons and floaters | Smallest `glow_pulse` `<= 0.14 m`, `alpha <= 0.26`; never a solid ball hiding the hand |
| **Hit** | `0.50–0.62 s` | `4–5` | `30–65` (ceiling 80) | `0.00` short flash `0.14 s` → `0.00–0.02` main hit mark/smoke/cloud → `0.02–0.04` sparks/icons → `0.04` wave ring | Ends crisply before the next swing, no stacking into a white smear on rapid hits |
| **Kill** | `1.85–2.60 s` | `6–7` | `75–140` (ceiling 160) | **Beat 1** (`0.00–0.14`) lead-in/shadow underlay → **Beat 2** (`0.12–0.20`) main burst + dynamic `light` → **Beat 3** (`0.18–0.85`) parabolic fountain/second wave/lingering sparks | Keep total `blend: "add"` area **below `40 m²`** and always close image edges with `edgeFade` |

### 4.5.2 Night vs day contrast balance (`normal` vs `add` & `edgeFade`)

1. **Dark road at night (85% of showcase clips):** high-`emissive` `add` layers catch GTA V Bloom hard. Stacking large `flash`, `pillar`, `shockwave` at once beyond `40 m²` loses true color into a screen-wide white blob (and `YptLint` warns `additive layers cover about N m2`)
2. **Bright grey road at noon:** pastels (pink, light blue, cream) or black-white in pure `add` wash out into the sunlight instantly
3. **Golden rule `60% normal + 40% add`:**
   - Use **`blend: "normal"` + `IsLit = 0` + `SuperAlpha = 1.0` + `emissive: 2.2–3.4`** for things needing vivid crisp color and clear shape day and night: main core ribbon (`ribbon_trail`), cartoon clouds (`cloud_puff_burst`, `cloud_column`), checker grids (`checker_scatter`), plastic/toy icons (`sheet_brick`, `sheet_plush`), ground-cutting charcoal smoke (`shadow_smoke`) and bright stamped seals (`pop_seal`)
   - Use **`blend: "add"`** only for layers that truly emit light: center flash (`flash`, `light_flash`), 8-point flare (`starburst_glints`), lightning (`sky_bolt_strike`, `ground_arc_web`), high-speed sparks (`spark_burst`) and faint ribbon sheath (`ribbon_halo` at `alpha <= 0.24`)
   - **Eliminate floating square frames (`Zero Square Quad Artifact`):** never draw glow touching the sprite image edge; always use a circular soft edge (`edgeFade` in `sprite`) so `alpha = 0` before the pixel edge: no faint square boxes around particles in night scenes

### 4.5.3 Five commercial Kill archetypes (5 Commercial Kill Archetypes)

| Kill template | Core recipe | Duration & contrast | Suits weapon style |
| --- | --- | --- | --- |
| **1. Grand Ground-Seal Ritual** | `implode` → `light_flash` → `pop_seal` / `magic_circle` + `light_beam` + `delayed_petal_burst` / `lantern_float` | `2.1–2.8 s`; emphasizes grandeur on the ground and a second beat | gothic church, magic, sky lantern, sakura, royal, street arcade (`arcade_clean`) |
| **2. Sky-Strike Lightning** | `light_flash` → `sky_bolt_strike` (`offset: [0,0,1.35]`) ×2 + `ground_arc_web` (`offset: [0,0,-0.80]`) + `plasma_orb` | `1.8–2.0 s`; tall sharp verticality, no magic circle covering the ground | PvP lightning (`sky_thunder`), clean metal weapons, energy sci-fi |
| **3. Singularity Void** | `implode` → `shadow_smoke` (black center core) → `accretion_vortex` (bright-edged vortex) + `ground_shock` + `ripples` | `2.1–2.3 s`; darkness sucking into the center against glowing cyan/purple edges | space sci-fi (`singularity`), nebula, void, mecha |
| **4. Compact High-Punch PvP Burst** | No giant ground circle! Choose: (a) `spectral_flames` + `checker_scatter`, (b) `shadow_smoke` + bright white `starburst_glints`, or (c) `cloud_column` (`normal`) + floating charms | `1.7–2.0 s`; compact, death point easy to read in group fights, smooth framerate | motorsport (`motorsport`), monochrome (`mono_drip`), kawaii cloud (`plush_cloud`), warm pets (`cozy_pet`), music beat (`orbit_beat`) |
| **5. 3D `Kill.Prop` Finisher Pairing** | 3D model `<= 1,500 tris` (`sword_drop`, `black_hole`, `chrome_cross`, `winged_emblem`) + `.ypt` base underlay/hollow surround | `2.0–2.4 s`; the 3D model is the star, `.ypt` adds shadow and outer sparkle | gothic chrome (`spectral_cross`), 3D black hole (`singularity`), winged mascot (`plush_cloud`) |

### 4.5.4 Orbiting Hold recipe around the weapon (`orbit_cards` + Lua `orbit_turns`)

Ideal for cyberpunk, street hype, hologram or music player (`orbit_beat`) sets that want UI cards / records / music notes orbiting the weapon without eating many handles:

1. **1 Handle in `.ypt` (`orbit_cards`):** emit `ui_card` or `sheet_ui_orbit` in a hollow cylinder (`shape: "cylinder"`, `radius: 0.24`, `inner: 0.16`, `gravity: -0.18`, `attach: [[0,0.85],[0.35,0.25],[1,0]]`, `blend: "normal"` + `emissive: 3.2`) with thin neon ribbons: card patterns read clearly day and night
2. **Real rotating orbit with the Lua `orbit_turns` field (`1nfx_weaponskin`):** use 1 compact looped effect and have it auto-rotate around the character (only `1 handle` of the `20` ceiling; never loop to create many handles):

```lua
Hold = {
    Effect = {
        {
            particleDictionary = "beatx_fx",
            particleName = "beatx_hold",
            bone = 57005,
            attach = true,
            isLoop = true,
            scale = 1.0,
        },
        {
            particleDictionary = "beatx_fx",
            particleName = "beatx_orbit_ring",
            bone = 24818,
            attach = true,
            isLoop = true,
            duration = 2400,
            orbit_turns = 1.0,
            offset = { x = 0.42, y = 0.0, z = 0.05 },
            scale = 1.0,
        },
    },
},
```

### 4.2 Four shader tiers used in weapon models and 3D FX

| Tier | Shader in GTA V / Sollumz | Actual use |
| --- | --- | --- |
| **Tier 1: Flat Glow** | `emissive` / `emissivestrong` / `emissivenight` | Glow lines, crystals, 3D magic circles or pure energy blades |
| **Tier 2: PBR + Glow** | `normal_spec` with `normal_spec_emissive` | The main standard for high-quality weapons: metal/carbon body taking scene light crisply, separate material only on rune grooves or eyes to glow |
| **Tier 3: UV-Scroll Aura Shell** | `emissive_additive_uv_alpha` + gradient strip texture `1024x8` (DXT5) | Build a thin mesh shell `2–4 mm` off the blade surface and scroll UVs constantly with `.ycd`, showing energy waves running along the edge or light pillars on kill |
| **Tier 4: Glass Enclosure** | `glass` + `spec` around an inner `emissive` core | Glass bottles, lanterns or scepters showing liquid/a glowing heart inside |

### 4.3 Self-animating weapon models with `.ytyp` + `.ycd`
To make weapon parts (magic rings, butterfly wings, gears or UV light bands) move constantly without Lua scripting every frame:
1. Put child bones for the moving parts under `Gun_Root` in the `.ydr`
2. Export the animation clip as `clip@<model>.ycd`
3. Bind `<clipDictionary>clip@<model></clipDictionary>` in `<model>.ytyp` and declare `data_file "DLC_ITYP_REQUEST" "stream/<model>.ytyp"` in `fxmanifest.lua`

---

## 5. Eight real mistakes never to repeat (Forensic Anti-Patterns Checklist)

Examining over `254` real `.ypt` dictionaries and over `3,700` external scripts found severe mistakes that break skins or fill client memory; check every time before delivery (full code-level contract in **`references/bone-and-memory-safety.md`**):

1. **The `DICT` name inside `.ypt` does not match the file name, or overrides base game names (`scr_*`, `cut_*`, `des_*`):**
   - *Problem found:* some external packs rename the file on disk but the dictionary name inside stays old, or name it `scr_ba_club.ypt` / `cut_martin1.ypt`, overriding GTA V's base effects server-wide
   - *Prevention:* always build with `ptfx.ps1 build`, which forces internal and file names to match (`<id>.ypt` or `<id>_fx.ypt`) and passes the recheck against `server-catalog.md`
2. **Embedding unused 4K junk textures (`32 MB` GFX Leak) or uncompressed `A8R8G8B8` images:**
   - *Problem found:* some external `.ypt` files hold only `8 KB` of real effect but forgot to remove a `4096×4096` texture no rule references, eating `32 MB` of `gfx` pages for free; and many embed 12–14 `A8R8G8B8` images (4x larger than `DXT5`)
   - *Prevention:* use only power-of-two `DXT5`/`DXT1` (`128`–`512 px`) with full mipmaps, with no orphan texture/emitter left (`ptfx.ps1 lint` checks automatically)
3. **Giving a multi-frame sprite sheet your own new name (`ClipRegions` Failure):**
   - *Problem found:* some external packs embed multi-frame grids under new names the game does not know (e.g. `electric_blue_hit_neon_splash`), so GTA V knows no frame table and draws the whole sheet stacked into one square
   - *Prevention:* have `sheets` in `ptfx.ps1 build` always embed multi-frame sheets under standard game slot names (`ptfx_fishes` `2x2`, `ptfx_multi_sheet_002_debris` `4x4`, etc.)
4. **Taking a giant effect (`ZoomScalar != 100`) and shrinking it with `scale = 0.02–0.10` in Lua:**
   - *Problem found:* very low `scale` in Lua does not fix `ViewportCullingSphereOffset`, so turning the camera slightly makes the effect vanish
   - *Prevention:* set `ZoomScalar = 100`, design at true size in JSON, then always use `scale = 1.0` in Lua
5. **Looping `StartParticleFxLooped*` spawns in a circle in Lua, or spamming `StartNetworkedParticleFx*`:**
   - *Problem found:* some external scripts loop creating handles at 36 points × 4 layers = over 144–400 handles per person until the PTFX pool fills and the game crashes, or spam `StartNetworkedParticleFx*` until OneSync kicks them
   - *Prevention:* make rings with `shape: "cylinder"` in `.ypt` (only 1 handle) and use local PTFX with the memory management in `references/bone-and-memory-safety.md`
6. **Raw sculpt/AI models without poly reduction, or dense LEGO studs around a shaft (`37k–398k tris`), and NPOT textures:**
   - *Problem found:* a cake model at `398,128 tris` (`7068×2776` NPOT) and the old LEGO cue with 700 26-segment studs around the shaft reaching `37,276 tris`
   - *Prevention:* every weapon stays within **`4,500–25,000 tris`** (`Kill.Prop` `<= 4,000 tris`), Hero Brick studs use 10–12 open-bottom segments, SNOT smooth grip zones and power-of-two sheets (`512`–`2048`) DXT1/DXT5 with mipmaps
7. **Blade axis in the wrong system (`+Y` Addon vs `+Z` Component of `[1nfx]`):**
   - *Problem found:* standalone Addon weapon models usually point the tip along `+Y`; used as `COMPONENT_SKIN_*` without rotating axes, the sword sticks out the back of the hand at `90°`
   - *Prevention:* melee tips point **`+Z`** (XZ plane, edge facing `+X`; knuckle finger holes point `-Y`; `Revolver` muzzle points **`+X`**) and always verify with `validate_model.py` + `inspect-ydr.ps1`
8. **`Bottle` slot model without a `Gun_Root` bone, or passing `boneIndex == -1` into a Native:**
   - *Problem found:* static-mesh bottle models have no armature so they cannot attach via `<AttachBone>gun_root</AttachBone>`, and scripts not checking `GetPedBoneIndex ~= -1` let the effect fall to world coordinate `(0,0,0)`
   - *Prevention:* all 7 slots must always have armature + `Gun_Root`, and Lua must pass `ResolveSafePedBone` / `DoesEntityExist` every time
