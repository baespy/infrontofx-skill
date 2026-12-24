# FiveM / GTA V custom map performance and layout facts (research 2026-12-09)
Tags: [n] = URL list at end. (folklore) = single community claim, no primary source. (unconfirmed) = looked, not found. (inference) = my reasoning, not sourced. (computed) = arithmetic from public format specs.
Cfx docs give almost no numbers; most numbers here are mapper tutorials and CodeWalker source (primary for what the tool writes, not for engine behaviour).

## 1. LOD chain (HD / LOD / SLOD)
- Entity lodLevel names: HD, ORPHANHD, LOD, SLOD1, SLOD2, SLOD3, SLOD4 = up to 6 parented levels. [2][12]
- Orphan HD = entity with no embedded LODs and outside any parenting (parentIndex -1). [2][37]
- A pro map (Gabz pale bank flag prop) ships orphan HD props with lodDist 100, PRI_REQUIRED, hdTextureDist 5.0. [37]
- lodDist (ymap entity) = max distance it is drawn; childLodDist = distance inside which its children replace it. [1][2][3]
- FiveM-doc recipe: LOD entity at the exact HD coords; LOD.childLodDist = HD.lodDist; LOD.lodDist raised to the wanted streaming distance. [1]
- Same recipe: LOD ymap is Parent of HD ymap; HD parentIndex -1 -> 0; LOD numChildren = 1; then generate _manifest.ymf. No numeric distances given, orphan HD/SLOD not covered. [1]
- Sollumz entity lodDist -1 = use archetype lodDist; archetype LOD Distance = "distance at which the object unloads". [13][27]
- Distance is measured pivot-to-player (Dekurwinator has a whole "pivot position" tutorial). [2]
- Entity lodDist must exceed the last embedded-LOD switch: lodDist 60 -> "all levels of LODs will not work", 500 works (his example). [2]
- MLO placement: do not set lodDist "500 or more", base it on shell size; the MLO's LOD model may take high values. [2]
- Entity order inside the files "must be exact": ymap1 HD then ORPHANHD; ymap2 SLOD1 then LOD; ymap3 SLOD3 then SLOD2. [2]
- Entity flags: HD 1572872; LOD/SLOD2/SLOD3 1572864; SLOD1 1572888. ymap contentFlags: 1 HD, 65 HD+embedded collision, 2 LOD, 18 SLOD1+LOD, 20 SLOD2+3, 32 occlusion, 128 LOD lights, 256 distant lights, 1088 grass, 513 critical. [2][3]
- ymap main flags: 0 start-up normal, 1 script-loaded normal, 2 start-up LOD, 3 script-loaded LOD. [3]
- CodeWalker CalcFlags: HD/ORPHANHD -> contentFlags bit0; LOD bit1 (+flags bit1); SLOD1 bit4; SLOD2-4 bits 2+4; physics dicts bit6 (64). [10]
- CodeWalker viewer (tool, not engine): visible if dist <= lodDist; children shown if dist <= childLodDist and numChildren > 0; orphan HD lodDist x (detail mult x 1.5). [11]
- CodeWalker loader: a child whose parent lodLevel <= its own becomes a root; cross-ymap parent needs parentIndex >= 0. [10]
- Levels a custom block needs: (unconfirmed). FiveM doc example uses 2 (HD+LOD); Dekurwinator's tutorial builds 5 (HD..SLOD3). [1][2]
- (inference) 150 x 130 m block: HD + one merged LOD (+ SLOD1 only if it must show from > 1 km); compare with vanilla dt1_* values.
- Vanilla scale: whole Vinewood Hills distant view = one draw call of 2,500 triangles; LOD swap uses 50% dither. [44][43]
- Drawable-internal LODs: up to 4 (High, Medium, Low, Very Low); "Very High" is vehicle-only. [26][2]
- Their distances live in the .ydr (Sollumz Lod Distance High/Med/Low/Vlow); single-LOD drawables carry 9998 in all four. [30] (community wiki)
- Example only: High 0-50, Medium 51-100, Low 101-150, Vlow from 151; vertex counts 25000/18000/8000/5000 "just example". [2][9]
- Same author: each LOD must really cut detail, use smaller power-of-2 textures per LOD, paint vertex colours on every LOD. [2]
- Reflections use LOD/SLOD (low-poly world feeds the cubemaps); reflection distances sit in timecycle metas; custom-prop-only reflections = LOD entities only. [2][44]
- Sollumz auto-LOD = Decimate modifier with a Decimate Step; "does not work well for all topologies". [26]
- Reported bug: SLOD2/SLOD3 drawn over HD ("double loading"), worse over long sessions; no root cause or staff fix (2023). Workaround SetFocusPosAndVel far away and back. [37] (folklore)

