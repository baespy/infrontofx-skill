# Style Families (inspiration and reference base, not a fixed preset menu)

> **Important:** all 25 families in this file are only a **library of inspiration and starting kits (Inspiration & Starting Kits)**, **not a limit or fixed preset menu**. For every new or hybrid brief, break it down on the 6 axes in `references/universal-sculpt-craft.md`, then always sculpt and design set-specific VFX from scratch with `scripts/blender/lib_weapon_craft.py` and `ptfx.design.json`

This document describes each family's look purely in words, as 25 reference families; no reference images need opening. Color and proportion values are starting points, freely adjustable or mixable across styles

## Structure all families share (composition rules from premium sets)

Every set reads at a glance from GTA V's third-person camera (`distance 2.5–4.0 m`) because it strictly follows 7 visual engineering rules:

1. **Color block and material ratio `70 / 20 / 10` (no scattering color into small spots like a busy rainbow):**
   - **~65–70% primary body color:** one material controls the outer silhouette (`silhouette`) so the shape reads clearly against Los Santos' busy road surfaces
   - **~20–25% secondary color zoned along the length:** split the weapon into 3–4 clear zones (`butt → grip → guard/frame → blade/barrel/tip`)
   - **~5–10% glowing accent (`emit`):** only where the eye rests (guard core, blood groove, revolver cylinder/sight, cue/bat tip), inside a dark material frame so PostFX Bloom does not wash it white
2. **Minimum detail size readable in game (`Third-Person & Mipmap Readability`):**
   - Details smaller than **`4.0 mm` (`0.004 m`)** vanish or break into moire at mip levels 2–4 of a `1024×1024` DXT5 texture
   - Block/pixel/brick sets must enlarge studs and steps `1.25×–1.5×` from real scale: blade-edge steps at least `3.5–6.0 mm` deep, sharp-edge bevel (`bevel`) `0.8–1.5 mm` wide, and joint grooves cut `0.6–1.0 mm` deep to bake dark crevice AO (`45–55%` floor), otherwise same-color blocks merge into a flat sheet under `emissive.sps`
3. **One raised motif and one hero topper:** repeat them on every piece of the set; laid side by side in all 6–7 slots it must instantly read as one family
4. **Grip zone free of studs and spikes (`Hand-Safe Ergonomic Grip Envelope`):**
   - The palm span around `Gun_GripR` (`Z ∈ [-0.038, +0.032]` for melee; `(-0.0948, -0.0167, -0.0614)` for `Revolver`) and `Gun_GripL` (`Z ∈ [+0.355, +0.465]` on `Poolcue`) must be a smooth rounded sleeve (`Ø 26–32 mm`). **Never place studs, spikes or hanging tassels where fingers close.** Always push guard and ornaments above `Z = +0.038 m` or below `Z = -0.048 m`
5. **Distinct shape per slot:** `Bottle` (dagger/scepter `~0.33 m`) and `Machete` (greatsword/cleaver `~0.48 m`) must not be the same model scaled; `Poolcue` (`~0.84 m`) needs a hero feature on the last `15 cm` of the tip; `Knuckle` smooth palm spine is at `+Y` and spikes/striking heads always point to `-Y`
6. **Framing of `96×96` icons and `1920×1080` screen-edge art:**
   - Weapon icon (`COMPONENT_SKIN_<SLOT>_<ID>.png`) tilted `+38° to +42°`, filling `82–88%` of the `96×96` frame on transparent background, paired with the card pack icon `skin_<slot>_<id>.png` (never substitute a full `1920×1080` screen image for an item icon)
   - Hit/Kill full-screen art (`1920×1080` RGBA) keeps patterns to the outer `12–18%` edge only and forces the central `60%` (`x ∈ [384, 1536], y ∈ [216, 864]`) to **exact `alpha = 0`** so the crosshair is not obscured
