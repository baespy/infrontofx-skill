# Integration

`scripts/new-skin.ps1` creates the `weapon_<id>` folder with `patches/` and `assets/effect/` without touching live files. The steps below import it into the system

Before editing system files, back up outside `resources` per the guidance in `weapon_core/README.components.md`, e.g. `_backup/<timestamp>_<id>/`

## Paths in `mainserver` and the PowerShell `-LiteralPath` rule

In the `mainserver` workspace system files are laid out as:

- System resources `[1nfx]`: `resources\[resources]\[1nfx]\1nfx_weaponskin`, `1nfx_inventory`, `1nfx_assetsimg`
- Weapon resources `[weapon]`: `resources\[resources]\[weapon]\weapon_core`, `weapon_<id>`
- Main item registry: `resources\[core]\1nfx_core\items.json` (or `es_extended/items.json` on older servers; `check-skin.ps1` supports both automatically)

**Mandatory rules for PowerShell on Windows:**
- Paths containing `[resources]`, `[1nfx]`, `[weapon]` or `[core]` **must always be passed with `-LiteralPath`**, because `-Path` treats `[...]` as a wildcard and returns nothing without an error
- **Never use `Copy-Item -LiteralPath "$src\*"`** when `$src` has square brackets (fails silently in PowerShell 5.1 because `*` is not expanded in `-LiteralPath` mode); back up or copy folders with `robocopy $src $dst /E` or copy file by file with `[System.IO.File]::Copy($srcFile, $dstFile, $true)`

| # | Target file | Action | Data from |
| --- | --- | --- | --- |
| 1 | `[weapon]/weapon_<id>/stream/` | Place `.ydr` and `.ytd` named exactly `<Model>` | Sollumz or `export_ydr.py` |
| 2 | `[weapon]/weapon_core/data/weaponcomponents.meta` | Insert after the last `COMPONENT_SKIN_*` | `weaponcomponents.insert.xml` |
| 3 | `[weapon]/weapon_core/data/weapons/weapon<slot>.meta` | Insert into the last `<AttachBone>gun_root</AttachBone>` block that still has no more than 11 `<Item>` (**never more than 12 per block**; if 12 is full open a new `<AttachBone>gun_root</AttachBone>` block after it, and **never insert into `WAPClip`!** For `revolver` also add to `weapons_revolver_mk2.meta`, and `bat` is in `weapons.meta` under `WEAPON_BAT`) | `weapon<slot>.attach.insert.xml` |
| 4 | `[weapon]/weapon_core/data/weaponarchetypes.meta` | Insert in `<InitDatas>` after `wm_elys_*` | `weaponarchetypes.insert.xml` |
| 5 | `[1nfx]/1nfx_weaponskin/config/weapons/<slot>.lua` | Add to `skins` (when opening a new slot such as `bat`, create `config/weapons/bat.lua`, add it to `fxmanifest.lua`, set `hidden_weapons.Bat = false` in `config.mixing.lua`, and set `WEAPON_BAT = true` in `1nfx_inventory/config/config.weaponskin.lua`) | `weapon_config.insert.lua` |
| 6 | `[1nfx]/1nfx_weaponskin/config/skins/<id>.lua` + `fxmanifest.lua` | Copy the skin file, and **always add `"config/skins/<id>.lua"` to `shared_scripts` in `1nfx_weaponskin/fxmanifest.lua` before the `"core/sh_mixing.lua"` line** (no glob!) | `<id>.skin.lua` |
| 7 | `[1nfx]/1nfx_weaponskin/html/img/effect/` and `html/sound/` | Copy the full-screen image `1920×1080` (`center alpha = 0`) into `html/img/effect/` and place `.wav` sounds in both `html/sound/` and `html/img/effect/` so both the `1nfx_weaponskin` NUI and `1nfx_preview` load all sounds | `assets/effect/` |
| 8 | DB table `items` | Run SQL with the owner confirming | `<id>.items.sql` |
| 9 | `[core]/1nfx_core/items.json` (or `es_extended/items.json`) | Add entry, mind the JSON commas | `es_extended.items.insert.json` |
| 10 | `[1nfx]/1nfx_assetsimg/items/` | Two `96×96` RGBA transparent icons, names: (1) item card pack icon `skin_<prefix>_<id>.png` (e.g. `skin_b_lego.png`, `skin_p_lego.png`, `skin_k_lego.png`, `skin_m_lego.png`, `skin_r_lego.png`, `skin_bat_lego.png`) and (2) weapon icon `COMPONENT_SKIN_<SLOT>_<ID>.png` (never paste a `1920×1080` full-screen image over them!) | `icon_<slot>.png` / paired `96×96` renders |
| 11 | `[1nfx]/1nfx_inventory/config/config.item.lua` | Add to both `action.use` and `action.give` so the item can be used and passed in inventory | `inventory_use.insert.lua` |

Notes:

