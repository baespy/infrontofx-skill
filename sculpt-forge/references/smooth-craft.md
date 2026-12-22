# Smooth Craft: shape rules and numbers

Numbers in this file come from three sources: 8 prop showcase clips by other creators (extracted only as shape language and numbers), binary measurement of 10 studio-level prop and map files with PyMateria, and real experiments in Blender 4.2.3. Never copy names, logos, characters, mascots, layouts or textures from those sources. Units in `SculptBuilder` are always meters.

## 1. Where smoothness comes from

| Source | Measured result |
| --- | --- |
| real curved geometry on every edge | the smoothest hero prop measured (cabinet 3.5 × 2.6 × 4.2 m, 39,370 tris) has no unrounded 90° corner; clay and flat images differ only by studs, rings and figures |
| smooth normals everywhere | only 1.7% of edges split normals; area-weighted averaged normals on a quad cage |
| flat color from swatches | a 4 × 4 swatch per material + one 1024 atlas for the character face; no normal map, no baked light in texture; 0.67 MB total |

- Other props that look soft get it from `emissive.sps`, pastel colors that hide shading, or a density of 7,520 tris/m², which is too expensive and not to be copied
- Order of thought: make the silhouette round with geometry first, then smooth normals. Do not expect smooth shading to hide 90° corners
- In `SculptBuilder`, edge radius is the primitive's `radius`/`edge` and the joint fillet, not segment count

## 2. Edge radius by object type

| Type | Radius | Measured or used examples |
| --- | --- | --- |
| cabinet body, box, chest | 7-10% of the shortest side | safe 5-7 cm on a 0.8 m body, ATM 4-5 cm on 0.75 × 0.5 m, stash box and chest ~7% |
| hero toy block | 15-20% | mailbox cabinet ~14% of width |
| puffy body in `round_box` / `pillow_box` | 7-14% | example kiosk `radius` 0.085 on 0.74 m depth = 11.5% |
| slab edge (tabletop, sign plate) | 35-50% of thickness | bench top 3.5-4 cm on 9-10 cm thick, example sign `edge` 0.045 on 0.12 m thick |
| fully rounded front edge | 50% of thickness | tabletop 6-8 cm thick |
| puck base, round dais | 50% of height (fully curved) or 25-35% (flatter top) | `round_cyl(edge=0.5 * height)` gives a fully curved puck |
| map slab (roof, stair step, bench, planter rim) | bullnose 25-35% of thickness | demo plaza 0.30 m edge reduced to 0.04 m at the stairs |
| stair nosing | 2-3 cm (realistic), 5-8 cm (toy) | demo 4 cm |
| minimum for a visible edge | ≥ 4-6% of the short side and ≥ 12 mm | |
| micro-chamfer (pixel/voxel theme only) | 1.5-2 cm (6-8% of a 20-30 cm part), 1 segment + Weighted Normal | |

Polygon parts (`bevel_box`, `poly_part`) use segments per 90° by radius: 3 when r ≤ 6 cm, 4 at 6-12 cm, 5-6 over 12 cm. Cost of a box beveled on every edge: 1 seg 44, 2 seg 108, 3 seg 188, 4 seg 300, 5 seg 428, 6 seg 588 tris. Studio cabinets bevel by part size: 0.15-0.4 m uses 2 seg × 1-8 mm, 0.4-1 m uses 3 seg × 10-20 mm, panels 1-3 m use 6 seg × 90-170 mm (median 1.9% of the part diagonal). Gloss on a large body needs ≥ 6 seg per 90°

## 3. Puff (puff, pillow)

| Part | Puff | Detail |
| --- | --- | --- |
| padded box | face bulge 5-7% of edge length | edges roll like a pillow, seam groove ~1.7 cm at 20-25% from the edge |
| sign plate, drawer, front panel | 3-4% of the short side: 1.2 cm on 0.30 × 0.20 m, 3 cm on 0.62 × 0.86 m | rim 3 cm (drawer) to 7 cm (sign), thickness 4.5-15 cm |
| awning strip | puff 1-1.5 cm | 7-9 strips per 0.8-0.9 m, 18-25 cm long, 4-5 cm thick, overlapping 3-4 mm so seam shadows show |
| cushion roof | top face only puffed | overhanging edge rounded about 30-40% of roof thickness |

