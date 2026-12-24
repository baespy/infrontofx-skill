# Environment craft digest for custom outdoor maps (garage-center)
Rules are imperative; "check:" says how to verify. Units in metres unless stated. Tags map to the source list at the end.
Provenance: `snip` = number seen only in a search-result summary (page not fetched or blocked), verify before use. `derived` = my arithmetic on a cited table. `(rule of thumb, unsourced)` = no source found.

## 1. Order of work and stop conditions
- Run: brief, key art/layout, blockout, proxies, final assets, polish/set dressing; lighting is touched at every stage, not saved for last. [McGowan-stages]
- Sketch the layout first; set a coarse grid from player width; keep a scale figure and a gridded ground plane in the scene. [LDB-blockout]
- Decide in blockout only: massing (heavy/light), metrics (fits, too big/small), wayfinding (can a stranger find the exit). [LDB-blockout]
- Set walls to 150-200% of the figure height and entries/halls to at least 2x figure width; colour floors and walls differently. [LDB-blockout]
- Check: walk it with real gravity, collision and vehicle speed, never by flying the editor; expect the first playtest to fail and rebuild freely. [LDB-blockout]
- Block out with one shape language (flat horizontal edges = climbable/usable) and one colour language, in colours not one grey. [Shaver-blockmesh]
- Stop condition for blockout: layout and flow survived repeated playtests and changes would now get costly; hand to art only after several iterations. [LDB-blockout, Shaver-blockmesh]
- Pre-leave checks: scale vs human eye height, camera height, paths/sightlines/landmarks, parts too hard to traverse, early value read of focal points. [RMCAD-playbook, weak source]
- Time the route in blockout at your fastest vehicle speed; fix top speed before routes, or roads feel tight. [80lv-cities]
- Bethesda pass order: layout (rhythm/flow, test kits; skip lighting, clutter, optimisation) > gameplay > content complete (nothing temporary) > artist lighting/FX/clutter > final polish and optimise on target platform. [Burgess14]
- Art budget split: base art 60-70% of level time, detailing 20-30%, polish/optimise 10-20%; every area reaches "good enough" before any is polished further. [FB-phases]
- Keep the map playable at every stage; never leave bare collision next to finished art. [FB-phases]
- Detailing goes gradually across the whole level, not one corner finished at a time. [FB-phases]
- Optimisation last: test draw calls, overdraw, LOD, streaming; killers are transparent foliage cards, heavy shaders, many unique textures, bad LODs. [RMCAD-playbook, weak]
- Design occlusion into layout: corners of 90 degrees or less block sightlines [LDB-mass]; Source culls with areaportals and hint brushes, while detail brushes are excluded from visibility, so small detail geometry cannot be counted on to block sight. [Valve-VIS snip]

## 2. Reading a site and planning
- Treat every wall, stair and light as a wayfinding aid; start subtle, add obvious aids only where playtest shows people lost. [LDB-wayfind]
- Structure with Lynch's five: paths, edges, districts, nodes, landmarks; paths start/end at nodes, few dead ends, landmark beside a node. [GD-legibility]
- A landmark must be unique, memorable and useful for orientation; decorative dressing is not a landmark. [LDB-compo]
- Make landmarks visible from many vantage points and larger as the player progresses, confirming the route. [Shaver-blockmesh]
- Reveal: show the goal, route out of sight of it, show it again closer; arrival feels better than walking straight at it. [Unity-guide, Shaver-slides]
- Start the player facing the way to go with the path visible; people look where they move and rarely look up. [Unity-guide, LDB-wayfind]
- Make the intended route the brightest thing on screen; check: squint at a screenshot. [Rogers-Disney]
- Make unwanted routes visually bland (back doors, service areas) and hide low-value areas from the main flow. [Wienies]
- Sightline = open trajectory into another area, used only when it fits the goal; a vista before a complex arena; an approach leads to a vista. [LDB-compo]
- Lines (roads, pipes, fences) lead the eye only where the player has a choice; a one-exit corridor guides no one. [Unity-guide]
- Hub with spokes: the strongest landmark dominates traffic (about 70% of first-timers went to the Matterhorn); put new attractions away from entrances so queues do not block them. [Wienies]
- Gathering spots: framed squares, courtyards and nodes hold people; pass-through negative space does not. [Totten]
- Plazas fill when there is somewhere to sit (movable chairs, steps and ledges of the right size); a stimulus such as a performer or sculpture ("triangulation") makes strangers talk. [Whyte snip]
- Vehicle routes: landmarks first then connect them; every bend has a reason; 1-3 memorable long-range landmarks; clear junctions and corner exits; major roads never dead-end and small roads feed large ones. [WRC-rally, 80lv-cities]
- Do not let empty or unreachable areas look like entrances or secrets; make non-routes look uninviting. [FB-light, FB-story]

