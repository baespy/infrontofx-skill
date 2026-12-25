---
name: car-forge
description: Builds or edits GTA V / FiveM cars in headless Blender with Sollumz (.yft, _hi.yft, .ytd, vehicles/handling/carvariations metas), paints liveries on the UV template, checks with a drive harness against a real game car. Use for ปั้นรถ, ทำรถ, แก้โมเดลรถ, ลายรถ, สติกเกอร์รถ, livery, yft, vehicle LOD. Not for handling-only tuning, garage scripts (infrontofx) or props (prop-forge).
---

# Car Forge

Builds a whole new car, edits an existing one, or paints a livery, and proves the file before anyone drives it. Everything runs through `node scripts/pipeline.mjs` (pack root), which finds Blender, CodeWalker, csc and Python and sets the paths. Read `references/technique.md` before changing a builder: bones, joints, LODs, shaders, light ids, glass, bounds, metas and traps T1 to T11, measured on 6 game cars.

## Quick path

```bash
node scripts/pipeline.mjs doctor
node scripts/pipeline.mjs setup
node scripts/pipeline.mjs car
```

1. `doctor` must say `CAN build a car`. It needs Windows, Blender with Sollumz, and `CAR_VANILLA`: the owner's own extracts (`<car>.yft`, `<car>.yft.xml`, `<car>_hi.*`, `meta/vehicles.meta`, `meta/handling.meta`, `carvariations.ymt.xml`). No game file is in this pack.
2. Pick the job in Choose. For a new car or livery, show 3 or 4 looks first (`concept-forge/SKILL.md`) and wait for the pick.
3. Once per donor car, calibrate: `car car_harness "$CAR_VANILLA/comet2.yft" "$CAR_VANILLA/meta/handling.meta" calib-comet2.json --handling-name COMET`. Game cars overlap tyre and body at full lock too, so a new car is compared with its donor, never with zero.
4. Build or edit, run the check of that job, open every render.
5. Report what the harness proved and what needs ต้องลองในเกม: driving feel, damage, night lights, LOD switch, sound.

(`car x y` above means `node scripts/pipeline.mjs car x y`.)

## Choose

| Job | Do |
| --- | --- |
| Edit a part, a material, a LOD | copy `scripts/car_edit.py`, change the edits, keep the manifest; `car edit_check <car> <work> [r,g,b]` compares with the game file: only the wanted changes may differ |
| New car | New car below |
| Livery, stickers, police paint | Livery below |
| Imported mod car | Before it reaches the server, below |
| Handling numbers only, garage, keys, fuel | Lua and metas: root `SKILL.md` |

## New car

1. Shape: `carshape.DEFAULT_PROFILE` or `profile` in the spec (width, floor, belt line, roof, glass width along the car). Preview in seconds: `car shape_preview 2 <out> spec.json`.
2. Spec: `{"name": "mycar", "donor": "<CAR_VANILLA>/comet2.yft.xml", "out": "<work>/build"}`; `"detail_set": 2` adds slim lamps, grille, diffuser, arch lips and wheel wells with steering room (`data/spec-detail2.json`).
3. `car car_build spec.json`, `car car_textures <name> <tex dir>`, then `car car_finish <build> <name> <tex dir>/<name>.ytd <out> comet2 COMET calib-comet2.json [paint] --drop-flag FLAG_BOOT_IN_FRONT`.
4. `car_finish` exits 0 only when the harness has no FAIL: load, wheels, stance, steering sweep at full bump and droop, every joint to its limit, collision cover, breakable groups.

The donor gives conventions only (bone names, flags, joint limits, masses, materials). Every mesh and bound is new.

## Livery

Art projected from flat side views reads as a sticker. Paint on the car's own UV template, panel by panel.

1. **Slot**: the texture is multiplied by its paint slot (`[PRIMARY]`, `[SECONDARY]`, `[WHEEL]`); read the slot in carvariations. White 134 shows the texture as painted, a black slot turns the art black. No tag means a fixed colour in the model: `livery yft_matcolor`, then `livery rsc7_patch`.
2. **Template**: `livery uvpos <car.yft> <tex> pos.json`, then `livery uvraster pos.json map 2048`.
3. **Prove it before any art**: `livery testgrid <car> map.npz test.png`, then `livery livery_shot <car.yft> out.png <tex>=test.png view=fl,rr,top,front`. Every label reads the right way and the grid runs straight over door gaps. `SHARED` texels are used by two sides: no text there.
4. **Paint** with `livery.Canvas` in this order: base, panel colours, stripes by 3D height (`cv.band`), decals (`cv.stamp`), then `cv.dilate(16)`.
5. **Save** under the same name: DXT1 when alpha is all 255, else DXT5, mips to 4x4, 2048 for sharp text; `livery ytd_replace` checks that every other texture is untouched.
6. **Judge renders, not the flat sheet**, of the base file and `_hi.yft` (players see `_hi` up close). Hard fails: stretched or mirrored text, a stepped stripe, a sticker look.
7. **Every slot**: replace each `*_sign_N` in `<car>.ytd` and `<car>+hi.ytd`; the game picks one at random.

## Before it reaches the server

- The model name exists neither in the game nor on this server. Back up first; install with an undo.
- Handling: a `handlingId` without an entry falls back to ADDER. Copy the entry under the new name.
- Texture parent: a txd parent the mod ships itself can stall the load ("model not loaded").
- Seats: a custom `<layout>` needs the mod's own `vehiclelayouts.meta`, holding only its own names; a full copy of the game file changes every car.

## Hard rules

- Real brand names and badges stay off the car; never copy meshes or art of another shop's car.
- Vertex group names live on every LOD mesh; window bounds are two thin planes; no even offset on solidify; split geometries at 5000 vertices (`car_finish` does it).
- Never touch `.fxap` files. Never pass a car on thresholds alone: the owner approves the look from renders.

## Done when

- [ ] `doctor` said `CAN build a car`, donor calibrated
- [ ] Harness or `edit_check` without FAIL; only the wanted changes differ from the game file
- [ ] Renders of base and `_hi` opened; owner approved the look
- [ ] Name, handling, layout and texture parent checked against the server
- [ ] Report in Thai separates ตรวจแล้ว from ต้องลองในเกม

## References

| Need | Open |
| --- | --- |
| Every command and spec key, liveries step by step | `references/workflow.md` |
| Bones, joints, LOD, shaders, lights, bounds, metas, traps T1 to T11 | `references/technique.md` |
| Fast search in it | `node scripts/lookup.mjs <words> --area car` |
| Full self-test (about 4 minutes, needs the game extracts) | `car selftest` |
