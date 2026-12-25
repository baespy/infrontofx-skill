# Map lessons for GTA V / FiveM

Hard-won rules from real map builds. One bullet = the rule, then the number or event that proved it.
Kit tools in [brackets] check the rule; where none is named, write a small check yourself.
Versions seen: game build 3889, CodeWalker.Core, Blender 5.x + Sollumz 2.8. "The reviewer" = the person who judges the look.

The big lesson: files that pass every check can still look broken in the game. Almost every fault below
was found by a person walking the map, not by a gate.

## 1. Gates pass, the game is broken (in-game pictures decide)

- A map is not ready until you have seen it in the running game. One pack passed every gate, door check, occluder check, light check and Blender render, went live, and 8 minutes later looked wrecked in the game: torn pavement, white-out light, empty rooms, 29 FPS. A rebuilt version was shown again without game pictures and was rejected again.
- Gates read files and render with Blender light. They do not show the game's own pavement and road meshes cutting through yours, bloom and exposure, plant cards seen up close, or FPS.
- After any swap take pictures in the real game at once: edges, night, inside, from above, FPS. Roll back the same minute if it is broken. Capture the game window without taking focus (PrintWindow with flag 2); black frames happen, take several.
- Big empty terraces and glass rooms with nothing in them pass every gate. Every area needs a job for the player.
- Measured causes on that failing map: base-game road meshes drawn over the new paving, about 830 m2 (the gate only compared collision already cut); paving reflectance 0.77 against a median 0.18 for game sidewalks; 691 shadowless lights, median 45 in range at one interior door; 1,949 entities in one ymap and no MLO. [map_game_check.py: drawn, decals, reflectance, white, lit, ymap]
- Judge a gate run from its full result file (every hard fail), never from the tail of printed output: with 703 checks the tail showed 2-3 FAIL lines while 23 hard fails stood (room boxes overlapping, door leaves swinging into walls, sliver window panes, stray glass, collision outside the shell). Generators must print every FAIL line. [map_gate.py, map_mlo.py]
- Read overlap details in full: "new overlaps new" lines come last and were missed once. Duplicate placement ids can stop a build before the gate file is written; check the gate file is newer than your spec or you read a stale result.
- A count is not a check. A collision read-back passed on triangle count while lane floor was scrambled in three places. Compare by position and by top height.
- If a gate compares your map with a snapshot of the live map, confirm the snapshot came from the right server and folder. Gates against the wrong one compared new maps with the wrong "live" map for a day.
- A piece resting on collision made only of box primitives always fails "no ground". That is a site fact: report it, do not loosen the gate.
- Gate time grows fast with base-game props placed (186 entities about 3 min, 312 about 40 min, 475 about 75 min before the pair stage was parallelised; 660 entities about 12 min after). Start it early.
- "Looks right in Blender" proves little: Blender draws both sides of a face, the game draws one. See section 4.

## 2. File formats and registration (ymap, ytyp, ybn, ydr, ytd, MLO, LOD)