In `SculptBuilder`:

- `pillow_box(size, radius, puff)`: `puff` is meters per axis (x, y, z). Each face pair bulges at the face center and falls to 0 at the edges with profile (1 - t²)². Example kiosk: `puff` (0.02, 0.012, 0.0) on a 1.22 × 0.74 × 0.96 m body, roof lid `puff` z 0.025
- `extrude2d(puff, puff_width)` domes a plate face; example sign uses 0.012 wide 0.12, cup uses 0.004-0.012. `back_puff=False` bulges the front only
- Positive `iso` (e.g. 0.002) inflates the whole piece evenly

## 4. Tubes, rails, beads

| Part | Radius | Note |
| --- | --- | --- |
| piping on 1-2.5 m signs | 2.5-3.5 cm (~1.5-3% of sign width) | example `tube(radius=0.032, fillet=0.016)` |
| thin gold piping | 0.5-0.8 cm (Ø 1-1.5 cm) | |
| color rim around sign head | 2-3.5 cm | |
| slime band over an edge | 8-12 cm wide × 4-5 cm thick | oval section about 2.5 : 1 |
| rope | 1.5-2 cm | |
| post | Ø 8-10 cm | example kiosk post `round_cyl(radius=0.045)` |
| handrail, armrest | Ø 4-5 cm | |
| map rail | r ≥ 3.5 cm | |
| pearl beads | Ø 3-4 cm on 1-2 m cabinets | base-row balls Ø 8-10 cm |

- Sink tubes into the parent surface by 30-50% of r (center ~0.35r below the surface), then fillet about 0.5r
- Tube bend radius ≥ 3r; tube ends finish with a 1.3r ball (`tube(ends=1.3)`) or a 1.25-turn curl
- No more than 1-2 piping lines per prop; make lines follow the panel outline with `Shapes` such as `{"shape": "rounded_rect", ...}`, not joined straight lines
- `tube` accepts variable radius (list or function of t), for tapered bars or cup handles

## 5. Puffy letters and signs

- Use 3D letters only for one main word per prop (e.g. ATM, SAFE, SHOP, CRAFT); secondary labels are textures on raised modules
- Stack three layers: plaque → outline plate protruding 1-2 cm → letters protruding another 2-3 cm from the outline
- Outline border 5-8% of letter height, or sticker border 1.5-2 cm
- Letter stroke ~8-10 cm on 0.3 m tall letters; letter rounding 35-45% of stroke width
- Emboss style: raised 0.6-1 cm from a panel in the same but darker color
- Reference cost: puffy letters 0.35-0.4 m 764-1,452 tris each (studio cabinet), 20 cm single-face letters 335-430 tris each

In `SculptBuilder` use `text()` in two layers: an outline layer (bigger `puff`, thinner `depth`, behind) and a letter layer 1-3 cm in front. Set `max_width` so letters do not hit the edge; fillet 0.004-0.008 so letters do not melt; `detail=True` (text default) protects density during reduction. The example sign uses `height` 0.30, `max_width` 0.98, outline `depth` 0.02 `puff` 0.02 with letter `depth` 0.05 `puff` 0.010, giving layers plaque → outline 1.3 cm → letters 2.7 cm. Guidance: letter strokes should be ≥ 6-8 voxel wide; below ~0.15 m letter height at voxel 5 mm, edges and color lines get coarse (a sign with 0.12 m letters at 3,000 tris crumples into lumps; 0.22 m letters at 6,000 tris are smooth). Enlarge letters, add budget, or lower `voxel` to 0.003-0.004. OFL fonts are in `prop-forge/assets/fonts/` (TitanOne, RussoOne)

