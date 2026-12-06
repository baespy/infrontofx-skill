---
name: weapon-forge
description: Builds FiveM weapon skin sets for 1nfx_weaponskin (Blender model, .ydr/.ytd, original .ypt hold/hit/kill particles, hit/kill screens, sounds, integration files) and splits AI weapon sets into slots. Use for สกินอาวุธ, weapon skin, ปั้นอาวุธ, ptfx, .ypt, particle, เสียงตี, เสียงฆ่า, or resources/[weapon] work. Not for props or maps (use prop-forge, map-forge).
---

# Weapon Forge

Bespoke FiveM weapon skin and VFX forge for `1nfx_weaponskin`: any style from first principles, models for all 7 slots plus 3D `Kill.Prop` finishers, vector decals, icons, original `.ypt` Hold/Hit/Kill particles, `center60_max_alpha=0` screens, sounds, integration files. Particles matter most to the owner: bespoke Hold, Hit and Kill per `references/particles.md`, each with a signature layer. Paths are relative to this folder; `$blender` is Blender 4.2.3 (`scripts/doctor.ps1` prints where; always `-t 10`). Full laws: `references/forge-laws.md`.

## Quick path

1. `scripts/doctor.ps1` -> READY or MISSING per tool. `references/server-catalog.md` lists taken names and open skins to study.
2. Brief: break the concept into silhouette and slot contract, form language, hardware, graphics, material and night contrast, Hold/Hit/Kill VFX (`references/universal-sculpt-craft.md`; style families are benchmarks, never presets).
3. Copy `templates/skin-spec.example.json` to `weapon_<id>/source/spec.json`; check originality (Hard rules).
4. Model: write `weapon_<id>/source/build_<id>.py` on `scripts/blender/lib_weapon_craft.py` (`WeaponForge`, `sculpt_sleek_cue`, `sculpt_tactical_knife`, `sculpt_sleek_bat`, `sculpt_bottle_vessel`, `sculpt_pistol_chassis`, `blade_loft`, `render_vector_decal`, `setup_clean_studio`, `pbr_*` shaders, `bake(..., pbr=True)`, `finish_weapon`; organic or kawaii only: `put_sdf_smooth`, `sculpt-forge`).
   - Poolcue stays sleek and straight (`max_r <= 0.021 m`, tip `<= 0.020 m`): no petals, wings or crystal bouquets (the "lotus" mistake) unless the owner asks for a wand.
   - Bottle and Knife read as a real ergonomic knife (`sculpt_tactical_knife`, `bolster <= 0.036 m`): no medieval crossguards, no cone spikes.
   - Surfaces split 70 / 20 / 10: matte base, CNC detail and graphics, 5-10% bold accent. No Voronoi crack noise, no pale white-on-silver with hair-thin inlays (midday sun turns them into white PVC): pair light panels with dark blocks (`#0c1018`) and saturated accents. Emissive shows the bake directly: keep bake lighting low.
   - Preview: `& $blender -t 10 -b --factory-startup --python-exit-code 1 -P build_<id>.py -- --preview`; open front, 3/4, close-up; iterate; bake 1024, icons, `.ydr`/`.ytd`; `validate_model.py` `RESULT fail=0`.
   - **Gate before bake and export:** `scripts/blender/qa_weapon.py --slot <slot> --final` must print `"pass":true`, and the `scripts/blender/review_shots.py` sheet (solid, then `--mode silhouette --tile 160`) must be opened and judged. Numbers alone never pass.
5. Particles: read `references/particles.md`, `vfx-weapon-field-study.md`, `bone-and-memory-safety.md`. Additive layers use `ptfx_sprite/RGB_soft` on premultiplied black (the builder does it). No large (`>= 0.8 m`) `normal`-blend cutouts over a ped, no raw white `shard` sheets: use a real `Kill.Prop`, sparks, glints, arcs, rings, ribbons, smoke. Effect length comes from the `.ypt` `duration`, not Lua; Hold must show something standing still. `ptfx.ps1 build` must say `RESULT ok`, 0 unexplained `WARN`.
6. Screens and sounds: Hit `<= 12-16%` coverage, Kill `<= 22-28%` with `center60_max_alpha == 0`; no AI scrollwork or flat triangles; Cycles perimeter renders or `render_clean_screens.py`; copy to `1nfx_weaponskin/html/img/effect` (+ `html/sound`) and `1nfx_preview/html/img/effect`; `scripts\new-skin.ps1 -Spec <spec.json> -OutRoot <[weapon]>` makes audio and patches. Inspect every image.
7. Export: Sollumz (ask before installing) or `export_ydr.py` (inside `finish_weapon`); `scripts\inspect-ydr.ps1 -Path <x.ydr> -Slot <slot>` until `RESULT fail=0`.
8. Gate: `references/bone-and-memory-safety.md` item by item on `.ydr`, `.ytd`/`.ypt`, meta (`<AttachBone>gun_root</AttachBone>`, at most 12 per block) and Lua.
9. Integrate only after owner approval: back up, follow `references/integration.md`, `scripts\check-skin.ps1 -SkinType <X>` until `RESULT fail=0`; run `scripts/catalog-weapons.ps1` and `scripts/sync-antigravity.ps1`. Owner tests in game.

