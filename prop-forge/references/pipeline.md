# Pipeline

## Coordinate contract

| Item | Value |
| --- | --- |
| Units | meters, Z up |
| origin | X/Y center of the prop, lowest point at z = 0 (markers also sit at z = 0 and Lua raises them) |
| Front | faces -Y in Blender; if it faces backwards in game, add heading 180 in the spawn code; never rotate the mesh after it is wired into the system |
| object | a single mesh named like the file, no parent, transforms applied |
| collision boxes | separate `<id>_col_N` objects in collection `<id>_collision`, shown as wire, not rendered |
| metadata | custom property `prop_forge` on the mesh stores JSON (archetype, size, tris, budget, shader, lodDist) |

## Finish: palette or bake

**Palette (fast / shape testing).** Every face is mapped to the center of a color cell of a 256x256 texture (32 px cells, 64 cells) named `<set>_palette`. The whole set shares one file, colors are crisp, memory use very low; good for the first shape test round (`--no-render` or fast renders). Resulting materials: `<id>_diffuse` (`default.sps`, or `default_spec.sps` when `"glossy": true` is set) and `<id>_emissive` (`emissive.sps`)

**Bake + Cycles AO + Flood-Fill against black edges (`--bake 512` recommended for FiveM game work, smooth and crisp without blur; `--bake 1024` for extra-close showcase pieces).** smart UV project (`island_margin=0.012`, `margin=16`), then bake both diffuse color and **Cycles Ambient Occlusion (`distance=0.28m`)** blended into `<id>_atlas.png`, followed by **100% full-area Vectorized Flood-Fill Dilation** (no black `#000000` gap left between UV islands, preventing black bleeding/blurry images at distance when the GPU reads lower mipmaps). (Important: before baking `DIFFUSE`, temporarily set `Metallic = 0.0` on every material, otherwise `gold` and `metal` materials bake as dark brown/grey; and keep emissive faces at full 100% brightness, not darkened by AO.) With `"glossy": true` on, the script uses the **`default_spec.sps`** shader (setting `specularIntensityMult=0.48`, `specularFalloffMult=48.0`, `specularFresnel=0.88` in `export_prop.py`)

**Low-Poly Mode (`"low_poly": true`) & Sharp PCA DDS Codec (`dds_codec.py`).** Turn on `"low_poly": true` in `props.json` to cut triangles ~50% (bevel segments to 1, drop micro-bevels on parts <3.2 cm, lower metaball target tris, crease angle 50° so vinyl surfaces still curve smoothly). At export, `dds_codec.py` encodes with **PCA principal-axis + exact RGB565 Euclidean argmin**: opaque atlases use **`DXT1` (4 bpp)**, half the VRAM of DXT5 (PSNR ~32.5 dB, solid blocks locked to prevent carry overflow); transparent decals use **`DXT5` (8 bpp)** + RGB bleed around transparent edges + linear premultiplied-alpha mipmaps + unsharp preservation `0.20` on mips 1-3 so lettering and logos do not blur at mid range

**Shared `.ytd` for the whole set (`--shared-ytd <ชื่อ>` e.g. `1nfx_ext_tex`).** Pass `--max-res 512 --shared-ytd <name>` when running `export_prop.py --format native` to stop duplicate texture embedding in `.ydr` (`embedded = False`), pack all unique textures (e.g. 12 atlases + 2 logos = 14 entries) into one binary `<name>.ytd` file (`RSC7`) via `pmg8.TextureDictionary.export_rsc`, and set `texture_dictionary = <name>` with **`hd_texture_dist = lod_dist`** (`80-120 ม.`) in every `.ytyp` so the game does not drop mipmaps and blur too early. Cuts VRAM by up to ~90% and total download size ~65%

## AI decals

Art that cannot be modeled as geometry (graffiti logos, line-art mascot stickers, ATM screen): generate it as an image and apply it as a decal sheet:

1. Generate the image with `poster-forge`'s script (pick the image generator per `../poster-forge/references/tools.md`); ask for it on a flat green `#00FF00` background, crisp edges, no floor shadow
2. Cut the background with `../poster-forge/scripts/cutout.ps1` to a transparent PNG, resized to a power of two (256 or 512)
3. Put it in the spec's `decals` and rerun; each decal becomes material `<id>_decal_N` (`decal.sps` or `cutout.sps` at export)

Starter prompt (edit brand name and colors):

```text
Flat vector sticker logo for a toy brand called "GOO LAB": bubbly rounded letters in acid lime #C9F31D with a thick dark #221E28 outline, a round purple #8E2DE2 mascot head with X eyes and a tiny gold crown, slime drips under the letters, small 4-point sparkles. Centered, no text other than GOO LAB, no shadow, no gradient background, solid pure green #00FF00 background, crisp edges, 1:1.
```

Never ask AI to imitate someone else's logo or mascot, and never feed images from reference clips as `-Ref` when generating logos

## Collision

- Collision boxes come from parts marked `collide=True`, as world-bounds (axis aligned) boxes; enough for ordinary floor props
- Pieces players stand against (ATM cabinets, safes, tables) must have a collision box around the main body, otherwise players walk through and `PlaceObjectOnGroundProperly` places wrongly
- markers have no collision; also set `SetEntityCollision(entity, false, false)` in code
- **Collision boxes must be inside the piece, not around it.** Sollumz BVH already adds a 0.04 m margin. If the box is bigger than the mesh (round post 0.198 m but box 0.36 m; one box around a whole body with tapered cones and star points), players hit air and **black cracks appear floating in mid-air**: the game puts decals on the collision surface, not the mesh. Shrink boxes so their surface sits 1-2 cm below the curved surface, and leave tapers/points/ribbons out of the box (lesson from `billie_pinata` 2026-12-05)
- **Collision material and flags decide whether hits leave marks.** The default `PLASTIC` (86) without flags gets black cracks when hit with a baseball bat. For props players hit, stand on or bump often, use soft materials `CARPET_SOLID` (97) for bases/stages/posts, `CLOTH` (100) or `FOAM` (106) for soft bodies, and add flags `NO_DECAL` (+ `NO_PTFX` stops debris dust when hit, does not affect ptfx scripts play themselves), `NOT_COVER`, `NOT_CLIMBABLE` for posts/hanging parts, `NO_CAM_COLLISION` for pieces that should not push the camera. Keep the original `type_flags`/`include_flags` (`MAP_TYPE_WEAPON` + `WEAPON_TEST`), otherwise hits will not register
- `export_prop.py --collision` can only set the material name, not flags. Export with `--collision CARPET_SOLID`, then run `scripts/blender/patch_bounds.py` on the `.ydr` (without `--factory-startup`) to stamp material + flags on every bound separately by position with `--rules rules.json` (matched by center coordinates, not index order, which can change). The script reimports to check packed id, FVF and textures are unchanged, then prints `PATCH_BOUNDS_OK {...}`. Resulting packed values, e.g. `0x1110000061` = CARPET_SOLID + NO_DECAL|NO_PTFX|NOT_COVER, `0x1152000064` = CLOTH + NO_DECAL|NO_PTFX|NOT_CLIMBABLE|NOT_COVER|NO_CAM_COLLISION (`NO_DECAL` = bit 32 of the 64-bit material id)

```powershell
& 'C:\Tools\blender-4.2.3-windows-x64\blender.exe' -b -t 4 -P "$skill\scripts\blender\patch_bounds.py" -- --ydr work\stream\<id>.ydr --rules work\<id>\bounds_rules.json
```

## Checking floating parts, gaps and intersections

Check every time before shipping, especially multi-part props (stages, posts, decorations):

