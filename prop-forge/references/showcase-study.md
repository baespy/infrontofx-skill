# Showcase Study: studio-grade brand-theme prop sets

Extracted from 8 in-game showcase clips the owner sent (2026-11-22, ~200 s total, 8 theme sets). Records only techniques and proportions; no images, brand names, logos or characters from the clips are in the skill, and they must never be reused. The clips belong to other studios and servers; some pieces are copyrighted toy characters

## What every set does the same

1. **One set = one brand, one mascot, 3-4 colors.** Every piece carries the same logo and the same mascot shows at least once; from a distance it reads instantly as one set
2. **Standard list of 8-12 pieces:** Garage arrow-post sign, Pound sign, floor-standing Shop/Economy sign, ATM, safe, Stash box, open-lid Loot chest, 1-3 crafting tables (general, car parts, food), floating mascot Marker, 2-3 theme items (claw machine, bus stop sign, snack cart, warp gate)
3. **Silhouette before detail:** every piece has a top "crown" breaking out of the box outline (3D logo, cloud, ears, crown, hat ball), 20-30% of the piece's height; no piece is a bare box with a sticker
4. **15-25% larger than real life:** ATM about 2.0-2.2 m tall, craft table 2.4-3.0 m wide and 2.4-2.8 m tall including sign, stash box 1.0-1.2 m, marker floating 1.6-2.0 m above the piece it points at
5. **Smooth vivid surfaces, no noise, no rust.** Depth comes from thick bevels, soft baked AO and dark outlines, not detailed textures
6. **Few, large letters:** one word per sign (ATM, SAFE, GARAGE, CRAFT), bold with a double outline, readable from 15 m
7. **Recolor sets from one model:** one bus stop set comes in 4 colors (pink, green, blue, orange) by changing only palette cells and seat color, at almost zero extra cost

## The 5 shape languages seen

| Style | Traits | Model with |
| --- | --- | --- |
| Vinyl slime (purple-lime) | rounded boxes, slime drooping from the top edge, round-headed X-eyed mascot, gold crown | `forge_prop.py` `vinyl_toy` (already exists) |
| Pastel kawaii (cream-pink-lilac) | candy-shop cabinets with striped awnings, clouds, bows, full-body bunny/bear mascot, four-lobe corner studs | `kawaii_studio.py` + mascot from image-to-3D |
| Weather/neon night theme (blue-lightning yellow) | vertical screen cabinets, frowning clouds, thick flat lightning bolts, strongly glowing screens and lights | `forge_prop.py` + emissive + screen decals |
| Voxel/8-bit arcade | everything blocky, warp gate with layered dotted light tunnel, ATM with spring head | `forge_prop.py` (bevel 0, emissive tile) |
| Diorama figures (penguin on snow base, character in a stump) | organic statues on round bases, snow/moss covering the edges, small props around the base | pure image-to-3D (`image-to-3d.md`) |

Box/cabinet/sign pieces in every style are still hard-surface work that primitives model crisper than AI. What makes a set look "expensive" is the full-body mascot and 3D logo, which are organic work. Mix both paths: bodies from builders, mascots and crowns from image-to-3D, then join into one mesh

## Per-piece composition recipes

**Craft table (the set's hero piece)**
- Three tiers: lower cabinet with 2 drawer sides + mascot coin centered on the front / table top overhanging 5-8 cm with 5-8 items on it / rear pegboard panel with hanging tools
- 3D logo sign on top, 60-80% of table width
- Specialized variants: car parts (model car on turntable, paint bottle shelf, wheels), food (cart with cloud roof, skewered food), industrial (smelter with funnel, three lights, metal ingot tray)

**ATM**
- Cabinet leans back 4-6 degrees, glowing screen is a decal, keypad is coarse geometry with 12 buttons, cash slot is a real groove
- Head is an ATM word sign on an awning or curved panel, mascot clinging to the side or peeking over the top
- Animated variant: screen changes image, 3-5 banknotes shoot from the slot and fall, mascot sways (3-4 s loop)

**Loot / Stash chest**
- Box with thick corner bumpers, two side handles, front latch, large logo on the main face
- Open variant: lid open 70-100 degrees, inside a raised coin pile + floating sparkles
- Floating spinning mascot marker above the box, with small drips or sparkles splashing around

**Post signs (Garage / Pound)**
- Single thick post 25-35 cm with a two-step flared base, arrow- or house-shaped head extending to one side, mascot or crown perched on top, vertical light strip on the post, total height 2.6-3.2 m

**Theme items**
- Bus stop: white round-tube frame, curved roof in set color, 3-seat cushion, 3-poster panel (decal), round sign on a separate post, mailbox beside
- Claw machine: animal-shaped body, clear glass on 4 sides (the only alpha piece in the set), dolls inside as low-poly blobs
- Warp gate: door frame 3.5-4 m tall, players walk through (collision only on the two posts), layered emissive inside faking depth
- Planters/trophy cups/floor dolls of 0.4-0.8 m fill gaps between large pieces

## Animations actually used

| Type | Example | How in prop-forge |
| --- | --- | --- |
| float + spin | mascot marker, cloud above machine, crown | single bone, one-sided upward hover wave (`crown_hover`, `marker_spin`) |
| open-close | chest lid, safe door | `chest_lid` coordinated with `chest_coins` |
| pop-hide | character pops out of a stump/box and ducks back | bone slides on Z 0.25-0.4 m, holds up 1.5 s, down 1 s; the container mouth needs a rim hiding the seam |
| spraying objects | banknotes from ATM, coins, slime drips | 3-6 small pieces, one bone each, parabolic arc then scale to 0 at the end |
| swaying | mascot clinging to cabinet | rotate around the attach point ±6 degrees, 2 s period |

All play by themselves with `.ycd` + `flag20` (Auto Start), no Lua threads; bone budget no more than 12 per piece

## Night must look as good as day

Half the clips were shot at night. Good-looking pieces have three things: screens/logos/light strips truly emissive (set `prop_forge_emissive_mult` 1.6-2.4), bodies light enough to catch street lamps, and no piece relies on Lua lights. A piece with no emissive vanishes in the dark; every set needs at least one emissive spot per large piece

## Showcase layout and in-game QA

- Line up the whole set on open ground, 3-4 m apart, and walk around every piece 360 degrees at both 12:00 and 23:00
- Walk into every piece, stand against cabinet fronts, check no clipping and the camera does not dive into models
- Step back to 30 m and 80 m; check lettering is still readable and textures are not blurry
- Record a short clip of the set into `work/<set>/qa/` to compare against the concept sheet

## "Studio grade" checklist before shipping

- [ ] All 8 standard pieces + at least 2 theme items
- [ ] Every piece has a silhouette crown and carries the set's mascot or logo
- [ ] At least 3 animated pieces (marker, chest, ATM or safe)
- [ ] Emissive on every large piece; looks good day and night
- [ ] At least 1 recolor set from the same palette
- [ ] `validate_prop.py` `fail=0 warn=0` on every file and shared `.ytd` no more than 12 MB
- [ ] No names, logos or characters of other servers/brands
