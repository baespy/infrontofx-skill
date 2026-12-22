# Weapon Anatomy

All numbers were read from `.ydr` files of unlocked skins on the server (elys, extreme, lego, eclipse, halloween, white_rabbit), units in meters. Updatable server-wide statistics are in `server-catalog.md`

## Two kinds of skin

| Kind | Traits | Examples |
| --- | --- | --- |
| Newly sculpted model | 5k–40k tris, embedded texture or paired `.ytd` | elys, extreme, lego |
| Retexture of the original model | `.ydr` about 4 KB (106 tris, `_hi` 282 tris) with a same-named `.ytd` | `w_me_poolcue_kradikjuu`, `_event`, `_lv1` |

The second kind is light and fast, suited to gang or tier skins; if the brief does not need a new shape, offer this first

## Axis directions

- Melee weapons: long axis = `+Z`, origin at the hand, weapon tip toward `+Z`, butt toward `-Z`
  - **Bottle / Knife (short knife / karambit):** pommel (or finger ring) at `Z ≈ -0.048 to -0.055`; the grip center at the hand (`Z = +0.0123`) must sit exactly on axis `X = 0, Y = 0` (blade or handle must not tilt diagonally off the `+Z` axis); the guard (guard/tsuba) must start at `Z ≈ +0.032 to +0.038` right above the edge of the hand, and the blade tip at `Z ≈ +0.24 to +0.28`; handle and blade thickness `Y` about `0.020–0.042 m`
  - **Machete:** pommel at `Z ≈ -0.045`, grip finger grooves at `Z = -0.035 to +0.035` (`X = 0, Y = 0`), guard at `Z ≈ +0.038 to +0.080`, blade tip at `Z ≈ +0.41 to +0.48`; thickness `Y` about `0.025–0.046 m`
  - **Poolcue:** grip zones for the right hand (`Gun_GripR` at `Z = +0.0123`) and left hand (`Gun_GripL` at `Z = +0.4127`) must be smooth cylinders centered at `(X = 0, Y = 0)`; butt at `Z ≈ -0.10 to -0.13`
- Blade: flat in the XZ plane, thickness is Y, edge faces `+X`
- Knuckle duster: flat in the YZ plane, thickness is X (`[-0.011, +0.011]`), finger row along Z (`[-0.068, +0.068]`). **Important:** the palm ridge must be on the `+Y` side (`+0.022 to +0.025`) and the 4 finger holes + front studs/spikes must point toward `-Y` (`-0.065 to -0.080`); never flip 180°
- Gun: muzzle toward `+X`, top is `+Z`, grip goes down `-Z`; the grip must enclose `Gun_GripR (-0.0948, -0.0167, -0.0614)`, trigger around `(X = 0, Z = -0.008)`; gun body thickness `Y` no more than `0.034–0.052 m`, height `Z` within `[-0.11, +0.11]`
- Exception found: `white_rabbit_poolcue` puts the long axis on Y; do not imitate

## Size and budget (balance standard for every piece, Server Standard Bounding Box)

| Slot | Total length | X bounds (min…max) | Y bounds (min…max) | Z bounds (min…max) | Hand grip point (`Gun_GripR`) |
| --- | --- | --- | --- | --- | --- |
| **Bottle** (short knife / wakizashi) | **0.332 m** | `-0.042 … +0.036` | `-0.016 … +0.018` | **`-0.050 … +0.282`** | Grip at `Z ∈ [-0.040, +0.025]` must be exactly centered at `(X=0, Y=0)` |
| **Knife** (short knife / karambit) | **0.290 m** | `-0.048 … +0.038` | `-0.0165 … +0.0165` | **`-0.052 … +0.238`** | Grip at `Z ∈ [-0.020, +0.028]` must be exactly centered at `(X=0, Y=0)` |
| **Machete** (sword / machete) | **0.482 m** | `-0.038 … +0.038` | `-0.016 … +0.016` | **`-0.046 … +0.436`** | Grip axis (`Z ∈ [-0.038, +0.035]`) must stand straight along `+Z` at `(X=0, Y=0)` |
| **Knuckle** (knuckle duster) | **Z = 0.163 m** | **`+0.011 … +0.035`** | **`-0.062 … +0.024`** | **`-0.054 … +0.109`** | Palm ridge at `+Y` (`+0.024`), finger holes and spikes point to `-Y` (`-0.062`) |
| **Poolcue** (cue / spear / glaive) | **0.837 m** | `-0.027 … +0.027` | `-0.027 … +0.027` | **`-0.142 … +0.695`** | Grip range `Z ∈ [-0.08, +0.45]` must be on the center axis `(X=0, Y=0)` |
| **Revolver** (handgun) | **X = 0.332 m** | **`-0.119 … +0.213`** | **`-0.021 … +0.021`** | **`-0.125 … +0.088`** | Gun grip encloses `Gun_GripR (-0.0948, -0.0167, -0.0614)`, barrel points `+X` |

Target: 8,000–25,000 tris per piece; above 30,000 reduce (real maximum 36k is a special case). `.ydr` files average 1.0–1.2 MB

## Skin icon standard in `1nfx_assetsimg/items/` (Dual Icon Standard 96×96)

Every skin needs `96×96` RGBA transparent-background icons, both **2 sets**, in `1nfx_assetsimg/items/` and `weapon_<id>/assets/items/`:
1. **`COMPONENT_SKIN_<SLOT>_<ID>.png` (single weapon image with drop shadow)**:
   - **Bottle / Knife / Machete / Poolcue**: placed diagonally clockwise (`+32° to +42°`), handle at bottom left, tip pointing out top right, edge facing down toward bottom right
   - **Knuckle**: horizontal (`Horizontal`), palm ridge at the bottom, the 4 finger holes and spikes/demon head pointing up (image `+Y` up)
   - **Revolver**: grip at bottom left, muzzle angled up to top right (`~42°`)