7. **Studio-grade clean silhouette and 2D graphics discipline (`Clean Pro-Studio Discipline`, full detail in `references/clean-studio-craft.md`):**
   - For clean styles (`street_arcade`, `clean_lux`, `pop_arcade`, `mono_street`, `clean_scifi`): keep `Poolcue` a straight slim billiard cue (`max_radius_xy <= 0.022 m`) with no scepter head/giant wings, and keep `Bottle` a compact designer knife (`bolster <= 0.044 m`)
   - Use a smooth satin surface without messy noise, `1.4–2.4 mm` rounded edges + dark AO grooves + 2D vector stickers with `aspect_v` corrected to the real surface area, via `scripts/blender/clean_forge.py`
   - Hold night tones to `2–3` values and order VFX `Hold < Hit < Kill` without blocking view in combat

## Matching table

| family (spec value) | Closest style | screen | sound |
| --- | --- | --- | --- |
| `holy_gothic` | gothic church, white-black-gold | `gothic` | `bell` |
| `obsidian_beast` | black-stone beast or dragon, white silver | `gothic` | `blade` |
| `silver_chain` | brushed silver, wrapped chains | `gothic` | `blade` |
| `mono_street` | street black-and-white, black-white pair, large lettering, ball-chain hang tag (`clean_forge.py` `hangtag/sawback`, `fx.theme: "mono_drip"`) | `tactical` | `gunmetal` / `blade` |
| `street_racing` | motorsport street racing, black carbon-neon lime, checkers, serrated-spine knife (`clean_forge.py` `checker/sawback`, `fx.theme: "motorsport"`) | `tactical` | `gunmetal` / `cyber_blast` |
| `toxic_graffiti` | graffiti, green slime, purple cyber | `drip` | `slime` / `glitch` |
| `clean_scifi` | clean white sci-fi, space black hole, glowing lines (`fx.theme: "singularity"` / `cyber`) | `mecha_hud` / `circuit` | `glitch` / `cyber_blast` |
| `mecha_armor` | tri-color mecha robot, white-blue-red-yellow, sharp armor grooves, glowing beam sword (`render_clean_screens.py` `mecha_hud`) | `mecha_hud` | `glitch` / `cyber_blast` |
| `storm` | vertical lightning strike, black-silver or white-gold, cut with blue-white electricity (`fx.theme: "sky_thunder"` / `storm`) | `bolt` | `thunder` |
| `cosmos` | galaxy, purple nebula | `nebula` | `cosmic` |
| `ocean` | sea, blue-white-pearl | `bubbles` | `splash` |
| `kawaii_mascot` | cute mascot, pastel pink | `hearts` | `toy` |
| `pastel_jewel` | pastel gems, sweet luxury | `hearts` / `bubbles` | `chime` |
| `pop_arcade` | arcade, stickers, pixels | `pixel` | `coin` |
| `street_arcade` | clean designer street arcade, rounded cast, crisp vector stickers, gradient blade (`clean_forge.py`, `fx.theme: "arcade_clean"`) | `pixel` | `toy` / `coin` |
| `clean_lux` | minimal clean luxury, pearl white/matte black-champagne gold, slim silhouette with no clutter parts (`clean_forge.py`) | `holy_halo` | `chime` / `coin` |
| `field_tactical` | field tools, dirty white, olive drab | `tactical` | `gunmetal` |
| `oni_blackgold` | black-gold-glowing red oni | `oni` | `oni` |
| `festival_lantern` | festival sky lanterns, blooming lotus, black lacquer-gold-pink (`fx.theme: "lantern"`) | `holy_halo` / `sakura_slash` | `chime` / `bell` |
| `crystal_prism` | prism crystals, glass butterflies, pastel rainbow (`fx.theme: "butterfly"`) | `frost` / `shatter` | `chime` / `shatter_glass` |
| `velvet_venom` | venom velvet, carbon black-deep magenta (`fx.theme: "velvet"`) | `gothic` / `drip` | `blade` / `chain_whip` |
| `cursed_pirate` | cursed pirate, dark jade-ghost emerald-gold (`fx.theme: "pirate"`) | `bubbles` / `gothic` | `splash` / `thunder` |
| `pumpkin_specter` | Halloween pumpkin, dark purple-fire orange-lime (`fx.theme: "spooky"`) | `gothic` / `oni` | `toy` / `dragon_roar` |
| `sweet_confection` | dreamy candy, cream pink-pastel blue-yellow star (`fx.theme: "sweet"`) | `hearts` | `toy` / `chime` |
| `brick_modular` | modular ABS plastic bricks, red-yellow-blue-technic grey, clear glowing studs | `pixel` | `toy` / `coin` |