Sign shape: squircle or rounded rect with the top bulging into 3-5 scallops (amplitude 4-6% of size, 3-6 cm at 1 m), e.g. `{"shape": "squircle", "w": 1.0, "h": 0.8, "exponent": 6, "top_lobes": 3, "amp": 0.05}` or `scalloped_rect` (example 8 scallops per meter amp 0.03). Art plates are die-cut 1-2 cm thick with a 1.5-2.5 cm white border (3-5% of width), protruding 0.5-1 cm. Never stick an image on a flat board in a rectangular frame

## 6. Cream scallops, drips, slime caps, icicles

| Part | Numbers |
| --- | --- |
| cream scallops | scallop 10-15 cm wide, hanging 6-10 cm, 2-3 cm thick, ~8 scallops per meter |
| cloud feet | scallop 8-12 cm |
| cloud wheels | Ø 35-40 cm, 10-12 cm thick, rounded 4-5 cm |
| slime drips | 5-8 cm wide (top r 2.5-4 cm), 10-30 cm long, 3-5 drips per 0.7-0.8 m edge, uneven gaps 6-25 cm, 1 in 3 has a detached drop r 1-1.5 cm 1-2 cm away |
| slime/snow cap on top | 4-6 cm thick, 2-4 cm past the edge, 2-4 cm scallops |
| icicles | r 1.2-2 cm, 4-12 cm long, a slot every ~10 cm, 55-60% filled |

In `SculptBuilder`:

- `scallops(path, drop, thickness, per_m)`: half-ellipsoid scallops hanging -Z. Use a counterclockwise horizontal path (`Shapes` dict in plane `XY` is already counterclockwise). Example kiosk `per_m` 8, `drop` 0.08, `thickness` 0.044
- `drips(path, count, length, radius)`: round-cone drips tapering from r to 0.62r and ending in a 0.95r ball. Example kiosk 14 drips `length` (0.06, 0.15) `radius` (0.022, 0.03) on a 1.49 × 0.99 m edge
- Fillet at drip and scallop joints must be ≥ 1.2-1.6 × drip r. Measured on the kiosk: `fillet` 0.015/0.02 gave 39 folds (FAIL), changing to 0.035 gave 0 folds and `SCULPT_QA fail=0` with almost no visible difference

## 7. Relief, grooves and modules

| Part | Numbers |
| --- | --- |
| relief icon (shield, star, leaf) | 1-2 cm high on a 0.5-1 m panel (1.5-3% of panel), sunk 20-30%, rounded 40% of height, 150-600 tris per icon |
| laurel leaf | 3-4 cm |
| small four-point star | 0.5-1 cm |
| panel groove (drawer, mail slot) | 1-2.5 cm deep, 4-6 cm border, inner fillet 0.8-1.2 cm |
| ink line at groove edge | 3-5 mm at 25-35% of the base color value (only groove edges and sticker art) |
| raised module (button, card slot, cash slot) | protrudes 2-4 cm, rounded 1-1.5 cm |
| value difference between panel and module | 15-25% |

Separate panels by depth and value within one hue, not dark line frames around every panel. In `SculptBuilder` a groove is `round_box(..., op="subtract", fillet=0.02)` and a relief is `extrude2d` sunk into the surface then filleted 0.006-0.012. Relief on a curved surface tilts with it (example cup rotates the star `rot` x 11.3°)

## 8. Joints and fillets

- Never leave a hard cut line where two parts poke into each other on a visible face; close it with a fillet or a collar (snow, slime, rope, piping, torus ring)
- Collar thickness 7-10% of part height (snow 10-18 cm on a 1.5-1.8 m figure), torus ring minor r 1.5-3 cm, overlapping both parts by at least 1.5 × the collar radius
- Sink parts into each other 20-50% instead of touching. Bases use a round pad 2.5-3 × post Ø, 2 cm thick, or a rounded base, not a sharp box
- `fillet` is the k of a polynomial smooth-min; at a 90° concave corner it behaves like a fillet of radius ≈ 0.85k (material fills k/4 deep along the bisector), so set k ≈ 1.2 × the radius you want to see

| Joint | k actually used |
| --- | --- |
| body group, roof | 0.03 |
| post r 0.045 into top | 0.03 |
| cup handle r 0.024 into cup body | 0.022 |
| piping r 0.032 | 0.016 |
| cream scallops | 0.02 (with drips should rise to 0.035) |
| drips r 0.022-0.03 | 0.035 |
| relief star | 0.012 |
| letters | 0.004-0.008 |

