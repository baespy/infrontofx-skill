# Toy-brand prop style

Before a new stylised set also read `toy-quality.md`: silhouette, baked light, colour roles, traps.

Extracted from the owner's reference clip (recorded 2026-11-11, 43 s, another server's prop set lined up on an airstrip): Garage and Pound Center arrow post signs, safe with a wheel door, floor-standing Shop sign, ATM, large stash box with a mascot head floating above it, small open chest with gold, craft table with a tool panel. Every piece uses the same purple, lime green and cream white. Usable only as "style direction": the brand name, logo and mascot in the clip belong to their original owner.

## DNA: 5 axes

| Axis | Traits |
| --- | --- |
| Shape | Chubby, round, puffy like a vinyl toy; every edge beveled 2-6 cm The top is usually a slime blob with drips running down, or a "blob" frame with a 2-3 scallop top edge. Signs are pointed arrow plates on a post; the base is a two-tier plinth |
| Material | Glossy plastic (roughness 0.2-0.45), slime glossier than the body, metal only on the gold crown and coins, screen and light strips are small emissive pieces. No rust, scratches or realistic textures |
| Motifs | Round mascot head with X eyes and tongue out, 5-point crown with ball tips and gems, 4-point sparkle stars, slime drips ending in round drops, chunky wordmark with a dark sticker-style outline, simple icons (house for Garage, cart for Shop) |
| Color | primary: saturated purple; accent: bright lime green; light: cream white for bases and frames; dark: grey-black for structure, screens, bases; gold: crown and coins; trim: fuchsia pink, very sparingly. Approximate ratio 50 / 25 / 15 / 10 |
| FX | No heavy FX: only slime drops floating around the stash box and a mascot bobbing above the box, done as floating geometry or light particles (see `integration.md`) |

## 6 composition rules

1. One main focal point per piece: arrow sign plate, blob frame, slime lid or wheel door. Never two competing.
2. Slime always flows top to bottom, ending in 2-3 round drops per face with unequal lengths. Never flowing upward or floating mid-face.
3. Every piece carries the brand wordmark; at least half the set has the mascot or crown. Function labels (GARAGE, ATM, SHOP) must be readable from 10 m, at least 15 cm tall.
4. The base is a cream-white or grey-black plinth with small accent-colored light slots; the base keeps the prop from looking like it floats on the game ground.
5. Contrast: accent sits against primary. Light lettering on accent needs a dark outline. Never put accent against cream white without a dark line between them.
6. Details must read at real scale. Pieces smaller than 2 cm are noise in game: make them decals or cut them.

## Look review criteria (every preview review)

- From the lineup it is instantly clear they are one set; primary and accent colors are identical on every piece.
- Reflections on curved surfaces are continuous; no broken facets on spheres or bevels.
- Lettering is not covered, sunk or overflowing the plate; the dark outline shows all around the letters.
- Slime/spray drips are plump round tubes ending in round drops, not flat pointed triangles; they do not pass through other parts or look like legs (if they look like legs, remove them from under the base).
- The base touches the ground, no gap, no unintentionally floating parts, except the marker, floating coins and surrounding sparkles.
- Compared with `targets/lineup.jpg` and the HD reference clip: more detailed, with contact shadows (AO) and a glossy vinyl-toy surface.

## Lessons from the HD reference clip (AAA Toy-Brand standard)

From 1080p frame extraction of every piece in the reference clip, 5 things separate AAA work from plain primitive boxes:

1. **Drips and frames are plump 3D round tubes, not flat pointed plates:** the Shop sign and ATM use a round tube frame (`blob_tube_frame`) wrapping the window layered over a 2-tone body; drips use `fat_curtain` / `fat_skirt` (round capsule shape with plump drop ends + floating round droplets) instead of flat triangle drips.
2. **Vivid colors that fight the sun, never a whole piece in black:** main body in saturated brand color (~50-60%), tube frames/drip caps in a bright contrast color (~25%), dark color (`dark`) reserved for cartoon outlines, steel structure, deep grooves, screens and bases (~15-20%).
3. **Complete mechanical hardware and dressing:**
   - Two-tier sloped base with light slots front and sides (`chamfered_base`).
   - Sign post with 4 slanted vent slits, mask screen with drips under the chin, arrow sign with vents on the left and a black divider edge.
   - Safe wheel must have 3 plump capsule spokes with a center color band + 8 bolts around the ring + twin hinges joined by a center pin + a `"SAFE"` label in a dark frame flanked by drips.
   - Stash box has ribbed handles with 4 corner bolts (`ribbed_handle`), bolts on corner bumpers, lower latch loops and a mascot under the side handle.
   - Loot chest has a drip skirt around the bottom edge + inside: stacked gold bars, cash bundles, a heap of coins and coins floating up.
   - The craft table must "feel alive": cutting mat with grid lines + paint splashes, tape dispenser, cup of brushes/pens, mini toolbox, mini spray cans, 2 shelves on the left, pinned notes on the pegboard, crown signs on both sides of the table and round X-eye bolts (`bolt_cap`).
   - The floating mascot has a chubby curved vinyl-toy shape, a tilted gem crown, drips at the neck and spray streaks swirling around it.
