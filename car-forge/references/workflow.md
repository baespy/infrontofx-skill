# Car workflow in full

The long version of `car-forge/SKILL.md`: calibration, editing, building, liveries on the UV template, what has to be right before a car reaches a server. Commands run from the pack root.

**Calibrate the harness once per donor car.** Game cars themselves overlap tyre and body at full lock, so absolute thresholds would fail every one of them. Measure the donor and compare against it:

```bash
node scripts/pipeline.mjs car car_harness "$CAR_VANILLA/comet2.yft" "$CAR_VANILLA/meta/handling.meta" calib-comet2.json --handling-name COMET
```

## Edit an existing car

`scripts/car_edit.py` shows three kinds of edit on one car (geometry added to a part and skinned to its bone, a material moved to the secondary paint layer, a part's medium and low LOD rebuilt). Copy it, change the edits, keep the manifest. Check with:

```bash
node scripts/pipeline.mjs car edit_check <car> <work dir> [paint r,g,b]
```

It exports (Sollumz native and CodeWalker XML, with the link patch on), reads the binary back with CodeWalker (`carsurvey.py`, `survey_diff.py` against the game file: only the intended changes may differ; `link_check.py --tol 0.05`) and with Sollumz (`carrender.py`), and renders before and after. Look at the renders yourself.

## Build a new car

1. The body shape is `carshape.DEFAULT_PROFILE` (width, floor, belt line, roof and glass width as control points along the car) or a `profile` in the spec. 21 stations by 11 section points make the cage; faces carry the part (bonnet, doors, boot, bumpers, glass, each light) and a trim flag. Preview a cage fast: `node scripts/pipeline.mjs car shape_preview 2 <out dir> [spec.json]`.
2. Write a spec and build (about 60 s):

```json
{"name": "mycar", "donor": "<CAR_VANILLA>/comet2.yft.xml", "out": "<work>/build",
 "profile": {"w": [], "zb": [], "zbelt": [], "ztop": [], "wtop": []}}
```

(leave `profile` out to use the default shape)

```bash
node scripts/pipeline.mjs car car_build spec.json
node scripts/pipeline.mjs car car_textures <name> <tex dir>            # <name>_interior + <name>_lights -> <name>.ytd, read back
node scripts/pipeline.mjs car car_finish <build> <name> <tex dir>/<name>.ytd <out> comet2 COMET calib-comet2.json [paint] --drop-flag FLAG_BOOT_IN_FRONT
```

The donor gives conventions only: bone names, tags and flags, joint limits, physics group values, collision materials, masses, generic vehshare materials. Every mesh and bound is new and donor meshes are deleted. LODs: very high (subsurf 2 plus thickness, goes to `_hi.yft`), high (subsurf 1), medium (cage plus thickness), low (cage), very low (decimated). `"detail_set": 2` in the spec (example `data/spec-detail2.json`) adds recessed slim lamps, grille, intakes, diffuser, arch lips, a dished wheel, dark rear quarter glass, a narrower bonnet and wheel wells with steering room (worst steer overlap 474 to 121 pairs; comet2 has 238). `guard_arch_clearance()` refuses a profile whose fender or bonnet sits inside the wheel-arch cutter.

3. `car_finish.sh` exits 0 only when the harness has no FAIL: CodeWalker re-save with geometries split at 5000 vertices (trap T5), resource pack (`car_pack.py`: metas from the donor's real entries with names changed, `0_default_modkit`, txd parent vehshare), CodeWalker read-back survey, drive harness (load, wheels, stance, steer sweep to `fSteeringLock` at full bump and droop, every joint swept to its limit, collision coverage, breakable groups) and renders of the final file.
4. Looks are judged by a person: make at least 3 profiles and show renders of each before shipping one.

`car_harness.py` needs 4 wheels and a steering wheel.

## Liveries painted on the car's UV template

Liveries projected from flat side or top views read as stickers. Paint on the car's own UV template, panel by panel, in layers. Tools are in `scripts/livery/`.

1. Find the livery texture and its shader: a `vehicle_paint1/2/3` material named `[PRIMARY]`, `[SECONDARY]` or `[WHEEL]`. The texture is multiplied by that paint slot, so read the slot in carvariations `<indices>` (order: primary, secondary, pearl, wheel, interior, dashboard; white 134 shows the texture as painted; a black slot turns the art black). An untagged paint material carries a fixed `matDiffuseColor` in the model that carvariations cannot change: list with `yft_matcolor.ps1 -In car.yft`, patch with `rsc7_patch.py <in> <out> "0.68235296,0.8235294,1,0" "1,1,1,0"` (a byte patch: CodeWalker `Save()` also re-orders the collision bounds) and prove it with a `cw.ps1 toxml` diff of one line. paint3 liveries are decals on UVMap 1; some cars carry `_sign_1` and `_sign_2`: replace both.
2. Dump the template: `node scripts/pipeline.mjs livery uvpos <car.yft> <tex> <pos.json>`, then `node scripts/pipeline.mjs livery uvraster <pos.json> <map> 2048` gives `<map>.npz` (per-texel object, position, normal) and `<map>_panels.png` (islands coloured per part).
3. Test the pipeline before any art: `node scripts/pipeline.mjs livery testgrid <car> <map>.npz test.png` (10 cm grid and one label per panel), then render with `livery_shot.py <car.yft> out.png <tex>=test.png view=fl,rr,top,front` (also `side`, `rside`, `bottom`). First dump the game's shared vehicle textures once: `node scripts/pipeline.mjs livery vsrpf -gta <GTA V folder> -out <cars>/tex/vehshare`; without them trim and carbon render pale grey. One dump serves many car folders (`VEHSHARE=`). Alpha-only (A8) textures such as vehshare `black` sample as black in the game while Blender shows white. Every label must read the right way and the grid must stay square and continue across door gaps. `uvraster.py` prints `SHARED` per part (texels used by two parts or two sides, mirrored or stacked UV): no text there, only symmetric art.
4. Paint with `livery.Canvas`, in this order: base colour (match the unpainted parts that share the slot), panel colours by part mask (colour changes on real panel gaps or body lines), stripes by 3D height or distance (`cv.band(z, lo, hi, mask)`) so they meet at gaps, decals with `cv.stamp(img, mask, centre_xyz, width_m, up_hint, normal)` (default `mode="surface"` samples the art per texel at real panel coordinates, so text stays straight across creases; use `mode="affine"` on flat panels only; it warns above 10 % stretch and on shared texels), then `cv.dilate(16)` so mips do not pull seams. Check each decal sits on an outboard panel: an inner wall hides behind spare wheels.
5. Format: keep the texture name; DXT1 when the original alpha is all 255 (else DXT5), mips to 4x4, 2048 for sharp text; replace with `ytd_replace.ps1` (it verifies every other texture is byte-identical).
6. Judge renders, not the flat sheet: `livery_sheet.py <prefix> <out.jpg> <title> [reference.jpg]`. Hard fails: stretched or mirrored text, a stepped stripe, an unreadable mark, a sticker look.
7. Players see `_hi.yft` up close: render it too (the base `.yft` and `tex/<car>_hi/` beside it) and pixel-compare with the base render; many mod `_hi` files are only the base mesh again.
8. Paint every slot the game can pick, in every dictionary: list the names in `<car>.ytd` and `<car>+hi.ytd` and replace each `*_sign_N` in both. A spawn picks a random livery index, so one missed slot shows the old markings. A livery texture is not always named `*_sign_N`: find it by shader (`DiffuseSampler2` of `vehicle_paint3`, or markings in the `vehicle_paint1` diffuse).

## Before anything reaches a server

- Harness PASS, and a person has approved the look.
- The model name must not exist in the base game or on your server.
- A mod imported as an add-on must keep what it depends on:
  - **Handling:** a `handlingId` with no handling entry falls back to ADDER ("Couldn't find handling"). Copy the game entry under the new name.
  - **Texture parent:** a txd parent the mod ships itself can stall the model load ("model not loaded"). Check the name against your game build.
  - **Seat layout:** a custom `<layout>` needs the mod's `vehiclelayouts.meta`, else the ped cannot sit. Ship it only when it defines nothing but the mod's own names; a full copy of the game file overrides every car.
- Install with a backup and an undo. Handling feel, damage, lights at night, LOD switching and audio can only be proven by driving it in game.

## Traps (details in `references/technique.md`)

Sollumz link-attachment bug (patched at runtime by `carkit.enable()`); `obj.data` is the active LOD mesh; vertex group names live on the Mesh (name them on every LOD mesh); window bounds must be two thin planes; no even offset on solidify or inset; one geometry per shader needs the 5000-vertex split; harness thresholds only make sense against a game car.