Guidance: organic parts fusing use k ≈ 0.5-1.0 × radius of the thinner part; narrow deep joints (drip neck, scallop groove) use k ≥ r of the small part; inlays that must stay crisp (letters, relief) use 0.004-0.012. Use `group` when each joint needs a different k

## 9. Sagitta and side counts

sagitta s = R(1 - cos(π/N)) is the distance the facet deviates from the circle. Hero prop target s ≤ 2-3 mm

| R | N giving s ≈ 2 mm |
| --- | --- |
| 2.5 cm | 8 |
| 5 cm | 12 |
| 10 cm | 16 |
| 25 cm | 24-28 |
| 50 cm | 36 |
| 1 m | 48 |
| 1.1-1.5 m | 64 |

- Visible round things on hero props need at least 12 sides; 8-10 sides only for studs or background posts. Use multiples of 4 so quarter arcs match bevel corners
- 1 px at 1080p FOV 50° ≈ 0.86 mm per 1 m of distance, so s 2 mm is under 1 px beyond ~2.3 m
- Architecture tolerates s 13-32 mm (48 sides at R 6-15 m), chord ≤ 0.25 m when R ≤ 10 m and ≤ 0.5 m when R ≤ 30 m. Plaza edges players stand on use ~64 sides per circle seen from distance ≥ R, ~96 from 0.5R, ~128 from 0.3R. A 28-sided ring at radius 70-200 m (s 0.46-1.3 m) is visibly faceted: never do that
- Polygon lathe parts (≤ 1.5 px at 1080p): r 4 cm 9 sides @2 m, 8 cm 13 @2 m / 8 @5 m, 12 cm 16 @2 m (22 @1 m), 20 cm 20 @2 m, 30 cm 24 @2 m / 16 @5 m, 50 cm 31 @2 m / 20 @5 m
- The SDF path has no direct side count; sagitta depends on `voxel` and budget. `validate_sculpt.py` measures per edge; the example set got p99 0.71-1.29 mm. Outlines in `Shapes` use `segments_for_radius(r, sagitta=0.002)` (multiples of 4)

## 10. Tris budgets

| Level | Numbers |
| --- | --- |
| hero density 2-4 m | 200-320 tris/m² (studio cabinet 224, airdrop box 318) |
| small SDF pieces | denser because of small surface: kiosk 933, sign 2,618, trophy 3,317, CAFE sign 3,959 tris/m² |
| forbidden brute force | ~7,500 tris/m² (a 1.2 m emblem using 57,820 tris) |
| `size_class` | hero 12,000 (`lod_dist` 150 m), medium 6,000 (120 m), small 3,000 (80 m); `budget` overrides |
| reference by part size | < 0.6 m 1,500-3,000; 0.6-1.4 m 3,000-6,000; 1.4-2.4 m 6,000-9,000; > 2.4 m 9,000-14,000 |
| figures and heads | figure 1-1.6 m 8,000-15,000, floating head 0.5 m 3,000-6,000, main silhouette ≥ 48 sides |
| map shell | ≤ 40,000 tris per shell (`begin_shell` cuts to the ceiling); budget by map type in `map-forge/references/studio-benchmarks.md` |

Per-part cost of studio cabinets: 10-17 cm stud 168 tris, 10 cm button 188, 0.5 m handle 236, 0.3-0.6 m hub 188-572, 0.35-0.4 m puffy letters 764-1,452 each, 1-2.4 m rounded panel 332, Ø 2.2-2.7 m ring 764-1,536, main 3.1 × 1.7 × 3.1 m shell 3,596, ~1 m mascot ~5,000. Budget split: rings 31%, letters 15%, mascot 14%, panels 10%, shell 9%, studs 5.5%. Spend budget on curves and silhouette, not flat panels. Props have a single LOD (`lod_dist` in meta)

## 11. Normals