4. **Baked AO + glossy surface (`default_spec.sps`):** run `--bake 1024` to bake Cycles Ambient Occlusion 16 sample into the texture (soft contact shadows on every drip, bolt and button groove without darkening emissive colors) and set `"glossy": true` to export as `default_spec.sps` (real specular highlights in GTA V sun, unlike `default.sps` which is fully matte).
5. **Crisp decal brand logo with clean edges:** place logos via `logo` / `logo_aspect` (`use_logo: true`), share one material per piece, and dilate RGB into transparent pixels before DXT5 conversion to prevent black/white edges when mipmaps shrink.

## Seamless, no-clipping craftsmanship standard (V4 Artisan Rules)

Real lessons from zoom-inspecting every frame and fixing clipping/seam bugs to studio smoothness:

1. **The round tube frame must always use the same outline as the body (`inset_outline` + `tube_along_outline`):** never call `blob_outline` twice separately for body and tube frame (each call randomizes different scallops and the body bulges out above the frame). Randomize `outer_pts = blob_outline(...)` only once, then use `inset_outline(outer_pts, ...)` to build the tube frame and inner panel so they hug every curve (used by `kiosk_sign`, `atm`, and the top sign of `workbench`).
2. **An openable safe must be a single seamless piece (`hollow_vault_shell` + `open_cyl_liner`):** never join 5 boxes around the opening (it leaves seam lines across the body and cuts the side logos). Use `hollow_vault_shell`, which creates a circular opening in a single body with soft beveled edges + a watertight cylindrical dark steel liner (`open_cyl_liner`) + a round door with 3 locking bolts; inner shelves must always have their width cut to stay within the circle radius.
3. **Never use `fat_skirt` when drips are wanted on only some sides:** `skirt()` still builds a rim band on all 4 sides, crossing front lettering/logos (e.g. `"ATM"` or the safe front logo). Use `fat_curtain` rotated onto only the needed sides, or `fat_skirt` with `corners=False` and `z_top` raised so it blends neatly into the top lid.
4. **Drip zones must never cover screens, drawers or locks:** arrow sign (`sign_post`): no under-sign drips across the monitor screen at the post neck (only under the overhanging right wing); craft table (`workbench`): limit `max_drop <= 0.07m` to clearly above the drawers; chest (`chest`): inset the black rim inside the white drip skirt and push the gold-white padlock forward clear of the drips.
5. **Mascot mount and fully 3D dressing:** use a shield plaque (`shield_plaque`) instead of a solid box; join lid straps into the center of a raised star coin instead of overlapping `+` (which z-fights); dress the chest lid interior with a brand-color cushion + gold frame + star; pegboard tools are real 3D shapes (`open_wrench`, `craft_scissors`); the floating mascot uses pointed arcs wrapping sides/back (`swoosh_arc`) with a front window left open (`-Y`) so the mascot face is 100% visible.
6. **Animation must start exactly at the Rest Pose on frame 1 (`u = 0`):** every track in `eval_anim_track` must give `loc = (0,0,0)` and `rot = (0,0,0)` at `u = 0` and `u = 1` (use `sin(u*tau)` or `0.5*(1-cos(u*tau))` instead of the non-zero `cos(u*tau)`), and when rendering the still `lineup.png`, remove the `ARMATURE` modifier before moving along X so rigged parts do not rotate and pry into the floor.

## V5 Vinyl Toy-Brand standard (`"style": "vinyl_toy"`)

**V5 Vinyl Toy-Brand** mode is the top level of `prop-forge`: it captures the full spirit of the street-art vinyl toys in the reference clip (shape, silhouette, organic slime, hand-paint colors that fight GTA V sun). Enable it by putting `"style": "vinyl_toy"` in the spec JSON together with `--bake 1024`:

1. **Vinyl-toy silhouettes matching the reference:**
   - **Garage / Pound sign (`mecha_sign_outline`):** stop using a hard triangular highway-style arrow plate. Use a white mecha-armor head, chamfered 45° on the left + plump capsule-like rounded right end; white armor post tapering into the base, with a paint puddle in front of the base and metaball drips under the monitor screen chin.
   - **Shop sign / ATM / craft table header (`crown_wave_outline`):** 3-wave crown top frame (tall center peak flanked by 2 round shoulders) fitted with a continuous 2-chamber metaball slime frame (top chamber holds `SHOP`/`ATM`, bottom chamber holds brand logo + icon/screen).
   - **Loot chest (`chest`):** wrap a **metaball slime skirt around the bottom base** (leaving the top lid edge free) so the chest looks squat and chubby, like a vinyl toy sitting in a puddle of molten paint.
   - **Craft table (`workbench`):** short chunky proportions (`2.0m x 0.90m`, top `0.88m`), asymmetric two-tone left/right drawers with crown icons, table edge of continuously fused metaball slime above the drawers, a crowned mascot shield in the center.
   - **Marker (`mascot_marker`):** squat vinyl can/mascot-head shape with a thick dark-edged collar, metaball drips on cheeks and can bottom, dark-outlined stars and glossy drops orbiting tightly.

2. **Truly organic slime with Blender Metaballs (`metaball_slime`, `slime_cap_mb`, `slime_frame_mb`, `slime_skirt_mb`, `slime_drips_mb`):**
   - Use `bpy.data.metaballs` instead of joining capsules segment by segment: seamless viscous curved joins like ZBrush sculpting, in `< 0.5 s`.
   - **Rule against holes and broken beads (Threshold Compensation):** at `threshold = 0.60` the real metaball surface radius is `~0.63 * R`. So the safe top lid must be covered by a single solid `CUBE` metaball sheet (`slime_cap_mb`) instead of a grid of ellipsoids, and tube frames and drips must use densely overlapping `BALL` chains (`eff_r = rad * 1.40..1.58`, `step <= rad * 0.85`).
   - **Clean geometry to pass the contract 100%:** after `convert` -> `SMOOTH` -> `DECIMATE`, always run `bmesh.ops.dissolve_degenerate(bm, dist=0.0003)` and delete tiny triangles, to get `0` non-manifold edges and `0` degenerate triangles, passing `validate_prop.py` `fail=0 warn=0`.

3. **Hand-Painted Vinyl-Toy Cycles Baker (`_vinyl_toy_colors` + `bake_finish()`: Hue-Aware HSV):**
   - With `"style": "vinyl_toy"` and running `--bake 1024`, Cycles computes shades automatically in HSV from the actual color pair in the spec (supports blood red-neon red-chrome white, purple-lime, navy-sky blue etc., not locked to yellow), then bakes 4 layers into `_atlas.png` (16 samples) so it looks good immediately on `default_spec.sps`:
     - **Hue-Shifted Vertical Gradient:** dark saturated body (`v < 0.58`) grades from deep velvet -> soft light; bright pop colors (`v >= 0.58`) grade from saturated shadow -> bright top (cap red highlight saturation `>= 0.74` so red surfaces do not wash out to salmon pink).
     - **Painted Top-Front Candy Gloss Sheen:** paint a candy-gloss highlight on the top-front (`Normal · (-0.30, -0.58, 0.75)`) directly into the color.
     - **Convex Edge Rim-Pop:** lift convex edges with Cycles `Geometry.Pointiness` so ridges stand out crisply.
     - **Deep Comic-Ink Crevice AO:** press crevices with `Ambient Occlusion` + concave `Pointiness` toward a deep ink color (`#140407`), giving crisp cartoon outlines around every slime drip, bolt and letter.

4. **Respect Brand Identity from a logo with background + support `logo_bg` (`banner_decal`):**
   - **Never invent contrasting slime colors outside the brand theme:** if the brand is dark-red-white (e.g. EXTREME COMMUNITY: blood red background `#660B16` + neon red `#FF1926` + chrome white `#F7F9FC` + black ink `#140B0F`), never add yellow slime that turns it into a fast-food tone. Separate contrast with **3 brightness levels within the real brand hue** (dark blood red body `primary` -> glossy bright red spray-paint slime `accent` -> chrome white armor/edges/wheels/lettering `light`), and keep gold (`gold`) only for crown, coins, gold bars and eye sparkle stars.
   - **Use 2 logo forms separately (`logo` vs `logo_bg`):** use a transparent `logo` with a faint glow halo (`extreme_logo_glow.png`) on open surfaces (Shop, Safe, Loot, ATM sides), and `logo_bg` with the brand background (`extreme_logo_bg.png`, power-of-two 1024x512, rounded corners) via `banner_decal` in closed frames (ATM screen, Stash crate wall, Workbench header).
   - **Emissive lights under AgX:** for vivid red LEDs, never use light pink-orange, because at `emit = 4.0` AgX washes it out to pastel pink. Use intense red (`#FF0B14` / `#FF121C`) so it glows true fiery red.