- Per-resource skin files need no `data_file` unless there is a `.ytyp` (e.g. `Kill.Prop` or a weapon model bound to `clipDictionary` with `clip@<model>.ycd`); then add `data_file "DLC_ITYP_REQUEST" "stream/<name>.ytyp"` to `fxmanifest.lua`
- If using your own `.ypt`, place it in `stream/` of `weapon_<id>`; the internal dictionary name must always match the file name (`<id>.ypt` or `<id>_fx.ypt`); never rename only the outer file
- **NUI and dual icon size rule (`Dual 96×96` vs `1920×1080`):** `Hit.Screen` / `Kill.Screen` images (`*effect.png`) must be `1920×1080` RGBA with the central `60% × 60%` zone at `alpha = 0`, while icons `1nfx_assetsimg/items/<item>.png`, including `skin_b_<id>.png` / `skin_p_<id>.png` in `html/img/effect/` (if present), **must be `96×96` only** (real bug found in the old `weapon_lego`, which copied a `1920×1080` image over `skin_b_lego.png` and `skin_p_lego.png`, making the NUI decode 237 times more pixels than needed)
- Real `DamagePlayback` rules in `1nfx_weaponskin/core/sh_mixing.lua:304–352`:
  - `Poolcue` and `Bottle` slots on a hit that does not kill (`not died`) play both `Hit.Effect` (`effects.hit`) and `Hit.Screen`, but do not fall back to `Kill.Effect` if `Hit.Effect` is empty (and do not spawn `Kill.Prop`), so always define `Hit.Effect` for every slot
  - `Revolver` always forces `phase = "hit"` (even if that bullet kills!) and falls back to `Kill.Effect` only when `Hit.Effect` is not set, so `Hit.Effect.Revolver` must be designed to read sharply at `scale = 1.0`, and if there is a 3D Finisher Prop (`Kill.Prop`) on `Revolver`, **put `on_hit = true` in the first entry of `Kill.Prop.Revolver`**; full details in `references/vfx-weapon-field-study.md`
- Gang skins add `gang_id` in `weaponEffects`, which excludes them from mixing
- Per-skin mix exclusion is in `config/config.mixing.lua`

## Bone and memory gate before import (`references/bone-and-memory-safety.md`)

Before loading a new skin into the server, check every item of `references/bone-and-memory-safety.md`:

1. **`.ydr` skeleton and matrices:** `inspect-ydr.ps1` must give `fail=0` for every slot (`Gun_Root` identity at `(0,0,0)`, child bones not stacked at origin, `ChildParentIndices` in full sets of 4 pairs, `BlendWeights` sum = `1.0`)
2. **`AttachPoints` in `weapons/*.meta`:** every `<AttachBone>gun_root</AttachBone>` block has no more than 12 `<Item>`, and no skin accidentally placed in a `WAPClip` block
3. **Lua-side safety (`1nfx_weaponskin`):** every PTFX/Prop attach checks `DoesEntityExist` and `boneIndex ~= -1` before calling natives, separates `boneIndex` (`StartParticleFxLoopedOnEntityBone`) from `boneTag` (`StartParticleFxNonLoopedOnPedBone`), does not keep permanent `ParticlePinnedAssets` for non-looped FX, and has PTFX/Model/AnimDict cleanup hooks on weapon switch, skin switch, Ped model change, death and `onResourceStop`
4. **VRAM and Particle budget:** `.ytd` per piece is DXT1/DXT5 with mipmaps no larger than `4 MB`, `.ypt` no more than `8 MB`, and no `Wait(0)` loop while holding a skin idle

## Loading into game

`weapon_core` must load before `1nfx_inventory`, `1nfx_utilities`, `1nfx_weaponskin`. Meta edits need a **full server restart and reconnect** because weapon metadata does not reload midway. Check that `weapon_<id>` is ensured the way the real `server.cfg` does it

## Completeness check

```powershell
& '.claude\skills\infrontofx\weapon-forge\scripts\check-skin.ps1' -SkinType <SkinType>
```

(or pass `-Root '<project>\resources\[resources]\[1nfx]'`; the script finds the parallel `[weapon]` folder and `[core]\1nfx_core\items.json` automatically)

Checks: skin config, meta component, attach point (including `weapons_revolver_mk2.meta`), archetype, `.ydr`, texture, item, inventory use button, icons, image and sound files, particle names in `.ypt`, scale/volume/duration values; ends with `RESULT fail=N warn=N` and exit code 1 when there is a FAIL

Every time before putting a new `.ydr` in game, pass `scripts\inspect-ydr.ps1 -Path <file> -Slot <slot>`, which checks structure against rules measured from real server models. Passing does not guarantee the game loads it, but failing means it should not be imported

## In-game QA

Things scripts cannot check must be viewed in game:

- [ ] Equipping the skin from the menu shows the model, not a blob or missing
- [ ] Hand grips the handle correctly, standing and attacking
- [ ] Poolcue left hand grips at `Gun_GripL`
- [ ] Revolver muzzle matches the flash, fires normally
- [ ] First-person view does not block the screen
- [ ] Preview menu plays Hold/Hit/Kill correctly
- [ ] Hit a real player: victim sees image + sound, killer hears the kill sound
- [ ] After switching skins back and forth no Hold particle lingers
- [ ] `resmon` does not spike when many players hold this skin