## 3. Scale and metrics (third-person, cars)
- Reference figure: Unreal capsule 0.60 x 1.76, eye 1.52; US real adult 0.51 x 1.75, eye 1.68. [LDB-metrics] A 0.5 x 0.5 x 1.8 cube is a common stand-in. [WoLD-scale]
- Door: game 1.10 x 2.20 (range 1.10-1.40 x 2.10-2.30, plus 0.10-0.20 frame) vs real 0.91 x 2.03, so about 1.2x wide and 1.08x tall. [LDB-metrics, WoLD-scale, derived]
- Hall minimum 1.50 and ceiling 3.00 vs real 1.22 and 2.44 (about 1.23x); wall thickness 0.20 vs 0.15; walls 3.0-4.0 high. [LDB-metrics, WoLD-scale, derived]
- Why bigger: camera clearance, safer collision/navigation, and true-scale rooms look cramped on screen; thin walls cause tunnelling and clipping. [GamesRadar snip, LDB-mass]
- Narrowest traversable gap at least 2 character widths so two NPCs pass; one common door-frame size across all kits. [Burgess13]
- Our lot sits inside vanilla streets: check any upscaling against neighbouring vanilla doors, kerbs and car size before enlarging (inference, unsourced). x.la says 1.3-2x indoors, 2-3x open plazas, but it is a weak source. [x.la-scale, weak]
- Stairs: game step 0.15 high x 0.25 deep vs real 0.18 x 0.28; 30-35 degree slope; landing every 12-16 steps; long stairs read as monumental. [LDB-metrics]
- Slopes: design kits for 30-45 degrees even if the AI can climb 60. [Burgess13] No in-game car-climb figure found; test by driving.
- Real ramps: floors with parking stalls at most 6.67% (prefer 5% or less); drive-only ramps 12-14% (Boise), up to 15% inside a building (Evanston); ends eased by half the grade change over at least 3 m; driveway grade change at most 8% (10% residential). [Boise-ramp, Evanston-ramp, TxDOT-driveway snip]
- Car size: AASHTO design car 2.13 x 5.79, min turning radius 7.3, inside radius 4.4. [AASHTO-P snip]
- Lanes: 3.0 urban (NACTO); arcade racing uses 1.6 car widths per lane, shoulder 50-75% of car width. [NACTO-lane snip, McMillan-arcade]
- Parking bay: perpendicular 2.4 x 4.8, off-street 2.6 x 4.8, parallel 2.0 x 6.0, add 0.5 beside a wall; 90-degree aisle about 6.6. [Surrey-bay, Vancouver-aisle snip]
- Kerb: 0.15 vertical, under 0.15 mountable, 0.10 or less to be driven over; pavement 12-15 cm comfortable. [TxDOT-curb snip, FilmStories-metrics]
- Enclosure: building height to road width about 1:1 feels urban, 5:1 claustrophobic, 1:6 formless. [FilmStories-metrics, secondary]
- Empty big spaces: vary altitude, alternate narrow/wide and detailed/sparse, add "picture spots" where a view opens. [Rogers-Disney, FB-compo]