- 100% smooth toy prop: split normals ≤ 2% of edges, only architectural corners of 60-90° and up, never on curves or bevels
- SDF path: transfer custom normals from high-poly (`DATA_TRANSFER`, `CUSTOM_NORMAL`, `POLYINTERP_NEAREST`) as the last step. Measured at 6,000 tris: plain normals mean 1.13° max 37.7°, transferred 0.76° / 9.3°
- Polygon parts (`bevel_box`, `poly_part`): Weighted Normal FACE_AREA weight 50 keep_sharp on a quad cage, then triangulate with keep_custom_normals; flat panels keep 0.68° tilt (plain smooth 10.43°)
- Never run Weighted Normal after triangulate on curved parts (causes 1.2-1.4° ripple)
- Large flat panels whose normals come from transfer tilt at the corners (kiosk mean 6.7° p95 13.1°), comparable to the pillow shading of studio cabinets (median 8.9°), but panels left with a few large triangles show diagonal cross marks. Handling is in `references/qa.md`
- Sollumz (default FACE_CORNER domain) writes corner normals into `.ydr` exactly; round trip error no more than 0.035°

What destroys custom normals (measured): mark sharp > 32° like `_clean_mesh_bmesh` 79.5°, Sollumz triangulating quads 20.5°, Decimate 0.8 17.9°, SMOOTH × 2 103°, SUBSURF 159°, Weighted Normal on top 25°, non-uniform scale 10.4°. Safe (< 0.05°): translate, rotate, uniform scale, bmesh round trip, `remove_doubles`, join, adding UV/color/material, `smart_project`, save and reopen, KawaiiBuilder's `sculpt_mesh` card (0.033°)

## 12. Color and texture

| Mode | How it works | Use when |
| --- | --- | --- |
| palette (default, `atlas=0`) | role → color cell in `<set>_pal.png` (grid 2^k cells × `cell_px` 32 px); each role's UV sits at cell center ±10% (`uv_spread` 0.2); the whole set shares one PNG (64 px for ≤ 4 roles, 128 px for ≤ 16 roles) | ordinary prop sets; VRAM near zero |
| atlas (`atlas=512` or `1024`) | smart UV + Cycles bake of role color × AO (0.6 + 0.4·AO) + flood-fill edge padding; `Color 1` keeps only the top light gradient | need AO or gradient in the texture |

- One material per finish, not per role (1-4)

| finish | shader | spec int / falloff / fresnel | roughness preview |
| --- | --- | --- | --- |
| matte | `default_spec.sps` | 0.06 / 18 / 0.22 | 0.72 |
| satin | `default_spec.sps` | 0.18 / 40 / 0.30 | 0.50 |
| gloss | `default_spec.sps` | 0.52 / 96 / 0.70 | 0.26 |
| emissive | `emissive.sps` | `prop_forge_emissive_mult` 1.5 | 0.50 |

- No normal maps for smoothness (prop export does not bind normal maps); model real bevels
- Default AO is SDF vertex AO into `Color 1`, grey R ≈ G ≈ B 192-255 (R minimum 194) from `ao_distance` 0.18 m. The studio advises AO distance 0.20-0.30 × the shortest side
- Textures: hero no more than 1-2 sheets of 1024 + swatches (≤ 1.5 MB), DXT1 for opaque, full mips, never DXT5 on opaque; export with `--max-res 512` and `--shared-ytd <set>_tex`
- Material families: matte pastel roughness 0.75-0.9 (spec 0.05-0.10 falloff 10-20), satin vinyl 0.45-0.55 (0.20-0.30, 30-50), satin gold 0.35-0.45 (0.5-0.7, 40-80), gloss only on small parts 0.12-0.25. Never one value for every role
- Keep contrast low (saturation 20-50%) so AO and shape do the work. Make two-tone edges with separate roles (rim, band, base) instead of drawn outlines. Another color set of the same shape is made by rebuilding with a new palette (same roles, new colors)

House palette (demo default):

