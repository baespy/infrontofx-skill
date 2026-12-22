# Particles

Particles are what make one skin look different from another: give this part the most time. This file covers: choosing a route, ready-made themes, custom design, design principles, what is proven and what is not, and the Lua-side config. The `.ypt` file structure, value units and game textures are in `ptfx-format.md`

## Choose a route

| Route | Use when | What you get |
| --- | --- | --- |
| A1. Start from a theme (starting-point set) | A theme is close to the set (36 reference themes) | Hold/Hit/Kill complete in one command, with matching screen and sound; every value editable afterwards |
| A2. Design your own | The set has an identity no theme has | An original `.ypt`, with full control of color, rhythm, shape and sprites |
| B. Call game effects | Need speed, or a game effect fits exactly (EMP, fireworks, fire) | No extra files; only `scale` `color` `alpha` adjustable |
| C. Study existing work | Want to know what an effect you like is made of | Summary text, preview images and texture images; for knowledge only |

All routes can be mixed in one skin. Work for sale should always end at A2: start from a theme, then change at least one layer to the set's own (sprite from `glyph`, the set's sheet, or the owner's image)

## A1. Ready-made themes

```powershell
scripts\ptfx\ptfx.ps1 themes                                   # list themes
scripts\ptfx\ptfx.ps1 new -Theme inferno -Name emberfang -Out <โฟลเดอร์> -Colors "primary=#ff5a14"
scripts\ptfx\ptfx.ps1 build -Spec <โฟลเดอร์>\emberfang.ptfx.json -Out <weapon_x\stream>
```

`new` writes a design with dictionary `<name>_fx` and effects `<name>_hold` (looped), `<name>_hit`, `<name>_kill`. Edit the palette and layers in that file directly, or put it in a skin spec and let `new-skin.ps1` run the whole chain:

```json
"fx": { "theme": "inferno", "theme_colors": "primary=#ff5a14,accent=#ff2a2a" }
```

When `fx.theme` is set and nothing else is specified, `new-skin.ps1` creates the design at `source\ptfx.design.json` (once; later runs reuse the file so hand edits are not overwritten), builds the `.ypt`, fills `Hold`/`Hit`/`Kill` in Lua and picks screen and sound presets per the table. Values you set yourself in `fx.screen` `fx.sound` `fx.hold` `fx.hit` `fx.kill` always win over theme values. Example: `templates/skin-spec.theme.example.json`

| Theme | Look | screen hit / kill | sound hit / kill |
| --- | --- | --- | --- |
| `inferno` | animated flames, fire slashes, fire ring around the corpse | dragon / dragon | blade / dragon_roar |
| `frost` | snow, shattering crystals, cold wave on the ground | frost / shatter | chime / shatter_glass |
| `storm` | lightning flickering on the weapon, double lightning strike, cracked ground | bolt / bolt | thunder / thunder |
| `holy` | sparkles, halo, rune circle, light beam, wings, ring above the head | gothic / holy_halo | bell / holy_choir |
| `abyss` | spinning spiral, purple slashes, corpse-sucking vortex | nebula / nebula | cosmic / cosmic |
| `toxic` | poison bubbles and vapor, splashes, skull floating from a puddle | drip / drip | slime / slime |
| `sakura` | falling petals, cross slash, petal storm | sakura_slash / sakura_slash | blade / katana_sheathe |
| `cosmos` | mini galaxy, star rain, nebula vortex | nebula / nebula | chime / cosmic |
| `cyber` | blinking data blocks, hex shield, digital glitch | circuit / cyber_hud | glitch / cyber_blast |
| `kawaii` | floating hearts, 16 icons, confetti | hearts / hearts | toy / chime |
| `casino` | floating card suits, card toss, coin jackpot | pixel / holy_halo | coin / coin |
| `blood` | red flecks, wet slashes, crossed swords with cracked ground | gothic / drip | blade / chain_whip |
| `ocean` | bubbles and droplets, water rings, fountain | bubbles / bubbles | splash / splash |
| `gold` | gold sparkles, flare, halo, crown, coins | holy_halo / holy_halo | coin / holy_choir |
| `beast` | hot flecks, triple claw marks, double maul | dragon / dragon | blade / dragon_roar |
| `arcane` | floating runes, upright magic circle, two counter-rotating magic circles | nebula / holy_halo | chime / cosmic |
| `phantom` | soul vapor, small ghosts breaking free, spirit rising from a vortex | gothic / nebula | chime / cosmic |
| `nature` | falling leaves, leaf wind, lotus mandala, spores | bubbles / sakura_slash | chime / bell |
| `arcade` | pixel bits, cartoon impact mark, coins and confetti | pixel / pixel | toy / glitch |
| `oni` | red fire, spinning tomoe crest, tomoe seal with fire ring and skull | oni / oni | oni / oni |
| `lantern` | 3-phase twinkling stars, petal-fan slash, lotus crest popping open, flickering sky lantern in a ring, second-beat petal burst | holy_halo / sakura_slash | chime / bell |
| `butterfly` | two-layer ribbon (sharp core + soft sheath) with butterflies, crystal shards, prism light column and a rising butterfly swarm | frost / shatter | chime / shatter_glass |
| `velvet` | magenta silk ribbon with poison flecks, poison splash slash, black smoke cutting the ground + crimson fire ring + ground light | gothic / drip | blade / chain_whip |
| `pirate` | emerald mist, anchor and salt-water slash, cursed-sea vortex + anchor/skull/gold coin | bubbles / gothic | splash / thunder |
| `spooky` | purple vapor and bats, bursting pumpkins and candy, pumpkin crest popping open with a bat swarm | gothic / oni | toy / dragon_roar |
| `sweet` | candy/hearts/letter Z drifting lazily, sugar flakes and cream splash, flower crest + confetti + soap bubbles | hearts / hearts | toy / chime |
| `brick` | toy-brick stud ribbon and slowly floating studs, brick pieces scattering in normal blend, gear plate + parabolic brick fountain | pixel / pixel | toy / glitch |
| `arcade_clean` | clean-colored twin ribbon (`normal` + light `add`) with floating stars that do not block view, short slash + bursting stars/bolts, star crest `normal` blend + parabolic coin/star fountain + confetti | pixel / pixel | toy / coin |
| `motorsport` | twin lime ribbon `silk_ribbon_pair` + white smoke + 8-point stars, flash + checkered tiles `checker_scatter` + `sheet_racing`, `spectral_flames` flames + parabolic checkered fountain (Compact Kill) | tactical (`motorsport`) | gunmetal / cyber_blast |
| `mono_drip` | wide-flicking white ribbon + `sheet_mono_drip` icons + 8-point stars `starburst_glints`, charcoal smoke `shadow_smoke` cutting the slash, `sheet_mono_drip` and bright white 8-point stars (high contrast day and night) | tactical (`mono_editorial`) | gunmetal / blade |
| `sky_thunder` | branching lightning `sheet_thunder_arcs` running along the shaft, white-blue core plasma ball + branching electricity on hit, multi-fork lightning `sky_bolt_strike` striking the corpse from the sky + `ground_arc_web` on the ground (PvP favorite) | bolt (PvP Zero-Screen) | thunder / thunder |
| `singularity` | twin cyan-white ribbon `silk_ribbon_pair` + 8-point stars, energy slash, black hole core `shadow_smoke` + mass ring `accretion_vortex` + layered ground waves (pair with `Kill.Prop` 3D black hole) | circuit (`mecha_hud`) | glitch / cyber_blast |
| `spectral_cross` | white soul vapor + floating `sheet_mono_drip` + 8-point stars, charcoal smoke cutting white flames `spectral_flames` + rising mini crosses and swords (pair with `Kill.Prop` sword stuck in the ground/chrome cross) | gothic (`gothic_filigree`) | blade / bell |
| `plush_cloud` | twin pastel silk ribbon + floating stars and `starburst_glints` while held, white `normal` cloud puff (`cloud_puff_burst`) wrapping a pink core on hit, cartoon cloud column `cloud_column` + bows/fruit/stars `sheet_plush` on kill | hearts (`cloud_lace`) | toy / chime |
| `orbit_beat` | neon ribbon + neon light + holographic cards `orbit_cards` / `sheet_ui_orbit` orbiting the weapon while held, bass shock + glitch bars on hit, neon flames `spectral_flames` + floating cards and beat waves on kill | circuit / cyber_hud | glitch / cyber_blast |
| `cozy_pet` | satin cream ribbon + cute bone `bone_cute` / paw / doodle stars while held, warm cream cloud `cloud_puff_burst` + bouncing bones on hit, cream cloud column + soft smoke + bone and 8-point doodle star fountain on kill | hearts (`starburst_clean` / `cloud_lace`) | toy / chime |