2. **`skin_<slot>_<id>.png` (card pack image `"CARD SKIN"` 3D Blister Pack)**:
   - Use a `"CARD SKIN"` card tilted clockwise `~16°` with a clear plastic cover in front (`blister reflection`)
   - Every weapon sits inside the clear plastic frame above the `"CARD SKIN"` text (for `Knuckle`, stand it along the plastic box with the spiked side to the top left and the palm ridge on the right)

## Skeleton

Every skin keeps the original weapon's bones; positions are local to parent

| Slot | Bones |
| --- | --- |
| All melee | `Gun_Root (0,0,0)` → `Gun_GripR (-0.0456, 0.0020, 0.0123)` → `Gun_Main_Bone (0.0425, -0.0195, -0.0072)` |
| Poolcue | Same as melee + `Gun_GripL (0, 0, 0.4127)` |
| Revolver | 10 bones: `Gun_Root`, `Gun_GripR (-0.0948, -0.0167, -0.0614)`, `Gun_Main_Bone`, `gun_crane`, `gun_cylinder`, `Gun_VFX_Eject`, `WAPClip`, `Gun_Muzzle (0.2468, 0, 0.0389)`, `Gun_Trigger_Pr`, `Gun_Hammer` |

**Key Skeleton rules in `.ydr` (`export_ydr.py`):**
- `Gun_GripR` in GTA V **does not have identity rotation `(0,0,0,1)`**:
  - Melee / Poolcue: `Gun_GripR` has `rot = (0.618959, -0.106120, 0.017754, 0.778019)` and `Gun_Main_Bone` has the inverse rotation `(-0.618959, 0.106120, -0.017754, 0.778019)`, making the world matrix of `Gun_Main_Bone` (bone index `2`, which all vertices bind to) exactly Identity (`Inv[2] = Identity`). With `(0,0,0,1)` the weapon twists ~78° off in the hand
  - Revolver: `Gun_GripR` has `rot = (0.655222, -0.003139, 0.038073, 0.754470)` and `Gun_Main_Bone` has the inverse rotation `(-0.655223, 0.003139, -0.038074, 0.754469)`
- Bone tags must be computed with `ElfHashUpperCase % 0xFE8F + 0x170` (not `joaat & 0xFFFF`): `Gun_Root=0`, `Gun_GripR=18308`, `Gun_Main_Bone=3360`, `Gun_GripL=18302`, `gun_crane=18771`, `gun_cylinder=3562`, `Gun_VFX_Eject=28405`, `WAPClip=1477`, `Gun_Muzzle=17833`, `Gun_Trigger_Pr=56099`, `Gun_Hammer=24730`
- `ChildParentIndices` at `skel + 0x40` must not be NULL and `BoneHashTable` must include `Gun_Root` (`idx=0, tag=0`)
- The `.ytd` paired with `.ydr` must have `grcTextureDX11` + real DXT5 data (`texCount >= 1`, `sf=0x00020000`, `gf=0xD0000086`); never create an empty 66-byte `.ytd` (`texCount = 0`) because the game will not find textures

## Supported slots

| Config key | Item prefix | Attach point file | Note |
| --- | --- | --- | --- |
| `Poolcue` | `skin_p_` | `weaponpoolcue.meta` | |
| `Bottle` | `skin_b_` | `weaponbottle.meta` | The actual model may be a scepter/short knife; need not be a bottle |
| `Knuckle` | `skin_k_` | `weaponknuckle.meta` | |
| `Machete` | `skin_m_` | `weaponmachete.meta` | |
| `Revolver` | `skin_r_` | `weaponrevolver.meta` | The actual model is usually a modern handgun shape |
| `Knife` | `skin_knife_` | `weapons.meta` | Only STLGreen and Rainbow exist |
| `Bat` | `skin_bat_` | `weapons.meta` | **No `config/weapons/bat.lua` yet**, so Bat skins do not work until this file is added |
| `Dagger` | - | - | Has config but `skins = {}` |

## Design ideas per slot

Every family in `style-families.md` uses the same structure: "two-tone material body + one kind of relief pattern + one hanging piece"

- **Poolcue/Bat:** split into 4 zones: grip, collar, shaft, tip. The focal point is on top (`topper`: `mascot`, `wings`, `shell`, `dragon`) or spiral wrapped (`wrap`: `scale`, `dragon`, `thorn`, `chain`)
- **Bottle:** choose the shape with `style.bottle_type`: `bottle` (crown-jag bottle), `scepter` (heart/winged scepter like ELYS/BALDWIN), `balisong` (butterfly knife like RYX), `war_pick` (double-headed war sickle like OUTCAST), or `katana` (samurai sword ~0.80 m long)
- **Machete/Knife:** two-layer 3D blade (slim front edge + shinogi ridge + blood groove `fuller`), pattern on the blade face and finger-grooved handle (`handle()`)
- **Knuckle:** choose the shape with `style.knuckle_type`: `standard` (4-ring knuckle + studs), `blade_knuckle` (knuckle with twin blades like RYX), `lace_fan` (lace fan knuckle like BALDWIN), or `jaw_shield` (demon jaw armor knuckle like OUTCAST)
- **Revolver:** patterns at two spots, slide and grip; supports `optic` (holographic sight), `tac_light` (under-barrel flashlight), `dragon_slide` (dragon head on slide) and `wings_slide` (wings on slide sides); ornaments must not block the sight