## 2. ymap
- Streaming extents = each entity's archetype bbox padded by its lodDist (CodeWalker CalcExtents). [10]
- Other padding there: LOD lights -950; distant LOD lights -3000; car generators -(len x 2) "just a random guess"; box occluders 0 "check this!". [10]
- (inference) One high-lodDist entity inflates its whole ymap's streaming extent; keep long-range LOD entities in their own ymap, HD props in small ones.
- streamingExtents = visibility distance of the props; too small -> invisible/flickering by camera angle. entitiesExtents = min/max of prop positions. [3]
- Tutorials say "Calculate all flags" then "Calculate extents" before Save. [58] (folklore)
- Many parallel ymaps or oversized extents make parts of the map unload. [57] (folklore, snippet only)
- Sensible entity count per ymap: no number found. (unconfirmed)
- Vanilla/Sollumz split convention: strm (entities+cargens), long (large lodDist), critical, milo, grass; big sets cut into numbered chunks by position; LOD entities stay in the parent. Chunk size undocumented. [15]
- Sollumz Priority Level (HD only): game may skip creating the entity in some cases; Gabz uses PRI_REQUIRED. [13][37]
- Console var game_setDefaultEntityCapLimitToLow = "default entity instance priority level cap to low". [41]
- Building pool in FiveM gameconfig.xml = 65000; users hit "pool full" after adding maps; local edits reportedly reset (2021). Whether custom ymap entities use it: (unconfirmed). [38] (folklore)
- Physics dictionaries only set contentFlags bit6; grass batches add v_proc1/v_proc2. Sollumz: archetype physics dict blank, or = archetype name if embedded. [10][27]
- Entity flags (his "YMAP flags" table): 4 DONT_INSTANCE_COLLISION (disables embedded collision), 8 LOD attached in parent, 4194304 DONT_RENDER_IN_SHADOWS, 16777216 DONT_RENDER_IN_REFLECTIONS, plus water/mirror variants. [4]
- Car generators: one entry = a collection of spawn points sharing a model or vehicle model set (vehiclemodelsets.meta), creation rule, flags, livery. [28]
- An entity whose archetype (ytyp) is not loaded crashed clients in the LOD/SLOD thread (gottfriedleibniz). [37]

## 3. Occlusion and interiors
- Sollumz occluders: box occluders (oriented boxes) and model occluders (low-poly triangle meshes); "Automatic" turns upright boxes/planes into boxes. No count/size/triangle limit documented. [14][5] (unconfirmed)
- Dekurwinator: select the box "inside building (not box for whole area)", delete its values in the vanilla occlusion ymap, save over the vanilla file. [5]
- (inference) Do this when your map deletes vanilla buildings, else their occluder boxes keep hiding your meshes; needs a streamed override of that ymap.
- When a custom map should ship own occluders: no published rule. (unconfirmed) Vanilla example file hw1_occl_01.ymap. [57]
- Portals: 4 corner points on door/window holes, made inside -> outside; room 0 = limbo (outside). Flags: 8256 exit door, 9 window, 1284 mirror, 0 door between rooms. Take coords from collision, not shell. [6][7][24]
- Every window needs its own portal: 2 rooms + 3 windows = 5 portals (his example). [6]
- Each room may have its own timecycle; every object must be attached to a room; room ID = collision floor material (one per room). [7][25]
- Portal/room count limits and per-portal cost: not documented. (unconfirmed)
- Claim: each portal (doors, windows, mirrors, reflections) lowers FPS; merge neighbours. [59] (folklore, snippet only)
- Car meet MLO author claims: full detail only at short range, LOD beyond, "special rendering flags in main rooms hide the exterior"; no measurement. [48]
- Default interior probe goes 4.0 units down; Rockstar's arena interior uses 150.0 (SET_INTERIOR_PROBE_LENGTH PR). [60] (snippet)
- (inference) An open-air downtown block should not be an MLO; use MLO only for enclosed volumes (the garage interior) and keep its portals few.