Do not memorize other creators' real set names, and never use them to name our sets. Use the "Closest style" column to choose the family matching the owner's brief

## DNA of each family

### holy_gothic
- **Shape:** curved pointed blade, saw teeth on the spine, or a clean silver-black cue/bat with gothic crosses
- **Material:** gloss black against porcelain white, polished chrome, quilted grip; the light version is white + gold, or a silver-black ghost version (`spectral_cross`)
- **Motif:** flared crosses, mini swords, wrapping thorns, hanging rosary, lace mesh, church-style relief carving
- **Colors:** `#0d0d11` `#f1eee7` `#dcdce4`, gold version `#f4f1ea` + `#c9a45c`
- **FX:** theme `holy` (sacred gold) or theme **`spectral_cross`** (white flames `spectral_flames` + charcoal smoke + crosses/mini swords `sheet_mono_drip` + 8-point stars `starburst_glints`; suits pairing a 3D `Kill.Prop` greatsword stuck in the ground or chrome cross, with screen frame **`gothic_filigree`**)

### obsidian_beast
- **Shape:** long smooth grip, a beast or dragon coiling around it as large relief, the head ending at the tip
- **Material:** black marble with thin white veins, polished silver; the NINJA version has white-wrapped grip + dark navy
- **Motif:** scales, fangs, damascus water pattern, demon mask, shuriken
- **Colors:** `#08080b` `#f2f2f4` `#e6e6ea`, NINJA version adds `#1d2747`
- **FX:** low-flowing black smoke, silver sparks, metal sounds

### silver_chain
- **Shape:** military pocket knife, curved edge, small teeth on the spine
- **Material:** high-gloss brushed silver, black woven grip
- **Motif:** real chain wrapped diagonally, spikes on the chain, four-point star as a repeated logo
- **Colors:** `#d9dbe2` `#16171c` `#f7f8fb`
- **FX:** short sharp glint flares

### mono_street
- **Shape:** slim clean silhouette (`clean_forge.py`), often a black-white pair (`Twin Black & White Colorway`) on the same frame: `Poolcue` straight with woven grip, `Bottle` tactical knife with saw-tooth spine (`style.sawback: true`), and the signature **metal ball-chain hang tag beside the collar/guard (`style.hangtag: true`)** clear of the palm zone
- **Material:** matte carbon black, matte chalk white, brushed chrome silver hardware (no neon, relies on strong black-white contrast)
- **Motif:** large crisp lettering, `∞` / `X` marks, diagonal stripes or checkers (`style.checker`), ball-chain hang tag
- **Colors:** `#111216` carbon black, `#f4f4f6` chalk white, `#d8dce4` brushed chrome
- **FX:** theme `mono_drip`: slim wide-flicking white ribbon + white symbols (`∞`/`✦`) while held, **charcoal smoke `shadow_smoke` cutting sparks and bright white 4-point stars** on hit/kill (Compact, no ground circle), Editorial screen frame (cracked-glass corners + diagonal tape strips + corner labels)

### street_racing
- **Shape:** motorsport clean silhouette (`clean_forge.py` + `style.checker: true`, `style.sawback: true`): `Poolcue` straight shaft, carbon black grip, twin neon ring collars, checker band and vertical lettering; `Bottle` tactical knife with saw-tooth spine, neon rear loop, full-printed blade with glowing edge line
- **Material:** matte carbon black with crisp white graphics and glowing neon lime edges (very prominent at night)
- **Motif:** `2×2` racing checker band, diagonal speed lines, race numbers/initials
- **Colors:** `#111316` carbon black, `#f5f7fa` graphic white, `#9eff00` neon lime, `#ff2a3a` racing red
- **FX:** theme `motorsport`: twisting lime ribbon + faint floating white smoke while held, lime flames + black-white checkers + triangle flecks on hit/kill (Compact High-Punch, no ground circle needed), diagonal checkered-flag corner frames (Hit 2 corners / Kill 4 corners)