## 4. Composition from eye height
- A level is the sum of many small compositions; compose from every likely viewing angle and player position. [Price-comp]
- One focal point (hero object) per area; too many points of interest and players run past. [Price-comp]
- Layers: foreground frames the focal point as near-silhouette (often forgotten in games); focal gets the most detail, light and colour; background muted and simpler. [GD-compo]
- Value first: view in grayscale, reduce to light/dark blobs; flat values fail to guide, random noisy values fail too. [FB-light]
- Put contrast where the eye should go and low contrast elsewhere; check: the highest-contrast spot is where the player should look. [FB-light]
- Colour share 60/30/10 (dominant/secondary/accent), accent spent sparingly. [itch-60-30-10, blog, guideline not standard] Accent colour = interactables (yellow/red). [80lv-TLOU]
- Gameplay objects use a different material and colour from decoration; decoration never shares gameplay colours. [FB-compo, FB-gameplay]
- Shape tiers: primary (silhouette) read first, then secondary, then tertiary; use large/medium/small in each; avoid long straight lines and 90-degree corners in big forms. [FB-compo, Dudley-dress]
- Facades: separate parts sized for people read as human scale; one large continuous monolith does not. [LDB-mass]
- Detail placement: alternate detailed and near-empty areas; place details unevenly, never on a grid or at even spacing. [FB-compo]
- Sparse surroundings make a landmark visible from afar; dense detail in dense realistic worlds hides it. [Shaver-nav]
- Depth: fade and desaturate distance, overlap layers; closer = more contrast; avoid long straight walls running at the camera. [GD-compo, FB-light, FB-compo]
- Economy: if removing an element does not weaken the picture, remove it; rule of thirds is hard with dynamic cameras. [Price-comp]

## 5. Modular kits and materials
- Every piece sits fully inside a footprint box; sub-kit footprints are multiples; snap grid is half the footprint; hallway kits tile on one axis, room kits on two. [Burgess13]
- One kit's example (not a standard): 3 m cubes, 1.5 m snap, 0.25 m trim subgrid, 0.125 m walls inset in the footprint. [IanLondon-kit]
- Pivot: ground plane centred by default; hinge or connection point for pipes/doors; decide early, later changes break hundreds of instances. [Burgess13, FB-blocks]
- Predetermine floor/wall thickness; stacked pieces sharing a plane z-fight; check: stacking test, loopback test, pillar test. [Burgess13]
- Keep kits lean; no patch-up pieces (half-length hall) that hide a footprint error. [Burgess13, 80lv-kits]
- Seams: include transition/border/trim pieces; inside corners need their own part, outside corners cap parts; keep joint-hiding trim slightly irregular. [FB-blocks, IanLondon-kit]
- Hide the grid: snap a rotated piece as its own origin, build a grid shell then add free pillars/balconies, cover odd joints with AO and lighting. [Burgess13]
- Texel density, third-person: 512 px/m (5.12 px/cm); first-person 1024; top-down 256 or less. [Maxon-TD] CryEngine aims for about 512 texels/m. [CE-TD snip]
- Consistency beats the number: keep density within about 25% across assets and scenes; no industry standard, it varies by studio. [UE-TD, IanLondon-kit]
- Stylised alternative: Trine uses 200 px/m, so 1k spans 5 m and 2k spans 10 m (walls 1k, terrain 2k). [FB-tile]
- Tiling textures: no large distinctive shapes, spread detail evenly, add real geometry so flat tiling does not look artificial. [FB-tile]
- Trim sheets: every strip tiles at least one way; avoid alpha blend; keep shapes rectangular; unique models get their own texture; no object-specific detail. [FB-tile, Roblox-art]
- Break big plain surfaces: vertex paint blending 3 materials, RGB masks (R dirt, G moss, B rust), edge-damage decal meshes, tiny scale variation. [80lv-evergreen]
- Repeated small props are noticed faster than repeated architecture; vary clutter, keep architecture separate from inhabitants. [Burgess13]

