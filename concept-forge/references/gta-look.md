# GTA V look + buildability, for image-prompt writers (22 Dec 2026)

Numbers [n] = sources at the end. "inference" = judgement, not sourced. "measured" = read from the base game files or counted in our own builds.
Target: GTA V Legacy engine as run by FiveM (game build 3095). The newer "Enhanced" edition was not studied.

## A. The GTA V look in prompt words

Base line (put in every prompt):
- "in-game screenshot of a modern Los Santos map, GTA V engine, filmic tonemapping, moderate bloom, 16:9" [1][4]
- "solid hand-modelled low-to-mid poly geometry, tiled textures, crisp hard edges, small grime decals" (measured)

Day
- "bright California sunshine, hard sun shadows, warm light with a little smog haze" [20][21]
- "blue sky, simple soft clouds, hazy bank of cloud on the horizon" (sky = noise-textured dome + horizon cloud ring) [1]; haze wording inference
- "volumetric sun shafts only faint, soft ambient occlusion in corners" [1]
- "real, handcrafted California city, not glossy CGI" [20]; "not glossy CGI" is inference

Golden hour
- "low orange sun, long shadows, warm facades, blue-violet shade, soft lens flare" (flare and streaks are sun sprites) [3]; the colour words are inference. No official palette source found.

Night
- "dark blue-black sky, small pools of light from lamps, lit windows as flat glowing panels, distant city as tiny light dots" [2][11][14]
- "bloom only on very bright sources, short blue anamorphic streaks on headlights" [3]
- "eye adapts to exposure: bright things bloom, dark corners stay readable" [1][14]
- "every walkable spot lit, nothing blown out"; white surfaces need less light (measured)

Asphalt
- "dark matte grey asphalt, visible tile grain, faded road paint, tyre marks, patches and stains as decals" (measured)
- "wet night road: headlight and lamp reflections" (only if rain is wanted) [2]

Plaster / concrete / paving
- "off-white plaster or stone cladding with joint grid, plinth at the foot, coping on every edge, streaks under copings" (measured)
- "mid-grey sidewalk paving, never paper white" (game sidewalk median reflectance 0.18; paving at 0.77 read as broken) (measured)
- "patterned ground: two-tone bands, kerb line at every material change" (measured)

Vegetation
- "palms, clipped hedges, massed shrubs in built-in planters, flat leaf cards with cut-out edges" [1] (measured); plants are 19-29 % of triangles on studied base-game sites (measured)

## B. Shows well / shows badly / cannot do

### Shows well
| Picture feature | Why | Note |
|---|---|---|
| Strong silhouette, one hero shape seen from far | distant areas are separate low-poly LOD models [2] (measured) | keep the form readable with few triangles |
| Tiled materials + decals (grime, paint, stains) | decal shaders are 2-5 % of base-game triangles (measured) | 10-19 materials a building (measured) |
| Emissive strips, signs, windows | emissive shaders, multiplier up to 16, median 8 (measured) | bloom gives the glow [1] |
| Rows of small warm lamps washing a wall | placed point/spot/capsule lights [10] (measured) | night-only via light hours / emissivenight (measured) |
| Flat lit night skyline | LOD lights + distant lights [2][11] | |
| Water pool or sea with reflection and refraction | dedicated water pass [1] | needs water quads via water.xml; fiddly in FiveM [17] |

