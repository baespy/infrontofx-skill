# Studio Benchmarks & Map Archetypes

The numbers and architectural guidance below are lessons from engineering analysis of 12 production FiveM maps covering 6 main job types. Use them to set budget ceilings and the visual standard before every modeling job.

## 1. Standard budgets by map type (Target Budgets)

| Map type | Custom `.ydr` | Hero Shell Tris | Total Custom Tris | Shared `.ytd` VRAM | Total disk | Total entities (Custom : Vanilla) | Collision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **1. Sky AFK / Floating Plaza** | 1–12 pieces | 2,000–18,000 | <= 35,000 | **1.0–5.0 MB** (max 8 MB) | 1.5–6.0 MB | 80–400 (5–15% : 85–95%) | Dual (Embedded + Static World `.ybn`) |
| **2. Spawn / Select Lobby** | 1–4 pieces | 1,800–12,000 | <= 20,000 | **0.6–2.5 MB** | 1.0–3.0 MB | 50–700 (2–15% : 85–98%) | Dual (Embedded + Static World `.ybn`) |
| **3. Airdrop / Warzone PvP Arena** | 1–3 pieces | 2,000–10,000 | <= 15,000 | **0.8–4.0 MB** | 1.0–3.0 MB | 40–260 (2–10% : 90–98%) | Static `.ybn` per zone (one `.ydr` can be shared by several `.ymap`) |
| **4. City Garage / Town Hub** | 4–16 pieces | 7,000–15,000 | <= 45,000 | **0.8–4.0 MB** | 4.0–8.0 MB | 500–2,500 (2–5% : 95–98%) | Static `.ybn` split `hi@`/`ma@` + Embedded |
| **5. Rebel / Industrial Outpost** | 2–5 pieces | 4,000–15,000 | <= 25,000 | **0.7–2.0 MB** | 1.0–5.0 MB | 300–2,200 (1–5% : 95–99%) | Static `.ybn` + Embedded |
| **6. City Building / Hospital / MLO** | 5–15 pieces | 10,000–30,000 | <= 90,000 | **2.0–8.0 MB** | 6.0–15.0 MB | 400–2,500 + MLO Rooms/Portals | MLO Collision + Exterior `hi@` `.ybn` |
| **7. City Parcel / Campus Block** (replaces a real city block, measured on real work 2026-11) | ~12 pieces (HIGH/MED/LOW) | 1,000–6,700 per piece | <= 40,000 (actually passed 17,000–35,400) | **2.7–4.0 MB** | 8.5–12 MB (incl. modified vanilla ground `.ydr`) | 167–225 (`flags = 32`) | Static `.ybn` + AVB against cars + vanilla `.ybn`/`.ymap` override (`references/city-parcel.md`) |

> [!WARNING]
> **Anti-Patterns to avoid absolutely (found in failing sample work and real lessons):**
> - **Raw CAD/SketchUp dump over hundreds of thousands of tris:** e.g. a single shell of 165,000–640,000 tris using 30+ MB of disk, causing stutter as soon as players gather. Never exceed 40,000 tris in a single shell
> - **DXT5 for all opaque images + 1024px on every slot:** VRAM exceeds 14 MB with only 12 images. Converting opaque surfaces to PCA DXT1 and shrinking flat colors to `4x4`–`32x32` cuts VRAM 60–85% with sharper images
> - **Modeling your own trees/shrubs with primitives or metaballs:** looks like plastic cartoon, wastes tris and lacks GTA V wind/leaf shadows
> - **"AI-made / cartoon house" look:** never make a flat round flying-saucer island + box houses with flat yellow stuck-on windows + wavy `sin()` wood grain + mud-brown planters. Use a real contemporary architectural language (rectangular/stepped plaza `110–140m × 50–65m`, deep Curtain Wall glass showing real 3D rooms inside, straight anisotropic wood slats, Terrazzo/architectural concrete with thin 2px joints, real green lawn and reflecting pools)

## 2. File architecture arrangements (3 Patterns)

### Pattern A: Single Hero Shell + Heavy Vanilla Dressing (fastest, smoothest)
- **Fits:** Sky AFK Plaza, Spawn Lobby, Warzone Arena, Rebel Hangar
- **Structure:** 1–2 main `.ydr` (plaza + curbs + planters + pavilion/roof frame merged for the fewest draw calls, ~10–15 materials) + 1 shared `.ytd` + 1 static `.ybn` + 1 `.ymap` placing 50–380 GTA V props
- **Pros:** very low draw calls (smooth 180–200 FPS even with 100 people), continuous UVs with seamless floor