## 6. Set dressing with purpose
- Give every prop a reason: who uses it, what is the space's history, new or old, what caused the wear. [FB-story, Dudley-dress]
- Support a hero piece with mid-size items then many small ones; no lone hero, no field of equal small items. [Dudley-dress]
- Pile debris in clusters rather than spreading it evenly; group props by proximity. [Dudley-dress, Price-comp]
- Vary rotation, scale, flip and colour per placement; start from about 3 item types; stop when it feels enough. [Tuts-polish]
- Dressing looks random when it is evenly spaced, same size, same asset repeated nearby, or placed where it could not occur (plants without light or water). [FB-compo, Tuts-polish, 80lv-evergreen]
- Leave rest areas; if a space is too busy remove assets, do not add. [Dudley-dress, Tuts-polish]
- Build wear in layers, large form to small; give all assets the same dirt and dust level so the world reads as one. [Dudley-dress, 80lv-Tokyo]
- Do not dress with gameplay lookalikes (fake ledges, ladders, doors that cannot open) inside the play area. [FB-gameplay]
- Workshop cell: rolling tool cart at rear, wall shadow board, parts shelf beside the car, parts room near bays, staged cars outside between entry and bay doors, finished cars near customer exit. [Autoleap-shop]
- Workshop sizes (real, vendor sources): 2-post bay 7.6 wide x 7.6-9.1 deep, 3.4 between columns, 1.2 clear each side, ceiling 3.4-3.7 (4.3 pro), door at least 3.0 x 3.7. [Autoleap-shop] Floors slope 0.75-1 degree to separators. [Mohawk-fleet]
- Real garage visits as reference; vehicle parts as dressing. [Polycount-garage snip]
- Public garage: well-lit signs, colour-code levels; zone lighting (stairwells and exit lobbies brightest, then ramps and corners; units unclear). [Kitchener-garage snip]
- Car meet (event-planning sources, no game source): one-way marked aisles, about 1.2 m between rows, zoned show/spectator/vendor areas, warm string lights not harsh white flood. [TicketFairy snip, Gauge-meet snip, Charlotte-CC snip]

## 7. Lighting with dynamic time of day
- Light in passes: global, wayfinding, gameplay, detail/mood; start a pass in blockout; avoid late over-tweaking. [LDB-light]
- Give each light a visible fixture; one fixture may motivate several lights; use few artificial sources. [LDB-light, 80lv-Yue]
- Light entrances from the approach direction; major exits brighter, secondary routes dimmer; destination lit brighter than story props. [LDB-light, GD-hallways]
- Use the same light components for every time of day and change only values; keep sun/sky movable; night = ambient light plus moonlight. [80lv-lightstudy]
- Check: view day, dusk, night screenshots; routes and landmarks must read in each (inference from one-rig-all-hours rule). [80lv-lightstudy]
- Diffuse albedo mostly 50-100% brightness; dark albedo makes bounce faint and shadows too dark. [LDB-light]
- Warm light with cool shadows, warm key against blue sky bounce; hue is relative, each source has its own hue. [FB-light, 80lv-Yue]
- One saturated spot in a desaturated scene grabs attention; saturation everywhere overwhelms. [FB-light]
- Emissive vs real: signs as emissive geometry, street lamps as real spotlights. [80lv-Tokyo] In GTA V emissive goes to the irradiance map and night lights are added one by one, so emissive alone does not light neighbours (inference). [Courreges-GTAV]
- Avoid flat night: lit background haze with a clearer foreground, selective visibility, volumetric fog to show shafts, AO to define form. [80lv-Yue, 80lv-Tokyo]
- Bloom saturates lights; fog hides low-poly distant buildings (GTA V does this). [80lv-Tokyo, Courreges-GTAV]
- Cost: dynamic lights can overload; switch off shadows/reflections on lights that do not need them. [LDB-light]
- No bright lights where the player cannot go. [FB-gameplay]
- Streetlamp heights for placing light pools: 6 on local roads, 12 on boulevards; pool radius itself (rule of thumb, unsourced). [FilmStories-metrics, secondary]

## 8. Pre-release walk checklist
- Walk and drive in the game camera at eye height; free-cam hides what players see. [FB-gameplay, LDB-blockout]
- Collision equals art: undersized clips, oversized floats; no invisible walls; try walking into every prop. [FB-gameplay]
- Nothing temporary, missing or unaccounted for. [Burgess14]
- Squint, shrink or grayscale a screenshot: is the layout and first eye-catch what you intended? [FB-gameplay, FB-light]
- Foreground never hides the player, car or key elements; main-route entrances are never hidden. [FB-gameplay]
- Joins: coplanar faces, seams, pivot clipping seen from several angles. [Burgess13, Roblox-art]
- Tiling: look at the whole tile for one standout element; texel density same across neighbours. [Roblox-art, IanLondon-kit]
- Repetition: the same prop or piece nearby twice. [Tuts-polish, Burgess13]
- Assets: ngons, thickness/backfaces, LODs forced on and working. [FB-asset]
- Drive each route with roadside content present; props or plants near the road must not hurt readability. [WRC-rally]
- Before/after screenshots from identical cameras; never revert to a less-detailed stage. [FB-phases]
- Final list: naming, collision, LOD/streaming, shader cost, scale drift, seams, readability, contrast, target performance. [RMCAD-playbook, weak]