## Extracting a new style from images or clips

When the owner sends a new image or clip, extract frames at intervals (if ffmpeg is not in PATH, this machine has `<home>\AppData\Local\Medal\recorder-2647.3706.1\ffmpeg7.exe` or search `ffmpeg*.exe` under `%LOCALAPPDATA%\Medal`), then fill the full 5-axis table as above, give 5 hex colors in the spec's `palette`, and clearly separate "style" (may take) from "the owner's identity" (name, logo, mascot, specific graffiti art: do not take). Then design our own new mascot and name.

## Ready-made palettes

| Set | primary | accent | light | dark | gold |
| --- | --- | --- | --- | --- | --- |
| Slime (GOO LAB example) | `#8E2DE2` | `#C9F31D` | `#F4F0E8` | `#221E28` | `#FFC62E` |
| Candy | `#FF4FA3` | `#3FE0E8` | `#FFF4F8` | `#2A2233` | `#FFD23F` |
| Gang red | `#D7263D` | `#111111` | `#F2EDE4` | `#1B1B1E` | `#F5B700` |
| Ocean | `#1F6FEB` | `#FFB703` | `#F1F6FF` | `#14213D` | `#FFD166` |
| **Billie Kawaii (`kawaii_billie`)** | `#C8966B` | `#E9BC8C` | `#FFFBF4` | `#3B281E` | `#FFD147` |

## V10 Kawaii Billie standard (`"style": "kawaii_billie"` + `"mascot_style": "billie_bear"`)

**V10 Kawaii Billie** mode is designed to match `billie-ui` (`theme.css` + `logo.png` + `bg.png`) directly; suits cute/school/cafe servers:

1. **Fluffy clouds instead of dripping slime:** `slime_collar_mb` uses `20` densely overlapping metaballs (`puff_r >= radius * 0.36`) to merge into one seamless fluffy cream cloud collar (no breaking into separate blobs), `slime_cap_mb` and `slime_skirt_mb` become warm cream cloud pillows `#FFFBF4`, and `slime_frame_mb` is a soft curved `.bbu-frame` card frame with no drips.
2. **3D bear mascot (`billie_bear`) & bear-ear crown with gold star:** plump round bear hood + bear ears + tiny orange on the head + cream face with pink cheeks and big highlighted eyes (`ear_inner="wood"` so the blonde bangs keep their color even when the prop changes `accent` to blue/red; set `detail="low"` so the tiny doll on the craft table saves tris).
3. **Soft Espresso-Cocoa Cycles Baker:** bake soft AO in cocoa `#3B281E` (`ao_max = 0.42`, `dist = 0.18m`) instead of harsh black ink so Milk-Cream `#FFFBF4` stays warm, bright and appetizing, not greyed, and use `shader="decal.sps"` with `billie_logo_bg` cropped from 4K `logo-bg.png` to stop AgX from boosting light and washing out the logo on the ATM screen.
4. **4 new activity and server-staple archetypes:** `redbox` (red wheeled 5-drawer cabinet at 1:1 scale replacing `imp_prop_tool_draw_01e`), `waterpipe` (water pipe with a gold valve spinning 360° replacing `1nfx_waterpipe`), `gachapon` (4-house egg gachapon machine with a gold star crank), and `washmoney` (washing machine with a silver spinning drum and 360° soap bubbles).

## V11 Concept-First + Kawaii Plush Artisan Studio standard (`kawaii_studio.py`)

Upgrade from V10 to remove the weak points of old procedural work (hard boxy boxes, chibi faces made by sticking on crude balls, jagged wavy metaballs, and materials over 4 slots):

1. **Concept-First 1:1 Reference Gate:** before 3D modeling, every piece needs a 3/4 Pop-Mart / Animal-Crossing / Sanrio style Concept Art image verified for color and logo against the real brand (`#FFFBF4` Milk-Cream, `#FAF0E2` Soft Latte, `#C8966B` Bear Caramel, `#E9BC8C` Honey Cream, `#3B281E` Espresso Cocoa, `#FFD147` Sunny Gold, `#F4A7B9` Blush Pink, `#86C5E8` Pastel Sky, `#82C48D` Matcha Sage, `#D95162` Berry Red), then check `_preview.png` side by side with the Concept Art piece by piece until flawless (no black AO marks on stars, no faceted bear ears, no decimating of curved shapes).
2. **Smooth Subsurf / Lathe / Swept-Tube Plush Primitives (`KawaiiBuilder`):**
   - Cabinet/sign bodies use `plush_box(..., puff=0.035, subsurf=1..2)`, puffed soft like vinyl toys, instead of hard bevel boxes.
   - Posts, gacha jars, water pipes, hooks and rails use `lathe`, `plush_cyl`, `plush_torus(arc_deg=...)`, and `plush_tube` (parallel-transport, no twisting).
   - Fluffy clouds use `plush_cloud` / `plush_cloud_pillow` / `plush_cloud_ring` (tightly overlapping ellipsoid pillow clusters with a flat base), and the cafe awning uses `cafe_awning` (alternating-color curved bands + round scalloped hem + cocoa edge bar).
   - 5-point stars (`plush_star`) and hearts (`plush_heart`) are plump pillow shapes with rounded tips, not flat pointed plates.