### Shows badly (avoid in the concept, or accept a weaker version)
| Betraying feature | Reason | Buildable substitute |
|---|---|---|
| Mirror-glossy floor reflecting people and cars | environment cubemap is 128x128 and leaves out cars and peds; mirrors cost an extra scene pass and turn black when far [1][2] | satin floor with painted inlay; one real mirror only if essential (inference) |
| Sharp full-scene reflections on a glass tower | same 128x128 scenery cubemap [1] | dark tinted glass + frame grid + lit floors behind |
| Large bright-blue glass walls | sun shadows show jagged on it (measured) | dark neutral glass, 15-25 % strength (measured) |
| Many overlapping glass layers | transparency sorting trouble (general engine behaviour, not confirmed for GTA V) [33] | one pane deep, welded frame |
| Thin single-sheet walls, fins, canopies | GTA culls back faces (measured) | give everything thickness, or model both sides |
| Lacy lattices, thin cables, hair-fine filigree | dithered LOD fades, alpha edges, shimmer [1]; inference | bars 5 cm or thicker, or a cut-out texture |
| Hundreds of overlapping real lights | far and simultaneous light counts are capped; a single-player patch reports 512 per frame [18]; 691 shadowless lights washed out interiors (measured) | few real lights (model budget street 4 / sign 14 / interior 8 (measured)) + emissive surfaces |
| Dense hanging foliage everywhere | foliage is cards, distance-culled [1][13] | massed shrubs at edges, a few hero plants |
| Huge smooth white plaza with nothing on it | blows out and reads bare (measured) | patterned paving, planters, one focal object |
| Empty rows of rooms and terraces | reads as unfinished | every area has a use |

### Cannot do (in a FiveM map/prop as we build it)
| Betraying feature | Reason | Substitute |
|---|---|---|
| Thick refractive / caustic glass, crystal prisms | glass is a simple transparent pass; refraction is described only for water [1] (inference) | tinted glass_env + bright edge strip |
| Ray-traced or bounced coloured light (a coloured lamp tinting a whole room softly) | pipeline is deferred + SSAO + cubemap, no GI described [1] (inference) | bake the tint into textures / vertex colours, add a few coloured lights [12] |
| Soft area light from huge ceiling panels | light types are point, spot, capsule (measured) | emissive panel + several small spots |
| Volumetric god-rays from placed lamps, fog cubes | not placeable as a material (inference; sun shafts are engine-made [1]) | emissive cone mesh sparingly (inference) |
| Holograms, animated liquid, morphing shapes | no such static shader assumed (inference; UV animation and screens exist [15]) | UV-scrolling emissive or a DUI screen |
| Cel outlines, painterly post-process | the game's shading and post stack applies to everything [1] | paint gradients and edge highlights into the diffuse texture |
| 4K unique textures on every surface | FiveM warns above 16 MiB physical memory per asset, escalating at 32/48/64 [22][23] | tiled 512-1024, 2048 for hero only; DXT1/DXT5 with mips, power-of-two [24] (measured) |

Asset facts: textures are DDS, power of two [24]; game normal maps are DirectX, DXT1 (measured); vertex colour channels carry night AO, artificial light and moonlight [12]; LOD chain HD -> LOD -> SLOD1.., game medians HD 179 m, LOD 400 m, SLOD1 1000 m (measured); collision is a separate asset [10].

Conflict: one guide calls 16 MiB a warning that still streams, another says FiveM refuses such a dictionary [22]. Official page stating it was not found.

## C. Size table (metres)

M = measured from base-game archetype boxes with `map_catalog.py` of the map-pipeline skill (w x d x h).