All 36 reference themes (starting points and inspiration, not a preset limit) build and lint with no error or warning. For the keyframe recipes and the 4 3D `Kill.Prop` blueprints see `references/vfx-weapon-field-study.md`; for the Compact No-Seal Kill / white `normal` blend cloud approach see `references/clean-studio-craft.md`

## A2. Design your own

1. `scripts\ptfx\ptfx.ps1 recipes` lists the layer recipes, sprite shapes and sheets available
2. Write a design building on `templates/ptfx-design.example.json` or the file `new` created; set `dict` to a new name not yet in `server-catalog.md`
3. `scripts\ptfx\ptfx.ps1 build -Spec <design.json> -Out <weapon_x\stream>`
4. Open `<dict>.preview.png` and `<dict>.sprites.png` **every time** (in `source/` when the target is `stream/`); edit the design until rhythm, color and proportion settle
5. Fill `fx.hold` `fx.hit` `fx.kill` to point at `dict` and the names from the `callable effect` line
6. Have the owner view it in game, then adjust from what they actually see

### Reading the build output

| Line | Meaning | What to do |
| --- | --- | --- |
| `RESULT ok` | File reads back complete, no dangling pointers, lint has no errors | Go on to view the images |
| `RESULT FAILED-lint` | At least one `ERROR` | Fix first; never ship this file |
| `ERROR ...` | Something that will not draw or clashes with the game: missing texture, zero size or alpha, name duplicating a game effect, more than 7 layers, keyframes out of order | Fix per the message |
| `WARN ...` | A value never found in real files, or a likely wrong setting | Read every one; fix it or explain why it is intentional |
| `NOTE ...` | Observation on budget and look | Consider |
| `LINT fields=N` | Count of numeric values in the file compared against value ranges from 183 real files | Nothing |

`RESULT ok` does not mean it looks right in game. It means the structure is valid and every value is within ranges real files use

## Design JSON

```json
{
  "dict": "myset_fx",
  "palette": { "core": "#ffffff", "primary": "#ff4a3a", "secondary": "#ff9a2a" },
  "sheets": { "marks": { "grid": "2x2", "cells": ["skull", "bone", "fang", "claw"] } },
  "effects": [
    { "name": "myset_hit", "duration": 0.6, "layers": [
        { "use": "flash", "color": "core", "size": 0.7 },
        { "use": "energy_slash", "color": "core", "color2": "primary" },
        { "use": "shape_burst", "texture": "marks", "color": "secondary", "burst": 10 }
    ] }
  ]
}
```

Effect level: `name` (name Lua calls), `loop` (true = looped, for `isLoop = true`), `duration` seconds, `scale` multiplies every layer, `cullDist` distance at which drawing stops (default 60 m), `layers` **no more than 7**

Layer level: `use` picks a recipe, then override only the values you want to change; or omit `use` and define everything yourself. `name` names the rule when the same recipe is used twice in one effect