3. **Hybrid 3D Plush + Crisp Illustrated Face Dome (`billie_bear_plush`):**
   - Hood, bear/rabbit/cat ears, orange on the head, bear nose and seated doll bodies are all smoothly curved 3D.
   - Chibi faces in `face_mode="illustrated"` mode use a curved 3D squircle-to-disc UV-mapped dome from the official 2048px mascot image (`bear_face_{brown,pink,skyblue,grey}.png`), its smooth edge hidden behind the 3D hood collar: starry eyes, pink cheeks and bangs like a genuine Pop-Mart doll 100%, without eating tris and without balls stuck on the face.
4. **Pure-NumPy Crisp Signage + Auto-Pack `<= 4` Materials:**
   - Text signs (`GARAGE`, `POUND`, `PARKING`, `SHOP`, `ATM`, `REDBOX`, `240V`, the `BILLIE BANK` screen, pressure gauge dial) render font `TitanOne-Regular.ttf` in a separate Cycles Ortho scene (~20ms), then build the sticker outline with circular alpha dilation in NumPy (no curve offset bug).
   - The `_build_and_join_cards()` system auto-packs several decals/cards onto a 512x512 sheet when they exceed the remaining slots, guaranteeing `1 <= materials <= 4` and every texture power-of-two `<= 512`, always passing `validate_prop.py` `fail=0 warn=0` and `--shared-ytd`.
5. **Soft Satin-Vinyl Cycles Baker (`default_spec.sps` `spec_int=0.38`, `falloff=38.0`):**
   - Bake warm cocoa AO shading `#4A2E1E` + soft highlight + diagonal stripes `stripe_*` into `<id>_atlas.png` with flood-fill dilation 100% to prevent black edges at every mip level, and render previews with a warm studio light `AgX` so Milk-Cream and pastels look true to the eye.

## V12 Sharp Pop-Art Low-Poly Engine standard (`kawaii_studio.py` V12)

Upgrade from lessons of V11's real in-game GTA V images (Smart-UV smudges `margin=16 > island_margin=5` on yellow stars, sawtooth corner edges, `REDBOX`/`CRAFTING`/`ATM`/`SHOP` signs blurred and stretched from being packed into a 244x244 cell + `--max-res 512`, blunt awning pipes, and high Subsurf polygons 10.5k–17.6k tris):

1. **Kill the Smart-UV 512px Cycles Bake -> use a Shared Master Palette (`billie_master_pal.png` 1024px) + Continuous Stripe UVs:**
   - Top half (`1024x512`, `16x8 = 128` cells of `64x64`): covers all 4 Billie School houses + accents (`cream`, `latte`, `caramel`, `cocoa`, `pink`, `pink_deep`/`berry_ink`, `sky`, `navy`, `grey`, `slate`, `lavender`, `redbox`/`berry`, `mint`/`sage`, `gold`, `amber`, `orange`, `red_collar`, `blue_collar` etc.), smooth vinyl shading in the central `40x40` frame plus a `12px` guard border on all 4 sides (UVs within `[0.25..0.75]`: no mipmap bleed ever!)
   - Bottom half (`1024x512`, `8` strips of `1024x64`): seamless 45° diagonal cafe stripes (`stripe_caramel`, `stripe_amber`, `stripe_pink`, `stripe_berry`, `stripe_sky`, `stripe_mint`, `stripe_grey`) + pop-art dot pattern `halftone_cream`. Rounded boxes use continuous `(x+y+z)` projection (no zigzags across bevel corners), and cylinders use integer-repeat cylindrical wrap (seamless, lock `v` to the middle of strip `[v0+0.26h..v1-0.26h]`).
   - Emissive colors split into `billie_glow_pal.png` (`256x256`, `4x4`), shared across the whole server (all per-piece `_atlas.png` removed!).