- A .ytyp must be in the manifest's `DLC_ITYP_REQUEST` data_file line AND in `files {}`. If it is missing, the model is never drawn: flat grey ground with no shadow, tree shadows cut off at its edge, collision still works. Two rounds of light fixes shipped with no effect because of this. [map_game_check.py: registered]
- A custom MLO needs a pack manifest (.ymf) marking its imap `INTERIOR_DATA`, or the client crashes when the interior is created (null interior proxy, build 3889 +93AFD7). Content: imap to the MLO ytyp; ytyp to the base-game ytyps its entities use; Interiors: MLO name to its ybn. Keep the MLO ytyp out of `DLC_ITYP_REQUEST`. A numeric `<hash>.ymt` is audio occlusion, not a manifest. [map_mlo.py writes and gates it]
- A LOD/SLOD parent must stand BEFORE its children in the ymap. Parent listed last made the far block draw over the near building at every distance (a plain grey box wrapped the whole building). The base game lists the parent first on 3,852 of 3,852 links. [map_game_check.py: lodorder; map_lod.py]
- The far model must carry the same signature parts as the near one (blades, signs, roof graphics), and its distance must not drop the detailed model too early (a detailed tower vanished at 90 m). Check every hero piece from far before showing.
- A ymap written from XML splits entities into several blocks; some readers list only the first (128 of 284, 256 of 403). Renders then show black roads and checks miss entities. Count entities from the XML conversion when a stripped ymap looks short.
- A renderer that keeps entities by ORIGIN within a radius drops a big road or water mesh whose origin is farther away (black square) although it is in the file.
- Collision geometry over 32,767 vertices is written without any error and everything past that index is scrambled or lost (floor holes; every parapet lost its collision). Weld equal vertices first, stay under the limit per geometry (split into several), verify the read-back by triangle centre and top height, not count.
- Placement flags: a build tool that marks every entity fixed (flag 32) makes doors that never open. Pass the real flags (1572864 for doors). Only models with special attribute 8 slide sideways (7 = swing); catalogue CSVs do not show it, read the ytyp.
- A "sink allowance" in a placement spec only lets the gate accept sinking; it never lowers the model. Lower with a negative z offset as well. Four review rounds flagged "exposed trunks" because only the allowance changed.
- A placement without "snap: none" is snapped to ground and moves the kit's z. Set it on every exact-height piece. A piece standing on another new piece needs attach_to + offset.
- Wrong relative paths: a render tool given relative output or camera paths fails every camera in about 1 s with exit code 0. Pass absolute paths.
- Rewriting a .ytd through CodeWalker drops the 2x2 and 1x1 mips of every DXT texture, edited or not (a check using the same length formula cannot see it). Give the texture the whole mip chain before building and compare over that size.
- CodeWalker cannot read some escrow-encrypted .ydr, the .yft files and SLOD .ydd: those stay as boxes or names in your tools.
- Merging map resources: the server keys stream files by file name per resource, so a second `_manifest.ymf` is silently dropped; the client loads every .ymf, so rename each to `<source>_manifest.ymf`. When two resources hold a same-named ymap, decide which wins. Encrypted files start with `FXAP`; a `dependency '/assetpacks'` line alone proves nothing.
- Never overwrite stream files of a RUNNING resource: players joining meanwhile may fetch bytes that do not match the announced hash. Put changed files in a new resource and swap the `ensure` line. Lua/config files are safe to replace early.
- Restarting a very large stream pack (several GB) stalls the server about 90 s and can crash a connected client. An empty player list is not proof nobody is loading: check the game process too, and restart only the small pack you changed.
- Before switching off a map resource, grep every stream file name across all resources. Others borrow its textures (a zone-border tape texture lived in a casino map), its models (a fallback jail built from map models) and its ground (market, ATMs, landing point). Scan coordinates of everything placed on it. A rollback only loads at the next restart. [map_borrow.py]
- Props or points placed by scripts at runtime are not in a map snapshot, so the gate cannot see them (flagpoles, bollards, kiosks, blips). grep configs for coordinates near the site and add them to the spec as live placements.
- A prop's DLC prefix must not be newer than `sv_enforceGameBuild` (3095: `m24_*` and `m25_*` are out).
- Doors: if a door must open in game, verify it in game; the flag and the model attribute are both needed.

## 3. Collision and ground

- Only collision with the `MAP_DYNAMIC` flag stops peds and props. `MAP_VEHICLE` alone is vehicle-only (a garage floor 0.5 m under the walk floor gave a false ground); `MAP_WEAPON` alone stops bullets only. Flags live in `CompositeFlags1` / `ChildrenFlags1[i].Flags1`.
- Custom plazas often have no .ybn floor: the floor is collision embedded in the .ydr (`Drawable.Bound`), in model space, placed by each entity. Primitives (boxes, spheres) are never usable as ground.
- `NONE` in CodeWalker XML for embedded collision means both "flag table absent" and "all zeros". An absent table is no proof that a prop is walk-through; base-game props have it too.
- The gate never counts a NEW piece as ground. Stairs on a floor pad, walkways on posts, crenels on a wall need attach_to.
- Decorations need collision (nothing walk-through, no kickable props), but bushes, ferns, grass and ivy get none; trees get the trunk; potted plants the pot. Wrapping every prop in its own collision box makes the gate report it "sunk": allow-list those ids only, keep real overlaps (a prop inside a wall reads 100+ surface points, a bed against a counter under 40).
- Base-game ground poking into your rooms: alley asphalt through a lounge ceiling for 45 m and 15 cm through the upstairs floor, a dumpster through a wall, old wires over the roof. Your own hole and z-fight checks read only your pieces; clip drawn base-game triangles to each room box.
- Compare your low faces with the highest drawn base-game ground (two speed bumps sat 8-9 cm under the road and every other check passed). Report how many samples had game ground under them: big ground models load by origin, which can be 100 m away, and with none loaded the result says CLEAN falsely.
- Leave no slit: old drawables also covered 0.2 m strips along a site edge that no street mesh covers (116 m2). Take them into your ground or there is a hole to fall through.
- Satellite or website tiles show vanilla GTA only; a live server may replace whole areas. A spot picked from tiles put a tree inside another map's tree. Check against real geometry. [map_gate.py, map_game_check.py]
- Reading base-game map data without a client: CodeWalker.Core `GameFileCache` with the retail game folder read-only (12-24 s per region). `FragDrawable` cannot be cast to `Drawable`, use `DrawableBase`.
- Where players really stood in logs: ped z is ground + about 0.98.