| Group | Keys | Meaning |
| --- | --- | --- |
| Time | `start`, `end` | Fraction of `duration` at which the layer starts and stops emitting |
| Count | `burst`, `rate`, `rateOverDist` | `burst` emits that many pieces once, `rate` continuous pieces/second, `rateOverDist` emits by distance the hand/weapon moves (pieces/metre, for `ribbon_trail` lines) |
| Lifetime | `life` | seconds `[min, max]` |
| Spawn point | `shape`, `radius`, `inner`, `offset` | `sphere` `box` `cylinder` (the cylinder axis is Y), metres; `offset` is measured from where Lua places the effect |
| Direction | `dir`, `spread`, `distance`, `speed` | `out` `in` `up` `down` `none` or a vector; `speed` in m/s |
| Physics | `gravity`, `accel`, `accelKeys`, `drag`, `noise` | Positive `gravity` falls, negative rises **in world axes**; `accelKeys` acceleration keys over age `[[t, x, y, z], ...]` for a late lifting-wind beat; higher `drag` stops sooner |
| Attachment | `attach` | 1 = follows the hand always, 0 or omitted = left in the world (do not put `attach` on `trail` lines, so they hang along the travel path) |
| Ribbon line | `trail`, `tessU`, `tessV`, `smoothness`, `trailWrap` | `trail: true` uses the `ptfx_trail` shader to join one emitter's particles into 1 continuous curve (`tessU: 2`, `tessV: 4`, `trailWrap: 1`) |
| Image | `texture`, `sprite`, `blend`, `technique`, `lit`, `frames`, `anim` | See the Texture section |
| Color | `color`, `color2`, `colorEnd`, `alpha`, `fadeIn`, `fadeOut`, `alphaKeys`, `emissive`, `emissiveKeys` | `color2` random color per piece between the two values, `colorEnd` color at end of life, `emissiveKeys` oscillates brightness over age `[[t, val], ...]` (e.g. sky lantern candlelight) |
| Size | `size`, `aspect`, `grow`, `sizeKeys`, `stretch` | `size` width in metres, `aspect` = height÷width, `sizeKeys` multiplier over age `[[t, x], ...]` |
| Rotation | `rot`, `spin` | Start angle in degrees (−180 to 180) and degrees per second |
| Alignment | `align`, `axis` | `camera` faces the camera, `velocity` the image's height points along travel, `ground` lies flat in world axes |
| Light | `light` | `{ "intensity": 2, "range": 2.5, "color": "primary" }` real light on the scene; real files use intensity 0.2–3 for small objects, 15–200 for explosions |

Colors use a name in `palette` or `#rrggbb`, both in layers and in `sprite`

### Texture