### toxic_graffiti
- **Shape:** an existing item coated over, white bone frame wrapped around
- **Material:** gloss black, bone white, glossy slime
- **Motif:** thick drips, spray splatter, graffiti crown, smiley with X eyes; the CYBERGEAR version adds cables and fans
- **Colors:** `#060608` `#f5f5f2` `#8cff1a`, CYBERGEAR version `#6a2bd9` `#3affb2` `#ff2fd0`
- **FX:** green splashes, liquid bubbles, squelch sounds

### clean_scifi
- **Shape:** sharp-cut planes, tanto or slim tactical knife tip, armor parts split by clean grooves (`clean_forge.py` / `lib_weapon_craft.py`)
- **Material:** aerospace ceramic white, matte rubber black/gunmetal, cyan-white glowing lines
- **Motif:** thin circuit lines (`circuit_traces`), vents, number codes, blue/red stripes
- **Colors:** `#f2f5f8` `#15181d` `#3ce8ff`, secondary `#d8504f`
- **FX:** theme **`singularity`** (black hole core `shadow_smoke` + cyan `accretion_vortex` + ground waves + supports a 3D black-hole sphere `Kill.Prop`), theme **`orbit_beat`** (neon light + holographic cards `orbit_cards` / `sheet_ui_orbit` orbiting the weapon + bass shock/glitch), or theme `cyber`

### mecha_armor
- **Shape:** robot armor weapons with clear panel lines (`panel lines`), sharp faceted armor pocket knife, white-core glowing beam baton/sword, mechanical grip
- **Material:** matte white plastic/ceramic cut with cobalt blue-red-signal yellow main armor, and a high-glow white-cyan energy core (reads clearly at night)
- **Motif:** armor groove lines, rivets, unit code numbers, vents and warning stripes
- **Colors:** `#f4f6fa` armor white, `#1c54d8` cobalt blue, `#e0282e` signal red, `#ffd028` yellow, `#3ce8ff` cyan plasma
- **FX:** blue electric sparks on hit, blue-white plasma burst + white-yellow star flecks on kill, with screen frame **`mecha_hud`** (riveted robot cockpit, center 100% clear)

### storm
- **Shape:** 2 lines: a fantasy line (zigzag blade/hammer) and a **popular clean line (`sky_thunder`)** using a slim cylindrical cue/bat (white-gold or gunmetal-silver) with electric charge lines running along the shaft
- **Material:** gloss black/gunmetal, or pearl white with warm gold collars, with blue-white charge grooves very bright at night
- **Motif:** branching lightning lines, metal ring collars
- **Colors:** `#07090f` / `#f4f6fa`, `#58d4ff` electric blue, `#ffffff` white core, `#e0b861` warm gold (white-gold version)
- **FX:** theme **`sky_thunder`**: electric charge running along the shaft while held, white-core plasma ball + branching electricity on hit (no obtrusive screen frame), **vertical lightning from the sky into the corpse + electric branches on the ground** on kill

### cosmos
- **Shape:** flowing long slender blade, technical black carbon grip
- **Material:** purple-to-blue nebula with star dots
- **Motif:** four-point sparkles, stardust
- **Colors:** `#3b1a9e` `#ff9df2` `#b58cff` `#16141c`
- **FX:** swirling stardust, purple halo

### ocean
- **Shape:** hook, sickle, trident, spiny shell, shark head
- **Material:** water-pattern blue on white, grey chrome, pearl white, with a black/white pair version
- **Motif:** rope spiral, square gems, fins, teeth
- **Colors:** `#7fd0f2` `#f4fbff` `#c9ced6`
- **FX:** floating bubbles, water splashes