- Objects placed on a floor/stage (gift boxes, coins, clouds) must sink 5-7 mm, computed from the mesh's real lowest point against the floor's top surface, not from the origin (they once floated 4.5 mm-1.5 cm, invisible in Blender but visible in game)
- Post bases/plinths must sit fully on the stage, not overhang the edge; if they do, move the post in or reduce the base radius
- Ribbons/hanging cords: every top point must be embedded in the piece it hangs from, spreading out only at the bottom ends. Bunting needs a continuous rope linking every flag with rope ends embedded in posts. Hanging ropes need a loop/hook attached to the real beam, no gap
- Hollow shells (valances, layered edges) must close their bottom edge into the core, otherwise a black gap shows from a low eye level
- Parts spinning/swinging via `.ycd`: make the orbit symmetric (equal angular spacing), otherwise the whole prop's origin shifts; measure the minimum distance to posts/beams over every frame (target > 0.1 m)
- Render-check at least 5 views, including low eye level, rear, and the furthest swing frame

## LOD

- `lod_dist` in `report.json` (80 for small pieces, 120 for signs and tables) goes into the archetype's `lodDist` in ytyp
- Pieces repeated in many spots across the map (Garage signs, ATM) should have a mid LOD: duplicate the mesh, add Decimate (Collapse 0.4) and use it as Med LOD in Sollumz. If the game stutters near prop-dense spots, lower `lodDist` before lowering geometry

## Export (Sollumz)

`scripts/blender/export_prop.py` does all Sollumz work automatically from the `forge_prop.py` `.blend`:

1. Convert material textures to `.dds` with `scripts/blender/dds_codec.py` (PCA DXT1 4 bpp for opaque atlases / DXT5 8 bpp + RGB bleed + linear premultiplied-alpha mipmaps + unsharp mip 1-3 for transparent decals, size capped by `--max-res 512`), re-encoding every time from `.png`
2. Convert materials to Sollumz shaders per `prop_forge_shader` (`default.sps`, `default_spec.sps`, `emissive.sps`, `decal.sps`, `emissive_alpha.sps`), set `emissiveMultiplier = 1.6` for glowing materials, and with `--shared-ytd <name>` set `embedded = False` and pack all unique textures into one `<name>.ytd`
3. **Force-prepare `UVMap 0` + white `Color 1` `(255, 255, 255, 255)` (`prepare_mesh_attributes`):** Sollumz 2.9 (`vertex_buffer_builder.py`) reads only a UV named `"UVMap 0"` and a Vertex Color named `"Color 1"` (`BYTE_COLOR`, `CORNER`). Leaving Blender's default `"UVMap"` or having no `"Color 1"` gives a `.ydr` without `TEXTURE0` and `DIFFUSE`, so every prop renders pitch black in GTA V. After a `--format native` export the script immediately re-checks with PyMateria (`verify_native_ydr`) that every geometry has `TEXTURE0` + `DIFFUSE = 255` + embedded or shared texture refs
4. Merge `<id>_col_N` into a Bound Composite (GeometryBVH) with collision material `PLASTIC` (change with `--collision`), then parent into the Drawable as embedded collision
5. Convert the mesh into a Drawable named `<id>`; create ytyp `<id>` with archetype `<id>` (`lodDist` from `report.json`; `hdTextureDist = lodDist` when using `--shared-ytd` so the game does not lower resolution and blur; `textureDictionary = <shared_ytd>` or `<id>`)
6. Export with `sollumz.export_assets` (GEN8 for FiveM) one piece per separate process, then build `<shared_ytd>.ytd` with `pmg8.TextureDictionary.export_rsc` (if `--shared-ytd` is on)

```powershell
& 'C:\Tools\blender-4.2.3-windows-x64\blender.exe' -b -P "$skill\scripts\blender\export_prop.py" -- --blend work\build --out work\stream --format native --max-res 512 --shared-ytd 1nfx_ext_tex
```

