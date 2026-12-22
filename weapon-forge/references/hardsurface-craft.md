# Hard-Surface Craft (top-level weapon modeling in Blender for every style)

For guns, baseball bats, bottles, cues, knives, swords and handheld props; follows `universal-sculpt-craft.md` (SDK, slot specs) and `clean-studio-craft.md` (color, light, bake rules). Smooth puffy work goes to `sculpt-forge`; recipe sources are in `credits.md`; live Blender connection is in `live-blender-mcp.md`

## 1. Work order (every style)

1. Blockout: real-scale mass inside the slot bounds (`weapon-anatomy.md`), no bevel yet. Passes when `qa_weapon.py --slot <slot>` has no `dims` error and `review_shots.py --mode silhouette --tile 160` identifies the weapon type at once
2. Primary: silhouette and big masses, about 60% of mass; use mirror on blades and guns; the shape must read from 6 angles
3. Secondary: panel grooves, slots, guard, with boolean depth 0.8–1.4 mm, then the stack (section 2). Passes when QA has no `zfight`, `floating`, `degenerate`
4. Tertiary: details under 4 mm (knurl, screws, lettering) live in the texture, not modeled as mesh
5. Materials and bake per section 5, then the Gate (section 7), `validate_model.py`, export

## 2. Modifier stack (`hardsurface_stack.py`)

Order Mirror, Boolean Union, Boolean Difference, Bevel, Weighted Normal, Triangulate (export copy only); runs on applied scale, names `HS_*`, rerunning replaces the old

| Variable | Value |
| --- | --- |
| Mirror | Y axis for blades and guns; `use_clip` + merge 0.1 mm; the modeled half must be open at the mirror plane (delete faces on the plane), otherwise doubled faces and non-manifold; not used for bats and cues |
| Boolean | cutters in collection `Cutters` (WIRE, render off), adders in `Adders`; solver `EXACT` (4.2 has `EXACT`/`FAST`, 5.x adds `FLOAT`/`MANIFOLD`); cutters watertight, overshoot the surface by 0.5 mm or more, never coplanar |
| Bevel | `ANGLE` 30° (or `weight` when selecting edges yourself), clamp overlap, `harden_normals`, miter arc, profile 0.55 |
| Weighted Normal | `FACE_AREA`, weight 50, keep sharp; needs smooth shading; never with custom-normal meshes from `sculpt-forge` |

| preset | radius x segments | Use for |
| --- | --- | --- |
| `cnc` | 1.8 mm x 3 | armor, injection molding, CNC, mecha, guns, wrapped grips |
| `blade` | 1.0 mm x 2 | knife blades, sword edges, crystals |
| `toy` | 4.0 mm x 4 | vinyl toys |
| `brick` | 0.55 mm x 1 | building-brick blocks, V-chamfer 45° |

```powershell
& $blender -b -t 10 --factory-startup --python-exit-code 1 -P hardsurface_stack.py -- --blend m.blend --objects Body --preset cnc --mirror Y --cutters Cut_A Cut_B --apply --triangulate --save m_final.blend
```

`--apply` cleans the mesh (merge 0.02 mm, dissolve degenerate, delete loose) before Weighted Normal and Triangulate so custom normals are the final step; then run `qa_weapon.py` at once

## 3. On-screen size and segment budget

Third-person camera at 3.5 m on 1080p ≈ 330 px per meter: 1 mm ≈ 0.33 px, 4 mm ≈ 1.3 px, hence the rule "under 4 mm goes in the texture" (a 0.3 m knife ≈ 100 px, a bat ≈ 260 px)

| Part | Ø | segments |
| --- | --- | --- |
| screws, studs | under 8 mm | 6–8 or flat as decal |
| grips, rings | 25–32 mm | 12–16 |
| cue shaft, barrel, bat shaft | 20–40 mm | 24 |
| bat head, bottle, hero cylinder | 50–70 mm | 32 |

Use multiples of 4 or 8; a capped cylinder of n segments ≈ 4n−4 tris; 3-segment bevel makes blocks 2.5–3 times heavier; put density at silhouette and edges; total budget 4,500–22,000 tris (`qa_weapon.py` compares per slot)

## 4. Silhouette and topology