### kawaii_mascot
- **Shape:** the sweet-style exception: `Poolcue` slim candy-striped shaft + gold collar + 3D bow at the guard + original 3D chibi mascot head on top; `Bottle` cloud-wave-edged knife + mini fruit/snack charm chained at the guard + mini figure perched on the spine (includes the **Cozy Toy / Pet** line with a plain cream-warm brown grip and mini bones/snacks; never copy copyrighted mascots)
- **Material:** sweet glossy vinyl/tile plastic (`gloss` / `porcelain`) or soft matte toy-figure satin, soft glow so the silhouette stands out at night
- **Motif:** candy stripes, bows, fruit/snacks, 4–5 point stars, clouds, lace, or sketch-style white doodle lines
- **Colors:** `#fff3f0` milk cream, `#ffd6e2` light pink, `#d9c2ff` lavender, `#ff86ab` bright pink, `#e6be6a` gold (Cozy Pet line: `#f6ead8` cream, `#d8b692` tan, `#7a5438` warm brown)
- **FX:** theme **`plush_cloud`** (twin pastel silk ribbon + 8-point stars while held, puffy white cartoon cloud `cloud_puff_burst` `blend: "normal"` wrapping a pink core on hit, cloud column `cloud_column` + bows/fruit/stars `sheet_plush` on kill) or theme **`cozy_pet`** (warm cream-tan pet line: `bone_cute` + `cloud_column` + 8-point doodle stars), with screen frame **`cloud_lace`** (scalloped cloud lace leaving an oval opening in the center) or **`starburst_clean`** (`center60_max_alpha = 0`) and toy sounds

### pastel_jewel
- **Shape:** heavy ornament, heart scepter, side wings
- **Material:** pastel marble, pearl, iridescent, clear glass; the AQUARIUM version puts water and sand in the glass tube
- **Motif:** gems in rows, wrapped cord, butterflies, heart key, lace, gold shell
- **Colors:** `#f6e3ef` `#cfe0f7` `#f6b7cd`, rose-silver version `#e9a7b3` `#d7d3d6`
- **FX:** butterflies, soft sparkles, curved ribbons

### pop_arcade
- **Shape:** pixel-style stepped blade, buttons, paw buttons
- **Material:** gloss plastic, matte cream, covered in stickers
- **Motif:** stickers, warning labels, stars, hearts, power bars, halftone
- **Colors:** `#ff2f8e` `#f7e3c5` `#16161c`, 8BIT version `#e8352e` `#2f6fe0` `#f6e7c9`
- **FX:** pixel blocks, coins, confetti

### field_tactical
- **Shape:** field tools, shovel, axe, karambit
- **Material:** dirty white, worn edges, olive drab, black rubber
- **Motif:** diagonal stripes, stencil numbers, red band
- **Colors:** `#eaeae2` `#4b5a2b` `#d8342a` `#1b1b1b`
- **FX:** sparks, grey smoke, heavy metal sounds

### oni_blackgold
- **Shape:** every piece uses a dedicated builder (`ONI_BUILDERS` in `forge_weapon.py`) when the style has `oni: true`: Poolcue = staff wrapped by a golden dragon + 3D dragon head (`dragon_head()`) + two-faced oni mask as topper, Bottle = katana (length ~0.8 m, over the real Bottle slot), Knuckle = four-ring knuckle with side blades and oni mask, Machete = saw-toothed rune sword, Revolver = short gun with circuit pattern and glowing sight, Knife = karambit
- **Material:** gloss black (`porcelain`) + chrome gold + glowing red, black grip wrapped in red diamond pattern (`tsuka-maki`)
- **Motif:** curved 3D oni mask `oni_mask()` (raised brows, deep glowing eye sockets, cheekbones, curved jaw, 4 fangs, segmented curved horns) repeated on every piece, runes on the blade, scalloped glowing edge
- **Colors:** `#0b0a0e` black, `#e2b24c` gold, `#ff2d3d` glowing red, `#a31828` dark red for the wrapping cord
- **FX:** layered red EMP sparks, full-screen `oni` art (slashes, sakura petals, sparks, 鬼影), low drum + sword slash sounds

### festival_lantern
- **Shape:** slim katana blade with blood groove, glass lantern scepter or lace fan in secondary slots, silk tassel at the butt
- **Material:** dark plum-brown lacquered wood (`lacquer`) against ivory-cream porcelain (`porcelain`) and warm gold joints (`gold`)
- **Motif:** blooming lotus, flower petals, warm sky lanterns, ribbon cord wrapping the grip, gold four-point stars
- **Colors:** `#1d1018` dark lacquer, `#f7ebd9` ivory cream, `#ff9ec6` lotus petal pink, `#ffcf6e` candlelight gold, `#e6b85c` metal gold
- **FX:** theme `lantern`: 3-phase twinkling stars at the hand, gold petal-fan slash, lotus crest popping open on the ground, sky lanterns in a flickering ring and a second-beat petal storm