## 4. Textures and memory
- Console text: "Asset X uses N MiB of physical memory. Oversized assets can and WILL lead to streaming issues (such as models not loading/rendering)". [34][33]
- Physical memory warnings are on .ytd; virtual memory on .yft (16.3, 23.8, 29.2 MiB shown for vehicles). [31][34]
- On-disk size is not in-game physical memory (forum reply). Tutorial case: 164 MB "uncompressed" = 166 MiB physical, 11.8 MB on disk. [33][32]
- Target < 16 MiB physical per ytd is a forum goal; no Cfx statement explains it. (folklore) [33][31]
- Colour tiers from one user's table: <16 none, <32 blue, <48 yellow, >64 red (48-64 gap). (folklore) [31]
- It is a startup check; physics validation runs at runtime (GitHub contributor). [40] FiveM source for the thresholds: not found. (unconfirmed)
- Oversized assets hurt clients, not the server ("texture loss", "city bug"). [34][32]
- Livery ytd talk: < 60 MB workable, 32 MB "vanilla-like", 1024 px rule of thumb (vehicles). [35] (folklore)
- Sollumz FAQ: max recommended texture 2048; power-of-2; .dds only. [20]
- Dekurwinator: DXT1 opaque, DXT5 alpha, ATI2 "env textures"; power-of-2 with mipmaps. BC7 never mentioned. [8]
- Texture-loss thread: DXT1 (<=1-bit alpha), DXT3, DXT5 (smooth alpha); A8R8G8B8 only if DXT turns black; ~500 px for most non-vehicle textures. [36] (folklore)
- Memory with full mip chain (computed): DXT1 0.667 MiB at 1024^2, 2.67 at 2048^2, 10.7 at 4096^2; DXT5/BC7/ATI2 double: 1.33 / 5.33 / 21.3 MiB.
- (computed) A 16 MiB ytd = about 12 x 1024^2 DXT5 or 3 x 2048^2 DXT5; one 4096^2 DXT5 alone exceeds it.
- HD split: base .ytd holds half-resolution copies, +hi.ytd full size; mipmaps required; declare in _manifest.ymf HDTxdBindingArray. [19]
- hdTextureDist (archetype) = distance at which +hi.ytd loads; flag Suppress HD TXDs (16) for props never seen close. [27][18]
- Embedded textures (Sollumz "Set all Materials Embedded") skip the .ytd; whether the warning then hits the .ydr: (unconfirmed). [29]
- Other texture-loss causes: Online casino IPL + casino MLO together; old artifacts (update fixed ~90% on one freeway); 4K textures; map combinations (reproduced with no scripts on 3 builds). [36][37]
- See it with console `strmem` (per-asset streaming memory + global overview), `strdbg` (what is loading), `strlist` (streamer entries). [41]