| Suggested role | Color |
| --- | --- |
| cream | `#FFFBF4` |
| caramel | `#C48E62` |
| ink (dark brown) | `#3B281E` |
| outline (brown edge) | `#4A3327` |
| honey | `#E8B04B` |
| gold | `#D9A441` |
| pink (pastel) | `#F2B8C6` |
| mint (pastel) | `#A8D8C8` |
| sky (pastel) | `#A9CBEA` |

The demo starts from cream/caramel/ink accented honey/gold; the pastel set uses pink/mint/sky on a cream base. Never name roles or files after someone else's brand

## 13. Emissive

- Glowing area 5-15% of the surface; screen recessed behind a 1-2 cm rounded bezel, light strips 1.5-3 cm (prop), map stair nosing 5-6 cm, under-cap strips 3-5 cm
- `prop_forge_emissive_mult`: screen 1.6-2.4, strips 1.0-1.6 (the engine's emissive finish sets 1.5)
- Warm `#F2B860` or `#FFF3DC` for architecture; vivid neon (pink, blue) only for sci-fi/arcade themes
- Never make the whole body glow (flat by day, glaring at night). Floor marker ring: torus R 0.6-0.8 m minor 4-5 cm + gradient disc

## 14. Reading at night

- Light bodies (value 0.75-0.85) catch street light by themselves; a warm brown palette must raise the body value, or add one glow point per main part
- Wide spec with low falloff looks good under street lights; gloss on a large body exposes every facet
- `Color 1` of engine props is grey R ≈ G ≈ B by kawaii semantics; in RAGE channel G is artificial night light, so the prop is about as bright at night as by day. Always test in game at 23:00 next to a vanilla street lamp. Map pieces use G = 0 outdoors and G 0.25-0.45 only within lamp radius (`references/map-pieces.md`)
- The red outline on interact is a runtime script; never bake it into the mesh
- Maps: hide light strips under stair nosings, wall caps and planter rims + warm `Drawable.lights` 2700-3000 K range 3-4 m every 4-6 m of planter, light posts every 12-15 m, floors stay dark

## 15. Don'ts

| Symptom | Cause | Do instead |
| --- | --- | --- |
| flat box with stuck decals, sign in a square frame | hard box shape, lettering is a printed image | layered puffy letters, die-cut plates, relief |
| bevel 1 segment, or 2 segments + crease 32° | edges are flat bands, light breaks into steps | real radius 7-14% in SDF, or ≥ 3-4 seg + Weighted Normal |
| crease-angle split on bevels (`set_sharp_from_angle`, `_clean_mesh_bmesh`) | every bevel step becomes a hard line and destroys custom normals (79.5°) | smooth everything, split only architectural corners ≥ 60-90° |
| shells poking into each other (the old boxy set had 56-234 shells per piece) | hard cut line at every joint | fillet in SDF or a collar over the joint |
| voxel remesh lumps without normal transfer | lumpy surface, dihedral p90 46-50° p99 ~105° | SDF + transfer, or corrective smooth then transfer |
| triangle soup / flat shading | 2.94 vertex per tri, split ratio ~3, faceted surface | welded mesh then smooth |
| brute-force density | 7,500 tris/m² wastes CPU and VRAM | real bevels + segments per the sagitta table |
| low-segment round things | UV sphere 14 × 9, 8-sided tube, hexagon wheels | ≥ 12 sides per the table, UV sphere 24 × 12 (528 tris) or more |
| normal maps to dress edges | prop export does not bind normal maps, and fake bevels show at the silhouette | model real edges |
| DXT5 texture on opaque, or no mips | wastes VRAM, image flickers | DXT1 + full mips |
| mesher adaptivity > 0, octree remesh, Laplacian smooth, Decimate `use_symmetry` | folds 180°, non-manifold, ~1000× slower, folds on asymmetric shapes | adaptivity 0 then collapse to budget |
| floating parts or parts touching without being sunk | looks stuck on, no contact shadow | sink 20-50% + fillet or collar |
| dark line frames around every panel | looks like line drawing, emphasizes boxiness | separate panels by depth and value |
| whole body glows | flat by day, glaring at night | emissive 5-15% as strips or screens |
| smooth, decimate, mark sharp or Weighted Normal after transferring normals | custom normals broken | finish geometry before transferring |