## Source conflicts (not silently resolved)
- Leading lines: LDB says no gaze evidence; Unity and Shaver use them. Use only where the player has a choice, playtest it. [LDB-compo vs Unity-guide, Shaver-blockmesh]
- Prospect-refuge: LDB calls it weak, prefers sightline plus cover; Whyte's plaza work stresses seating. [LDB-compo vs Whyte snip]
- Lighting timing: LDB, Frozenbyte and McGowan put a first pass early; Bethesda runs lighting/clutter late and artist-led. Do a value pass in blockout, final mood after dressing. [LDB-light, FB-phases, McGowan-stages vs Burgess14]
- Dressing density: Tuts+ says do not be stingy; Price and Frozenbyte say economy and empty areas. Use clusters plus rest areas. [Tuts-polish vs Price-comp, FB-compo]
- Texel density 200 vs 512 vs 1024 depends on style and camera; only consistency is agreed. [FB-tile, Maxon-TD, UE-TD]

## Could not find or reach
GTA V-specific metrics and texel density; in-game slope car limits; Gehl edge effect; a primary-source senior review checklist; night-flatness specifics; Naughty Dog/Blizzard/Valve talks beyond Shaver (paywalled); Polycount wiki and Beyond Extent (host refused/archive blocked); Dan Taylor only via blog notes [Taylor-notes] (low value for maps); Valve VIS pages 403; no panel-joint rule.