## 4. Replacing a building: the leftovers

- Land disappears while walking = occluder ymaps (`*_occl_*.ymap`) still hold the old building's boxes and triangles. Check the LIVE copy of every occluder file, also ones another resource owns.
- Floating bits = a base-game model whose origin is off your site but whose mesh reaches into it. Check vertices, not entity positions.
- Flicker = faces closer than about 40 mm. A 20 mm lift still flickers from 40 m: cut the hidden face out (6,477 m2 of near-coplanar faces became 43 m2). `delaunay_2d_cdt` silently ignores clockwise cover polygons.
- The old building's collision outside your own line: about 1,650 m2 of canopy collision and walls over the pavements stayed behind with the drawables gone (invisible ceilings and walls). List what survives by height above the street, then drop the old collision files whole after proving the street's own files still carry the pavement round the site.
- The game keeps the interiors (MLO) of a removed building in its own cache and keeps loading their collision even when the placement ymap is empty. Only a client script calling `DisableInterior` at a point inside the interior's box stops it. A player bumping into nothing = this. [map_game_check.py: interiors]
- GTA draws a face only from the side whose corners run counter-clockwise. Blender draws both, so every picture looked right while 36-39 % of the outer walls were missing in game. Cause: `r is polygon.exterior` is never true in shapely (`.exterior` is a new object on every call), so every outer ring was written inside out. Compare rings by index. [map_game_check.py: facing: rays from 1.65 m over walkable ground and from 14 m up must hit a front face; fail over 1.0 % of hits for the map]
- Blender previews must set `use_backface_culling` on every material, or they show faces the game never draws.
- Glass: the game culls back faces, so every pane needs both sides.
- Run all of these before showing any map that replaces a building. They all passed the normal gate and were found in game.

## 5. Lights and night (bright everywhere, not blown out)

- Measure light coverage before any picture goes to a reviewer; judging by eye failed: a map had 77 lights but only 17 % of its surfaces lit. Sample every up-facing surface with the game's falloff, cone and surface angle. [tools/lightcheck/lightcheck.py; map_game_check.py: lit]
- A ceiling lamp's range must exceed the ceiling height. Range 8 m under a 7.6 m ceiling (set for an earlier 3-4 m ceiling) lit the floor at 0.04. Re-run the check whenever a height changes.
- Cover open ground and roofs too: players fly and look from above. Use floods from a tall element plus overhead fills on unlit carriers. Avoid free-standing lamp posts.
- Both limits are real. 0.03-0.04 reads as not bright at all; a median of 4.05 on white terrazzo reads as too bright. Working band: median 1.0-1.6 per area, at least 0.5 on 97 % of samples; fail both ways (MIN 0.5, MAX median 1.8). White surfaces need less light than grey: check each area's median, not the total. Calibrated from two screenshots, so recalibrate in your game.
- Colour: neutral white 4300-5000 K, range about twice the mounting height. 3000 K on beige paving reads as mud; a flood right behind a white deck burns it out. Many shadowless lights piled on one door (691 lights, median 45 in range) belonged to the same failed look.
- Emission: a material "emit" parameter in a kit may never reach the game. The exported value comes from the piece's emissive multiplier (default 2.0); a big emissive face at 2.0 blooms to near white at night (texture 92,209,158 read 160,243,220). Use 1.0 and a deeper colour.
- Props can carry their own light: a DJ-stand prop shines green for 50 m. Read the prop's light list before placing it.
- Servers often stream their own copies of base-game lamps with changed colour (retail sodium 255,120,10 became white 227,233,255). Read the lamp colours the players actually see before choosing yours.
- Restyling a lit landmark: keep it at least as bright at night as before. A glowing tower turned into a dim screen read as if the lights were gone. Send the night picture next to the day one.
- Missing light pools in a night render usually mean the light models were dropped by the renderer (section 9), not a lighting error.
- A "full run" of a lights tool can rebuild every prop from source size and overwrite your hand builds. Run only from the lights step (`--from lights`). [map_lights.py]