### Pattern B: Modular Architectural Kit + Shared PBR YTD (easiest to rearrange)
- **Fits:** Sky Campus / Theme Park / Modular Courtyard that needs to move pavilions, gates, bridges, fountains and reuse pieces (instancing)
- **Structure:** 6–12 modular `.ydr` (e.g. main plaza, bridge, pavilion, gate, fountain, rest shelter, brand lamp posts) sharing one `.ytd` + 1 static world `.ybn` holding all collision + 1 `.ymap` mixing custom instances with vanilla GTA V props
- **Pros:** change the layout or make a new branch by editing `map-spec.json` without remodeling the whole plaza, and instancing saves memory

### Pattern C: City Replacement / Multi-YMAP Split + MLO
- **Fits:** hospitals, city garages, council/gang bases with interiors
- **Structure:** split `.ymap` by load distance (`_base`, `_outside`, `_inside`, `_light`, `_strm_0`, `_long_0`, `_critical_0`), split `.ybn` into `hi@` (detailed, near) / `ma@` (coarse, far), and declare rooms/doors in `.ytyp` as `ArchetypeDefinitionMlo` (`rooms`, `portals`, `entities`)

### Pattern D: Enclosed 4-Faction Sky-Stadium PvP / Airdrop Arena (lessons from `sadddsa/ubbu_airdrop` & `ubbu_warzone_freeforall`)
- **Fits:** 60–128 player Airdrop Battle Royale, Team PvP Arena, School War Event with several zones (`GANG` / `FAMILY` / `CITIZEN`) and a shrinking circle `startRadius = 100–120m`
- **Production structure (200 FPS even with 128 players clashing):**
  - **1 Hero Stadium Shell (`.ydr`, 12,000–32,000 tris) + 1 Shared `.ytd` (1.5–3.5 MB VRAM)** reused across all 3 zones via per-zone `.ymap` + `.ybn` (`flags = 32`, `<= 35` entities per zone!)
  - **Open circular combat floor (`R = 95–122m` matching `startRadius`):** flush turf with alternating stadium stripes over `90%+` of the area (never put obstacles in the middle `R = 0..14m`, because the script warps players at `offset 3..5m` and places the airdrop box at `(0, 0, Z_config + z_offset)`!)
  - **4-quadrant stadium walls per house/faction (N/E/S/W, 90° each):** `12–16m` tall with large house banners + invisible `24m` collision wall so nobody can jump out, 100%
  - **Outer decoration above the wall (`R > R_wall + 10m`):** 8 stadium light masts + floating hot-air balloons out of collision range + 4 corner arches hugging the wall: grandeur without costing FPS or blocking PvP running lanes
  - **Animated Prop Clip (`.ycd`):** for airdrop boxes or floating spinning logos, studios bind `clipDictionary` in `.ytyp` paired with a `.ycd` file (3–55 KB) so the logo/box moves without Lua scripts
- **City Replacement Reference (`sadddsa/ubbu_mainschool`):** split `.ybn` into `dt1_13_0.ybn`, `hi@dt1_13_0.ybn` (detailed), `ma@dt1_13_0.ybn` (far) and place `vw_lodlights` / `vw_distlodlights` separately from the main `.ymap`

### Pattern E: Organic Sky/Sea Plaza Island + Themed Prop Dressing (from the owner's showcase clip 2026-11-22)
- **Fits:** central plaza/Spawn Hub floating in sky or at sea, used to place brand prop sets (ATM, craft table, marker) and as a promo backdrop
- **Layout:** rounded-corner rectangular island about `120–160m`, all edges flowing curves, no right angles; central circular plaza `R = 25–35m` with 80%+ clear smooth tiles and dark curved inlaid walkways forming concentric patterns (done with decals/mesh strips, not one large texture)
- **3 Hero pieces that make it look expensive:** (1) one big tree at the back of the plaza on a 3–4 step circular stair plinth with an inlaid floor logo (2) a glowing openwork crescent/ring frame `15–20m` tall embracing the tree (3) long curved leaf/wave roofs on both sides as repeating wood ribs (one piece instanced along the curve) topped with turquoise-green sheets
- **Island edge:** undulating wood wall stepping `2–8m` serving as backdrop and fall guard, with 2–4 entrance arches carrying entrance name signs, low curved planters placed rhythmically along the plaza edge
- **Night lighting:** warm emissive strips hidden under stair nosing and planter edges (never stick thin `emissivenight` strips on bright floors, they turn into black dotted lines by day, see `shaders-lighting-vcol.md`), tall twin vertical lamp posts `2–3m` every `12–18m`, crescent frame as `emissivenight.sps`; keep the plaza floor `G = 0` truly dark so emissive props stand out
- **Prop zones:** keep a flat radius `>= 2.5m` clear around every brand prop spot, place groups of 3–5 along the plaza edge facing inward, `3–4m` apart; leave the center empty for gatherings
- **Budget:** Hero shell `18,000–40,000` tris split into 4–6 `.ydr` (floor, edge+wall, instanced leaf roof, crescent frame, tree plinth), Shared `.ytd` `2–5 MB`, use genuine GTA V props for shrubs/trees per `gta-prop-catalog.md`; sea maps need full island floor `.ybn` and an invisible wall around the edge
- **Curved surfaces:** all curved pieces use World-Scale Tiled UV along curve length (unwrap follow-active-quads), not smart UV, so wood/tile patterns follow the curve