2. **Soft Plush Vertex Color AO (`Color 1`, `CORNER`, `BYTE_COLOR`):**
   - Compute BVHTree 16-ray hemispherical AO + warm studio top light into the body's `Color 1` `default_spec.sps`, locked to range `[212..255]` (bright both in GTA V sun and shadow, no black crevices, no UV seams!), and set pure `(255, 255, 255, 255)` on every vertex of emissive, decal, sign, sticker and face dome.
3. **Ultra-Crisp `1024px` Shared Official Art Pipeline (`prepare_billie_art_v3`) + Aspect-Aware Packing:**
   - Combine official art `1nfx_selectschool` + `1nfx_assetsimg` into central sheets: `billie_art_houses.png` (2x2 `house-print-*.webp`), `billie_art_stickers.png` (2x2 RGBA die-cut `mascot-*-sticker.webp` with RGB bleed), `billie_art_faces.png` (2x2 2048px face crops with unsharp), `billie_art_logo.png` (`1024x512` cropped directly from `2000px logo-bg.png`), `billie_art_campus.png` (`512x512`), `billie_atm_screen.png` (`1024x1024`), `billie_gauge_dial.png` (`512x512`), and `sign_*.png` signs (`1024x512` with pop-art halftone corners).
   - Use `b.decal_region(sheet, ART_UV[...], ...)` / `b.house_poster()` / `b.mascot_sticker()` to reference the central sheets directly (adding no junk to the YTD); when several images must share one slot, `_pack_image_group(..., size=1024)` lays them out aspect-aware (stacks 2:1 signs as `1024x512` top-bottom at full resolution, not squashed to square!) and export with `--max-res 1024 --shared-ytd <name>_tex`.
4. **True Low-Poly Smooth Geometry (`low_poly=True` default, `2,100-4,500` tris/piece, `auto_decimate=False`):**
   - `plush_box(subsurf=0, bevel_segs=2)`, `plush_cyl(segs=12)`, `plush_pill(segs=8)`, `plush_star(~60t)`, `face_dome(6x6=72t)`
   - **Redesigned `cafe_awning()` (~330 tris):** continuous smooth French cafe curved roof + thin semicircular scalloped valance (the blunt cylinders protruding at the front of V11 are permanently removed!).
   - **Detailed 4-House 3D Mascots (`billie_bear_plush`):** smooth round hood `u=16, v=10` + facet-free face rim collar `seg_major=16`, 3D bangs, and every identity of the 4 houses (`brown` bear ears+non-clipping inner ear pads+orange+mint leaf+rabbit ears, `pink` floppy rabbit ears against cheeks+pompom+sakura clip+belly heart, `skyblue` droopy puppy ears+top hair curl+red-blue collar+gold belly star, `grey` pointed cat ears+forehead tiger stripes+gold star clip+lavender bow+curled striped tail).

## V13 Unified Warm-Brown Edge-Craft Engine standard (`kawaii_studio.py` V13)

Upgrade from V12 so the whole collection of **14 pieces blends into one warm BILLIE BROWN tone 100%** and **finishes the edges of every corner/ring/sign frame/awning meticulously** while keeping low-poly smoothness (`2,490–4,798` tris/piece, `auto_decimate=False`):

1. **Unified Warm-Brown Studio Palette (`billie_master_pal.png` `1024px` + `billie_glow_pal.png` `256px`):**
   - All body colors belong to the **BILLIE BROWN Studio Caramel-Cocoa-Cream-Gold** family: `cream` `#FFFBF4`, `latte` `#FAF0E2`, `biscuit` `#F0DEC6`, `honey` `#E5B98A`, `caramel` `#C8966B`, `caramel_deep` `#A67248`, `walnut` `#7C4F32`, `cocoa` `#3B281E`, `espresso` `#2B1B13`, `chestnut` `#A84438` & `chestnut_soft` `#C86454` (roasted chestnut red for the Redbox cabinet to fit the warm brown tone), `gold` `#FFD147`, `gold_deep` `#D99B26`, `amber` `#F5A623`, `orange` `#FFA34F`, `sage_warm` `#8BB084` (leaves/banknotes), `aqua_cream` `#C6DDE6` (glass/water drops), `blush` `#EFA49B`, `skin` `#FFF0E1`, `metal_warm` `#D4C4B4`
   - 8 seamless 45° stripe bands in warm brown (`stripe_caramel`, `stripe_walnut`, `stripe_honey`, `stripe_chestnut`, `stripe_gold`, `stripe_cocoa`, `stripe_biscuit`, `halftone_brown`) + warm emissive colors (`glow`, `glow_amber`, `glow_cream`, `glow_honey`, `glow_chestnut`, `screen`)
