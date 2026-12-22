# Archetypes

All archetypes are in `scripts/blender/forge_prop.py` (`ARCHETYPES`); sizes in meters, front facing -Y. Sample images are in `targets/`

| archetype | In-game use | Default size (width x depth x height) | tris budget | Collision | Spec parameters |
| --- | --- | --- | --- | --- | --- |
| `sign_post` | vehicle retrieval point, impound point, signpost (V9 low 360° round base without screen, same scale as Airdrop + two-sided sign spinning 360° + specialized topper) | 1.44 x 1.28 x 1.48 | 15000 | none when `collision: false` is set (walk/drive through) or base+post+sign | `circular` (`true` default = low 360° round base without screen), `collision` (`false` to make the prop passable in both `.ydr` and config), `label`, `sub`, `icon` (`house`), `topper` (`car` vinyl sports car spinning 360° on Garage, `tow_siren` 720° siren + swinging twin gold tow hooks on Pound), `board`, `text`, `use_logo` (5-7 bones, 181f = 6.0s) |
| `parking` | parking/vehicle storage point (V9 low 360° round base without screen, same scale as Airdrop + `PARKING` sign spinning 360° + twin barrier arms raising and lowering + round `"P"` coin spinning 360°) | 1.74 x 1.30 x 1.55 | 15000 | none when `collision: false` is set (walk/drive through) or base+post+sign | `collision` (`false` = passable), `label`, `body_role`, `accent_role`, `base_role`, `text_resolution`, `use_logo` (7 bones: `root`, `sign_ring`, `gate_l`, `gate_r`, `p_badge`, `crown`, `orbit` 181f = 6.0s) |
| `kiosk_sign` | floor-standing shop sign | 0.96 x 0.44 x 1.35 | 11000 | base, sign board | `label` |
| `atm` | ATM / deposit-withdraw machine | 0.96 x 0.77 x 1.71 | 12000 | base, cabinet | `label` |
| `safe` | safe, house storage cabinet | 1.10 x 1.02 x 1.11 | 14000 | cabinet | `label`, `w`, `d`, `h` |
| `crate` | stash, airdrop, reward box | 1.34 x 1.17 x 1.03 | 12000 | box | `w`, `d`, `h` |
| `chest` | loot, open-lid treasure chest | 0.81 x 0.61 x 0.80 | 10000 | chest | `open` (degrees, 0 = closed), `coins`, `w`, `d`, `h` |
| `workbench` | crafting table | 2.02 x 0.92 x 2.26 | 18000 | table, drawer cabinet, back panel | `w`, `d`, `top` |
| `mascot_marker` | marker floating above an interaction point | 1.00 x 0.64 x 0.91 | 5000 | none | `radius` |
| `airdrop` | Airdrop crate with animation | 1.87 x 1.87 x 1.51 | 15000 | cage + base | `body_role`, `accent_role`, `core_role`, `w`, `h`, `use_logo` (5 bones: `root`, `core`, `gyro`, `crown`, `orbit` 181f = 6.0s) |
| `powerbox` | Blackout power/control cabinet with breaker switches and spinning sirens | 1.71 x 1.57 x 1.82 | 15000 | base + cabinet | `body_role`, `accent_role`, `voltage`, `w`, `d`, `h`, `text_resolution`, `use_logo` (7 bones: `root`, `switch_a`, `switch_b`, `siren_l`, `siren_r`, `crown`, `orbit` 121f = 4.0s) |
| `redbox` | red car-boot cabinet / rolling tool chest (replaces `imp_prop_tool_draw_01e` at 1:1 scale) | 1.14 x 0.60 x 1.32 | 13000 | cabinet | `body_role`, `drawer_role`, `accent_role`, `mascot_role`, `w`, `d`, `h`, `use_logo` (4 bones: `root`, `top_drawer` slides ajar to show items, `crown` mascot on tray, `orbit` spinning star 151f = 5.0s) |
| `waterpipe` | pipe for the plumbing repair activity (replaces `1nfx_waterpipe`) | 1.07 x 1.12 x 1.45 | 13000 | base + pipes | `body_role`, `pipe_role`, `base_role`, `use_logo` (4 bones: `root`, `valve` gold valve wheel spinning 360°, `crown`, `orbit` 151f = 5.0s) |
| `gachapon` | egg-turning gachapon activity cabinet (`1nfx_gachapon` / Lucky Event) | 1.22 x 1.22 x 2.00 | 14000 | base + cabinet + egg jar | `body_role`, `accent_role`, `w`, `d`, `use_logo` (4 bones: `root`, `crank` gold star crank spinning 360°, `crown`, `orbit` 151f = 5.0s) |
| `washmoney` | money-laundering activity washing machine (`washmoney` dropoff) | 1.27 x 0.98 x 1.64 | 14000 | base + machine | `body_role`, `accent_role`, `w`, `d`, `h`, `use_logo` (4 bones: `root`, `drum` drum spinning cash bundles and soap bubbles 360°, `crown`, `orbit` 121f = 4.0s) |

