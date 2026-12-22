# Image-to-3D: generate an image, then model it into a prop

The third prop-forge path, used when a piece is an organic shape primitives cannot reach: plush mascots, figures sitting on cabinets, clouds, animal heads capping cabinets, chunky 3D logos, animal-shaped rides. Boxes/signs/plain cabinets are still modeled with `forge_prop.py` or `kawaii_studio.py` as before because they are crisper and lighter.

```text
Brief + brand palette
  -> 1. Concept sheet (image gen)                         3/4 view, white background, one piece, no floor
  -> 2. Image-to-3D (any service or local model)          .glb with texture
  -> 3. import_ai_prop.py (Blender 4.2.3 CLI)             fewer tris + new atlas bake + origin + collision
  -> 4. Live touch-up through Blender MCP (if needed)     separate moving parts, add emissive/decal
  -> 5. validate_prop.py -> export_prop.py -> 1nfx_prop    .ydr + .ytyp (+ .ycd) + shared .ytd
```

## Choosing a path

The owner models with Claude + Blender MCP and **does not use Tripo** (Tripo Bridge was removed from Blender 5.3 on 2026-11-23). There is no standing image-to-3D service; pick a path in this order every time:

| Level | Use when | Tool | Cost |
| --- | --- | --- | --- |
| A. Builder only | cabinets, signs, boxes, tables, posts and simple mascots (round head, bear, cloud, star, heart, lightning) | `forge_prop.py` / `kawaii_studio.py` | 0 |
| B. Hand-sculpt organics in Blender (main path for organic work) | full-body mascot or animal shapes the builders lack | Blender MCP: several ellipsoids + voxel remesh per the section "Hand-sculpting organics" | 0 |
| C. External image-to-3D service (only when the owner asks for it) | hero pieces B cannot reach, e.g. detailed diorama figures | any service exporting `.glb` -> `import_ai_prop.py` | per service; the owner signs up and enters the key themselves |
| D. Local model (option) | want unlimited image-to-3D without spending credits | Hunyuan3D-2 mini / TripoSR on the machine (RTX 5070 12 GB suffices for small models) | 0 but needs Python + PyTorch installed first; not installed yet |

Rules:

- Always model cabinets, signs, tables and boxes with a builder: crisper, lighter, recolorable. Do not send them to image-to-3D
- Make one full-body mascot per set and place it repeatedly on every piece with rotation, scale and half-body cuts. Do not model a new mascot per piece
- Check the concept image passes the criteria of step 1 before sending it down any path
- Alternate color sets are made by editing the atlas or palette, not regenerating
- Keep every source `.glb` in `work/<set>/ai/` and the central library `work/_library/ai/` for reuse across sets

## MCPs used