## 5. Geometry, draw calls, splitting
- Sollumz: judge by face count, not vertices; a game vertex = position+normal+colour+UV; export merges duplicate face corners, so final verts lie between Blender verts and faces x 3. [20][21]
- 65,535 vertices per geometry: no GTA source found; rests on 16-bit index reasoning from other engines. (unconfirmed)
- (inference) Worst case verts = 3 x tris, so keep each material/geometry under about 21,800 triangles.
- Triangles per drawable for maps: no published budget. (unconfirmed) Vehicle L0 60k-120k (R*); "<150k tends not to be an issue" is a vehicle forum remark. [46][47] (folklore)
- One vanilla frame: 4,155 draw calls, 1,113 textures, 88 render targets (2015). Baseline, not a budget. G-buffer+depth+stencil about 1,900, cascaded shadows about 1,000, planar reflection 650, cubemap about 30/face. [43]
- (inference) A drawable is drawn in several passes (G-buffer, shadow cascades, reflections), so geometries/materials per drawable cost more than triangles; merge materials, use atlases.
- Geometries or shaders per drawable limit: no published number. (unconfirmed)
- Splitting big meshes: LOD distance is from the entity pivot, so a 150 m mesh switches all at once; chunks give per-chunk LOD [2] and (inference) per-chunk frustum culling.
- Entity flags: Dont Fade (pops), Draw Last (glass), Double-sided (foliage), Disable alpha sorting (overlapping transparency), Dont Cast Shadows 8192, Shadow Only 2048 (cheap fake shadow), Static = default for map props. [18][4]
- Vertex colour/UV attribute names must follow the Sollumz convention or the model is invisible in CodeWalker. [20]
- Instancing of repeated props: engine static-prop instancing not documented. (unconfirmed) Courrèges shows only instanced distant lights (32x32 quads) and particles. [44][43]
- The real instancing feature is ymap grass batches (contentFlags 1088, v_proc1/2); Sollumz grass tooling needs Blender 5.0+. [3][10][13]
- (inference) Same archetype placed many times shares one drawable and one texture set in memory; unique merged meshes cost memory per copy but save calls.
- Time archetype = props shown by hour (example: night window emissives). [27]

## 6. Collision
- Sollumz: primitives (Poly Box/Capsule/Sphere) for the majority; mesh only if "cannot be made up of multiple primitive shapes"; "more performance friendly and reduces unnecessary asset size". [22]
- Hierarchy BoundComposite > BoundGeometryBVH > PolyMesh/Box; apply a flag preset to the BVH or collision does not work. [23][20]
- Embedded bounds: one reply "max is 32k tris", embedding "roughly doubles the YDR size"; ~30,000 verts on one object stopped loading until split across objects. [39] (folklore)
- Use world .ybn for terrain/large static; embedded for props. [39][22]
- Invalid poly edge references ("Poly 40 edge reference is invalid...") are logged at load and can precede crashes; re-export through Sollumz. [40]
- Collision file kinds: normal, hi@ (bullets), ma@ (procedural grass/trash). [23]
- VertOffset 0.002 default, 0.02 for simple collision; stairs flag only on stair meshes, never ground. [9]
- Overriding vanilla .ybn is where real maps break: lost collision in neighbouring blocks, invisible entrance walls. [52][53]

## 7. Lights
- Sollumz light flags: Interior Only, Exterior Only, Cast Shadows, Cast Static Shadows (static ydr meshes), Cast Dynamic Shadows (player), Corona Only, Not In Reflection, Higher/Only Low Res Shadows, Enable Culling Plane, Far LOD Light. [17]
- Entity flags 524288 = lights cast static shadows, 1048576 = dynamic; 1572864 (both) is on doors/LOD entities; 2097152 disables YDR lights. [4]
- (inference) Clearing the shadow bits and using Corona Only on non-key lights is the cheapest; no cost numbers published.
- Cost of a shadow-casting local light, lights per drawable, lights per interior: (unconfirmed).
- Sollumz LOD-light bake: lodlights (child map, full light) + distlodlights (parent map, position+RGBI only); default only HD entities at PRI_REQUIRED. [16]
- Lights with non-zero Light Fade Distance are skipped; Small = any, Medium = falloff >= 10 and intensity >= 1, Large only with hand-set Far LOD Light. Streetlight regex sets bit 24. [16]
- Claimed vanilla caps (mod author): LOD-light list 6,144; point-light buffer 512 (extras silently dropped); spot 6,144; capsule 384. (unconfirmed) [45]
- Emissive alternatives: entity flag 8 and Time archetype for night glow; USE_AMBIENT_SCALE (536870912) stops glowing at night. [4][27]
- Vanilla distant lights: instanced 32x32 quads, tens of thousands of polygons in few calls. [44]
- Time-of-day: "Calculate From Sun" light flag, per-room MLO timecycle; Time-archetype hours not found. [17][7] (unconfirmed)

