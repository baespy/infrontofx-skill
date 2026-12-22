# Tools and steps (full text)

The original intro, step list, commands, script options and tool catalog, moved here from `SKILL.md` on 2026-11-24. `SKILL.md` keeps the short Quick path. Machine paths are written as `<blender-4.2.3>` and `<project>`.

## Original intro

Build a server's own prop set where every piece looks like one brand (same colors, mascot, crown, dripping slime, sticker lettering) from a single JSON spec file, producing `.blend` per piece, preview images, a palette texture for the whole set, collision boxes and a tris report. Every piece is built from beveled primitives merged into a single mesh, origin at floor center, front facing -Y, units in meters

The direction the owner wants was extracted from the owner's reference clips (2026-11-11) and is described in text in `references/style-toybrand.md`; the usable target images are our own work in `references/targets/` (GOO LAB sample set). No images from the clips are in the skill

## Original step list

1. **Take the brief & generate Concept Art before modeling (V11 Concept-First):** define the set name (`set` starting with `1nfx_`), brand, main palette and prop list, then first generate a 3/4 Pop-Mart / Vinyl Toy concept image of every piece (check it against the server's official logo and mascot, 100% match) as a 1:1 reference for the 3D modeler and QA. Never copy anyone else's name, logo or mascot
2. **Pick the modeling tool:**
   - **Street vinyl / JSON spec work (`vinyl_toy`):** copy `templates/prop-spec.example.json` to `<งาน>/source/props.json` then run `scripts/blender/forge_prop.py`
   - **Kawaii / pop-art crisp Low-Poly work + high-resolution Pure Quad-Flow 4-house mascots + 3D architecture without flat signs (`kawaii_studio.py` V18 + `billie_v7_assets.py`, recommended for Kawaii / Billie School themes):** write per-piece modeling scripts with `KawaiiBuilder(..., low_poly=True)` in `scripts/blender/kawaii_studio.py` together with the Quad-Flow model library in `scripts/blender/billie_v7_assets.py`. Cabinet bodies/tools use the **Anti-Playdough Crisp Engine** (`crease_deg=32.0`, Matte Collectible Vinyl `spec_int=0.05–0.09` against jelly-like shading in GTA V sunlight + Crevice Vertex AO `Color 1`); organic parts carry `organic_smooth=True` (`68°`), with **high-resolution Pure Quad-Flow mascots faithful to the source, 4 houses 1:1** (`brown` Bear, `pink` Lop-Bunny + 2 braids, `skyblue` Floppy-Puppy + red-blue collar + 5-point star, `grey` Monster-Kitty + 2 white fangs + tiger stripes; human ears showing beside the cheeks, 3 fluffy bang curls + 2 four-leaf clover clips, pink paw pads + modeled fingers in all 3 poses `full` `3,648–4,472t` / `peek` `2,648–3,208t` / `head` `2,248–3,000t`), V8 anime face sheet `1024x1024` (`assets/mascots/billie_faces_v8.png`, `512x512` per house, big sparkly eyes + soft pink nose + bang shadow), Micro-Fleece plush palette (`billie_master_pal.png`), single-piece Cumulus clouds (`add_sculpted_cloud_v7`), and a gimmick/3D architecture library without flat stickers (café awning, koi lantern, 3D medals, coiled hose, croissant, 18 tools), helping cut `billie_prop_tex.ytd` to just **5 textures (`212 KB` / VRAM `2.21 MB`)**!
   - **Organic work from images (Image-to-3D: full-body mascots, figures on bases, clouds, 3D logos, animal-shaped cabinets):** follow `references/image-to-3d.md`. The owner does not use Tripo and there is no standing image-to-3D service; the default is hand-sculpting organics with Blender MCP (several ellipsoids + voxel remesh + palette) per the section "Hand-sculpting organics with Blender MCP (path B)" in that file. Use an external image-to-3D service only when the owner asks, generating a single-piece white-background concept sheet -> `.glb` -> `scripts/blender/import_ai_prop.py` (reduce tris + bake new atlas + origin + collision boxes to pass the same contract as other paths). Studio-grade sets mix both paths: bodies from builders, mascots and crowns from the organic path
3. **First modeling pass and visual check against Concept:** open every piece's `<id>_preview.png` side by side with the Concept Art and the "look criteria" in `references/style-toybrand.md`. Never ship stiff boxy shapes, stuck-on ball faces, clipped ears/warped frames or pieces dented by decimation
4. **Fix until it fits:** polish proportions/light/star position/ears/awnings/edges on every piece until it passes the cuteness criteria within the low-poly budget (`2,400-4,800` tris) without auto-decimate, then render `lineup.png` (`2400x1200`) with all pieces
5. **Special patterns (if any):** use `prepare_billie_art_v4()` / `ART_UV_V4` / `make_text_banner(..., width=1024, height=512)` / `v4_art_panel()` / `v4_art_medallion()` / `decal_disc()` / `decal_region()` / `billie_logo_badge()` of `kawaii_studio.py` (generates TitanOne font signs + pop-art halftone with 100% smooth sticker edges inside Blender using NumPy, no PIL install needed), or generate transparent PNGs per `references/pipeline.md`
6. **Check the contract:** run `scripts/blender/validate_prop.py` until every file gives `fail=0 warn=0`
7. **Export:** run `scripts/blender/export_prop.py` (without `--factory-startup`) with `--format native --max-res 1024 --shared-ytd <ชื่อ>_tex` (or `--max-res 512` for VRAM-focused sets), giving `.ydr` + `.ytyp` + `.ycd` + one shared `.ytd` file with automatic PyMateria FVF check (note: PyMateria is licensed with Take-Two/Rockstar; never install it on the owner's behalf)
8. **Wire into the server:** follow `references/integration.md` (stream, `data_file "DLC_ITYP_REQUEST"`, spawn code that releases memory). Back up files before editing a real resource every time
9. **Report:** tell the owner clearly what has been checked and what has not been tried in game

## Commands and options

```powershell
$blender = '<blender-4.2.3>\blender.exe'
$skill   = '<project>\.claude\skills\infrontofx\prop-forge'
& $blender -b --factory-startup -P "$skill\scripts\blender\forge_prop.py" -- --spec work\source\props.json --out work\build --lineup
& $blender -b --factory-startup -P "$skill\scripts\blender\forge_prop.py" -- --spec work\source\props.json --out work\build --only 1nfx_goo_atm
& $blender -b --factory-startup -P "$skill\scripts\blender\validate_prop.py" -- --blend work\build
```

Options of `forge_prop.py`: `--only id1,id2` builds only given pieces; `--lineup` renders all pieces side by side; `--bake 512` (recommended for real game work: fast + smooth + sharp without blur thanks to flood-fill, 0% black edges) or `--bake 1024`; set `"low_poly": true` in the spec to cut tris ~50% while keeping smooth-shaded glossy vinyl; `--no-render` no render; `--samples 24`; `--list` lists archetypes and color roles. A full 12-piece set takes about half a minute

Options of `export_prop.py`: `--format native` (default), `--max-res 512` (resize and encode DDS with PCA DXT1 for opaque atlases / DXT5 + RGB bleed + unsharp mip for transparent decals), `--shared-ytd <ชื่อ>` (e.g. `1nfx_ext_tex` packs all unique textures into one `.ytd` file, ~90% less VRAM, and sets `hdTextureDist = lodDist` so the game does not lower resolution and blur)

## Tools

| File | Role |
| --- | --- |
| `scripts/blender/forge_prop.py` | builds props from the JSON spec: **15 archetype** (`sign_post`, `parking`, `kiosk_sign`, `atm`, `safe`, `crate`, `chest`, `workbench`, `mascot_marker`, `airdrop`, `powerbox`, `redbox`, `waterpipe`, `gachapon`, `washmoney`) with modes `"style": "vinyl_toy"` and `"style": "kawaii_billie"`, bone rigging + animation (`"animate": true`), mesh merge, debris cleanup, decals, collision boxes, preview, lineup, `report.json` |
| `scripts/blender/kawaii_studio.py` | **V17 Dual-Threshold (`32°` Hard / `68°` Organic) Matte Vinyl + Anti-Playdough Studio Engine (`KawaiiBuilder`, `low_poly=True` default)** for Pop-Mart / Billie School collections: separates smoothing of organic parts (`organic_smooth=True`, `68°`) from architectural edges (`32°`), Matte Collectible Vinyl specular (`spec_int=0.05–0.09`) against jelly-like shading under GTA V sun, supports `kind="mochi_face"` (`9×8` bulged cheek dome mapped 1:1 to `billie_faces_v7.png`), Shared Master Palette `1024x1024` (Row 1 warm tones + Row 2 4-house colors and small items), car `plush_car()` V15, `.ycd` rig and `render_lineup` |
| `scripts/blender/billie_v7_assets.py` | **V17 Pure Quad-Flow 4-House Mascot, Seamless Cloud & 18 Crisp Mini-Prop Library**: models 4 house mascots (`brown`, `pink`, `skyblue`, `grey`) × 3 poses (`full`, `head`, `peek`) from true Quad Loft/Lathe (100% free of Voxel-Decimate mush) + seamless single-piece Cumulus cloud (`add_sculpted_cloud_v7`) + 18 crisp 3D mini items/tools/gimmicks (paint bottle, nut box, tape dispenser, pencil cup, claw hammer, wrench, screwdriver, toolbox, bench vise, bubble milk tea, donut, gift bag, laundry detergent gallon, traffic cone, pipe wrench, water drop, coin and gem pile) |
| `scripts/blender/import_ai_prop.py` | converts AI models (`.glb`/`.gltf`/`.fbx`/`.obj`) into `.blend` props per the contract: merge mesh, delete loose debris, scale to meters and place at floor center, weld + decimate to budget `--tris`, smart UV + bake color and AO into a single atlas (`--bake`), fill empty space against black edges, stacked collision boxes by height (`--colliders`), `prop_forge` metadata, preview |
| `scripts/blender/validate_prop.py` | checks `.blend` per file or whole folder: name, transform, origin at floor, size, tris vs budget, NaN, broken triangles, UV, materials, power-of-two textures, collision boxes, bone rig/vertex group/keyframes (when animated), orphans. Works headless and in live Blender via MCP |
| `scripts/blender/export_prop.py` | uses Sollumz to convert `.blend` into a Drawable (static or bone-rigged Armature) + forces `UVMap 0` and white `Color 1` (255) + embedded collision + ytyp (sets `clipDictionary`, `flag10`/`flag20`/`flag30`, `textureDictionary` and `hdTextureDist = lodDist` automatically) + `.ycd` binary (`--format native`) or `.ycd.xml` (`cwxml`) + one shared `.ytd` file with `--shared-ytd <name>` and automatic PyMateria FVF check after export |
| `scripts/blender/dds_codec.py` | vectorized PCA DXT1 (BC1, 4 bpp) / DXT5 (BC3, 8 bpp) DDS encoder with linear premultiplied-alpha mipmaps, RGB bleed against black edges and unsharp mip levels 1-3 for sharp images without blur and maximum VRAM savings |
| `scripts/blender/ycd_rsc7.py` | pure Python `.ycd` binary (`RSC7 v46`) compiler/decompiler converting Sollumz `.ycd.xml` into FiveM-streamable `.ycd` without the CodeWalker GUI (includes a round-trip checker) |
| `scripts/blender/render_anim_preview.py` | renders animation previews from rigged `.blend` as looping GIFs and an H.264 MP4 video with all shots (Lineup, Airdrop, Power Box, Safe open-close, Marker spinning over Stash, Loot Chest) |
| `templates/prop-spec.example.json` | the complete 9-piece GOO LAB sample set spec |
| `assets/fonts/` | OFL fonts (Titan One, Russo One) for lettering on props |

Uses only Blender 4.2.3 (`<blender-4.2.3>\blender.exe`); no add-on or separate Python needed for modeling and checking. Sollumz is used only at export

## Original reading table

| Task | Read |
| --- | --- |
| art direction, color, proportion, patterns, composition rules, look criteria, V5 Vinyl Toy-Brand mode, extracting a new style from images/clips | `references/style-toybrand.md` |
| generate an image then model a prop: required MCPs, concept sheet prompt, image-to-3D settings, `import_ai_prop.py`, tris/atlas budgets, splitting moving parts | `references/image-to-3d.md` |
| breakdown of 8 studio-grade brand-theme prop sets (2026-11-22): standard piece list, 5 shape languages, per-piece composition recipes, animation, pre-ship checklist | `references/showcase-study.md` |
| all 11 archetypes, sizes, parameters, tris budgets, spec schema and how to add a new archetype | `references/archetypes.md` |
| coordinate contract, palette vs bake, AI decals, collision, LOD, Sollumz export, ytyp | `references/pipeline.md` |
| modeling via Blender MCP, .blend files 4.2 vs 5.3, working with other agents | `references/blender-live.md` |
| fxmanifest, stream file names, spawn code, spinning/floating markers, in-game QA | `references/integration.md` |
| target images of the sample set | `references/targets/` |
| need designer-toy smooth surfaces: puffy shapes, filleted merges, puffy letters/signs, slime drips, organic things (this folder's builders give boxy shapes with thin bevels) | infrontofx's `sculpt-forge` skill (file `sculpt-forge/SKILL.md` in the parent folder); results pass `scripts/blender/validate_prop.py` and export with this folder's `scripts/blender/export_prop.py` directly |

## Original hard rules

**Originals.** Reference clips belong to other servers or creators; use them only for style direction. Never feed clip frames, photos of real toys or copyrighted characters into image-to-3D. Never use their brand name, logo, mascot or textures. Every set must carry our own brand name in the spec; never put real trademarks on a prop

**Coordinate contract.** A single mesh named like the file (`[a-z0-9_]`), transforms applied, lowest point at z = 0 centered in X/Y, front facing -Y, meters, collision boxes named `<id>_col_N` (markers have none). Never change the name or origin after wiring into the server

**Budgets.** tris within the budget in `references/archetypes.md`, no more than 4 materials (diffuse, emissive, decal), power-of-two textures no larger than 2048, the whole set shares one palette file. Details smaller than 2 cm go in as decals, not geometry

**System files.** Never touch a resource with `.fxap`. Editing `fxmanifest.lua`, other resources' config and restarting the server require a file backup first and the owner's confirmation

**Working together.** One prop set, one agent; two agents must never send commands to the same live Blender at once

**Report truthfully.** `RESULT fail=0` means the `.blend` file structure passes the contract. Preview images are Eevee renders, not in-game images. Until the owner exports and sees it in game themselves, say it is not tested in game. When the owner reports in-game results, record them under "What has been proven" in `references/integration.md`

## Original code style

Lua you add (spawn, interaction) must follow `infrontofx` in the pack's top-level `SKILL.md`: OOP module table, no comments, no file-level `local function`, 4 spaces, double quotes, trailing comma, use `lib.spawn.pointProp` of `1nfx_lib`