Every prop accepts `seed` (changes slime drip and scallop shapes), `palette` (per-piece color override; that piece gets its own texture), `style` (`"vinyl_toy"` for V5-V9 street vinyl slime + black ink edges, or **`"kawaii_billie"`** for V10 cream-caramel-cocoa kawaii: slime drips become seamless fluffy clouds, crown becomes gold star + bear ears on a cloud, kawaii smiling screen and Cycles Baker soft cocoa shadows `#3B281E`), `low_poly` (`true` at set or piece level to cut polygons ~50% for smooth FiveM servers while keeping all smooth-shaded gloss), `budget`, `lod_dist`, `collision: false`, `decals`, `text_resolution` (lettering resolution, default 2; use `1` to save tris on two-sided signs), `mascot_style` (`"slime"`, `"spray_can"`, or **`"billie_bear"`** brown-hooded orange-topped bear mascot head + cream face with pink cheeks on a cloud), `glossy` (`true` to use `default_spec.sps` glossy vinyl), `logo`, `logo_aspect` (logo's true width/height ratio), `use_logo` (`true` to place the brand logo automatically at the standard position and enable AAA-level detail), `detail_tier` (`"aaa"`), `icon` (`"house"` on `sign_post`, `"cart"` on `kiosk_sign`), `float_coins` (`true` on `chest`), `dark_border` (`true` on `sign_post`)

## Spec schema

```json
{
    "set": "1nfx_ext",
    "brand": { "name": "EXTREME COMMUNITY", "short": "EXTREME" },
    "font": "TitanOne-Regular.ttf",
    "style": "vinyl_toy",
    "mascot_style": "spray_can",
    "glossy": true,
    "animate": true,
    "logo": "art/extreme_logo_glow.png",
    "logo_aspect": 1.5277,
    "logo_bg": "art/extreme_logo_bg.png",
    "logo_bg_aspect": 1.5277,
    "palette": { "primary": "#660B16", "accent": "#FF1926", "light": "#F7F9FC", "dark": "#140B0F", "gold": "#FFD024", "trim": "#C81022" },
    "props": [
        { "id": "1nfx_ext_garage", "archetype": "sign_post", "label": "GARAGE", "icon": "house", "dark_border": true },
        { "id": "1nfx_ext_shop", "archetype": "kiosk_sign", "label": "SHOP", "icon": "cart", "use_logo": true },
        { "id": "1nfx_ext_atm", "archetype": "atm", "use_logo": true }
    ]
}
```

- `set`: set name, used as the shared palette texture name (`<set>_palette`) and material name before finish
- `brand.name` is used for the large wordmark, `brand.short` for narrow spots (Shop sign, ATM side)
- `font`: file name in `assets/fonts/` or full path
- usable color roles: `primary`, `accent`, `light`, `dark`, `gold`, `trim`, `metal`, `screen`, `glow`, `glowtrim`, `wood` (`screen`, `glow`, `glowtrim` go into the emissive material)
- `decals[].side`: `front`, `back`, `left`, `right`, `top`; `center` is [horizontal of that face, z height] in meters; `width`; `height` (omitted = per image ratio); `offset` float distance from surface (default 4 mm), flat faces only

## Adding a new archetype

Write function `build_<name>(b, p)` in `forge_prop.py` then add it to `ARCHETYPES` and `TRIS_BUDGET`; build every part with `PropBuilder` (`b`) methods:

| Method | Use |
| --- | --- |
| `b.box(size, loc, role, bevel, rot, M, matrix, collide)` | bevel box (bevel capped at 40% of the shortest side) |
| `b.cyl(radius, depth, loc, role, axis, segments, radius2, bevel)` | cylinder/cone, axis `X` `Y` `Z` |
| `b.sphere(radius, loc, role, scale, u, v)` | sphere, squash with `scale` |
| `b.torus(major, minor, loc, role, axis)` | ring (safe door rim, contactless symbol) |
| `b.shape(pts, y0, y1, role, bevel, loc, M, collide)` | 2D shape in the X-Z plane extruded along Y, used with `rounded_rect`, `blob_outline`, `arrow_outline`, `star_outline` |
| `b.text(body, height, loc, role, depth, max_w, outline_role, rot_z, M)` | mesh text facing -Y with dark outline behind (`rot_z=math.pi` for the back side) |
| `b.skirt(w, d, z_top, role, max_drop, drops_per_side, sides)` | slime dripping around a box top edge (thin) |
| `b.fat_drip(...)`, `b.fat_curtain(...)`, `b.fat_skirt(...)` | chubby capsule-shaped 3D paint/slime drips with floating droplets (AAA standard) |
| `b.blob_tube_frame(w, h, y_center, tube_r, role, lobes, lobe_amp)` | chubby curved 3D tube frame around Shop sign / ATM cabinet / table header sign |
| `b.chamfered_base(w, d, h, role, pad_role, glow_role)` | two-step sloped base with front and side light slots |
| `b.ribbed_handle(loc, role, side_sign, scale)` | industrial handle with 4 corner bolts, dark groove and corrugated grip |
| `b.bolt_cap(loc, radius, role, x_role)` | round stud/bolt head with X cross on table legs and beams |
| `b.cash_gold_treasure(w, d, z_base, coins, float_coins)` | stacked gold bars + cash bundles + coin pile and floating coins |
| `b.crown(loc, radius, height, tilt)` | 5-point crown with rolled edges and diamond gems |
| `b.mascot(...)`, `b.spray_can(...)` | X-eyed mascot head or chubby curved 3D vinyl spray can with angry brows, star eyes, spray smoke and tilted crown |
| `b.shopping_cart(...)`, `b.angry_screen_face(...)` | 3D shopping cart icon and glowing angry face on the sign-post screen |
| `b.decal(...)`, `b.logo_decal(...)` | place logo sticker sheets by group coordinates (shares material automatically, supports `decal.sps` and `emissive_alpha.sps`) |
| `b.x_mark(center, direction, size, role)`, `b.star(loc, size, role, direction, crossed)` | X eyes, sparkle stars (`crossed=True` makes a two-axis crossed 3D star, pretty from all 360° with no dark ridge) |
| `b.lightning_bolt(loc, size, role, direction)` | cartoon dark-outlined 3D lightning bolt for power cabinets / energy effects |
| `b.curved_pillar(sections, role, corner, segs)` | S-sweep curved or pinched-waist lofted rounded-rect post/body (fixes stiff 90° boxes) |
| `b.round_column(profile, role, segs)` | 360° lathe round column with pinched curved waist for signs/interaction points usable from every direction |
| `b.slime_collar_mb(radius, z_top, role, drips, drip_angles)` | metaball slime color collar flowing around a 360° circle seamlessly (`drip_angles` sets drip angles so they land in gaps without covering the logo plate) |
| `b.mini_toy_car(loc, scale, body_role, stripe_role)` | tiny 3D vinyl sports car spinning 360° as Garage sign topper |
| `b.tow_hook_assembly(loc, scale, role)` | impound tow hook + chain and 3D pulley swinging as a pendulum for the Pound sign |

- `M` is the group matrix (e.g. `Matrix.Translation((x, 0, z))` of a sign board); every part in the group moves together
- `collide=True` adds a collision box from that part's bounds; set only on big parts players walk into, 1-4 boxes per prop
- Build upward from floor z = 0, facing -Y; the script centers X/Y and puts the lowest point at z = 0 at the end
- Run with `--only <id> --no-render`, check tris in `report.json` first, then render. Lettering eats the most tris; if over budget lower `text_resolution`, drop back-side lettering or shrink `max_w`

## Modeling Kawaii V15 Anti-Playdough Crisp Low-Poly collections with `KawaiiBuilder` (`scripts/blender/kawaii_studio.py`)

For bespoke Pop-Mart / Billie School work in a unified warm brown tone needing `1024px` sharpness, a Satin-Matte Designer Vinyl look (no clay look) and light polygons for FiveM (`2,300-4,800` tris/piece, zero auto-decimation), import `kawaii_studio as ks` (run with Blender `--factory-startup`, no add-on or PIL needed):

| Method (`KawaiiBuilder`, `low_poly=True` default) | Use |
| --- | --- |
| `plush_box(size, loc, role, r_bevel, bevel_segs, puff, collide, stripe_freq)` | rounded cabinet/box (`subsurf=0, bevel_segs=2` ~124 tris; `stripe_*` patterns continuous `(x+y+z)`, no zigzag!) |
| `edge_piped_box(size, loc, body_role, trim_role, accent_role, ...)` | refined-edge storage cabinet: 45° bottom-top mouldings + 4 vertical corner bumper rails + 8 gold corner studs (~404 tris) |
| `smooth_bezel_ring(r_outer, r_inner, depth, ..., segs=24)` | 24-sided ultra-smooth two-layer curved bezel ring (outer espresso + inner stepped gold) |
| `plush_pill(size, loc, role, segs, collide)` | capsule/button/handle/leg/rounded beam (`segs=8` ~48 tris) |
| `plush_cyl(r, h, loc, role, bevel, segs, r_top, axis, collide, stripe_freq)` | round base, wheel, coin, washer drum, post (supports `segs >= 5` when stated, hero default `20-seg`; `stripe_*` patterns spiral 360° seamlessly) |
| `plush_sphere(r, loc, role, scale, u, v)` | glass jar, gachapon egg, soap bubble, bead (`u=14, v=9`) |
| `lathe(profile=[(r,z),...], loc, role, segs, smooth_profile)` | 360° turntable, curved dome, bottle, bell, pinched-waist post (hero default `20-seg`) |
| `plush_torus(major_r, minor_r, loc, role, axis, arc_deg)` | porthole ring, 90°/180° pipe elbow, tow hook, curved rail |
| `plush_tube(points, radius, role, segs, closed, smooth_steps)` | 3D curved tube, ribbon, cable, basket handle (`segs=8`) |
| `plush_extrude(pts_2d, depth, loc, role, bevel)` / `plush_frame(...)` | rounded sign, `.bbu-frame` edge armor |
| `plush_cloud(pts_r)` / `plush_cloud_pillow(w, d, h)` / `plush_cloud_ring(r, z)` | fluffy cloud pillow (`6` puffs `u=10,v=6`), 360° cloud ring (`8` puffs `u=8,v=6`) |
| `plush_star(loc, size)` / `plush_heart(loc, size)` / `plush_lightning(loc, size)` | 5-point star (~60 tris), heart (~56 tris), cartoon lightning |
| `cafe_awning(w, d, h, loc, stripe_role, alt_role, trim_role, bead_role, scallops)` | smooth curved café awning with espresso edge + gold beads at scallop tips |
| `billie_bear_plush(loc, radius, school, face_mode, with_body, with_cloud, with_orange, detail)` | **V15 Re-Sculpted 3D Billie Bear** (`low`: `966t` head / `1,502t` full body; `high`: `1,146t` head / `1,782t` full body; 3D bangs hugging the espresso edge + twin star clips, face dome `7x6` `billie_face_crisp_v5.png`, concave bear ears, forehead `• T •`, 6-segment orange + pointed leaf, pleated bow, waving arm with pink paw, flat-soled bear slippers `z=-1.96*r`) |
| `v4_art_panel(key, w, h, ...)` / `v4_art_medallion(key, r, ...)` / `decal_disc(...)` / `decal_region(...)` / `billie_logo_badge(...)` | place art from the central `1024px` sheets (`ART_UV_V4` 4 sheets `billie_v4_art_{a,b,c,d}.png` + `billie_art_logo`, `billie_atm_screen`, `billie_gauge_dial`) in two-layer Espresso+Gold frames (`segs_corner=6`) or a 24-seg round frame (`<= 4` materials always!) |
| `decal_card(img_path, w, h, ...)` / `text_sign(text, w, h, ...)` | place warm-brown `1024x512` signs mixing pop-art halftone, TitanOne font, sticker edge |
| `plush_car`, `plush_coin`, `plush_banknote`, `plush_basket` | **V15 `plush_car()` (`944t`)** tiny sports car with recessed glass + A/B/C pillars + 3-bar gold grille + wheel arches + 18-seg wheels + gold bumpers + side mirrors, gold coin, cash bundle, basket |
| `bolt_cap_x`, `craft_toolbox`, `craft_tape_dispenser`, `craft_hammer`, `craft_screwdriver` | **V15 Sharpened Workshop Helpers:** X bolt studs, sloped-lid toolbox + corner guards (`184t`), tape dispenser with grip cheeks + cutter (`180t`), claw hammer with grooved handle (`180t`), 6-flute-handle screwdriver (`148t`) |
| `define_bone` / `use_bone` / `set_anim` / `collider_from` / `finalize_and_save` | rest-exact bone rig (`u=0`), collision boxes, Master Palette UVs + `crease_deg=32.0` + Satin-Matte Vinyl (`Roughness=0.46`) + BVHTree Crisp Vertex AO (`Color 1` `[192..255]`), save `.blend` + studio preview |

> **Standard Low-Poly budgets for set V15 (Zero-Decimation Rule):** Marker `<= 2,600 (0 col)`, Shop `<= 3,400 (2 col, ultra-slim <=0.38m)`, Loot `<= 3,600 (1 col)`, ATM/Redbox/Powerbox `<= 3,800`, Waterpipe/Washmoney `<= 3,900`, Pound `<= 4,000 (0 col)`, Parking `<= 4,200 (0 col)`, Airdrop `<= 4,400 (2 col)`, Garage `<= 4,500 (0 col)`, Gachapon `<= 4,600 (3 col)`, Crafting Workbench `<= 4,800 (3 col, wide ~2.0m)`. Keep `auto_decimate=False` and export with `--format native --max-res 1024 --shared-ytd <name>_tex`!