### crystal_prism
- **Shape:** faceted spear-like blade, gem-headed scepter, clear butterfly wings decorating guard and gun slide
- **Material:** iridescent crystal (`iridescent`), glowing cracked marble (`cracked_marble`) and high-gloss chrome silver edges
- **Motif:** glass butterflies, prism scales, gems in rows, thin light lines along sharp ridges
- **Colors:** `#e8f6ff` clear glass blue, `#c7a8ff` lavender purple, `#7be3ff` prism blue, `#ff9ce6` iridescent pink
- **FX:** theme `butterfly`: two-layer ribbon (sharp core + soft light sheath) with butterflies following the hand, crystal shards on hit, prism light column and rising butterfly swarm on kill

### velvet_venom
- **Shape:** wavy kris blade (`kris`) with saw teeth and blood groove, balisong knife, knuckle with fang blades, dragon topper and sharp claws
- **Material:** pitch black forged carbon (`forged_carbon`) alternating with dark oxblood lacquer (`lacquer`), black quilted grip (`quilted`)
- **Motif:** rose thorns wrapping the grip, diamond scales, deep magenta poison drops, cross hanging at the end
- **Colors:** `#090408` pitch black, `#38091e` dark velvet red, `#ff2468` venom pinkish red, `#ff5c9a` glowing pink
- **FX:** theme `velvet`: magenta-red silk ribbon with poison vapor and fire flecks, poison splash slash, pitch black smoke against the bright ground, blood-crimson fire ring and light column with a point light on the ground

### cursed_pirate
- **Shape:** curved sickle-hook blade (`scythe`), armor-piercing war pick (`war_pick`), jaw-armor knuckle (`jaw_shield`), spiny shell topper
- **Material:** deep-sea jade (`jade`), dark green damascus water-pattern steel (`damascus`) and antique gold ornaments (`gold`) wrapped with rope and chain
- **Motif:** anchors, skulls, pirate crown, shackle chains, cursed gold coins
- **Colors:** `#071c1b` sea-floor green, `#13423c` damascus green, `#26f2a6` spirit emerald, `#ffd15c` old coin gold
- **FX:** theme `pirate`: emerald spirit mist at the hand, anchor slash and salt spray, emerald whirlpool vortex, gold coins, anchors and skulls bursting above a shadow cloud

### pumpkin_specter
- **Shape:** heavy saw-toothed cleaver blade (`cleaver`), notched-head axe, demon-jaw knuckle, bat wings on the topper
- **Material:** midnight purple lacquer (`lacquer`) against pumpkin orange gloss (`gloss`) and dark grey brushed steel (`brushed_steel`)
- **Motif:** grinning pumpkin faces, skeleton wrapping the grip, orange drips, bats and spider webs
- **Colors:** `#160824` black purple, `#ff7b1a` pumpkin lantern orange, `#9b3cff` spirit purple, `#9dff3a` glowing lime
- **FX:** theme `spooky`: purple vapor and bats circling the hand, candy and pumpkin faces bursting on hit, glowing pumpkin crest popping open on the ground with a circling bat swarm on kill

### sweet_confection
- **Shape:** soft rounded puffy forms, candy scepter, cookie-and-marshmallow padded grip, sleeping kitten mascot on top
- **Material:** soft matte pastel (`porcelain`) against shiny icing glaze (`gloss`), no hard chrome surfaces
- **Motif:** bow-wrapped candy, five-point stars, hearts, soap bubbles, snack stickers, and dreamy `Z` letters
- **Colors:** `#ffd8ec` iced milk pink, `#fff7fb` cream white, `#8be8ff` soda blue, `#ffe875` lemon star yellow
- **FX:** theme `sweet`: candy, hearts and `Z` letters drifting lazily around the hand, sugar flakes and cream splash on hit, flower crest popping open with candy rain, confetti and soap bubbles on kill