2. **Fresh V4 Custom Pop-Art 4-Sheet Packaging (`prepare_billie_art_v4` + `ART_UV_V4`):**
   - Pack freshly drawn Billie Brown Bear pop art for all 14 pieces + `logo_panel` + `campus` into 4 central `1024x1024` sheets (`billie_v4_art_{a,b,c,d}.png`, crisp `504x504` per cell + espresso `6px` border + `4px` edge bleed), plus 14 warm-brown signs (`1024x512`, halftone dots + gold border + gold star), `billie_atm_screen.png` screen (`1024x1024`, caramel-cream-gold-sage `BILLIE BANK` tone), and `billie_gauge_dial.png` gauge dial `:3` (`512x512`, honey-gold-chestnut-espresso tone).
   - The smart slot allocator in `_build_and_join_cards()` always locks central sheets `billie_v4_art_{a,b,c,d}.png` and `billie_art_faces.png` as DIRECT when slots remain (`<= 4` mats), keeping full `1024px` resolution and lowering VRAM in `billie_prop_tex.ytd`.
3. **Edge-Craft Polish Helpers & Silky 20–24 Seg Curves:**
   - **`edge_piped_box()` (~404 tris):** rounded cabinet body wrapped with 45° mitered top-bottom molding trim (`_add_mitered_molding_slab`), 4 vertical corner bumper rails, and 8 domed gold corner studs; no bare box edge anywhere.
   - **`smooth_bezel_ring(segs=24)` (~480 tris) + `decal_disc()` / `v4_art_medallion()`:** perfectly smooth two-layer 24-sided curved frame ring (outer espresso + inner stepped gold) paired with true UV discs/domes (`24-seg`: no octagon edges and no square corners poking out on gauges/medallions/wash door/gacha jar).
   - **Double-Stepped Plaque Frame (`decal_card` / `decal_region` / `v4_art_panel`, `segs_corner=6`):** outer angled espresso frame + inner stepped gold inlay, with a rounded-rectangle sign mesh (`rrect`) fitting the inner edge 100%.
   - **Upgraded `cafe_awning()`:** espresso edge rails added on the top bar, front eave and left-right curved edges, with gold beads at the tip of every scallop.
   - **Silky `billie_bear_plush()` (`1,504` head / `2,332` full body):** `u=18, v=12` hood + `20-seg` collar + bear ears on a stacked Polar-Y axis `18-seg` (perfectly round, no clipping 100%) + no stacked bang beads when using a painted face (`face_mode="illustrated"`), so no triangles poke through the forehead.

## V14 Workshop Workbench & Ultra-Slim Flat Shop standard (`trainskills` 8-Video Study)