## 6. Textures

- Render and design against the textures the PLAYER sees. If the server replaces road textures, retail-texture renders show the wrong road, kerb and pavement. Measured (mean sRGB): asphalt 47-51 clean vs retail 62-65 stained; kerb plain pale grey vs painted red/yellow; pavement dark grey pavers 83 vs pale slabs 129. Texture repeat: road and pavement about 5.9 m, kerb about 3.2 m.
- Paving reflectance matters: new paving at 0.77 against a median 0.18 for game sidewalks read as glowing. [map_game_check.py: reflectance]
- A join to the street must vanish: kerb bands turn into the street's kerb on a radius and their ends sink into it; ramps end under the road surface; no square corners or lips. Measure the street kerb edge finely (2 mm), it is not a straight line. Up-facing road faces take the normal straight up. Copy vertex colour, shader values and normal maps from the street. Carry the street's 0.66 m gutter strip across the mouth.
- Road textures of mods are often 256 px with a 512 "hi" copy over the same UVs: size any world-scale detail from the base texture (one 256 px texture covers about 5.9 m).
- GTA normal maps are DirectX (green = down), plain DXT1, X in R, Y in G, Z in B. Blender/glTF/Poly Haven OpenGL maps must be green-flipped before export; DirectX maps go as is. Test: the DirectX share of the slope field must beat the OpenGL share (an unflipped map read 0.561 vs 0.873).
- Do not re-encode textures that are already block compressed (BC): downsize by dropping top mips. Pillow's DXT writer truncates to 565 and tints dark greys green ((15,15,15) became (8,12,8); up to 7 % of a car's dark pixels), and leaves 4x4 staircases on sharp colour edges. Encode greys with grey-only endpoints (n * 255 / 31), judged by block mean.
- Rockstar's own sites use far more material variety than a kit map: one building = 10-19 materials, a site = 110-270 distinct diffuse textures (a kit map had about 12). Decal shaders (grime at the wall foot, streaks under copings, tyre marks, road paint) = 2-5 % of triangles. [map_game_check.py: decals]
- Glass (shader `glass_env`): dark neutral (66/74/76), total strength 15-25 % (texture alpha x vertex alpha). Bright blue glass shows sun shadows as jagged edges.
- Small or far repeated things (slat ceilings, bottles on back shelves) belong in a texture, not in geometry. Texture tricks are welcome.
- Embedded textures must be DDS (PNG is refused); add mips yourself if your encoder writes none.

## 7. Props and Sollumz (headless Blender)

- Export native .ydr headless with `export_assets(direct_export=True, target_formats={'NATIVE'})`; this needs PyMateria, which exists on Windows only. Without it the call returns FINISHED but silently writes only XML; `tools/sollumz_bridge.py` then lets CodeWalker write the binary from that XML.
- Sollumz shader trees read the UV layer named `UVMap 0`; another name renders untextured and exports with no warning. Add a `Color 1` vertex colour attribute (white) or the prop may draw dark.
- `mesh.materials.clear()` resets every face's material index to 0 (glow faces become body faces). Save and restore indices.
- In bmesh, adding a layer makes earlier layer handles stale: UVs written through them are dropped and faces render black. Re-fetch every handle. `bevel` and `triangulate` rebuild faces: track pieces by a face layer, not by face references.
- A bound box not centred on its object exports with centroid 0 and a too-small sphere: centre the mesh, place the object.
- Import the .ytyp before the .ydr when reading back, or Sollumz auto-links and fills the physics dictionary in what it prints.
- Slivers under 1e-6 m2 make CodeWalker and Sollumz triangle counts differ: drop them. Count triangles from the XML index buffers; a dump tool's "0 geometries" line is not reliable.
- A logo traced onto a +Y-facing face maps image right to world -X; +X mirrors it.
- Two builds give byte-identical XML but binaries differ in a few fields: a hash is not a rebuild check.
- Base-game props face model -Y. Look at any prop at real size on a contact sheet before placing it.
- Props a reviewer will look at start from references, then concept pictures (several options), the reviewer picks, only then build. Three procedural props that passed 19 hard gates were rejected as lifeless; a realistic weathered one was rejected too; stylised game art worked better.
- Study how Genshin-family and Aniimo props are made: clear silhouette first, chunky bevels that catch light, a few large colour blocks with painted gradients instead of noisy photo textures, detail only where the eye lands, layered shapes (base, frame, accent). Keep scale and lighting that fit the GTA world.
- Triangle costs seen in a kit: bevelled 2-segment post 152, bevelled box 44, plain box 12. Auto ambient occlusion splits long edges and raises the count.