### brick_modular
- **Shape:** weapons assembled entirely from real square LEGO-style bricks as a **`LegoMocForge` True Interlocking Shell-Voxel MOC**: subdivide a 3D integer stud grid into staggered interlocking bricks (`staggered running-bond`: `4×2`, `3×2`, `2×2`, `4×1`, `3×1`, `2×1`, `1×1`) for the **outer shell only (`outer-shell-only`)**, leaving the core hollow to keep polys within `< 28,000 tris` (`gap = 0` with `45°` edge `chamfer 0.55 mm` giving a crisp `1.1 mm` wide V-groove with no light leak), plus open-bottom 10-sided 3D cylinder studs (`20 tris/stud`) on every exposed step! Archetypes true to the real thing: `Bottle` = water/glass bottle built from real LEGO bricks (use `stud_dir = -1` so studs on the bottle shoulder and cap point up toward the cap), `Poolcue` = cue built entirely of LEGO bricks, `Bat` = stepped brick baseball bat, `Revolver` = brick revolver 4 studs wide, `Machete` = brick sword, `Knuckle` = brick knuckle (smooth palm bar `+Y`, stud plate pointing `-Y`, no sharp spikes or animal fangs, and smooth non-cutting palm zones `Gun_GripR`/`Gun_GripL`)
- **Material:** classic bright glossy injection-molded ABS (`gloss`, no metallic, and **no sci-fi neon `emit`** for a genuine classic toy-brick look), AO baked into the `1.1 mm` V-groove and around every stud base so each brick joint is crisp in all lighting
- **Motif:** real staggered brick seams (`running-bond brick seams`), stepped round 3D studs on weapon spine, bottle shoulder, gun slide and bat head, clean contrasting primary-color bands
- **Colors (Classic Glossy LEGO ABS Palette):** `#dd1a21` classic LEGO red, `#fac80a` bright yellow, `#0057a8` bright blue, `#f4f4f2` clean white, `#a5aab0` light grey, `#4c5157` dark grey and `#1b1e23` black (no glowing neon blue for classic sets; use `emit` only when the owner asks for a Sci-Fi Technic style)
- **FX:** theme `brick` / `lego`: toy-brick stud ribbon with tiny `1×1` studs and `2×2` blocks floating around the hand under world gravity (`gravity`), on hit bursting into brick pieces and studs arcing and falling with gravity, on kill a brick plate opening on the ground with a multicolor brick fountain, brick screen frame with center `alpha = 0` exactly, and crisp plastic-clack sounds

### street_arcade
- **Shape:** studio-grade clean designer style, built with `scripts/blender/clean_forge.py` per `references/clean-studio-craft.md`: `Poolcue` straight slim billiard cue (`max_radius_xy <= 0.022 m`) with no scepter head/giant wings, flush bumper rails, mini hex bolts and a flush 3D round crest on the collar; `Bottle` compact designer tactical knife (`Z ∈ [-0.055, +0.282] m`, rounded guard `<= 0.044 m`) with tapered spine armor plate following the point and a rounded-chamfer butt ring
- **Material:** smooth satin-matte ABS with no messy noise, `1.4–2.4 mm` rounded cast edges, fine-grooved charcoal rubber grip, satin chrome and smooth gradient anodized blade (`violet → hot pink → coral → gold`)
- **Motif:** 2D SDF vector stickers with per-piece `aspect_v` correction (diagonal hazard stripes, triangle warning labels, circle-slash, halftone dots, barcode, short word labels `PLAY`/`01`/`1UP`) with one puffy 3D round crest symbol repeated on every piece
- **Colors:** warm cream `#f3ddc1`, neon pink `#ff3a98`, matte charcoal `#181a22`, yellow accent `#ffd43b` and cyan `#29e8ff`
- **FX:** theme `arcade_clean`: twin ribbon (`ribbon_trail` `normal` + `ribbon_halo` light `add`) with slowly floating star/bolt/coin icons while held, short `0.52 s` slash + star sparks on hit, star crest `pop_seal` (`normal` blend, vivid and not washed white) + parabolic icon fountain + floating rings on kill, and a clean outer-edge screen frame with center `alpha = 0`