| MCP | Role | Status on this machine (2026-11-22) |
| --- | --- | --- |
| `blender` (Blender Foundation, 26 tools, `<home>\blender-mcp`) | controls live Blender 5.3: `execute_blender_code`, `get_objects_summary`, `render_viewport_to_path`, API manual search | installed in Claude Code |
| `fivem-mcp` | search natives, check `fxmanifest.lua`, review Lua when wiring the prop into a resource | installed (the project's `.mcp.json`) |
| `meshy` (`@meshy-ai/meshy-mcp-server`, official) | image-to-3D, multi-image-to-3D, remesh, retexture, rig, download into `meshy_output/` | **not installed**; needs Node >= 18 in PATH and an API key (Pro or higher) |
| poster-forge's image generator | concept sheets and decals | Claude cannot draw images itself; use the image generation script in `../poster-forge/references/tools.md` |

The minimum fully working setup is `blender` MCP + one image generator (paths A and B need no external service at all). If the owner chooses an image-to-3D service, download the `.glb` and put it in `work/<set>/ai/`; the Meshy MCP only lets the agent generate and download on its own

Add Meshy to the project's `.mcp.json` (or `claude mcp add`). The owner enters the key; the agent must never create accounts or write the key into a file in the repo:

```json
{
  "mcpServers": {
    "meshy": {
      "command": "cmd",
      "args": ["/c", "npx", "-y", "@meshy-ai/meshy-mcp-server"],
      "env": { "MESHY_API_KEY": "<your key>" }
    }
  }
}
```

## 1. Concept sheet

Rules for images image-to-3D reads well:

- One piece per image filling 80% of the frame, 3/4 front view, camera at chest height, not looking up or down
- Plain white or grey background: no floor, no cast shadow, no scenery, no other characters
- Soft light over the whole piece: no strong rim light, no bloom, no depth of field (shadows and light in the image get baked into the texture)
- Thick chubby shapes with rounded edges: no thin lines, wires, cables, single-sheet leaves or transparent things (these come out as mush; add them yourself in Blender)
- Leave lettering and logos on the prop as blank plates, then apply separately generated decals (AI 3D warps lettering every time)
- Moving parts (lid, arm, banknote, floating crown): generate as separate part images, or generate the open pose so the joint is clear

Starter prompt (edit the piece name, theme and hex colors):

```text
Single collectible vinyl toy prop, [ATM kiosk shaped like a candy shop with a striped awning and a plush bunny mascot hugging its side], chunky rounded proportions, thick soft bevels, smooth matte plastic with subtle gloss, pastel palette [#F7C6D9 pink, #FFF6EC cream, #F2B84B gold], blank sign plate with no text, three-quarter front view, eye-level camera, centered, full object visible, plain white background, soft even studio light, no ground shadow, no scene, no extra objects, no text, no watermark.
```

Generate the whole set with the same prompt skeleton, changing only the first bracket, so every piece shares one shape language and color set. With multi-image-to-3D, also generate back and side views with "same object, back view" from the first image

Never use frames from reference clips, photos of real toy products or copyrighted characters as image-to-3D input. Every piece must come from a newly generated concept with the server's own mascot and brand name

## 2. Image-to-3D

This machine has no `node`/`npx`/`uv` in PATH. To use the Meshy MCP, install Node LTS first and restart Claude Code after editing the config

### Default values for external services (path C)

| Setting | Value |
| --- | --- |
| Mode | image-to-3D from a single image, or multi-image when the back matters |
| Meshy | `ai_model: "latest"`, `texture_resolution: "2k"`, PBR on; if using `model_type: "smart-topology"` set `target_polycount` 15000-30000 |
| Polycount at generation | keep it detailed (30k-300k) and let `import_ai_prop.py` reduce; never let the service reduce to 3k because the bake becomes coarse |
| Pose | characters to rig yourself: A-pose; static statue characters: final pose directly |
| File format | `.glb` (textures embedded) |

Keep the source file in `work/<set>/ai/<id>.glb` with the concept image `work/<set>/concept/<id>.png`. Never overwrite

Check before accepting: mascot face not distorted, no holes, back not paper-flat, no base or floor attached. If it fails, fix the concept image and regenerate: always cheaper than repairing the mesh

## Hand-sculpting organics with Blender MCP (path B)

For every mascot and animal shape the builders lack. The result is a smooth vinyl-toy shape, which already matches the prop set style. Not suited to fur, wrinkled cloth or realistic human faces

**Step 0: try the builders first.** `kawaii_studio.py` has `billie_bear_plush`, `plush_cloud`, `plush_cloud_pillow`, `plush_star`, `plush_heart`, `plush_lightning`, `plush_pill`, `plush_sphere`, `plush_tube`, `plush_coin`, `plush_banknote`; `forge_prop.py` has `mascot`, `billie_bear`, `metaball_slime`, `slime_cap_mb`, `fat_drip`. If it can be assembled from these, finish on path A

**Step 1: break the concept image into blobs.** Claude looks at the concept image and writes the blob list as a table: part name, shape (sphere/capsule/ellipsoid), position, three-axis radius, color. One full-body mascot uses 14-22 blobs: head 1, cheeks 2, ears 2-4, torso 1, arms 2 (capsules), hands 2, legs 2, feet 2, tail 1, accessories 2-4. Toy proportions: head 45-55% of height, no neck, short chubby limbs

**Step 2: build the blobs as ellipsoids, then fuse with voxel remesh.** Via `execute_blender_code` (or CLI): use `bmesh.ops.create_uvsphere(radius=1, u_segments=24, v_segments=16)` per blob, then transform with `Translation @ Rotation @ Diagonal(rx, ry, rz)` from the table; the sizes match the table numbers exactly. Join all blobs into one mesh, set `mesh.remesh_voxel_size = 0.012` and `bpy.ops.object.voxel_remesh()`. Overlapping blobs fuse into one surface. Parts needing a smooth join (arm to body, ear to head) should sink into each other 30-40% of the radius; parts needing a sharp seam (hood and face, held items) stay separate objects, joined after surface smoothing

Do not use MetaBall objects for this: the resulting surface is about 0.575× smaller than `radius` (at `threshold = 0.6`), and `size_x/y/z` of `ELLIPSOID`/`CAPSULE` is not a direct scale, so ears detach from the head and arms get too long (tried 2026-11-23). Use metaballs only through the slime builders of `forge_prop.py` whose values are already tuned

**Step 3: smooth the surface.** `Smooth` modifier 8 iterations factor 0.5, then Decimate to 2,500-5,000 tris, `shade_smooth`. Never open Sculpt mode through MCP (brush strokes need a real viewport and cannot be reproduced); use only modifiers and `bmesh`

Starter table for a 1.2 m standing rabbit mascot (position, x/y/z radius, tilt around Y), tried and readable in 4,000 tris; scale the whole table to the height you want:

| Part | Position | Radius | Tilt |
| --- | --- | --- | --- |
| Head | 0, 0, 0.66 | 0.30, 0.28, 0.27 | 0 |
| Body | 0, 0, 0.27 | 0.21, 0.18, 0.22 | 0 |
| Arms | ±0.22, 0, 0.30 | 0.07, 0.07, 0.13 | ±40 |
| Feet | ±0.10, -0.03, 0.06 | 0.09, 0.11, 0.06 | 0 |
| Ears | ±0.13, 0, 1.02 | 0.07, 0.05, 0.20 | ±8 |
| Tail | 0, 0.19, 0.22 | 0.07, 0.07, 0.07 | 0 |

**Step 4: face and details.** Eyes, mouth, blush, nose, shirt pattern: make as thin domed geometry (`decal_disc` / flattened sphere sunk 1-2 mm) or generated PNG decals per `pipeline.md`. Eyes must be at least one truly raised layer so they sparkle when rotating

**Step 5: coloring.** Point every part's UV at a color cell in the set palette (`<set>_palette` or the master palette of `kawaii_studio.py`) per the colors in the step 1 table. No new texture bake, so it matches the cabinets immediately and adds 0 VRAM

**Step 6: check against the concept.** Render front, side, 3/4 with `render_viewport_to_path` and compare with the concept image every round; edit the blob table and rerun steps 2-3 until the silhouette matches. Once it passes, move the code into a new method in `kawaii_studio.py` (e.g. `bunny_plush`) so the next set can call it without resculpting

Starter prompt for Claude:

```text
ใช้ skill prop-forge อ่าน references/image-to-3d.md หัวข้อ "Hand-sculpting organics with Blender MCP (path B)" แล้วปั้นมาสคอตตามรูป work/<set>/concept/<id>.png ด้วย Blender MCP: เขียนตารางก้อนก่อน สร้างทรงรีแล้วหลอมด้วย voxel remesh เกลาด้วย smooth+decimate ลงสีด้วย palette ของชุด เรนเดอร์ 3 มุมเทียบ concept ทุกรอบ งบ 4,000 tris ห้ามใช้ Sculpt mode
```

### Option D: image-to-3D on this machine

This machine has an RTX 5070 12 GB + 31 GB RAM and can run small open models (Hunyuan3D-2 mini or TripoSR). Results are coarser than paid services but unlimited. Output files go into `import_ai_prop.py` exactly the same way. Not installed: needs Python 3.10+, a PyTorch version supporting 50-series cards and several GB of model weights. Install only when the owner asks

## 3. import_ai_prop.py

```powershell
& 'C:\Tools\blender-4.2.3-windows-x64\blender.exe' -b --factory-startup -P "$skill\scripts\blender\import_ai_prop.py" -- --src work\ai\bunny_atm.glb --id 1nfx_brand_atm --out work\build --height 1.9 --tris 6000 --bake 1024 --glossy
```

| Option | Meaning | Default |
| --- | --- | --- |
| `--height` / `--width` | real size in meters (Z height or X width), give one of them | height 1.6 |
| `--tris` | triangle budget after reduction | 6000 |
| `--bake` | atlas size (256-2048 power of two) | 1024 |
| `--yaw` | rotate around Z (degrees) so the face points -Y | 0 |
| `--rot x,y,z` | extra rotation when the model lies flat or upside down | 0,0,0 |
| `--strip-islands` | delete loose debris smaller than this fraction of the largest piece (by diagonal), 0 = off | 0.04 |
| `--ao` | weight of baked AO blended into color 0-1 | 0.45 |
| `--glossy` | use `default_spec.sps` glossy vinyl surface | off |
| `--colliders` | number of collision boxes stacked by height, 0 = no collision (marker) | 3 |
| `--lod-dist` | `lodDist` in ytyp | 100 |

Produces `<id>.blend`, `<id>_atlas.png`, `<id>_preview.png`, `<id>_import.json`. What the script does: joins meshes, merges duplicate points then deletes debris, scales and centers on floor z = 0, weld + decimate, new smart UV, bakes color from the detailed model into a single atlas (sets Metallic = 0 before baking to avoid dark colors), blends AO, fills atlas empty space with the average color to prevent black edges, creates `<id>_col_N` collision boxes, writes `prop_forge` metadata

Recommended budgets:

| Piece | tris | atlas |
| --- | --- | --- |
| marker / small floating item (< 0.6 m) | 1,500-3,000 | 512 |
| standing mascot, box, safe (0.6-1.4 m) | 3,000-6,000 | 1024 |
| ATM, claw machine, ride (1.4-2.4 m) | 6,000-9,000 | 1024 |
| craft table, bus stop sign, arch (> 2.4 m) | 9,000-14,000 | two 1024 (body and sign separate) |

Always open `<id>_preview.png`. If the mascot face is dented, raise `--tris` by 1,500 at a time before raising the atlas size. If `atlas_coverage` in `_import.json` is below 0.6, the piece has too many tiny UV islands: raise `--weld` to 0.001

## 4. Finishing in Blender 5.3 via MCP

Do only what is necessary, and record it in `source/manual-edits.md`:

- **Signs and screens:** cut off the blank sign face, add a decal sheet (`<id>_decal_0`, `decal.sps`) from the separately generated logo per `pipeline.md`
- **Glowing parts:** select light/screen/neon faces, split into material `<id>_emissive` (`prop_forge_shader = "emissive.sps"`) pointing at the same texture; no more than 4 materials per piece
- **Moving parts:** split with `mesh.separate` by island (lid, arm, banknote, crown), then fill the holes left by splitting. Rig per the `.ycd` rules in `pipeline.md` (bone points +Y length 0.05, vertex group weight 1.0, Action baked per frame). Add `meta["anim"]` for `validate_prop.py` to check
- **Collision boxes:** automatic boxes are stacked by height. If the piece has an overhanging roof or a table with legs, delete them and place boxes yourself only where players actually collide
- **Med LOD:** for pieces repeated across the map, duplicate then Decimate 0.4 as the mid LOD

Files saved from 5.3 cannot be opened by the 4.2.3 CLI: validate and export in 5.3, or send back as `.glb` per `blender-live.md`

## 5. Validate and export

```powershell
& $blender -b --factory-startup -P "$skill\scripts\blender\validate_prop.py" -- --blend work\build
& $blender -b -P "$skill\scripts\blender\export_prop.py" -- --blend work\build --out work\stream --format native --max-res 1024 --shared-ytd 1nfx_brand_tex
```

Must get `RESULT fail=0 warn=0` before export, then wire into the server per `integration.md`

## Acceptance criteria for AI-made pieces

- Instantly readable from 5 meters and matches the other pieces (same color, shape, rounding)
- No shading baked onto the wrong side (one side permanently bright, one dark); if present, regenerate the concept with flat light
- No warped AI lettering left; all lettering is decals
- No one else's name, logo or character
- Flat base: sits on the ground without floating or sinking; players can stand against it without clipping
- The whole set's textures fit in a single `.ytd`, no more than 12 MB

## What has been proven

- 2026-11-22: `import_ai_prop.py` on a 252k tris test GLB (material Metallic 0.8 + 1 loose debris) -> 4,999 tris, atlas 512, 3 collision boxes, `validate_prop.py` `fail=0 warn=0`, `export_prop.py --format native` gave `.ydr` + `.ytyp`, passing `verify_native_ydr`. Not yet tried with files from a real image-to-3D service, and not tried in game
- 2026-11-23: path B, 9 ellipsoids + voxel remesh 0.012 + smooth 8 iterations + decimate on headless Blender 4.2.3 gave a 1.21 m rabbit mascot, 4,000 tris, readable silhouette. Not yet colored, faced or exported