## 8. Design and look

- Hero buildings are models, not code boxes. A tower, dome or facade built from boxes and flat procedural textures could not reach a painted concept in any number of polish rounds, though every gate passed. Image-to-3D of the cropped concept for the visible architecture; code keeps rooms, portals, collision, floors, doors and system points.
- Gates prove it works, not that it is beautiful. An independent AI grade of 5.0-5.5 against the concept was also rejected: a grade is not a substitute for a human eye.
- Use the WHOLE site. A plan that built a strip on the street and left the rest to the base game was rejected. Fill every street and corner, print the area split (building / yard / edge), show 2-3 different big forms each beside a real building photo before any room plan.
- Walls on the kerb line; edges straight with clean right angles or one clean curve; no kinks, notches or bulges. No dead planted strip between two walls.
- On a base-game site, a "dressing" of pieces on the old complex is no design. A fresh design over the whole site; the old layout is not a constraint, only the outer roads, hills and neighbours are fixed. What worked: 4 big forms painted on the real site, one picked by number.
- The reverse for extending a vanilla place: match its concrete, fences, palette and weathering; put things where a real facility would (gatehouse joined to the perimeter fence, parking outside); real objects (jersey barriers, bollards) not random cover blocks.
- One bold structural gesture first (one curved tower, one flowing skin) that reads from far and from above. Then a pass over every surface: walk the whole perimeter and roof, list any wall over about 10 m with no glass, opening, planting or relief; blank ground floors, flat back sides and bare roofs all failed. A form liked in renders can still fail in game if it wastes the site.
- "Prettier / more creative" means STRUCTURE: curves, arches, vaults, tall open volumes. Loose decor props on a boxy building (lanterns, neon words, plush toys, giant claw) read as clutter and were deleted. Props are not a design layer.
- Monotony is bad: a row of equal bays or windows reads as repetition. Mix wide and narrow, keep few openings. A closed side is a tall wall.
- Bare is also a failure: a hall needs a use built in (shops, craft tables); no space without a purpose; large open paving reads empty. Plan 3-5 composed photo spots per public map and check each from the player's eye.
- Dress by real-life logic, not clumps on a floor: real parking lots (aisle plus two rows, never cars along a loop or inside a building), street trees in rows, hedges round lots, seating where people would sit, a reason and a spot for every item. Modern, dressed, not cluttered.
- Finishes read brand new: clean, modern materials. No aged stone, rustic wood or dark box kiosks against a wall. Public halls about three storeys tall; roofs taller and airier. "Two floors" means two real full floors, never a mezzanine.
- Surfaces calm and smooth: no contrasting joint lines or grids on walls and floors; joints same colour and shallow. A hairline in a render can read as a bold pattern in game, so judge wall detail from the far in-game look. Also no triangle diagonals showing in glass.
- Edges: one mitred moulding along one outline for roof edges, caps, gutters and light lines, never boxes meeting at corners. Glass walls share the corner post. Glass frames: one welded closed mesh, not joined boxes. Checks that cast rays through every wall line and corner, and that find small steps in outlines, caught open glass corners and stepped roof corners that all passed z-fight and the gate.
- Plants: use the game's own bushes and trees (trees_* shader), never a hedge made of a box with a leaf texture. Trees are the heaviest polygon item: rebuild with your own cards, atlas and LODs. Judge a tree from a few metres, not from the air or by triangle count; cut the trunk and hidden helper meshes, never the leaf cards that form the crown. Flowers and flowering trees in full colour.
- One big feature piece beats a row of small copies (one large vault door, not six). Station groups need a composed design, not boxes along a wall. Every door, gate and garage door opens and closes.
- A place must read as its purpose in one second. A "grand" car place needs cars on show, a drive loop, a canopy over a drop-off; palace arcades and a golden sphere read as a palace. Lawn is not filler: a single 40 m tree in grass is a park with a statue. A signature landmark seen from far, 2-4 hero cars on podiums at most, bays left empty; do not fill a lot with rows of cars. No separate asphalt parking-bay block on a designed plaza.
- A reference photo sets materials and form, not a licence for a new accent colour (pink from a reference was rejected). A land's name colour is a name, not a paint order: one name sign, the rest in the best palette. Do not force your brand mark onto everything.
- Study the game's own maps, DLC included, before designing; one reference is not a study. Rockstar sites: plants 19-29 % of triangles, massed in planters at a rhythm (276 + 117 + 81 bushes in 80 m), hedges following curves, gravel or mulch under; no flat tone anywhere (cladding joint grids, plinth, a moulded band round every arch, coping on every edge); ground in two-tone bands tied to the building with a kerb band at every change; 30-56 wall lights a site plus CCTV, vents and roof AC; interiors with timber walls washed by rows of small warm spots, a few statement objects, dark ceilings with bright pools.
- When asked to copy a top server's version, use a numbered board of real screenshots, a reviewer picks, then copy it closely on your footprint. An AI-painted concept is not a substitute.
- Polygon budgets count only your own models; base-game props placed in the map are free. Budgets given: 80k, 150k, 200k own triangles. A map far under its budget that looks bare is the failure, not a saving. Long walls are the trap: a 576-triangle wall segment along 470 m is 68k alone; use long plain segments where nobody walks.
- Start from a to-scale blueprint as DATA (world coordinates, sizes, floor levels, removed / kept / newly paved, budgets, numbered camera stations). Show a labelled clay massing from it, not the plan drawing. Concept pictures come after the blueprint is accepted and are generated at its camera stations. A massing sheet shows positions only; it is not design options.
- A concept picture without measured positions cannot be built as drawn, so what is approved and what is delivered differ.
- Build order: remove the old map first (do not tie removal to the new design's grade), build up part by part with your own models over the bare base map, main buildings enterable, play space out to the edge of the lot with your own fence, dress what is visible around it, centrepiece gets most care. Once built, stop pixel-matching a concept from above: walk the real map at eye height spot by spot, textures first, then dressing.
- A flaw you can see in a render goes back to the builder before the build is reported. Open the code before telling anyone a spot is already fixed.

## 9. Rendering previews

- Blender renders from the pipeline use the default 36 mm sensor: any pixel-to-world camera model must use F = lens / 36 * width. A 32 mm assumption shrank every traced feature about 11 % toward the centre and every review said "pulled back". Overlay a known layout on a render to check it lands. [map_render.py]
- A multi-cluster render writes an "all" folder that draws only the first cluster's pieces; pieces more than about 80 m away appear only in their own cluster folder. Grade from the folder of the piece each camera looks at (a yard was graded 1/10 "nothing built" from the wrong folder). [map_render.py]
- A renderer silently drops any of your own models listed in its cache's missing-models file after ONE failed export, and drops their instances with no warning: night renders then show no light pools. After rebuilding models, render with the retry switch (`INF_RENDER_RETRY=1`) and read `missing_models` in render.json before judging. [map_render.py]
- A build step may empty the exclusion list of replaced vanilla models, so a plain render of an assembled map draws the old vanilla block too. Write the strip list back before rendering.
- Renders can come out south-up (rotate 180 for north-up). A camera 1,200 m up with lens 180 gives a near-orthographic plan at 10 px/m on 2400x1500.
- Base-map renderers do not draw MLO interiors; use a dedicated interior view (with the interior's own lamps) before judging a game interior.
- A render with retail textures next to a modded street shows the wrong street (section 6). Use a private texture cache; never overwrite a shared one.
- Map picture and blips (for map UI work): GTA map picture origin is left edge x -4140, top y 8400, 9000 x 13500 units; using -4000 is 140 m wrong. White blip art is tinted by blip colour; greys in DXT get a green or pink tint unless each grey is n * 255 / 31.

## 10. Before you show a map (checklist)

1. Gate: read every hard fail from the full result file. [map_gate.py, map_mlo.py]
2. Game check on the real stream folder beside its manifest: registered, ymap, lodorder, drawn, decals, reflectance, white, lit, facing, interiors. [map_game_check.py]
3. Replacing a building? Occluders, off-site origins, faces under 40 mm, old collision outside your line, old interiors switched off.
4. Light coverage from both sides (not under 0.5 on 97 %, no area median over about 1.8). [tools/lightcheck/lightcheck.py]
5. Far models carry the same look; LOD order correct. [map_lod.py]
6. Borrowed assets grepped before removing any resource. [map_borrow.py]
7. Pictures from the game itself: ground level, from above, day and night, inside, FPS. Walk every side.
8. Every area has a job, every door works, nothing walk-through that should not be, nothing bare, nothing cluttered.