### clean_lux
- **Shape:** slim silhouette like `street_arcade` (`Poolcue` straight and tight `r <= 0.022 m`, `Bottle` refined plain pocket knife with no cluttering protrusions), emphasizing deep sharp chamfer lines, two-tone metal color breaks and 1 minimal flush crest
- **Material:** pearl white ceramic or satin matte black (`noise-free`) against champagne gold/fine brushed silver, and smooth polished metal blade
- **Motif:** thin geometric bands, minimal serial numbers, edge-polished metal ring collars and a flush emblem
- **Colors:** `#f2f0eb` pearl white or `#121318` matte black, `#e0b861` champagne gold, `#d8dee8` satin silver
- **FX:** faint 4-point star sparkles + thin ribbon while held, short sharp flare on hit, ring and soft light beam on kill (hold night tones, no white wash)

## Deriving a new style from a description (Bespoke 6-Axis Breakdown)

When the owner asks for a new style, a hybrid, or sends reference images in chat, **never force the brief into a fixed preset**. Break it down First-Principles per `references/universal-sculpt-craft.md`:

1. Summarize the owner's request into all **6 axes**: (1) silhouette & weapon slots, (2) form language Hard-Surface vs Organic SDF, (3) 3D hardware/signature repeated on every piece, (4) 2D Vector graphic pattern (`DecalCanvas`), (5) material & night contrast (as hex values), and (6) VFX behavior (`Hold`/`Hit`/`Kill` + `Kill.Prop` + screen frame or PvP Zero-Screen)
2. Write a set-specific sculpt script `weapon_<id>/source/build_<id>.py` importing `scripts/blender/lib_weapon_craft.py` (plus `sculpt-forge` if there are mascots/puffy letters/complex organic forms), and design a set-specific `source/ptfx.design.json`
3. To keep a new style as inspiration for the next set, add a DNA block at the end of the section above with the same headings (Shape, Material, Motif, Colors, FX), keeping 100% originality; never use other people's brand or character names

## Look check before delivery

Compare `<id>_sheet.png` with the chosen family's DNA description, not with images:

- Primary color matches the stated hex and covers the most area; secondary and accent colors appear in correspondingly smaller proportions
- The family's repeated motif appears at least once on every piece of the set
- The family's charm or topper sits where the eye rests (grip end, cue head, side of the slide)
- Surface gloss/matte matches the "Material" field, e.g. `kawaii_mascot` must be soft matte, never polished chrome, while `holy_gothic` must be high gloss
- Main shape differs from the nearest reference set in at least one prominent point, per the originality rule in `SKILL.md`

## Adjustable style values

| key | value |
| --- | --- |
| `wrap` | `none` `thorn` `chain` `rope` `ribbon` `bone` `bolt` `scale` `dragon` |
| `motif` | `none` `cross` `star4` `star5` `heart` `paw` `bolt` `crown` `diamond` `hex` `shuriken` `bars` `butterfly` `x_face` |
| `charm` | `none` `cross` `heart` `star` `tag` `tassel` |
| `cap` | `ring` `drip` `claw` `gem` `mascot` |
| `topper` | `none` `mascot` `wings` `shell` `dragon` |
| `mascot` | `bunny` `bear` `cat` `pig` |
| `blade` | `clip` `spear` `tanto` `kris` `bolt` `pixel` `scythe` `cleaver` `katana` |
| `bottle_type` | `bottle` `scepter` `balisong` `war_pick` `katana` |
| `knuckle_type` | `standard` `blade_knuckle` `lace_fan` `jaw_shield` |
| Gun switches (`revolver`) | `optic` `tac_light` `dragon_slide` `wings_slide` |
| General switches | `lace` `stones` `bands` `vents` `glowlines` `stickers` `bow` `serrate` `fuller` |
| `finish.*` | `matte` `gloss` `porcelain` `chrome` `carbon` `quilted` `rope` `marble` `nebula` `lightning` `iridescent` `emit` `damascus` `forged_carbon` `cracked_marble` `brushed_steel` `jade` `lava_crack` |