| Thing | Size | Basis |
|---|---|---|
| Ped | 1.82 tall; eye line 1.7 | [25]; (measured) |
| Door opening | 2.0-2.2 (tutorial) / 2.3 (tool table) | [26][25] conflict |
| Game door model | 1.0 x 0.2 x 2.5 (box, incl. frame parts) | M v_ilev_csr_door_l |
| Sliding door leaf | 1.754 wide | measured |
| Room / storey | 3.0-3.5 floor to floor; showroom ceiling 4.2 | inference; (measured) |
| Stair rise / counter | 0.17 / 0.9 (bar 1.07) | [26][25] |
| Seat height / desk | 0.455 / 0.8 | [25] |
| Traffic lane | 3.0-3.35 (min 2.7) | real LA standard [27], not measured in game |
| Parking bay | 2.6-2.7 x 5.5-5.8 | real US city codes [28][29] |
| Kerb | about 0.15 | inference |
| Car length | about 4.2-5.2 | inference; wreck prop box is 2.0 x 5.1 (measured) |
| Street lamp | 9.0-9.4 | M prop_streetlight_01/03 |
| Traffic light arm | 5.5 x 1.0 x 9.5 | M prop_traffic_01a |
| Vending machine | 1.0 x 0.9 x 1.9 (snack 1.1 x 1.0 x 1.8) | M |
| ATM freestanding / wall unit | 0.5 x 0.6 x 1.6 / 1.3 x 0.3 x 1.9 | M prop_atm_01 / prop_fleeca_atm |
| Bench | 2.4 x 0.7 x 1.0 | M prop_bench_01a |
| Chair | 0.7 x 0.8 x 0.9 | M prop_chair_01a |
| Bin / bollard / hydrant | 1.0 / 1.1 / 1.0 tall | M |
| Phone box / bus stop | 1.6 tall / 3.9 x 1.7 x 2.4 | M |
| Work barrier / cone | 2.0 x 0.9 x 1.1 / 0.6 tall | M |
| Fence panel | 3.0 wide x 3.4 tall | M prop_fnclink_03a |
| Fuel pump / parking hut | 2.5 tall / 3.8 x 2.7 x 3.2 | M |

Prompt trick (inference): name one known-size object in the picture ("a person, 1.8 m, beside it").

## D. How makers show maps and props (camera set)

Observed in community release posts [30][31][32] and showcase sheets. Lens and camera height are never published there; the values below are inference.

- Exterior hero: high three-quarter drone, clear day, the whole block and the streets around it [30].
- Street shot: near eye level from across the road, dusk or night, signs and light strips doing the work.
- Interior: wide from a corner or balcony, all lamps on, hero objects few and spaced.
- Interaction props: in place, third person with a player for scale, day and night pair [31][32].
- Weapon skin art is usually marketing art on a themed backdrop, not in-game: do not use it to judge buildability.
- cfx.re release rules prefer video and ask for polygon counts, texture sizes and LOD [34].

What makes the good ones read (inference): one landmark, two or three materials plus one accent, light coming from the architecture, clutter only where a person would leave it, open floors.

Camera set to ask the image model for (inference):
1. Drone 3/4, about 35-60 m up, 28-35 mm, late morning.
2. Eye level 1.7 m from the approach road, 24-28 mm, with one person and one car.
3. Same as 2 at night.
4. Interior from a corner at 2.5 m, 20-24 mm.
5. Prop: chest height, 50 mm, in its real spot with a person; one night version.

## E. Composing a stylised fantasy plaza so it can be built

1. One tall main form, flanks about half as high, still readable as an outline in haze.
2. One hero shape per plaza (a disc on one leg, a giant tree, a sky ring), seen from every entry, floor under it empty. A landmark must stand apart and still fit the street [37].
3. Calm walkable floor: a slab or hex base of about 1 m and one warm path about 3 m wide leading to the goal; kerbs curve.
4. Height and detail at the rim only; repeat arches and columns evenly with gaps that show sky.
5. Edge in two steps: a carved band, then a low kerb; hanging plants outside it.
6. A floating or raised form: the underside is its own design, 3 to 5 inverted stepped tiers, depth 0.3 to 0.6 of the width. Back faces must exist.
7. Repeat one kit at several distances to show scale (near, middle, far); vary plant sets to hide the repetition [35].
8. Zone by colour and floor inlay, not by walls.
9. One sky hue against one floor hue; brightest pool in the centre, darker rim; one warm accent on a cool field.
10. Night: warm lamps on ribs and rim against cool stone, never outlines of light.
11. Colour lives in the textures. Games with a custom stylised pipeline tint grass and blend terrain by code [35]; in GTA V we can only paint it into diffuse textures (inference).
12. Never copy logos, names or a whole design.

## F. Sources

"opened" = page fetched and read; "search" = seen in search results only; "blocked" = fetch refused, known from search text only. Dates only where known.