Must run **without** `--factory-startup`, otherwise Sollumz does not load. Output per piece: `<id>.ydr` + `<id>.ytyp` (native) or `<id>.ydr.xml` + `<id>.ytyp.xml` + folder `<id>\` with `.dds` (cwxml). The `EXPORT {...}` line reports material, collision box count and written files, ending with `RESULT ok=<n> fail=<n>`

| `--format` | Requires | Produces |
| --- | --- | --- |
| `native` (default) | Sollumz + szio + PyMateria (Cfx.re add-on licensed with Take-Two/Rockstar; the owner must accept it themselves, the agent must not install it for them) | `.ydr` `.ytyp` binaries ready to stream |
| `cwxml` | Sollumz + szio | XML that must be imported into CodeWalker to convert to binary before streaming (FiveM cannot load `.xml`) |

State of this machine (2026-11-19): Sollumz 2.9.1 + szio 1.4.0 + PyMateria 0.2.1 installed on both Blender 4.2.3 and Steam 5.3 (the owner accepted the PyMateria license themselves), so `--format native` works. No CodeWalker yet

Things to know:

- Blender 4.2.3 crashes on exit after export (`EXCEPTION_ACCESS_VIOLATION` in `node_free_node`). Files are fully written before the crash, so the script flushes its output then exits with `os._exit`, and uses one process per piece. Never remove either
- ytyp is one file per prop (`<id>.ytyp`), like the existing `1nfx_prop`; add `data_file "DLC_ITYP_REQUEST"` one file at a time
- Recommended: use `--max-res 512 --shared-ytd <ชื่อ>` to pack all unique textures into one `.ytd` (e.g. 12 DXT1 512x512 atlases + 2 DXT5 512x256 logos = ~2.33 MB VRAM / ~1.31 MB on disk) instead of embedding duplicates in each `.ydr` (which costs ~24.7 MB VRAM). FiveM streams `stream/*.ytd` automatically with no special `data_file` in `fxmanifest.lua`
- Model names must not collide with any other prop on the whole server; search `resources` before naming

## Animation & Native `.ycd` (no CodeWalker needed)

When `"animate": true` is set in the `props.json` spec (set level or per piece):

1. **Rigging in `forge_prop.py`:** each moving part (e.g. `door`, `wheel`, `crown` on Safe; `mascot`, `streaks` on Marker; `lid`, `coins` on Loot Chest) goes into a bone group via `b.define_bone(name, pivot, parent)` + `with b.use_bone(name):`, bound as a Vertex Group with weight `1.0` (never `remove_doubles` across bone groups). After centering, it builds Armature `<id>_rig` (every bone points `+Y`, length `0.05m`, `roll=0`, so local axes match prop axes), binds it to the mesh with an `ARMATURE` modifier (no `root.parent`, so `validate_prop.py` passes 100%), and bakes per-frame keyframe Actions with continuous quaternion chaining (`dot >= 0`)
2. **No-sink/no-clip animation rule:** floating crowns (`crown_hover`) and floating mascots (`marker_spin`) must use an upward-only hover wave (`0.5 * (1 - cos(u * tau))`) so they never sink into the lid or crate; chest lids (`chest_lid`) must coordinate the closed angle with coin height (`chest_coins`) so coins do not poke through the lid
3. **Export as `.ydr` + `.ycd` + `.ytyp`:** `export_prop.py --format native` will:
   - Convert `<id>_rig` into a `sollumz_drawable` Armature, set `bone_properties.tag = 0, 1, ...` and enable all 9 DOF flags (`RotX..Z`, `TransX..Z`, `ScaleX..Z`); without DOF flags GTA V locks the bones still
   - Set in `.ytyp`: `clip_dictionary = <id>`, `flag10 = True` (`Has Anim (YCD)`), `flag20 = True` (`Auto Start Anim`), `flag30 = True` (`Use Ambient Scale`)
   - Build `CLIP_DICTIONARY` with 2 clips (`pack:/<id>.clip` for autoplay right at spawn and `pack:/idle.clip` for triggering via `PlayEntityAnim`), export `.ycd.xml` with Sollumz then immediately compile to binary `.ycd` (`RSC7 v46`, incl. `PageMap + 0x1010`) with `scripts/blender/ycd_rsc7.py`
4. **Animation preview render:** running `scripts/blender/render_anim_preview.py --build work\build --out work\previews --ffmpeg <ffmpeg.exe>` gives a looping GIF per piece + `animations_showcase.mp4` (H.264 `yuv420p` 1280x720 30fps) and an image of the safe door opening automatically