## 8. FPS causes and how to test
- resmon = CPU and memory per resource; (inference) it does not show map rendering cost. Profiler docs cover script frame time. [41][42] (snippet)
- Map-side tools: strmem, strdbg, strlist, cl_drawperf, cl_drawfps; Enhanced build also con_streamingMonitor, con_poolInspector, con_archetypeMonitor. [41]
- GPU-side profiling for FiveM (RenderDoc etc.): nothing FiveM-specific found. (unconfirmed)
- Shutdown crash seen: "too many 2d effects" (CBaseModelInfo::Shutdown), GitHub contributor. [40]
- Most repeated cause in forum threads: oversized/4K textures and model size "including textures" (opinion). [35][36][47] (folklore)
- Published budgets by reputable mappers: none found. (unconfirmed) Seller file sizes: single garage 10-13 MB [55]; Garage Center 83.8 MB [54]; car meet lot 86 MB [51]; Mosley 289 MB [52].
- (inference) Test plan: strmem at 4 viewpoints, toggle the resource and compare cl_drawfps, read server console for oversized and LOD-loss lines. [41][36]

## 9. Layout evidence (garage / car meet / mechanic maps)
- Garage Center MLO (rpscripts, resource garage_center, replaces downtown block dt1_20 + a road): same name as this project folder, probably the caller's own work; not counted. [54]
- Car Meet MLO (luky3d, free): Tuners meet as walk-in; access tunnel -> main rooms + garage door; entity sets (tyres, banners, extra lights, open/closed gates); audio occlusion; minimap. Comments: praise, no bug/FPS reports. [48]
- Car Meet Parking Lot (86.2 MB, 34 comments): complaints = empty (no cars/peds/tuning shop), garage door will not open, blocks another interior, one loading loop. [51]
- 204s Precision Motorwerks: 6 bays, 4 overhead doors, display area, locker room, customer loft, 2 rooftop helipads; static-lift and no-lift (scripted lifts) versions; 10-13 MB. [55]
- Drifty's Auto: 2 lifts, 2 work stations, 1 express station, paint booth, display platforms, reception, parts counter; gated parking, lot reworked for access, street lights; 4 rooms. [50]
- Sandy Mechanic: gated yard + back-lot haul access, 3 lifts, 5 roll-up doors, drift/0-100 test pad, detailing zone, lounge, boss office; lift exports, 16 doorlock rows. [56]
- Coastline Customs: showroom + workshop bays + outdoor bar/seating for meets; "clean portals"; no counts or reviews. Hayes Auto V2: four lifts, lot, signage, 3 locations. [49][61]
- Mosley's Auto Shop (289 MB, 4.02/5, 188 comments): collision lost in surrounding blocks (people fall through), odd ramp texture, vehicles spawn on street, map conflicts. [52]
- City Parking Garage (1.29 MB, 4.83/5 from 3 votes): invisible entry wall from vanilla hei_bh1_rd_6.ybn; one-way gate wall; objects vanish by camera angle; MLO conflict; asks for lifts/tools/waiting area. [53]
- Pattern (inference): praise goes to toggles, working doors, lifts, parking; complaints to vanilla-collision overlap, neighbour-map conflicts, empty lots; no comment I read mentions FPS or lighting.

## Not found
- Vanilla lodDist/childLodDist per level (read them from vanilla dt1_* ymaps in CodeWalker); occluder and portal limits/costs; entity count per ymap; BC7 handling; static-prop instancing cost; per-drawable light limits and shadow-light cost; GPU profiler for FiveM; FiveM source of the 16 MiB tiers.