- Silhouette readable at 5% of screen; large masses 60%, medium 30%, small 10%; thickness and negative space no less than 4 mm; one focal point outside the grip zone (±38 mm); readable from side and top; 3 color values per `clean-studio-craft.md` §4; the bans on lotus, giant guard and stuck-on spikes are in §8 of the same file
- n-gons allowed on flat faces, never on curved surfaces; poles on flat areas; no long thin triangles on curved surfaces
- Edges over 60° are UV seams, hidden at the back or under parts; corners from 5 mm up must be beveled (no rounded edge = no rim light)
- Separate shells must interpenetrate by 2 mm or more, or be unioned; no coplanar, no face against face, no floating pieces; delete zero-area (causes NaN normals)
- UV: pack margin 4–8 px at 1024, texel density spread no more than 3x, no overlap

## 5. Wear, grime, decals baked into the `emissive` look

Baked color is the in-game look, so wear is painted color in the image, not reflections

| Layer | Mask (Cycles at bake) | Value |
| --- | --- | --- |
| Base | flat matte color | matte black grip roughness ~0.4, metallic no more than 0.25, coat no more than 0.12 |
| edge wear | Bevel node (normal differs from Geometry Normal = convex edge) times chip-grain noise | `_studio_rig(g)` in `lib_weapon_craft.py` returns `edge`, `pbr_clean_anodized(edge_hex=...)` already uses it; amount 0.2–0.3 clean work, 0.3–0.45 military or street, no more than 0.5; reveal an undercoat slightly brighter than base, not metallic 1.0 |
| cavity grime | AO at 15 mm and 3.8 mm distance (`occl`) | darken 25–35% only in grooves; do not multiply over glow lines |
| roughness | noise ±0.1–0.2 on metal baked `pbr=True` | breaks up highlights |
| decal | `render_vector_decal` 2048 px or `DecalCanvas` + `aspect_v`; main lines 4 mm wide or more | in one atlas, no extra draw call |
| real raised plates | mesh 1.2 mm thick or more, same material as body | never offset 0 (z-fight) |

Before baking: `world_strength` about 0.55, `exposure` about −0.45 (lesson from GLACIA v5)

## 6. Styles (blockout, detail, material)

Usable on every slot, adjust proportions per slot; never copy others' names, logos, mascots

| Style | Blockout | Detail | Material |
| --- | --- | --- | --- |
| Mecha | 3 layered armor plates, big 45° cuts on the silhouette; bats as segmented clubs | `cnc` 1.8; panel grooves 0.8–1.2 mm; light slots recessed 1–2 mm; screw decals | white, black, accent 40/35/15; glow lines 2.8–3.8 mm recessed; wear 0.2–0.3 |
| Sci-fi | continuous surfaces, long single-radius curves, light slots as recessed lines | `cnc` 1.4; long slots | matte black anodized, accent strip 2.8 mm; glow no more than 10% |
| Katana or blade | blade tapering in 3 stages (mid, kissaki), handle about 1/4 length, small guard | `blade` 1.0; hollow grind 0.25–0.42; shallow blood groove | damascus or matte steel; hamon as a gradient in texture; matte black handle |
| Tactical | compact angular; guns with slide, grip, trigger guard; tanto or drop-point knife with 3 finger-groove handle | `cnc` 1.4–1.8; 2–3 rail pieces; knurl and Torx as decals | carbon or matte black + brushed metal, single accent; wear 0.3–0.45 |
| Fantasy | one focal piece (head, crystal) no more than 25% of length, outside the grip zone, not splaying sideways | shallow engraving as decal; gems 1.2 mm thick | brushed gold or chrome + padded leather; wear 0.3 |
| Organic | `sculpt-forge` SDF with fillet on every joint, 3–12k tris | radius 3–6 mm; no Weighted Normal | smooth matte color, 2–3 large color blocks; custom normals as final step |
| Toy or cute | puffy shapes, no sharp corners, one charm | `toy` 4 mm or SDF | shadows in saturated cool color (purple or blue), not grey; pastel or pearl; wear 0 |
| Retro | rounded-end cylinders, thick chrome bands | `cnc` 2.4; double lines and lettering as decals | cream or mint + brushed chrome; edge wear 0.3–0.5 |

## 7. Gate before export

```powershell
& $blender -b -t 10 --factory-startup --python-exit-code 1 -P qa_weapon.py -- --blend m.blend --slot knife --final --json qa.json
& $blender -b -t 10 --factory-startup --python-exit-code 1 -P review_shots.py -- --blend m.blend --out review.png
```

`qa_weapon.py` prints one line `@@QA_WEAPON {json}`, exit 1 on errors (`--strict` counts warnings). Fix every warning or write the reason for accepting it. Image passes use `solid`, `wire`, `silhouette`, and real images must be viewed