| Value in `texture` | Effect |
| --- | --- |
| Shape name such as `glow` `energy_slash` `magic_circle` | Generates a new sprite embedded in the file, named `<dict>_<shape>`; tune with `sprite: { ... }` |
| Sheet name (`sheet_*` or a name in the design's `sheets`) | Multi-frame texture, see the Sheet section |
| Game texture name such as `ptfx_smoke_wispy_anim` | Referenced from the game's `core.ypt`, adds no file size. Names and frame tables are in `ptfx-format.md` |
| Name declared in the design's `textures` | The owner's image: `{ "name": "x", "file": "art.png", "size": 256 }` |

Generated sprites are white on alpha, then tinted with the layer's `color`. For several colors in one image, bake them with `sprite.color` (edge) `sprite.mid` (middle) `sprite.core` (core), and leave the layer `color` white

**94 shapes (95 including `image`)**: run `ptfx.ps1 sprites -Out x.png` to see all (every non-ribbon sprite passes `edgeFade=0.08` + radial bloom taper so edges are exactly `alpha = 0`, with no floating square frame in night scenes)

| Group | Shapes |
| --- | --- |
| Light and energy | `glow` `disc` `ring` `sparkle` `starburst8` `streak` `comet` `flare` `beam` `nova` `plasma` `fire` `wisp` `smoke` `swirl` `accretion_ring` `shockwave` `ripple` `impact` `energy_slash` `slash` `bolt` `arc_branch` `crack` `ribbon_line` |
| Magic and symbols | `magic_circle` `rune` `tomoe` `holy_cross` `eye` `sun` `crescent` `star` `burst` `glyph` `lantern` |
| Weapons and beasts | `sword` `claw` `fang` `skull` `bone` `bat` `web` `chain` `shuriken` `wing` `wings` `feather` `anchor` `dragon_crest` |
| Nature | `petal` `leaf` `flower` `sakura` `lotus` `clover` `butterfly` `snowflake` `drop` `bubble` `flame` `paw` `cloud_puff` `berry` |
| Cute and games | `heart` `note` `cat` `ghost` `crown` `zap` `arrow` `coin` `dice` `card` `spade` `club` `diamond` `pumpkin` `candy` `bow` `bone_cute` |
| Geometric and digital | `hex` `hexgrid` `triangle` `square` `cross` `shard` `glass_shard` `splat` `gear` `glitch` `pixel` `checker_tile` `ui_card` |

`glyph` accepts any character or symbol from a local font (`text`, `font`); use it for kanji, numbers or the set's letter logo. The default font `Segoe UI Symbol` has symbols and runes but no Asian characters; specify the font yourself: Japanese `MS Gothic` or `Yu Gothic`, Chinese `Microsoft YaHei`, Thai `Leelawadee UI` (all four tested on Windows Server 2019). If the font lacks the character you get a square box; check `.sprites.png` every time

`sprite` keys

| Group | Keys |
| --- | --- |
| Basics | `size` (power of two 16–2048), `seed`, `rotation`, `aspect`, `fit` |
| Shape | `points`, `inner`, `thickness`, `radius`, `sweep`, `jag`, `branches`, `twist`, `rings`, `detail`, `sharp`, `text`, `font`, `glyphs`, `face`, `slit` |
| Color | `color`, `mid`, `core`, `corePower`, `glow`, `glowStrength`, `hollow`, `softness`, `edgeFade` |
| Image transforms (work with every shape) | `erode` 0–1 eats the edge with noise so it reads as energy, `warp` 0–0.3 distorts the shape to look natural, `streaks` 0–1 streak lines (`streakMode`: `linear` `radial` `ring`, `streakAngle`), `fade` (`top` `bottom` `left` `right` `out` `in`), `toon` 2–4 cartoon color levels, `mirror` (`x` `y` `both`), `kaleido` N makes N-fold rotational symmetry from any shape |

Examples: skull with a flaming edge `{ "use": "flash", "texture": "skull", "sprite": { "erode": 0.5, "warp": 0.06, "color": "#ff2a00", "core": "#ffe9a8" } }`; mandala from petals `{ "texture": "petal", "sprite": { "kaleido": 8, "size": 256 } }`

### Sheet (multi-frame texture)

A texture with a new name is always drawn by the game as a single frame. The only way to get multiple frames is to embed our sheet under **a game texture name that already has a frame table**. The builder does this: declare a sheet and use its name in `texture`; the builder picks a free game name with a matching table

```json
"sheets": {
  "marks":  { "grid": "2x2", "cells": ["skull", "bone", "fang", { "shape": "glyph", "text": "鬼", "font": "MS Gothic" }] },
  "myfire": { "grid": "5x5", "size": 512, "loop": 1,
              "flipbook": { "shape": "fire", "color": "deep", "mid": "primary", "core": "hot" },
              "animate": { "phase": [0, 1] } }
}
```

| Type | Write | Effect on layer |
| --- | --- | --- |
| Random icons | `cells: [...]` | Each piece gets one random cell, no animation |
| Animation | `flipbook` + `animate` (+ `loop: 1`) | Loops with `anim` `loop`; without `loop` it plays once and ends with the lifetime |
| Random set from one shape | `flipbook` + `animate: { "seed": 1 }` | Each cell is the same shape with a different seed (4 lightning variants, 4 crack variants) |

Usable grids: `2x2` `3x3` `4x4` `5x5` `6x6` `7x7`. One dictionary can have 2–5 sheets per grid. `animate` interpolates any sprite key from first to last frame, e.g. `{ "rotation": [0, 90], "erode": [0, 0.9] }`. Shapes `fire` `plasma` `wisp` `swirl` `ripple` take `phase` 0–1 and loop smoothly

Layer `anim`: `"loop"` loops at 18–28 frames per second from a random frame, `"once"` plays exactly over the lifetime then holds the last frame, `"random"` picks a new random frame 15 times per second, `"smoke"` unfolds slowly with age (for the game's smoke sheets), or write `{ "mode": "loop", "fps": [10, 14], "last": 24 }`

**29 ready-made sheets**, use the name in `texture` directly

| Name | Grid | Content |
| --- | --- | --- |
| `sheet_fire` | 5x5 loop | 25 frames of flame, tintable to any color |
| `sheet_energy` | 5x5 loop | plasma ball with flowing filaments |
| `sheet_vortex` | 4x4 loop | spiral with arms flowing into the center |
| `sheet_wisps` | 4x4 loop | swaying smoke strands |
| `sheet_arcs` `sheet_cracks` `sheet_puffs` `sheet_splats` | 2x2 | lightning, cracks, smoke puffs, splashes, 4 variants each |
| `sheet_shards` `sheet_suits` `sheet_stars` `sheet_petals` | 2x2 | crystal shards, card suits, stars, petals and leaves |
| `sheet_clouds` `sheet_racing` `sheet_mono_drip` `sheet_thunder_arcs` `sheet_ui_orbit` | 2x2 | 4 puffy clouds, checker/fire/racing bolt, mono/cross/8-point star, 4 branching lightnings, holographic UI cards and music notes |
| `sheet_runes` | 4x4 | 16 runes |
| `sheet_kawaii` `sheet_gothic` `sheet_casino` `sheet_tech` `sheet_nature` | 4x4 | 16 icons per category |
| `sheet_festival` `sheet_spooky` `sheet_pirate` `sheet_sweet` `sheet_brick` `sheet_plush` | 4x4 | sky lanterns and lotus, Halloween and bats, anchors and cursed coins, candy and letter Z, 16 bricks and gears, kawaii-plush clouds/bows/cherries/bones/8-point stars |

### 79 layer recipes

| Group | Recipes |
| --- | --- |
| Flash and light | `flash` `light_flash` `core_glint` `glints` `twinkle_glints` `starburst_glints` `lens_flare` `nova_rays` `star_flare` `impact_star` |
| Hold aura | `glow_pulse` `aura_swirl` `motes` `ember_rise` `flames` `wisp_rise` `bubbles` `shape_float` `dream_float` `rune_glyphs` `arc_crackle` `snow` `petals` `orbit_cards` |
| Hit marks | `slash_arc` `energy_slash` `claw_marks` `spark_burst` `speed_lines` `arc_bolts` `electric_arcs` `glitch_bits` `hex_shield` `ink_splats` `plasma_orb` `cloud_puff_burst` `checker_scatter` |
| Rings and waves | `shock_ring` `shockwave` `ground_ring` `ground_shock` `ripples` `halo` |
| On the ground | `rune_circle` `magic_circle` `pop_seal` `vortex` `accretion_vortex` `ground_crack` `ground_arc_web` `fire_ring` `mist` |
| Upright and rising | `pillar` `light_beam` `bolt_strike` `sky_bolt_strike` `wings` `magic_circle_air` `lantern_float` `cloud_column` `spectral_flames` |
| Scattering debris | `shape_burst` `icon_burst` `card_throw` `star_shower` `petal_storm` `delayed_petal_burst` `crystal_break` `shards` `confetti` |
| Smoke and lead-in | `implode` `smoke_puff` `soft_smoke` `shadow_smoke` `energy_wisp` |
| Moving ribbon lines | `ribbon` `ribbon_trail` `ribbon_halo` `silk_ribbon_pair` (pair with the `ribbon_line` shape or a `512x128` PNG) |

Each recipe's description is in the output of `ptfx.ps1 recipes`. Add the set's own recipes in the design's `"archetypes": { ... }`

## Design principles

**Structure of each phase**

| Phase | Layers | Time | Composition |
| --- | --- | --- | --- |
| Hold | 2–3 | loop 1–1.3 s | One aura layer + one floating layer; must not hide the weapon or disturb aiming |
| Hit | 3–5 | 0.5–0.7 s | Flash → main shape (slash, impact mark) → debris → wave ring. Must end fast because it happens often |
| Kill | 6–7 per effect | 2–2.3 s | Lead-in (suck in) → flash → ground items → upright items → debris → lingering items |

**7 layers is the ceiling.** No effect among 2,021 in real files, including the game's `core.ypt`, has more than 7, and the builder refuses to build beyond it. A Kill needing more: split into two effects (`x_kill`, `x_kill_veil`) and call both in `fx.kill`; see the example in `templates/ptfx-design.example.json`

**Each phase has a different axis.** This is the most common cause of an effect looking wrong

| Phase | Lua places it at | Effect on design |
| --- | --- | --- |
| Hold | Hand bone (`57005` or `28422`), attached the whole time | The effect's axes rotate with the hand. **Do not use `dir: "up"`/`"down"` or `offset` to express up/down.** Make things rise with negative `gravity` and fall with positive `gravity`, which act in world axes. The hold-aura recipes already do this |
| Hit | Victim's head bone (`31086`) | Same as Hold; use things symmetric around the point (flash, slash, outward sparks, camera-facing wave ring) |
| Kill | Victim body `bone = 0`, not attached | The Z axis truly points up, `offset` is usable: the origin is around the hips, ground at z ≈ −0.95, head at z ≈ +0.75 |

`camera` sprites always stay upright to the screen however the bone rotates, and `ground` always lies flat in world axes, so both work in every phase

**Timing order.** Stagger layer starts by 0.02–0.2 of `duration` with `start`. The brightest things should be shortest (0.1–0.2 s); long-lingering things should be faint and slow. Kill should spend 0.15 of its time on a lead-in before the flash

**Color.** No more than three colors per effect: a bright core (near white), the main color, and a shade color for the fade. `colorEnd` toward a dark color makes sparks look like they cool. Many stacked `add` layers turn pure white: reduce `alpha` or `emissive` of the large layer. Real files use `emissive` median 14, p90 120

**Sizes at `scale = 1.0`.** Hold motes 3–7 cm, hand flame 15–28 cm, hand aura 25–40 cm, sparks 1.2–2.4 cm wide and 9 times as long, slash 1.1–1.3 m, final wave ring 1.2–1.5 m, ground magic circle 1.6–2.2 m, the whole Kill inside a cylinder 2–3 m wide and 2.5 m tall. Design at true size, then set `scale = 1.0` in Lua

**Budget.** Hold no more than 60 simultaneous pieces (recommended 18–45), Hit 80 (recommended 30–65), Kill 160 (recommended 75–140; lint warns beyond double). File no larger than 2 MB. A 7x7 sheet at 1024 px weighs 1.3 MB; use 512 px unless it is the set's highlight

**Identity.** A good set has at least one thing no other set has: its own sheet from `cells`, a sprite from `glyph` or the owner's image, or a shape run through `kaleido`/`erode`/`warp` into a unique pattern

### Commercial VFX look and choreography guide (Commercial VFX Choreography)

Distilled from all **60 sets** of real commercial FiveM showcase work (YouTube 23 + TikTok 16 + image sets 21), so every effect reads sharply both on dark night roads and in harsh daylight:

**1. `normal` vs `add` balance, day-night contrast and square-frame prevention (`edgeFade`)**
- **Never use pure `add` for a whole effect:** in bright sun, light-colored `add` particles wash out into the road; at night, `add` layers overlapping beyond **`40 m²`** (the `YptLint` checker reports `additive layers cover about N m2`) merge into a white blob that loses the set's true color
- **Clear role split:**
  * Use **`blend: "normal"`** (`SuperAlpha = 1.0`, `IsLit = 0`, `emissive: 2.2–3.4`) for ribbon cores (`ribbon_trail`), cartoon clouds (`cloud_puff_burst`, `cloud_column`), checker grids (`checker_scatter`), UI cards (`orbit_cards`), plastic/toy pieces, bright stamped seals (`pop_seal`) and contrast-cutting charcoal smoke (`shadow_smoke`)
  * Use **`blend: "add"`** only for flashes (`flash`, `light_flash`), 8-point flares (`starburst_glints`), lightning (`sky_bolt_strike`, `ground_arc_web`), high-speed sparks (`spark_burst`) and the faint soft ribbon sheath (`ribbon_halo` at `alpha <= 0.24`)
- **Eliminate quad square edges (`edgeFade`):** with `glow` on a high-`emissive` sprite, keep the `edgeFade` / soft circular border falloff so alpha drops to `0` before the pixel edge: no faint square shadows around particles in night scenes
- **3-phase rhythm (`Hold < Hit < Kill`):**
  * **Hold (`1.0–1.3 s` loop):** `ribbon_trail` (`normal`) + `ribbon_halo` (`add`, `alpha <= 0.24`) + floaters `attach: 0`, `gravity: -0.22..-0.35`, `rate: 3–5` (or `orbit_cards` for cyber/music styles)
  * **Hit (`0.50–0.62 s`):** `t=0.00` short flash (`0.14 s`, `0.50–0.65 m`) → `t=0.00–0.02` main shape (slash, plasma, puffy cloud, checker) → `t=0.02–0.04` sparks/icons → `t=0.04` wave ring `0.88–1.05 m`
  * **Kill (`1.85–2.60 s`):** Beat 1 (`0.00–0.14`) lead-in/underlay shadow (`implode` or `shadow_smoke`) → Beat 2 (`0.12–0.20`) flash + main selling point + dynamic `light` → Beat 3 (`0.18–0.85`) fountain `accelKeys` / second wave / lingering sparks

**2. Compare 5 commercial Kill templates (pick to fit the set's personality: not every set needs a magic circle)**

| Kill template | Core composition recipe | Visual strength | Example themes / pairing |
| --- | --- | --- | --- |
| **1. Grand Ground-Seal Ritual** | `pop_seal` / `magic_circle` + `light_beam` + `delayed_petal_burst` / `lantern_float` | Full-area ritual, grand 2-beat, a resting point for the eye on the ground | `lantern`, `holy`, `arcane`, `oni`, `arcade_clean` |
| **2. Sky-Strike Lightning** | `sky_bolt_strike` (`z = +1.35`) + `ground_arc_web` (`z = -0.80`) + `plasma_orb` | Vertical bolt from the sky to the corpse, sharp at night, does not cover the ground | `sky_thunder`, `storm` |
| **3. Singularity Void** | `shadow_smoke` (dark core) + `accretion_vortex` + `ground_shock` + `ripples` | Contrast of a black hole sucking inside a glowing ring, futuristic sci-fi | `singularity`, `abyss`, `cosmos` |
| **4. Compact High-Punch PvP Burst** | No large magic circle: `spectral_flames` + `checker_scatter`, charcoal smoke + bright white `starburst_glints`, or `cloud_column` (`normal`) + charms | Compact, high contrast day and night, no screen clutter in multiplayer fights (**recommended default for clean-style skins!** Over 75% of 39 clips of real sets on sale use no giant ground circle) | `motorsport`, `mono_drip`, `plush_cloud`, `cozy_pet`, `orbit_beat`, and clean ice/tech sets |
| **5. 3D `Kill.Prop` Finisher Pairing** | 3D Prop (`sword_drop`, `black_hole`, `chrome_cross`, `winged_emblem`) + `.ypt` underlay shadow/hollow surround | 3D model is the centerpiece; `.ypt` adds light and depth without covering its shape | `spectral_cross`, `singularity`, `plush_cloud` (full recipe in `vfx-weapon-field-study.md`) |

**3. Orbiting Hold recipe (`orbit_cards` + Lua `orbit_turns`)**
- In the `.ypt`, use the `orbit_cards` recipe (with `ui_card` or `sheet_ui_orbit`, `blend: "normal"`, `emissive: 3.2`) to float holographic/music-player cards crisply around the weapon barrel using only 1 handle
- For particle groups to truly circle the character, set `orbit_turns = 1.0..1.5` together with `isLoop = true`, `duration = 2000..2600` and `offset = { x = 0.42, y = 0.0, z = 0.05 }` in the Lua config (see the sample code in `vfx-weapon-field-study.md` section 4.5.4)

## Proven and not yet proven

Proven from real files (`254` `.ypt` dictionaries readable from several servers, totaling `1,498` effects, `2,854` emitters, `2,923` particle rules, and the game's `core.ypt`)

| Topic | Evidence |
| --- | --- |
| Reader and writer are correct | Unpacking a file to spec and reassembling it gives every byte of every struct identical for 158 of 163 files without 3D models; the other 5 source files are themselves abnormal |
| Sizes are metres, multiplied by the emitter's `SizeScalar`% and the effect's `Zoom`% | Game effects compute to real sizes: bullet water splash 0.43 × 1.7 m, cockroach 4.5 × 6.7 cm, pistol muzzle flash 0.4 m (always set `ZoomScalar = 100` and `SizeScalar = 100` so that `scale = 1.0` in Lua matches real metres) |
| `velocity`: the image's height points along travel | The game's tracer is 0.6 wide and 500 tall; sheets `ptfx_sparks` and `ptfx_bullet_tracer` are vertical bars |
| `ground` = 2-axis mode (0,0,1) | The game's water bubbles, blood pools and cockroaches all use this value |
| Game textures can be referenced by name | 80 of 182 files by other creators do this, 340 times |
| A new-name texture = single frame (`ClipRegions` is bound to the name) | The game looks up UV frame tables from the standard hash name (`ptfx_fishes` 2x2, `ptfx_casino_chips` 2x2, `ptfx_multi_sheet_002_debris` 4x4, etc.). With your own new name such as `electric_blue_hit_neon_splash`, the game draws the whole grid stacked in one image without cutting frames |
| Sheet under a game name | 758 rules in real files embed textures under game names, at sizes differing from the game's; the frame table is read directly from the game slot name (confined to our skin's `.ypt`, does not affect the base game) |
| 7 layer ceiling | Across `1,498` real effects the maximum is `7` (`0` files over 7) |
| `gravity` and `accelKeys` always act in world axes | `93.8%` of particle rules use `Acceleration.ReferenceSpace = 0`, so they can force blocks or sparks to shoot up then fall to the real world ground even when attached to hand bone `57005`, which flips constantly |
| Animation playback values | The value sets for `loop` `once` `random` `smoke` are taken from game rules that use those sets |
| `SuperAlpha` on an unlit sprite must be `1.0` | Proven in real FiveM and in the old `lego.ypt` (`SuperAlpha = 20`, `IsLit = 1`, `LightingMode = 2`): high values blur edges and turn plastic colors into white blobs in daytime. `YptDesign` therefore always forces `SuperAlpha = 1.0`, `IsLit = 0`, `LightingMode = 0` |
| Bright plastic / toy bricks (`brick_modular`) and dark-tone skins must use `blend: "normal"` (`BlendSet = 0`) + `emissive: 1.8–3.0` | Proven in real FiveM at noon: painting ABS plastic colors (red `#e3242b`, yellow `#ffd500`, blue `#006cb7`, grey `#2f353d`) or dark red carbon into a sheet (`ptfx_fishes` / `ptfx_multi_sheet_*`), then setting `color: "#ffffff"`, `blend: "normal"`, `IsLit = 0`, `LightingMode = 0`, `emissive: 1.8–3.0` gives multi-color vivid plastic pieces in one layer, not washed out in sun nor blown out at night (use `blend: "add"` only for star sparkles and neon light lines) |
| Hold must be a single line (`ribbon_trail`) or tiny studs/flecks drifting free in the world (`attach: 0.0`) | Proven in real FiveM: a layer spraying up along the bone axis (`dir: "up"`) points sideways out past the hip while standing holding; `ribbon_trail` (`rate = 30–36`, `rateOverDist = 20–26`, `attach = 0`) with slowly floating pieces at `gravity: -0.25..-0.35` gives calm, clean depth when standing and a nice unfurling line on a swing |
| Never use `shape_float` (`blend: "normal"`) on Hold (`bone = 57005`), and never use bright `cloud_puff_burst` on the Kill ground | Proven in real FiveM in daytime (`GLACIA v1 -> v2`): `shape_float` particles on the wrist bone float as solid white/blue round dots clumping on the wrist, and bright ground-level `cloud_puff_burst` (`blend: "normal"`) (`z = -0.88`) merges into an opaque milk puddle that completely hides the ground seal. Replace with a thin ribbon (`ribbon_trail` + `ribbon_halo`) + small translucent flecks on Hold |
| **Every additive sprite must use `ptfx_sprite/RGB_soft` (`DiffuseMode = 4`, `BlendSet = 1`) + a premultiplied texture on pure black `#000000` (`A = 255`)** | Proven from binaries of `.ypt` files actually sold, server-wide (`wm_elys.ypt`, `extreme_fx.ypt`, `eclipse_fx.ypt`, `starlight_rgb.ypt`) against real in-game photos (`GLACIA v3`): using `RGBA_soft` (`DiffuseMode = 0`) + `BlendSet = 1` + `Emissive = 5–9` with a texture not premultiplied on black (`RGB` at full brightness even at `alpha = 10/255`) makes GTA V expand the soft edge around `starburst8` stars into **hard solid blue dots (polka dots)** and expand `accretion_ring` into **a solid blue frisbee disc on the ground**. `YptDesign.cs` and `YptTex.cs` therefore automatically force `blend: "add"` layers (other than `ptfx_trail`) to use `RGB_soft` (`DiffuseMode = 4`) + `rgbBlack = true` (premultiply onto `#000000`, `A = 255`), and cut the halo circle around `starburst8` leaving only crisp light spikes |
| **Never paste large rigid 2D billboards (`>= 0.8 m`, `blend: "normal"`) in front of the character, and never use flat white `shard`/`diamond` pieces in `normal` blend** | Proven in real FiveM (`GLACIA v3`): a camera-facing 2D ice-spear billboard (`1.48 m`, `blend: "normal"`) instantly looks like a flat cardboard sign stuck over the player's face, and a `ptfx_fishes` sheet drawing flat white `shard`/`diamond` in `normal` blend looks like grey-white paper cuttings blowing in mid-air. For a real 3D object on Kill use **`Kill.Prop`**, a `.ydr/.ytd` model in the 3D world; in the `.ypt` use `RGB_soft` lightning/beams (`arc_branch`, `sheet_thunder_arcs`), velocity-stretched sparks (`align: "velocity"`, `streak`), crisp light spikes (`starburst8`/`sparkle`), energy rings on a black base (`shockwave`/`accretion_ring`) and the game's moving smoke (`ptfx_smoke_wispy_anim`, `RGBA_soft`) |

| **No small thin-detail sprites (`< 0.15 m`) + high emissive, no clusters of solid `normal` smoke, set `softness` 0.6–1.0** | Proven in real FiveM (`GLACIA v4`, owner: "particle กากจุด เหมือนก้อนๆ"): `starburst8` at `0.03–0.15 m` + `emissive 7–22` loses its thin star arms to mipmapping, leaving a bright core that blooms into a round dot, and 9+5 navy `shadow_smoke` puffs became floating solid lumps. The default `Softness = 5` blurs edges around the character. Fixed in `v5`: removed tiny glints and solid smoke; used the game's moving textures (`ptfx_starbursts_rgb` 0.7–1.1 m, `ptfx_sparks_arcing_anim`, `ptfx_smoke_wispy_anim` in `add` alpha `<= 0.26`), streak flecks `0.02–0.03 m` aspect 10, self-drawn sprite emissive `5–8`, `"softness": 0.8` on every layer |
| **The duration of a non-looped effect (`isLoop = false`) comes only from the effect's `duration` in the `.ypt`, not `duration`/`loop` in Lua; and a Hold made only of `ribbon_trail` is invisible while standing still** | Read from `1nfx_weaponskin/core/cl_effects.lua` (non-looped keeps no handle; `SetTimeout(duration)` is used only for looped non-Hold) and the owner's `GLACIA v5` test ("effect อยู่แปบเดียว ที่มือแทบไม่เห็น", Hit 0.55 s, Kill 1.85 s, Hold a 0.075 m ribbon + faint vapor). Fixed in `v6` (not yet tested in game): Hit 1.7 s, Kill 3.6 s + crown 3.4 s with `rate` + `start`/`end` layers (snow `gravity 2.2` so it really reaches the ground; with `gravity < 1` it hangs as dots at head height), Hold adds soft light `glow_pulse 0.4 m` + `aura_swirl 0.46 m` + vapor and snow around the hand (symmetric `shape: sphere/box`) to be visible while standing, `scale = 1.2` in Lua, and Lua `duration`/`loop` adjusted to match the effect to avoid confusion. The `alive~` figure in the build log assumes the hand moves 2 m/s, so a Hold peaking at ~65 pieces moving is ~40 standing still |
| **No effects built from flat icons (v6 "ดูเหมือน AI แข็งๆ"), and never enlarge the game's water-droplet/bokeh/vapor textures into main visuals (v7 "เป็นก้อน")** | Owner tested `GLACIA v6` and `v7` in game (2026-11-27): v6 was icon snowflakes, stacked rings, spinning rings, white fog; v7 used `ptfx_water_splashes_sheet` 0.6-1.2 m, which became paint splashes and white blobs, and `water_splashes_sheet_c` became translucent hexagons. Fixed in `v8`/`v9` (v8: "แปลกนิดนึง มีม่วง ขอละเอียดกว่านี้"; v9 not yet tested in game) with crystals and ice shards rendered in 3D ourselves with `render_crystal_sprites.py` as a normal-blend sheet, `align: velocity`. The server's original `winterfrost` set also uses shaded crystal sprites. Full rules: `references/natural-fx.md` |

Inferred (has supporting reasons but no direct evidence)

- `gravity` works in world axes: 2,605 of 2,839 rules use `ReferenceSpace = 0`, including sparks that must fall to the ground whichever way the car faces
- A sheet we draw ourselves under a game name will be frame-cut like the game's: follows from the two evidence points above combined

Not yet proven

- **Newly designed files have never been loaded in game on this machine.** Every value of every struct is within ranges real files use, but the on-screen result must be confirmed by the owner. Say this to the owner plainly every time you deliver
- `light` and `ribbon` are built per the structure found in real files, but the result has never been seen
- The preview image is a simulation: no scene lighting, no bloom, no soft particles. Use it to judge timing, color, shape and proportion, not true brightness

## Limitations

1. Tinting can only multiply. A game texture with baked color, such as orange fire, cannot be tinted blue; use `sheet_fire`, which is white
2. `comet` has a head and tail; it is not yet known which end of the image points forward under `velocity`. If the tail leads in game, set `sprite.rotation` plus 180
3. 3D-model particles (`ptfx_model`) can be read and summarized but cannot yet be created
4. The file name must equal the dictionary name; effect names must not duplicate game effects (lint checks against 964 names in `core.ypt`) and should start with the set's id
5. Previewing game textures requires `core.ypt` on the machine; the builder searches the work folder itself, or specify `-Core <path>`. Without it, a substitute image is used and the report says so

## Study existing effects (route C)

```powershell
scripts\ptfx\ptfx.ps1 inspect -Path <file.ypt>              # text summary: layers, textures, timing, every keyframe
scripts\ptfx\ptfx.ps1 preview -Path <file.ypt>              # simulated image using that file's real textures
scripts\ptfx\ptfx.ps1 textures -Path <file.ypt> -Out <โฟลเดอร์>   # extract every texture as PNG
scripts\ptfx\ptfx.ps1 lint -Path <file.ypt>                 # check any file with the same criteria as build
scripts\ptfx\ptfx.ps1 decompile -Path <file.ypt> -Out x.json
```

Works only on files that can be opened and read. Folder-wide scan commands and `textures` skip resources containing `.fxap`. A spec from `decompile` carries `_source`, and `build` refuses to reassemble it, because that would be copying someone else's work, unless `-AllowDerived` is passed when the source file is our own work. Images from `textures` are only for understanding technique; never put them into our sets

What to note from a study: layer count, timing order, size ratios, alpha curves; then write a new design on those principles with our own shapes and colors

## Lua side

### Actual playback rules

Checked directly from `core/sh_mixing.lua:304–352` (`DamagePlayback`) and `core/cl_effects.lua`

| Weapon | Hit that does not kill (`not died`) | Kill (`died`) |
| --- | --- | --- |
| Poolcue, Bottle | Plays `Hit.Effect` + `Hit.Screen` (but no fallback to `Kill.Effect`, and no `Kill.Prop`) | `Kill.Effect` (else `Hit.Effect`) + `Kill.Prop` + `Kill.Screen` |
| Knuckle, Machete, others | `Hit.Effect` + `Hit.Screen` | `Kill.Effect` (else `Hit.Effect`) + `Kill.Prop` + `Kill.Screen` |
| Revolver | Always enters `phase = "hit"`: plays `Hit.Effect` (else `Kill.Effect`) + `Hit.Screen` | Always the same path as `hit` (if there is a `Kill.Prop`, set `on_hit = true` on the first entry of `Revolver`) |

So every skin should define all of `Hold.Effect`, `Hit.Effect` and `Kill.Effect`, with `Hit` and `Kill` spawned at world coordinates at the victim (`attach = false`, `bone = 0`) so the ragdoll does not tilt the ground stamp; `Hold` attaches to the right hand `bone = 57005` (`SKEL_R_Hand`) with `isLoop = true`, `scale = 1.0` (bone contract and memory release in **`references/bone-and-memory-safety.md`**)

### Config structure

```lua
Config.General.weaponEffects["SkinType"] = {
    Hold = { Effect = { {...} } },
    Hit = { Effect = { {...} }, Screen = {...} },
    Kill = { Effect = { {...} }, Screen = {...}, Prop = { {...} } },
}
```

`Effect` is one list used for all weapons, or split as `Effect = { Poolcue = {...}, Bottle = {...} }`. `Screen` can also be split per weapon. `Prop` is usable only under `Kill`

| Field | Meaning | Range |
| --- | --- | --- |
| `particleDictionary`, `particleName` | Dictionary and effect names | Required |
| `scale` | Size | 0.01–4.0; median in real files 0.5 (p10 0.1, p90 2.0) |
| `offset`, `rot` | Position/rotation | offset ±5, rot ±360 |
| `bone` | ped bone | 0 = entity |
| `attach` | Follows the body | `false` = spawns at one point |
| `ground` | Raycasts to place on the real ground | `true` suits `Kill.Effect` that must always lie on the ground |
| `delay` | Delay before start, ms | 0–10000 |
| `isLoop` | Must match the effect type | `true` only for effects built with `"loop": true` |
| `loop`, `duration` | Replay period for non-looped, play time for looped | max 10000 |
| `restart` | Restarts periodically while held | Hold |
| `color`, `alpha` | Tint and opacity 0–1 | |
| `orbit_turns`, `growScale`, `growSteps`, `growStepTime` | Orbit around the body, grow during playback | looped only |

Hold can be done two ways: a looped effect with `isLoop = true`, or a one-shot effect with `isLoop = false` and `loop = <ms>` to refire rhythmically. The latter gives crisp pulses and does not linger when changing skins

Common bones: `57005` right hand, `28422` PH_R_Hand (Hold default), `24818` chest, `18905` left hand, `60309` PH_L_Hand, `31086` head, `12844` IK head, `24816` belly, `0` entity

Limits in `Config.General.setting`: `particle_max_handles = 20`, `particle_max_per_second = 60`, `hit_effect_distance = 60`, `hold_effect_distance = 30`, `hold_effect_max_peds = 10`

Player-wide tuning: convar `1nfx_weaponskin_particles`, `1nfx_weaponskin_custom_particles` (only the `weapon_particle` dictionary that merges every skin into one file; effect names are `<สกิน>_<บทบาท>`, internal pieces are `<สกิน>_em_`, `_pt_`, `_tx_`, `_dr_`, `_sub_`; re-merge with `_dev/tools/weapon-particle/merge.ps1` then verify with `verify.ps1`, `texcheck.ps1`; texture names in the dictionary may be renamed, but never change `TextureName` in shader vars because the game uses that name to find the flipbook frame table; if changed, smoke/fire break into many small blobs) and the export `SetEffectScale`

### Layering in Lua

All entries in `Effect` play at once; use `delay` to stagger. A Kill split into two effects goes in as two entries with equal `delay`; the internal timing is already in the design (`start`). Every entry uses one handle of the 20 ceiling, so no more than three entries per phase

### Route B: game effects

Confirmed in use on this server: `veh_xs_vehicle_mods / exp_xs_mine_emp`, `core / ent_ray_heli_aprtmnt_exp`, `core / exp_grd_molotov`, `core / ent_dst_gen_water_spray`

Commonly used on other servers: `scr_rcbarry2 / scr_exp_clown`, `scr_rcbarry2 / scr_clown_bul`, `scr_rcbarry2 / scr_clown_death`, `scr_rcbarry1 / scr_alien_teleport`, `scr_indep_fireworks / scr_indep_firework_trailburst`, `scr_indep_fireworks / scr_indep_firework_starburst`, `scr_powerplay / sp_powerplay_beast_appear_trails`, `scr_xs_celebration / scr_xs_money_rain`, `scr_ba_club / scr_ba_club_champagne_spray`, `scr_agencyheistb / scr_agency3b_elec_box`, `scr_mp_controller / scr_mp_elec_dst`, `scr_bike_business / scr_bike_cfid_camera_flash`

Never modify or pull from third-party creators' dictionaries or files in resources containing `.fxap`

## Prop (optional)

Fields: `model`, `duration` (200–10000), `delay` (0–2000), `offset`, `rotation`, `relative_rotation`, `scale`, `attach`, `ground`, `billboard`, `distance`, `cooldown`, `animDict`, `animName`, `animLoop`, `animBlend`, `animSpeed`, `animHoldLastFrame`, `on_hit` (Revolver only). Limit 12 pieces, distance 15 metres. Readable example: `config/skins/lazy_thunderx.lua`