## URLs (D=https://dekurwinator-mods.bitrix24.site  S=https://docs.sollumz.org  C=https://forum.cfx.re/t  M=https://www.gta5-mods.com)
[1] https://docs.fivem.net/docs/assets-manual/beginner-series/part-6/  [2] D/lods/  [3] D/ymap/  [4] D/flags/  [5] D/occlusions/
[6] D/portals/  [7] D/rooms/  [8] D/ytd/  [9] D/ydr  [10] https://raw.githubusercontent.com/dexyfex/CodeWalker/master/CodeWalker.Core/GameFiles/FileTypes/YmapFile.cs
[11] https://raw.githubusercontent.com/dexyfex/CodeWalker/master/CodeWalker/Rendering/Renderer.cs  [12] https://github.com/dexyfex/CodeWalker
[13] S/documentation/maps/entities.md  [14] S/documentation/maps/occluders.md  [15] S/documentation/maps/partitioning.md  [16] S/documentation/maps/lod-lights.md
[17] S/documentation/lighting-.ydr/light-flags.md  [18] S/documentation/archetype-definition.ytyp/archetype-flags.md  [19] S/documentation/texture-dictionaries.md
[20] S/support/faq.md  [21] S/2.5/support/faq  [22] S/tutorials/creating-static-collisions.md  [23] S/documentation/collisions.ybn.md
[24] S/tutorials/creating-interiors/create-ytyp.md  [25] S/tutorials/creating-interiors/collisions.md  [26] S/documentation/drawables.ydr/level-of-detail-lods-editing.md
[27] S/documentation/archetype-definition.ytyp.md  [28] S/documentation/maps/car-generators.md  [29] S/tutorials/creating-static-meshes.md
[30] https://vichomodding.gitbook.io/main/sollumz/sollum-objects/drawable  [31] C/virtual-physical-memory-for-assets/1689728  [32] C/virtual-physical-memory-for-assets/1689728/4
[33] C/how-to-optimize-texture-size-fixing-oversized-assets-bring-any-texture-dictionary-under-16-mb-physical-memory/1764640  [34] C/oversized-assets-can-and-will-lead-to-streaming-issues/1761205
[35] C/streaming-memory-on-fivem-server/2007070  [36] C/server-texture-loss/1667553  [37] C/lod-slod-texture-issues/5074672  [38] C/request-increase-building-poolsize-from-65000-to-75000/1943287
[39] C/help-two-custom-objects-embedded-with-collisions-but-only-one-loads/5301779  [40] https://github.com/citizenfx/fivem/issues/2799
[41] https://docs.fivem.net/docs/client-manual/console-commands/  [42] https://docs.fivem.net/docs/scripting-manual/debugging/using-profiler/
[43] https://www.adriancourreges.com/blog/2015/11/02/gta-v-graphics-study/  [44] https://www.adriancourreges.com/blog/2015/11/02/gta-v-graphics-study-part-2/
[45] M/misc/lodlightlimitpatch  [46] https://www.modding-forum.com/guide/1-lod-models/  [47] C/framerates-fire-trucks-and-fivem-why-most-fivem-servers-are-laggy-for-some-people/180778
[48] C/car-meet-mlo/5376265  [49] C/coastline-customs-garage-dealership-mlo-paid/5431237  [50] C/driftys-auto-performance/5334611
[51] M/pl/maps/car-meet-parking-lot-interior-mlo-fivem-sp  [52] M/maps/mosley-s-auto-shop-interior-sp-fivem  [53] M/maps/mlo-city-parking-garage-add-on-sp-fivem
[54] https://rpscripts.net/shop/garage-center-mlo/  [55] https://rpscripts.net/shop/204s-precision-motorwerks/  [56] https://prompt-studio.gitbook.io/prompt-studio/sandy-maps/sandy-mechanic
[57] https://www.nexusmods.com/gta5/mods/714 (403; snippet only)  [58] https://blog.tebex.io/how-to-create-a-custom-map-for-fivem/ (snippet only)
[59] https://vag.gg/threads/mlo-optimization.4563/ (403; snippet only)  [60] https://github.com/citizenfx/fivem/pull/2371 (snippet only)  [61] https://vertexmods.com/shop/hayes-auto-v2 (403; snippet only)