Lessons on structure, proportion and real function from 8 studio-level FiveM prop clips (`trainskills`; only structure/proportion/layout used, 0% copying of others' brands/logos/mascots):

1. **A true craft table (`workbench` / `billie_crafting`: no cafe awning!):**
   - **True workbench proportions:** width `~1.95–2.05 m × depth 0.85–0.90 m × top height ~0.88–0.92 m`; sturdy legs at all four corners with mounting plates and X bolts (`bolt_cap_x`) at both the bottom base and top of the upper posts.
   - **Symmetric 3-bay lower cabinet:** 2-drawer units left and right (4 drawers total) flanking a center bay with a medallion/circular mascot (`smooth_bezel_ring` / `v4_art_medallion`).
   - **Tabletop full of real craft gear:** cutting mat + blueprint in the center, tape dispenser (`craft_tape_dispenser`), tool/brush cup, two-tone toolbox (`craft_toolbox`), glue/oil bottles, and a bench vise at the table edge.
   - **Full-width Pegboard back panel (no canvas awning):** 2 shelves on the left (3 paint jars + 2 parts boxes) next to a perforated pegboard (`halftone_brown`) center-right hung with a full 3D tool set (`craft_hammer`, `_mini_wrench`, `craft_screwdriver`, a swinging star wand), topped with a `CRAFTING` sign and a mascot head peeking over the top edge.
2. **Flat floor-standing shop sign (`kiosk_sign` / `billie_shop`: flat, not a thick arch!):**
   - **Very slim proportions for FiveM storefronts/sidewalks:** width `~0.96–1.16 m × depth up to 0.34–0.38 m` (actual sign panel only `14 cm` thick!), height `~1.55–1.65 m`.
   - **Complete 2-layer front-back structure 360°:** thin stepped base with warm LED strips front and back, vertical `edge_piped_box` panel clearly split in 2 zones (top = crisp 2:1 `SHOP` sign; bottom = large main art + 4 cm low-relief shopping basket charm in front / official logo on the back), top with a thin cloud+mascot ears+gold star flush with the sign plane (`~3,060 tris`, `2` thin collision boxes).
3. **New helper tools in `kawaii_studio.py` V14:** `bolt_cap_x`, `craft_toolbox`, `craft_tape_dispenser`, `craft_hammer`, `craft_screwdriver`: reusable in any set with low tris (`<= 4,800` for craft tables, `<= 3,400` for flat Shop signs).

## V15 Anti-Playdough Crisp Designer-Vinyl Engine standard (`kawaii_studio.py` V15)

Upgrade from V13/V14 to **kill the "playdough" look** (greasy surfaces, mushy soft edges, egg-head dolls without 3D bangs, bread-loaf cars, soft round tools/parts) into **Pop-Mart Designer Satin-Matte Vinyl** with crisp lines everywhere on a true Low-Poly budget (`auto_decimate=False`):

1. **Global Anti-Playdough Engine (`kawaii_studio.py` V15):**
   - **Crisper Hard-Edge Auto-Crease (`crease_deg=32.0`):** lower `_clean_mesh_bmesh` from `44.0°` -> `32.0°` so mechanical edges, molding, wrist cuffs, shoe soles, window posts and tool edges stay sharp, while smooth curves (`>= 12 segs`) still shade continuously.
   - **Designer Satin-Matte Vinyl Shader (`_new_game_mat`):** reduce the playdough greasiness (`Roughness=0.46`, `Coat Weight=0.12`, `prop_forge_spec_int=0.22`, `prop_forge_spec_falloff=64.0`, `prop_forge_spec_fresnel=0.72`).
   - **Deeper Crisp Crevice Vertex AO (`Color 1`, `[192..255]`):** set BVHTree AO to `max_dist=0.22` with floor `192/255` (`min >= 192`, `mean ~233`) so folds, ear rims, shirt buttons and seams stand out in GTA V sun while staying bright and clean, not muddy black.
   - **Crisp Anime Chibi Face Sheet (`billie_art_faces.png` `1024x1024`):** load the high-sharpness anime chibi face image `billie_face_crisp_v5.png` (uniform skin base `#FCEBD9` with no hair/edges; starry eyes+lashes+pink cheeks+bright smile within `y=44%..75.5%`) into slot `brown` (`512x512`) with edge-color harmonization and light unsharp.
2. **Re-Sculpted 3D Billie Bear (`billie_bear_plush()` V15: supports `detail="high"` even in `low_poly=True` mode!):**
   - **Precise polygon budget:** `detail="low"` **`966t`** head / **`1,502t`** full body; `detail="high"` **`1,146t`** head / **`1,782t`** full body (slipper soles keep coordinate `z = -1.96 * r`, supporting old scripts 100%).
   - **Pop-Mart figure-level detail:** seamless hood + inner espresso piping (`seg_major=18` high / `14` low), truly concave bear ears with espresso outer rim + caramel cup + deep concave cream ear bowl, bear forehead `• T •` (walnut muzzle + espresso T nose + twin bead eyes), 6-segment orange + dark stem + 2 pointed leaves, **3D bangs curving snugly under the hood rim with no gap + twin white 4-point star clips**, curved face dome `7x6` (`84t`) placed under the bangs without covering the eyes, pleated bow with ribbon tails; full body has an espresso collar + cream belly with shirt placket band + 2 gold buttons + arms with espresso cuffs (right hand waving with thumb + pink paw pad) + flat espresso-soled bear slippers with tiny ears and nose dot + bear tail at the back.
3. **Detailed Designer Mini Sports Car (`plush_car()` V15, `944` tris) & Sharpened Workshop Tools:**
   - Mini sports car with chamfered sporty body + sloped roof + `aqua_cream` glass recessed in an espresso A/B/C pillar frame + recessed grille with 3 gold bars + round headlight housings with glowing lenses + tail lights + curved wheel arches + cocoa 18-seg wheels with gold-cream hubs + gold chrome bumpers with bumper knobs + twin side mirrors.
   - Crisp craft tools with no playdough look: `craft_hammer` (`180t` grooved handle+gold collar+octagonal head+twin claw), `craft_screwdriver` (`148t` 6-flute grooved handle+hex collar+flathead tip), `craft_toolbox` (`184t` sloped lid+4 corner guards+two-piece latch), `craft_tape_dispenser` (`180t` chamfered base+spindle cheeks+tape strip over a gold cutting blade).

Swap `palette` in the spec or pass `palette={...}` into `KawaiiBuilder` and re-run the whole set; every piece changes color together because they use the same roles.