### Pattern F: City Parcel Replacement (school/campus plaza on a city block)
- **Fits:** replacing a parking lot/low buildings downtown with a brand plaza players can walk into from the street 360°
- **Structure:** full-parcel floor from several convex polygons + separate hero buildings `.ydr` (main building, left-right wings, curved stairs, car arch, warp pavilion, stage) + 12-tri light emitter + override of the block's vanilla files (sink props, cut original ground, remove SLOD) + AVB keeping cars out around the pedestrian plaza
- **Full details** (parcel survey, vanilla clearing, script coordinate sync, multi-stage QA): `references/city-parcel.md`

## 3. Texture Tiering (keep VRAM 0.6–4 MB yet sharp)

Checking `.ytd` of leading studios shows 4 tiers of texture size allocation:

| Tier | Size (px) | Format | Used for |
| --- | --- | --- | --- |
| **Micro-Swatch** | `4x4` – `32x32` | DXT1 | flat color of steel posts, aluminum edges, trim, plain glass, dark surfaces (VRAM almost 0 KB!) |
| **Secondary Tiled** | `256x256` | DXT1 | planter soil, smooth plaster, roof, road edges, extra Normal/Spec |
| **Primary Architectural Tiled** | `512x512` | DXT1 | paving stone (Terrazzo/Travertine/Paver), wood slats (Cedar), architectural concrete, marble, real grass |
| **Hero Surface / Brand Decal** | `1024x1024` | DXT1 (opaque) / DXT5 (transparent) | server logo, welcome sign, central floor map/graphic (no more than 1–3 per map!) |

**Texel Density rules:**
- Walkways/plazas: set tile scale so one `512x512` sheet covers **1.5–2.5 m** (= 200–340 px/m)
- Walls/posts/slats: one `512x512` sheet covers **1.5–3.0 m**
- **Never** stretch a single `512x512` image over a whole 60 m plaza

## 4. Architecture design for an "expensive and realistic" look (Visual Craft Checklist)

From production work seen in person (Sky Lobby, Garage Terrace, Steel Truss Hangar, Hospital Exterior):
1. **Stepped Elevation & Curbs:** do not make one flat rectangle; split into at least 2–3 levels, e.g. central plaza raised +0.18m with a beveled curb, 2–3 steps with a tubular handrail, raised planters or curved planting wells (organic kidney/oval planter cutouts)
2. **Structural Framing:** pavilions/awnings/roofs need footings (plinth/pedestal), beams, rafters or steel trusses (trusses + X-bracing), fascia/eaves overhang; open steel trusses use only ~3,000–12,000 tris yet look AAA real
3. **Circulation First:** keep main paths at least **4–6 m** wide and gathering/parking areas clean (no props blocking paths or warp points) so 50–100 players can run/AFK comfortably
4. **Material Contrast:** expensive-looking architectural palette in GTA V is **warm light stone/plaster + real wood + dark steel/brass + dark green planting/contrasting flowers**; avoid splashing neon across whole buildings, use brand color as accent (signs, edge strips, lights, central logo)
5. **Sky Island Skirt:** sky maps must finish the sides and underside (architectural edge band, supports under the plaza or clean substructure); never show razor-thin polygons or backfaces from low angles
6. **Control albedo brightness (measured from real in-game images):** cream stone/plaster at sRGB `0.88–0.99` is blinding white under GTA sun; calibrate down to about `0.74–0.81` (travertine `0.75`, cream plaster `0.81`); use darker outer edge/plaza `~0.45` against the inner plaza to show architectural lines, and reduce specular on matte surfaces per `shaders-lighting-vcol.md`
7. **Roofs must match:** a flat white roof on a pavilion looks unfinished; use gable/dome roofs in the same material as the main building (e.g. terracotta tile + stone gable) across the whole map