Web
1. https://www.adriancourreges.com/blog/2015/11/02/gta-v-graphics-study/ (2015-11-02) opened
2. https://www.adriancourreges.com/blog/2015/11/02/gta-v-graphics-study-part-2/ (2015-11-02) opened
3. https://www.adriancourreges.com/blog/2015/11/02/gta-v-graphics-study-part-3/ (2015-11-02) opened
4. https://www.nvidia.com/en-gb/geforce/news/grand-theft-auto-v-pc-graphics-and-performance-guide/ opened
5. https://cgvr.informatik.uni-bremen.de/teaching/vr_literatur/GTA%20V%20-%20Graphics%20Study%20-%20Adrian%20Courreges.pdf search
6. https://cgpress.org/archives/gta-v-graphics-study.html search
7. https://docs.sollumz.org/llms.txt opened
8. https://docs.sollumz.org/2.6/tutorials/creating-props/setting-up-sollumz-shaders search
9. https://docs.sollumz.org/documentation/fragments.yft/vehicle-shaders search
10. https://docs.sollumz.org/documentation/lighting-.ydr.md opened
11. https://docs.sollumz.org/documentation/maps/lod-lights.md opened
12. https://docs.sollumz.org/tutorials/creating-interiors/texturing.md opened
13. https://docs.sollumz.org/documentation/maps/entities/lod-hierarchy.md opened (no distances there)
14. https://forum.cfx.re/t/how-to-let-els-brighter-without-affect-interior-light-overexposed/5400977 opened
15. https://docs.sollumz.org/documentation/archetype-definition.ytyp/archetype-flags search
16. https://docs.sollumz.org/documentation/lighting-.ydr/light-flags.md opened
17. https://forum.cfx.re/t/help-sp-mlo-to-fivem-mlo-water-xml/2860956 search
18. https://www.gta5-mods.com/misc/lodlightlimitpatch search (single-player mod, not FiveM)
19. https://forum.cfx.re/t/onesync-people-stuttering-blinking-and-going-invisible-inside-interiors-mlos/778397 search
20. https://www.dualshockers.com/grand-theft-auto-vs-art-director-on-creating-los-santos-id-never-want-to-rebuild-a-city/ search
21. https://www.igrandtheftauto.com/gta5/news/buzzfeed-interviews-art-director-aaron-garbut search
22. https://five-forge.com/guides/fivem-oversized-assets search
23. https://fivemdocs.com/scripting/assets-streaming search (third party, not Cfx)
24. https://docs.sollumz.org/tutorials/creating-interiors/texturing.md (same page as 12; texture rules) opened
25. https://molossen.github.io/polymorph/ opened
26. https://mlo-studio.com/guide search
27. https://completestreetdesignmanual.engineering.lacity.gov/e-600-cross-section-elements/e-610-streets/e-612-width-standards-and-component-arrangements blocked (403)
28. https://cudahy.municipal.codes/CMC/20.64.050 search
29. https://hermosabeach.gov/home/showpublisheddocument/18140/638079125809330000 search
30. https://forum.cfx.re/t/car-point-5-maps-in-1/5426290 opened (text only; pictures seen in search)
31. https://forum.cfx.re/t/project-x-atm-robbery-v3-8-approaches-2-custom-atm-props-qb-qbox-esx-custom/5233564 (2024-05-13) search
32. https://forum.cfx.re/t/esx-qb-world-interactions-interact-with-props-around-the-map/5276676 (2024-10-21) search
33. https://forum.playcanvas.com/t/disappearing-glass-issue-sorting-or-mesh-problem-not-sure/8128 search (other engine)
34. https://forum.cfx.re/t/releases-rules-and-faq/240725 opened
35. https://www.famitsu.com/news/202107/23228135.html (2021-07, GDC 2021 Genshin talk report) opened
37. https://gamedeveloper.com/design/level-design-postmortem-sixth-street-zenless-zone-zero- opened
46. https://fivemx.com/blog/how-to-create-fivem-mlos search
47. https://www.wikipedia.org/wiki/Development_of_Grand_Theft_Auto_V search
48. https://www.youtube.com/watch?v=dza5SyGNSb0 search (thumbnail only)