## Choose

| Situation | Use |
| --- | --- |
| any custom weapon skin or `Kill.Prop` (primary) | `build_<id>.py` on `lib_weapon_craft.py` + `references/universal-sculpt-craft.md` |
| organic mascots, puffed text, drips, chibi heads | `WeaponForge.put_sdf_smooth()` or a `sculpt-forge` mesh via `forge.put_object()` |
| 1920x1080 screen overlay (`center60=0`) | `ScreenCanvas`, `render_clean_screens.py`, `render_fx_assets.py` |
| AI set or bought model | `split_ai_set.py` + `templates/ai-set.example.json`, `import_ai_model.py` |
| interactive modeling | `references/antigravity.md`; owner's live Blender 5.3: `references/live-blender-mcp.md` |
| hard-surface stack, wear, silhouette, 8 styles | `references/hardsurface-craft.md`, `scripts/blender/hardsurface_stack.py` |
| numeric QA and 6-angle sheet | `scripts/blender/qa_weapon.py`, `review_shots.py` |
| `.ypt` particles (94 sprites, 29 sheets, 79 archetypes, 36 themes) | `templates/ptfx-design.example.json` or `ptfx.ps1 new -Theme`, then `build`; study: `inspect`, `textures`, `decompile`, `census` |

## Hard rules

- **Bone and memory gate**, never skipped: `Gun_Root` at (0,0,0) identity, no child bones on the origin, `BlendWeights` sum 1.0, no NaN normals; Lua keeps `boneIndex` apart from `boneTag`, guards `DoesEntityExist` and `boneIndex ~= -1`, never spawns at world (0,0,0), gives every `Request*` a timeout and a release. Full list: `references/forge-laws.md`.
- **Particles**: never ship another creator's textures (`-AllowDerived` only for our own files); names start with the set id; at most 7 layers per effect; Hold and Hit use `gravity`, not `dir: "up"`; a sold set has a signature layer.
- **Originality**: style families are direction only; no copied models, logos, set names or mascots; no real trademarks.
- **Locked files**: never decrypt, extract or edit `.fxap` resources; the open-for-study list is in `references/forge-laws.md`.
- **System files**: `new-skin.ps1` never touches live files; back up meta, config and `items.json` first; SQL and restarts are the owner's call.
- **Paths and tools**: `-LiteralPath` for `[bracket]` folders (copy them with `robocopy`); scripts need only PowerShell 5.1 and Blender; never add Python or Node dependencies.
- **Collaboration**: other agents edit here too, check modified times; edit only `.claude/skills/infrontofx/weapon-forge`, never `.agents/`; sync after each edit.
- **Honest report**: split checked from untried in game; `RESULT ok` is structure, not in-game proof; previews are simulations. Owner results update `references/particles.md`.
- **Lua**: root standard, 4 spaces, double quotes, trailing commas, no comments.

## Done when

- [ ] Name free, originality checked, sheet and icons match the family DNA
- [ ] Particle build `RESULT ok`, no unexplained `WARN`; Hold, Hit, Kill plus a signature layer
- [ ] `qa_weapon.py --final` `"pass":true`, `review_shots.py` sheet opened
- [ ] `inspect-ydr.ps1` and `check-skin.ps1` `RESULT fail=0`; bone and memory gate passed
- [ ] Backups made; SQL and restarts left to the owner; catalog and Antigravity copy updated; report splits checked from untested

## References

`references/`: `forge-laws.md` (full laws, open study sets) · `bone-and-memory-safety.md` (pre-ship gate) · `universal-sculpt-craft.md` · `clean-studio-craft.md` · `hardsurface-craft.md` · `live-blender-mcp.md` · `antigravity.md` · `particles.md` (design JSON, recipes, proven facts) · `vfx-weapon-field-study.md` · `ptfx-format.md` · `modeling-pipeline.md` · `weapon-anatomy.md` · `screen-sound.md` · `integration.md` · `style-families.md` · `server-catalog.md` · `credits.md` · `workflow.md` (every script).