## Sources (tag = URL; base URLs shortened; snip = summary only)
Base LDB = https://book.leveldesignbook.com/process/ ; LDB-metrics=blockout/metrics, LDB-blockout=blockout, LDB-mass=blockout/massing, LDB-compo=blockout/massing/composition, LDB-wayfind=blockout/wayfinding, LDB-light=lighting
Base FB = https://wiki.frozenbyte.com/index.php/ ; FB-compo=Level_Art:_Composition, FB-light=Level_Art:_Color_and_Lighting, FB-story=Level_Art:_Environmental_Storytelling, FB-phases=Level_Art:_The_Level_Art_Phases, FB-gameplay=Level_Art:_Level_Art_Related_Gameplay_Issues, FB-tile=3D_Asset_Workflow:_Tile_Textures_and_Trimsheets, FB-blocks=3D_Asset_Workflow:_Blocksets, FB-asset=3D_Asset_Workflow:_Completed_asset_checklist
Base 80lv = https://80.lv/articles/ ; 80lv-kits=building-huge-open-worlds-modularity-kits-art-fatigue, 80lv-evergreen=concrete-evergreen-making-a-modular-scene-less-repetitive, Shaver-nav=dealing-with-navigation-players-behavior/, Shaver-blockmesh=blockmesh-tips-from-david-shaver/, 80lv-TLOU=see-how-level-design-lighting-helped-make-the-last-of-us-more-immersive, 80lv-cities=hidden-design-decisions-behind-believable-open-world-cities, McGowan-stages=the-stages-of-environment-art-in-gamedev, Dudley-dress=breathing-life-into-environments-tips-tricks/, 80lv-Yue=lighting-environments-tips-and-tricks, 80lv-Tokyo=tokyo-night-scene-in-unity-tips-and-tricks, 80lv-lightstudy=studying-lighting-in-games
Base GD = https://gamedeveloper.com/design/ ; Burgess13=skyrim-s-modular-approach-to-level-design, GD-compo=composition-in-level-design, GD-legibility=realism-and-legibility-in-open-world-level-design, WRC-rally=racing-level-design-the-rally-case, McMillan-arcade=feature-the-fundamentals-of-arcade-style-racing-track-design, GD-hallways=making-better-hallways, Totten=excerpts-from-an-architectural-approach-to-level-design
Price-comp https://www.gamedeveloper.com/art/applying-the-elements-of-design-and-principles-of-design-in-level-art
Burgess14 https://www.slideshare.net/JoelBurgess/3-10gdc2014-iterativeleveldesignprocess ; Shaver-slides https://www.slideshare.net/slideshow/dshaverinvisibleintuitiondirectorscutpptx/258716962
Unity-guide https://unity.com/blog/level-design-basics ; Rogers-Disney https://craphound.com/disneylandleveldesign.txt ; Wienies https://www.above-the-garage.com/wienies/
Taylor-notes https://sereynoldsgd.blogspot.com/2013/10/gdc-2013-10-principles-for-good-level.html ; WoLD-scale https://www.worldofleveldesign.com/categories/ue5/guide-to-scale-dimensions-proportions.php
Maxon-TD https://help.maxon.net/c4d/en-us/Content/html/Texel_Density.html.md ; UE-TD https://forums.unrealengine.com/t/textel-density-for-2048-texture-for-3rd-person-game/678150 ; CE-TD (snip) https://www.cryengine.com/docs/static/engines/cryengine-5/categories/23756816/pages/52199429
Roblox-art https://create.roblox.com/docs/tutorials/curriculums/environmental-art/develop-polished-assets ; IanLondon-kit https://ianlondon.github.io/posts/modular-level-kit-geometry ; x.la-scale https://x.la/metasites/docs/creator-toolbox/realistic-env-org
Courreges-GTAV https://www.adriancourreges.com/blog/2015/11/02/gta-v-graphics-study/ ; Tuts-polish https://code.tutsplus.com/how-to-polish-your-games-environments--cms-21012t ; itch-60-30-10 https://itch.io/blog/478705/a-short-recommendation-color-palettes-and-the-60-30-10-rule ; RMCAD-playbook https://www.rmcad.edu/blog/environment-artist-playbook-from-blockout-to-final-pass/
FilmStories-metrics https://filmstories.co.uk/features/making-cities-the-importance-of-size-scale-and-metrics/ ; Autoleap-shop https://autoleap.com/blog/auto-shop-layout-ideas-to-maximize-efficiency/ ; Mohawk-fleet https://fleetmaintenance.com/shop-operations/shop-management/article/21221394/mohawk-lifts-designing-your-shop ; Surrey-bay https://surreycc.gov.uk/land-planning-and-development/healthy-streets/requirements-and-guidance/section?id=10.4
AASHTO-P (snip; page 404 on fetch, casing from search result) https://chescoplanning.org/Municorner/MultiModal/28-Vehicle.cfm ; Vancouver-aisle (snip, 403) https://guidelines.vancouver.ca/bulletins/bulletin-parking-loading-design-supplement.pdf
Boise-ramp (snip) https://www.cityoflfp.gov/DocumentCenter/View/7697/Excerpts-from-Boise-Parking-Structure-Design-Guidelines ; Evanston-ramp (snip) https://cityofevanston.org/home/showpublisheddocument/2134/636164694930370000 ; Kitchener-garage (snip) https://www.kitchener.ca/media/fpgf0ttm/dsd_plan_ud_10_parking_structures.pdf
TxDOT-driveway (snip) https://www.txdot.gov/manuals/des/rdw/chapter-16-driveways/16-3-profiles.html ; TxDOT-curb (snip) https://www.txdot.gov/manuals/des/rdw/chapter-4--basic-design-criteria/4-10-cross-sectional-elements/4-10-12-curbs-and-curb-gutter.html ; NACTO-lane (snip, 403) https://nacto.org/publication/urban-street-design-guide/street-design-elements/lane-width/
Whyte (snip) https://www.themarginalian.org/2013/08/22/the-social-life-of-small-urban-spaces-whyte/ ; GamesRadar (snip) https://www.gamesradar.com/why-are-the-doors-so-big-in-video-games-some-developers-explain ; Valve-VIS (snip) https://developer.valvesoftware.com/wiki/Func_detail ; Polycount-garage (snip) https://polycount.com/discussion/comment/2805690/
Gauge-meet (snip) https://gaugemagazine.com/?p=42752 ; TicketFairy (snip) https://www.ticketfairy.com/blog/attendee-parking-lot-planning-for-festivals.md ; Charlotte-CC (snip) https://www.charlottemotorspeedway.com/documents/carsandcoffee_2025.pdf
